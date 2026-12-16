"""Business rules at the series / single-image queue boundary."""

from copy import deepcopy
import json
from pathlib import Path

import pytest
from sqlalchemy import select

from app.api import prompt_recipes
from app.config import get_settings
from app.core import queue
from app.db import database
from app.db.models import GeneratedArtifact, GeneratedImage
from app.db.series import SeriesAttempt
from app.db.series_catalog import SeriesEntry, SeriesImport
from app.services import comfyui_history_watcher, series_worker as worker
from .test_recipe_admission import recipe_generation
from .test_recipe_capture import RecipeExecution


class Server(RecipeExecution):
    def __init__(self):
        super().__init__()
        self.sent = {}
        self.lose_reply = False
        self.error = False

    def submit_prompt(self, workflow, *, extra_data):
        pid = f"prompt-{len(self.sent)}"
        self.sent[pid] = [1, pid, workflow, extra_data]
        if self.lose_reply:
            raise TimeoutError()
        return pid

    def get_history(self, prompt_id):
        if self.error:
            return {prompt_id: {"status": {"status_str": "error"}, "outputs": {}}}
        return super().get_history(prompt_id)

    def get_full_history(self):
        return {pid: {**self.get_history(pid)[pid], "prompt": info} for pid, info in self.sent.items()}


@pytest.fixture
def series_runtime(client, recipe_generation, tmp_path, monkeypatch):
    document, _, _ = recipe_generation
    saved = client.post("/api/recipes", json=document)
    assert saved.status_code == 201, saved.text
    monkeypatch.setattr(get_settings(), "gallery_dir", str(tmp_path / "originals"))
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    queue._reset_for_test()
    worker.enable()
    yield Server()
    worker.disable()
    queue._reset_for_test()


@pytest.fixture
def series(series_runtime):
    with database.SessionLocal() as db:
        db.add(SeriesImport(id="book", sha256="a" * 64, sheet="Sheet", active=True))
        db.add_all([SeriesEntry(import_id="book", a=action, b="b", c="c", d="d", e=action)
                    for action in ["open", "closed", "full", "empty"]])
        db.commit()
    return series_runtime


def _request(client, key="one", ids=(1, 2), **options):
    selection = None if ids is None else {"count": len(ids), "entry_ids": ids}
    response = client.post("/api/series/preview", json={
        "recipe_id": "cup", "subject": "orange", "selection": selection, **options,
    })
    assert response.status_code == 200, response.text
    return {"request_key": key, "preview": response.json()}


def _start(client, body=None):
    response = client.post("/api/series/start", json=body or _request(client))
    assert response.status_code == 200, response.text
    return response.json()


def _run(client, n=1):
    return client.get(f"/api/series/runs/{n}").json()


def _generate(server):
    worker.tick(server)
    queue._process_pending(server)
    queue._check_running_complete(server)


def test_admission_replays_before_live_rechecks_and_freezes_the_order(client, series):
    body = _request(client, ids=(2, 1), overrides={"seed_policy": "fixed"})
    client.delete("/api/series/catalog/entries/3?revision=1")
    result = _start(client, body)
    client.delete("/api/series/catalog/entries/2?revision=1")
    assert _start(client, body) == result
    assert [i["entry"]["id"] for i in result["items"]] == [2, 1]
    other = deepcopy(body)
    other["preview"]["subject"] = "green"
    for request, code in ((other, "series_request_conflict"),
                          ({**body, "request_key": "new"}, "series_preview_stale")):
        assert client.post("/api/series/start", json=request).json()["detail"]["code"] == code
    _generate(series)
    row = _run(client)["items"][0]
    assert row["status"] == "completed", row
    with database.SessionLocal() as db:
        artifact = db.get(GeneratedArtifact, row["artifact_id"])
        source = json.loads(artifact.metadata_json)["prompt_recipe_source"]
        assert source["positive_prompt"] == row["entry"]["positive_prompt"]
        assert source["sampling"]["seed"] == row["seed"] == str(2**63 - 1)
        assert source["replaceable_positions"] == [1]


def test_stale_recipe_or_modified_preview_cannot_start(client, series, tmp_path):
    request = _request(client)
    bad = deepcopy(request)
    bad["preview"]["items"][0]["positive_prompt"] = "another"
    assert client.post("/api/series/start", json=bad).status_code == 409
    bad = deepcopy(request)
    bad["preview"]["images_per_group"] = 2
    assert client.post("/api/series/start", json=bad).status_code == 409
    bad = deepcopy(request)
    bad["preview"]["overrides"]["steps"] = bad["preview"]["sampling"]["steps"] = 32
    assert client.post("/api/series/start", json=bad).status_code == 409
    path = tmp_path / "recipes/cup.json"
    path.write_bytes(path.read_bytes() + b" ")
    assert client.post("/api/series/start", json=request).status_code == 409


def test_single_fifo_slot_skips_paused_series_and_drains_in_maintenance(client, series):
    _start(client)
    _start(client, _request(client, "two"))
    worker.tick(series)
    worker.tick(series)
    assert len(queue.get_status()["queue_pending"]) == 1
    client.post("/api/series/runs/1/pause")
    assert not worker.idle()
    _generate(series)
    assert _run(client)["status"] == "paused"
    _generate(series)
    assert _run(client, 2)["completed"] == 1
    client.post("/api/series/runs/1/resume")
    worker.disable()
    worker.tick(series)
    assert worker.idle()
    worker.enable()
    _generate(series)
    assert _run(client)["status"] == "completed"
    assert _run(client, 2)["outstanding"] == 1


def test_ordinary_queue_stays_available_while_other_series_rows_remain_durable(client, series):
    _start(client)
    _start(client, _request(client, "two"))
    worker.tick(series)
    ordinary = queue.submit({"prompt": "ordinary cup", "template": "default"})
    _generate(series)
    worker.tick(series)
    assert [row["job_id"] for row in queue.get_status()["queue_pending"]] == [ordinary]
    assert _run(client)["completed"] == 1
    assert _run(client, 2)["status"] == "queued"
    assert queue.cancel(ordinary)
    _generate(series)
    assert _run(client)["status"] == "completed"


def test_missing_pinned_resource_pauses_before_dispatch(client, series, tmp_path):
    _start(client)
    (tmp_path / "checkpoint.safetensors").write_bytes(b"changed")
    worker.tick(series)
    assert _run(client)["status"] == "paused"
    assert worker.idle() and not any(queue.get_status().values())


def test_restart_before_intent_reuses_reserved_job(client, series):
    _start(client)
    worker.tick(series)
    job_id = _run(client)["items"][0]["job_id"]
    queue._reset_for_test()
    _generate(series)
    assert _run(client)["items"][0]["job_id"] == job_id
    assert len(series.sent) == 1


def test_lost_ack_reconciles_by_marker_without_external_duplicate(client, series, monkeypatch):
    _start(client)
    series.lose_reply = True
    _generate(series)
    queue._reset_for_test()
    monkeypatch.setattr(comfyui_history_watcher, "_process_external_prompt", lambda *args: pytest.fail())
    comfyui_history_watcher._poll_once(series)
    worker.tick(series)
    assert _run(client)["completed"] == len(series.sent) == 1


def test_unknown_outcome_waits_for_idle_then_skips_to_next_row(client, series, monkeypatch):
    _start(client)
    series.lose_reply = True
    _generate(series)
    monkeypatch.setattr(series, "get_full_history", lambda: {})
    with monkeypatch.context() as patch:
        for state in ({}, {"queue_running": [[1, "active"]], "queue_pending": []}):
            patch.setattr(series, "get_queue", lambda: state)
            worker.tick(series)
            assert not worker.idle()
    series.lose_reply = False
    worker.tick(series)
    assert client.post("/api/series/runs/1/items/0/retry").status_code == 409
    _generate(series)
    result = _run(client)
    assert result["status"] == "partial"
    assert result["needs_review"] == result["completed"] == 1
    assert len(series.sent) == 2


def test_confirmed_failure_retries_only_that_row_with_same_seed(client, series):
    original = _start(client)
    series.error = True
    _generate(series)
    assert _run(client)["failed"] == 1
    series.error = False
    assert client.post("/api/series/runs/1/items/0/retry").status_code == 200
    _generate(series)
    assert _run(client)["completed"] == 1
    with database.SessionLocal() as db:
        attempts = list(db.scalars(select(SeriesAttempt).order_by(SeriesAttempt.prompt_id)))
        assert [a.state for a in attempts] == ["failed", "completed"]
        assert attempts[0].item_id == attempts[1].item_id
        assert all(a.source["sampling"]["seed"] == original["items"][0]["seed"] for a in attempts)


def test_published_png_recovers_once_even_with_lost_history(client, series, monkeypatch):
    _start(client, _request(client, ids=(1,)))
    with monkeypatch.context() as patch:
        def interrupted(*args):
            raise OSError()
        patch.setattr(worker, "_link", interrupted)
        _generate(series)
    queue._reset_for_test()
    monkeypatch.setattr(series, "get_history", lambda pid: {})
    worker.tick(series)
    worker.tick(series)
    result = _run(client)
    assert result["status"] == "completed"
    with database.SessionLocal() as db:
        image = db.scalars(select(GeneratedImage)).one()
        artifact = db.scalars(select(GeneratedArtifact)).one()
        assert image.job_id == artifact.job_id == result["items"][0]["job_id"]
        path = Path(get_settings().gallery_dir) / image.image_path
        assert path.read_bytes() == series.content
        path.rename(path.with_suffix(".moved"))
    assert _run(client)["needs_review"] == 1
    assert len(series.sent) == 1


def test_late_receipt_resolves_only_the_marked_job_without_resubmitting(client, series, monkeypatch):
    _start(client, _request(client, ids=(1,)))
    series.lose_reply = True
    _generate(series)
    with monkeypatch.context() as patch:
        patch.setattr(series, "get_full_history", lambda: {})
        worker.tick(series)
    assert _run(client)["needs_review"] == 1
    monkeypatch.setattr(worker, "_last_history_check", float("-inf"))
    worker.tick(series)
    worker.tick(series)
    assert _run(client)["completed"] == len(series.sent) == 1
    job_id = _run(client)["items"][0]["job_id"]
    assert client.get(f"/api/generate/job/{job_id}").json()["status"] == "completed"


def test_malformed_failure_output_does_not_authorize_retry(client, series, monkeypatch):
    _start(client)
    monkeypatch.setattr(series, "get_history", lambda pid: {
        pid: {"status": {"status_str": "error"}, "outputs": {"9": {"images": [{}]}}}
    })
    _generate(series)
    worker.tick(series)
    assert _run(client)["needs_review"] == 1
    assert client.post("/api/series/runs/1/items/0/retry").status_code == 409


def test_replaced_original_is_not_presented_as_a_valid_result(client, series):
    _start(client, _request(client, ids=(1,)))
    _generate(series)
    row = _run(client)["items"][0]
    path = Path(get_settings().gallery_dir) / "series" / (row["job_id"] + ".png")
    path.write_bytes(b"wrong")
    assert client.get("/api/series/runs").json()["items"][0]["needs_review"] == 1
    assert _run(client)["items"][0]["original_url"] is None


def test_random_seeds_are_bound_once_per_image_even_on_retry(client, series):
    body = _request(client, ids=(2, 1), images_per_group=2)
    view = body["preview"]
    assert view["original_sampling"]["seed_policy"] == "fixed"
    assert view["sampling"]["seed_policy"] == "random" and view["sampling"]["seed"] is None
    first, second = view["items"]
    original = _start(client, body)
    assert _start(client, body) == original
    assert original["images_per_group"] == 2
    assert [item["entry"] for item in original["items"]] == [first, first, second, second]
    seeds = [item["seed"] for item in original["items"]]
    assert len(set(seeds)) == 4 and all(seed.isdecimal() for seed in seeds)
    series.error = True
    _generate(series)
    assert client.post("/api/series/runs/1/items/0/retry").status_code == 200
    series.error = False
    _generate(series)
    assert _run(client)["completed"] == 1
    assert all(str(info[2]["3"]["inputs"]["seed"]) == seeds[0] for info in series.sent.values())


def test_subject_only_repeats_without_a_catalog_or_replaceable_slot(client, series_runtime):
    body = _request(client, ids=None, images_per_group=200)
    entry, = body["preview"]["items"]
    assert entry["id"] is None and entry["positive_prompt"] == "a cup,orange"
    run = _start(client, body)
    assert run["total"] == 200 and len({item["seed"] for item in run["items"]}) == 200
    _generate(series_runtime)
    assert _run(client)["completed"] == 1
    assert series_runtime.sent["prompt-0"][2]["6"]["inputs"]["text"] == entry["positive_prompt"]


def test_total_image_limit_counts_repeats_at_preview_and_admission(client, series):
    excessive = {
        "recipe_id": "cup", "subject": "orange", "selection": {"count": 2}, "images_per_group": 101,
    }
    assert client.post("/api/series/preview", json=excessive).status_code == 422
    assert client.post("/api/series/preview", json={
        **excessive, "selection": None, "images_per_group": 201,
    }).status_code == 422
    body = _request(client, images_per_group=100)
    tampered = deepcopy(body)
    tampered["preview"]["images_per_group"] = 101
    assert client.post("/api/series/start", json=tampered).status_code == 422
    assert _start(client, body)["total"] == 200


def test_full_series_preserves_200_positions_for_sheet_rows_manual_order_and_locks(client, series_runtime):
    with database.SessionLocal() as db:
        db.add(SeriesImport(id="book", sha256="a" * 64, sheet="Sheet", active=True))
        db.flush()
        db.add_all(SeriesEntry(import_id="book", source_row=n, a=f"pose {n}", b="b", c="c", d="d",
                               e=f"cup {n}") for n in range(2, 203))
        db.commit()
    rows = {"count": 200, "row_start": 2, "row_end": 201}
    preview = _request(client, selection=rows)["preview"]
    assert [item["source_row"] for item in preview["items"]] == list(range(2, 202))
    excessive = client.post("/api/series/preview", json={
        "recipe_id": "cup", "subject": "orange", "selection": {**rows, "row_end": 202},
    })
    assert excessive.status_code == 422 and excessive.json()["detail"]["code"] == "series_range_invalid"
    ids = [item["id"] for item in reversed(preview["items"])]
    manual = _request(client, ids=ids)["preview"]
    locked = _request(client, selection={"count": 200, "locked": dict(enumerate(ids))})
    assert [item["id"] for item in manual["items"]] == ids
    assert [item["entry"] for item in _start(client, locked)["items"]] == manual["items"]


def test_run_overrides_reach_every_workflow_and_leave_the_saved_recipe_untouched(
    client, series, recipe_generation, tmp_path, monkeypatch,
):
    _, _, ordinary = recipe_generation
    monkeypatch.setattr(prompt_recipes, "generation_object_info", lambda: {
        "KSampler": {"input": {"required": {
            "sampler_name": [["dpmpp_2m", "euler"]], "scheduler": [["normal", "karras"]],
        }}},
    })
    path = tmp_path / "recipes/cup.json"
    saved = path.read_bytes()
    original = json.loads(saved)["sampling"]
    overrides = {
        "seed_policy": "fixed", "seed": "9007199254740993", "width": 768, "height": 1024,
        "sampler_name": "euler", "scheduler": "karras", "steps": 32, "cfg": 5.5, "denoise": 0.8,
    }
    body = _request(client, ids=(1,), images_per_group=2, overrides=overrides)
    assert body["preview"]["original_sampling"] == original
    run = _start(client, body)
    assert run["sampling"] == body["preview"]["sampling"] == overrides
    assert [item["seed"] for item in run["items"]] == [overrides["seed"]] * 2
    _generate(series)
    _generate(series)
    assert _run(client)["completed"] == len(series.sent) == 2
    for _, _, workflow, _ in series.sent.values():
        sampler = workflow["3"]["inputs"]
        assert sampler["seed"] == int(overrides["seed"])
        for key in ("sampler_name", "scheduler", "steps", "cfg", "denoise"):
            assert sampler[key] == overrides[key]
        assert workflow["5"]["inputs"] == {"width": 768, "height": 1024, "batch_size": 1}
    assert path.read_bytes() == saved
    assert _request(client)["preview"]["sampling"] == {**original, "seed_policy": "random", "seed": None}
    assert client.post("/api/recipes/generate", json={"recipe_id": "cup"}).status_code == 201
    assert ordinary[0]["prompt_recipe_source"]["sampling"] == original
