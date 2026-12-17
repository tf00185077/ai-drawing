"""Private series history, durable selections and explicit publishing decisions."""
from app.api import series
from app.config import get_settings
from app.db import database
from app.db.models import PublishBatch
from app.services import publishing as pub, series_picker_media as media
from .test_recipe_admission import recipe_generation, shared_style
from .test_series_discord import AUTH, BOT, _admit, _ok, _pending, _preview, _reject, bot_token, runtime
from .test_series_runs import _generate, _request, _run, _start

PICK = BOT + "/runs/1/picker"
OTHER = {**AUTH, "X-Series-Scope": "10:20:31"}


def _workbench(client, runtime, count, *, total=None):
    _start(client, _request(client, ids=None, images_per_group=total or count))
    for _ in range(count):
        _generate(runtime)
    return [r["image_id"] for r in _run(client)["items"][:count]]


def _pick(client, numbers, revision=0):
    return _ok(client.post(PICK, headers=AUTH, json={"numbers": numbers, "revision": revision}))


def _save(client, revision, **kwargs):
    return client.post(PICK + "/save", headers=AUTH, json={"revision": revision, **kwargs})


def _queue(client, saved):
    return client.post(PICK + "/queue", headers=AUTH,
                       json={"batch_id": saved["batch"]["id"], "revision": saved["revision"]})


def test_history_includes_web_for_private_review_without_loading_images_or_notifying(client, runtime, monkeypatch):
    _workbench(client, runtime, 1, total=200)
    own = _admit(client, _preview(client))
    assert [n["id"] for n in _pending(client)] == [own["id"]]

    def forbidden(*args, **kwargs):
        raise AssertionError("Listing or selecting a series must not open a Gallery file")

    with monkeypatch.context() as patch:
        patch.setattr(series, "_verified_url", forbidden)
        patch.setattr(media, "_sources", forbidden)
        records = _ok(client.get(BOT + "/runs?include_workbench=true", headers=AUTH))["items"]
        assert [r["origin"] for r in records] == ["discord", "workbench"]
        summary = _ok(client.get(BOT + "/runs/1/summary", headers=AUTH))
        assert summary["completed"] == 1 and summary["outstanding"] == 199
        assert "input" not in summary and "items" not in summary
        assert _ok(client.get(PICK, headers=AUTH))["available"] == [1]
        foreign = _ok(client.get(BOT + "/runs?include_workbench=true", headers=OTHER))["items"]
        assert [r["id"] for r in foreign] == [1]
    _reject(client.get(PICK), "series_forbidden", 403)
    _reject(client.post(PICK.replace("/1/", "/2/") + "/sheet", headers=OTHER, json={"numbers": [1]}),
            "series_not_found", 404)
    _reject(client.get(BOT + "/runs/1", headers=AUTH), "series_not_found", 404)
    original = client.post(PICK + "/original", headers=AUTH, json={"numbers": [1]})
    assert original.content == runtime.content
    _reject(client.post(PICK + "/original", headers=AUTH, json={"numbers": [2]}),
            "series_original_unavailable")
    _reject(client.post(PICK, headers=AUTH, json={"numbers": [1, 2], "revision": 0}),
            "series_picker_unavailable")


def test_picks_survive_reopen_with_owner_and_revision_isolation_and_approval_only(client, runtime):
    ids = _workbench(client, runtime, 2)
    picked = _pick(client, [2])
    assert _ok(client.get(PICK, headers=AUTH))["selected"] == [2]
    assert _ok(client.get(PICK, headers=OTHER))["selected"] == []
    _reject(client.post(PICK, headers=AUTH, json={"numbers": [1], "revision": 0}), "series_picker_changed")
    saved = _ok(_save(client, picked["revision"]))
    assert saved["batch"] is None
    assert _ok(client.get("/api/publishing/state"))["pool"] == ids[1:]
    _reject(_save(client, picked["revision"], new_batch_name="Duplicate"), "series_picker_changed")
    state = _ok(client.get(PICK, headers=AUTH))
    assert state["selected"] == [] and state["approved"] == [2] and state["available"] == [1, 2]


def test_series_approval_copies_selection_to_pool_and_draft_after_commit(client, runtime, tmp_path, monkeypatch):
    root = tmp_path / "private-publishing"
    monkeypatch.setattr(get_settings(), "publishing_dir", str(root))
    ids = _workbench(client, runtime, 2)
    picked = _pick(client, [1])
    saved = _ok(_save(client, picked["revision"]))
    pool = root / "發布批次" / "未建立批次" / f"{ids[0]}.png"
    assert pool.read_bytes() == runtime.content
    picked = _pick(client, [2], saved["revision"])
    saved = _ok(_save(client, picked["revision"], new_batch_name="Review"))
    batch = root / "發布批次" / f"Review [{saved['batch']['id']:03}]"
    assert (batch / f"001_{ids[1]}.png").read_bytes() == runtime.content


def test_selected_numbers_append_in_order_and_require_separate_queue_confirmation(client, runtime):
    _admit(client, _preview(client, images_per_group=10))
    for _ in range(10):
        _generate(runtime)
    ids = [r["image_id"] for r in _run(client)["items"]]
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="members")
    picks = _pick(client, [2, 1])
    saved = _ok(_save(client, picks["revision"], new_batch_name="Cup"))
    _reject(_queue(client, saved), "batch_too_small")
    picks = _pick(client, list(range(10, 2, -1)), saved["revision"])
    assert picks["batched"] == [1, 2]
    batch = picks["drafts"][0]
    saved = _ok(_save(client, picks["revision"], batch_id=batch["id"], batch_version=batch["version"]))
    assert _ok(client.get(PICK, headers=AUTH))["last_saved"] == saved
    [draft] = _ok(client.get("/api/publishing/state"))["batches"]
    assert draft["status"] == "draft" and draft["image_ids"] == ids
    assert _ok(_queue(client, saved)) == {"position": 1}
    assert _ok(client.get(PICK, headers=AUTH))["last_saved"] is None
    _reject(_queue(client, saved), "series_picker_changed")
    [batch] = _ok(client.get("/api/publishing/state"))["batches"]
    assert batch["status"] == "ready" and batch["image_ids"] == ids


def test_approval_is_atomic_when_files_or_other_batch_membership_change(client, runtime, tmp_path):
    ids = _workbench(client, runtime, 2)
    revision = _pick(client, [1, 2])["revision"]
    path = tmp_path / "originals" / "series" / (_run(client)["items"][1]["job_id"] + ".png")
    path.write_bytes(b"changed")
    _reject(_save(client, revision, new_batch_name="No draft"), "series_original_unavailable")
    assert not _ok(client.get("/api/publishing/state"))["batches"]
    with database.SessionLocal() as db:
        pub.approve_into_draft(db, ids[1:], "web", batch_id=None, new_batch_name="Taken")
    _reject(_save(client, revision, new_batch_name="Conflict"), "series_picker_unavailable")
    status = _ok(client.get("/api/publishing/state"))
    assert status["pool"] == [] and [b["image_ids"] for b in status["batches"]] == [ids[1:]]
    assert _ok(client.get(PICK, headers=AUTH))["selected"] == [1, 2]


def test_changed_draft_cannot_be_appended_or_enqueued_from_an_old_view(client, runtime):
    ids = _workbench(client, runtime, 3)
    with database.SessionLocal() as db:
        pub.approve_into_draft(db, ids[:1], "web", batch_id=None, new_batch_name="Draft")
    picked = _pick(client, [2, 3])
    [draft] = picked["drafts"]
    with database.SessionLocal() as db:
        db.get(PublishBatch, draft["id"]).name = "Updated"
        db.commit()
    _reject(_save(client, picked["revision"], batch_id=draft["id"], batch_version=draft["version"]),
            "series_picker_draft_changed")
    saved = _ok(_save(client, picked["revision"], new_batch_name="Other"))
    with database.SessionLocal() as db:
        pub.set_batch_images(db, saved["batch"]["id"], image_ids=[ids[2], ids[1]])
    _reject(_queue(client, saved), "series_picker_draft_changed")
    assert _ok(client.get(PICK, headers=AUTH))["last_saved"] is None


def test_queue_confirmation_rechecks_the_selected_originals_after_reopen(client, runtime, tmp_path):
    _workbench(client, runtime, 10)
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="members")
    picked = _pick(client, list(range(1, 11)))
    _ok(_save(client, picked["revision"], new_batch_name="Review"))
    saved = _ok(client.get(PICK, headers=AUTH))["last_saved"]
    path = tmp_path / "originals" / "series" / (_run(client)["items"][0]["job_id"] + ".png")
    path.write_bytes(b"replaced")
    _reject(_queue(client, saved), "series_original_unavailable")
    [draft] = _ok(client.get("/api/publishing/state"))["batches"]
    assert draft["status"] == "draft" and draft["queue_position"] is None


def test_draft_capacity_is_checked_before_approving_any_extra_image(client, runtime):
    ids = _workbench(client, runtime, 11)
    with database.SessionLocal() as db:
        pub.update_settings(db, max_images=10)
        pub.approve_into_draft(db, ids[:9], "web", batch_id=None, new_batch_name="Nine")
    picks = _pick(client, [10, 11])
    [draft] = picks["drafts"]
    _reject(_save(client, picks["revision"], batch_id=draft["id"], batch_version=draft["version"]),
            "series_picker_limit")
    state = _ok(client.get("/api/publishing/state"))
    assert not state["pool"] and state["batches"][0]["image_ids"] == ids[:9]
