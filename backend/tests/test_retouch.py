"""Owner actions and recovery for prompt-free Gallery retouch."""
import io
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.db import database
from app.db.models import GeneratedImage, PublishApproval
from app.main import app
from app.services import retouch, retouch_worker as worker

API = "/api/retouch"


@pytest.fixture
def owner(tmp_path, monkeypatch):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    monkeypatch.setattr(get_settings(), "gallery_dir", str(gallery))
    with database.SessionLocal() as db:
        for number in (1, 2):
            Image.new("RGB", (104, 152), (150, 120, number * 40)).save(gallery / f"{number}.png")
            db.add(GeneratedImage(id=number, image_path=f"{number}.png"))
        db.commit()
    return TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1234))


def run(owner, **overrides):
    body = dict(image_ids=[1], request_id="save-1", settings={"ai": 0, "long_edge": 0})
    response = owner.post(API + "/runs", json={**body, **overrides})
    assert response.status_code == 200, response.text
    return response.json()


def test_manual_retouch_preserves_original_and_replays_request(owner):
    path = Path(get_settings().gallery_dir) / "1.png"
    original = path.read_bytes()
    first = run(owner)
    assert first == run(owner)
    worker.tick()
    state = owner.get(API + "/state?image_id=1").json()
    job, = state["jobs"]
    assert job["status"] == "completed", job
    assert Image.open(io.BytesIO(owner.get(job["url"]).content)).size == (104, 152)
    with database.SessionLocal() as db:
        assert db.query(GeneratedImage).count() == 2
        assert not db.query(PublishApproval).count()
    assert path.read_bytes() == original and state["pinned_id"] is None


def test_only_latest_edit_survives_stale_tab(owner):
    url = API + "/drafts/1"
    change = {"revision": 0, "settings": {"saturation": 93}}
    assert owner.post(url, json=change).json()["revision"] == 1
    assert owner.post(url, json={**change, "settings": {}}).status_code == 409
    assert owner.get(API + "/state?image_id=1").json()["draft"]["settings"]["saturation"] == 93


def test_old_preset_revision_remains_reproducible(owner):
    first = owner.post(API + "/presets", json={"name": "Print", "settings": {"ai": 25}}).json()
    updated = {key: first[key] for key in ("name", "id", "revision")}
    updated["settings"] = {"ai": 70}
    assert owner.post(API + "/presets", json=updated).json()["revision"] == 2
    assert owner.post(API + "/presets", json=updated).status_code == 409
    with database.SessionLocal() as db:
        assert retouch.get_preset(db, first["id"], 1)["settings"]["ai"] == 25
        assert retouch.get_preset(db, first["id"])["settings"]["ai"] == 70


def test_preview_cannot_be_pinned_or_cancel_another_run(owner):
    preview = run(owner, preview=True, crop=dict(x=0.25, y=0.25, width=0.5, height=0.5))
    worker.tick()
    key = preview["jobs"][0]["id"]
    assert owner.post(API + "/images/1/pin", json={"job_id": key}).status_code == 409
    batch = run(owner, request_id="new-batch", image_ids=[1, 2])
    url = API + "/runs/" + batch["run_id"]
    assert all(j["status"] == "paused" for j in owner.post(url + "/pause", json={}).json()["jobs"])
    worker.tick()
    assert all(j["status"] == "queued" for j in owner.post(url + "/resume", json={}).json()["jobs"])
    worker.tick()
    assert sorted(j["status"] for j in owner.post(url + "/cancel", json={}).json()["jobs"]) == ["canceled", "completed"]


def test_recovery_never_resends_unknown_submission(owner):
    job = run(owner)["jobs"][0]
    with database.SessionLocal() as db:
        stored = db.get(retouch.RetouchJob, job["id"])
        stored.status, stored.attempt = "sending", "lost-reply"
        db.commit()

    class Empty:
        def get_full_history(self):
            return {}

        def get_queue(self):
            return {"queue_running": [], "queue_pending": []}

        def submit_prompt(self, *args, **kwargs):
            pytest.fail("Resubmitted after ambiguous timeout")

    worker.tick(Empty())
    with database.SessionLocal() as db:
        assert db.get(retouch.RetouchJob, job["id"]).status == "uncertain"


def test_edited_file_cannot_inherit_a_mask_from_an_older_tab(owner):
    state = owner.get(API + "/state?image_id=1").json()
    path = Path(get_settings().gallery_dir) / "1.png"
    Image.new("RGB", (88, 64), "green").save(path)
    edit = dict(settings={"ai": 0}, expected_hash=state["source_hash"])
    assert owner.get(state["source_url"]).status_code == 409
    assert owner.post(API + "/drafts/1", json=dict(edit, revision=0)).status_code == 409
    response = owner.post(API + "/runs", json=dict(edit, image_ids=[1], request_id="stale"))
    assert response.status_code == 409
    assert not owner.get(API + "/state?image_id=1").json()["jobs"]


def test_pending_version_is_not_readable_or_pinnable(owner):
    job, = run(owner)["jobs"]
    assert owner.get(API + "/jobs/" + job["id"] + "/file").status_code == 409
    assert owner.post(API + "/images/1/pin", json={"job_id": job["id"]}).status_code == 409


def test_preapproval_selection_needs_folders_and_an_unchanged_pin(owner, tmp_path, monkeypatch):
    job, = run(owner)["jobs"]
    worker.tick()
    state = owner.get(API + "/state?image_id=1").json()
    pin = dict(job_id=job["id"], pin_token=state["pin_token"])
    url = API + "/images/1/pin"
    assert owner.post(url, json=pin).status_code == 409
    monkeypatch.setattr(get_settings(), "publishing_dir", str(tmp_path / "publish"))
    updated = owner.post(url, json=pin).json()
    assert updated["pinned_id"] == job["id"]
    assert owner.post(url, json=dict(pin, job_id=None)).status_code == 409
    assert owner.post(url, json=dict(job_id=None, pin_token=updated["pin_token"])).is_success


@pytest.mark.parametrize("changed", ["working", "approval", "pin"])
def test_combined_selection_rejects_replaced_bytes_and_stale_choices_atomically(owner, tmp_path, monkeypatch, changed):
    from app.services import publishing as pub
    monkeypatch.setattr(get_settings(), "publishing_dir", str(tmp_path / "publish"))
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="gold")
        pub.approve_images(db, [1, 2], "gallery")
        path = retouch.source_path(db, 2, "working")
    ids = [2] if changed == "pin" else [1, 2]
    scope = dict(image_ids=ids, source="working")
    selection = owner.post(API + "/selection", json=scope)
    assert selection.is_success, selection.text
    body = dict(**scope, pin=True, selection=selection.json(), settings={"ai": 0, "long_edge": 0})
    if changed == "working":
        Image.new("RGB", (88, 64), "green").save(path)
    elif changed == "approval":
        with database.SessionLocal() as db:
            pub.withdraw_approval(db, 2)
            pub.approve_images(db, [2], "gallery")
    else:
        accepted = run(owner, **body)
        assert run(owner, **body) == accepted
    response = owner.post(API + "/runs", json=dict(body, request_id="stale"))
    assert response.status_code == 409, response.text
    assert not owner.get(API + "/state?image_id=1").json()["jobs"]
    second = owner.get(API + "/state?image_id=2").json()
    if changed == "pin":
        assert second["pinned_id"] == accepted["jobs"][0]["id"]
        assert len(second["jobs"]) == 1
    else:
        assert not second["jobs"] and not second["pinned_id"]


def test_failed_download_recovers_the_same_prompt_without_another_submission(owner, monkeypatch):
    import hashlib
    job, = run(owner)["jobs"]
    path = Path(get_settings().gallery_dir) / "1.png"
    monkeypatch.setattr(retouch.renderer, "model_path", lambda: path)
    with database.SessionLocal() as db:
        row = db.get(retouch.RetouchJob, job["id"])
        row.status, row.attempt, row.prompt_id = "submitted", "attempt", "accepted"
        row.settings = {**row.settings, "ai": 10}
        row.render_key = retouch.render_key(row.source_hash, row.settings)
        db.commit()

    class Interrupted:
        def get_history(self, pid):
            assert pid == "accepted"
            return {pid: {"prompt": [1, pid, {}, {worker.MARKER: "attempt"}],
                          "status": {"status_str": "success"},
                          "outputs": {"4": {"images": [{"filename": "temp.png", "type": "temp"}]}}}}

        def get_queue(self):
            return {"queue_running": [], "queue_pending": []}

        def fetch_image(self, *args, **kwargs):
            raise TimeoutError()

    worker.tick(Interrupted())
    with database.SessionLocal() as db:
        row = db.get(retouch.RetouchJob, job["id"])
        assert row.status == "uncertain" and row.prompt_id == "accepted"
    class Recovered(Interrupted):
        def fetch_image(self, *args, **kwargs):
            result = io.BytesIO()
            Image.new("RGB", (416, 608), "red").save(result, format="PNG")
            return result.getvalue()

    monkeypatch.setattr(worker, "_next_lookup", 0)
    worker.tick(Recovered())
    with database.SessionLocal() as db:
        row = db.get(retouch.RetouchJob, job["id"])
        assert row.status == "completed" and row.prompt_id == "accepted"
        assert hashlib.sha256(retouch.job_path(row).read_bytes()).hexdigest() == row.output_hash
