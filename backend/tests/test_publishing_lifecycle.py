"""Working selections can change independently of a claimed or sent post."""
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.config import get_settings
from app.core.recording import save
from app.db import database
from app.services import publishing as pub

NOW = datetime(2026, 12, 17, 9)
POST = "https://www.patreon.com/creator/posts/42"
DRAFT = POST + "/edit"


def _approved_images(db, numbers):
    ids = []
    for i in numbers:
        name = f"{i}.png"
        Image.new("RGB", (8, 8), (i, 12, 40)).save(Path(get_settings().gallery_dir) / name)
        ids.append(save(image_path=name, db=db).id)
    pub.approve_images(db, ids, "workbench")
    return ids


@pytest.fixture
def selection(tmp_path, monkeypatch):
    settings = get_settings()
    monkeypatch.setattr(settings, "gallery_dir", str(tmp_path / "gallery"))
    monkeypatch.setattr(settings, "publishing_dir", str(tmp_path / "publishing"))
    monkeypatch.setattr(pub, "_clock", lambda: NOW)
    gallery = Path(settings.gallery_dir)
    gallery.mkdir()
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="paid", publish_time="09:00")
        ids = _approved_images(db, range(11))
        batch = pub.create_batch(db, "Original", ids[:10])
        pub.mark_ready(db, batch.id)
        yield db, batch.id, ids


def _folder(db, batch_id):
    from app.services import publishing_files
    return Path(publishing_files.inspect_folder(db, db.get(pub.PublishBatch, batch_id))["path"])


def _omit(db, batch_id, *numbers):
    for n in numbers:
        next(_folder(db, batch_id).glob(f"{n:03}_*.png")).unlink()


def test_upload_freezes_latest_authorized_folder_and_rechecks_live_claim(selection):
    db, batch, ids = selection
    claim = pub.claim_next(db)
    assert claim.files == [] and claim.capture_required
    pub.withdraw_approval(db, ids[0])
    pub.update_batch(db, batch, name="Updated", tier_override="gold")
    with pytest.raises(pub.PublishingError, match="authorization_changed"):
        pub.capture_attempt(db, claim.attempt_id, title=claim.title, tier=claim.tier)
    captured = pub.capture_attempt(db, claim.attempt_id, title="Updated", tier="gold")
    assert captured.image_ids == ids[1:10]
    pub.update_batch(db, batch, name="Later", tier_override="silver")
    assert pub.active_capture(db, claim.attempt_id) == captured
    pub.update_settings(db, paused=True)
    with pytest.raises(pub.PublishingError, match="paused"):
        pub.active_capture(db, claim.attempt_id)


@pytest.mark.parametrize("manual", [False, True])
def test_settle_only_original_unchanged_omissions_and_preserve_sent_history(selection, manual):
    db, batch, ids = selection
    other = pub.create_batch(db, "Second").id
    _omit(db, batch, 2, 3, 4, 5)
    Image.new("RGB", (9, 9)).save(_folder(db, batch) / "extra.jpg")
    attempt = pub.claim_next(db).attempt_id
    saved = pub.capture_attempt(db, attempt, title="Original", tier="paid")
    assert saved.image_ids == [ids[0], *ids[5:10], None]
    if manual:
        pub.report_attempt(db, attempt, "unknown_after_publish", draft_url=DRAFT)
    pub.withdraw_approvals(db, [ids[0], ids[4]])
    pub.approve_images(db, [ids[4]], "discord")
    pub.append_to_batch(db, other, ids[2:4])
    pub.append_to_batch(db, batch, [ids[3], ids[4], ids[10]])
    pub.update_batch(db, batch, name="Next", tier_override="gold")
    assert pub.publish_state_for(db, [ids[1]])[ids[1]]["approved"]
    if manual:
        done = pub.resolve_needs_check(db, batch, expected_attempt_id=attempt, published=True, post_url=POST)
    else:
        done = pub.report_attempt(db, attempt, "published", post_url=POST)
    assert (done.status, done.name, done.tier_override, done.queue_position) == ("published", "Next", "gold", None)
    states = pub.publish_state_for(db, ids)
    assert not states[ids[0]]["approved"] and states[ids[0]]["previous_batch_id"] == batch
    assert not states[ids[1]]["approved"] and states[ids[1]]["batch_id"] is None
    assert states[ids[2]]["batch_id"] == other
    assert [i for i in ids if states[i]["published"]] == ids[5:10]
    assert all(states[i]["approved"] and states[i]["batch_id"] == batch for i in (ids[3], ids[4], ids[10]))
    pub.update_batch(db, batch, name="After")
    pub.withdraw_approval(db, ids[5])
    for action in (pub.mark_draft, pub.mark_ready):
        with pytest.raises(pub.PublishingError):
            action(db, batch)
    upload = db.get(pub.PublishUpload, attempt)
    assert upload.confirmed and upload.archived
    assert upload.manifest["title"] == "Original" and upload.manifest["tier"] == "paid"
    assert upload.manifest["image_ids"] == saved.image_ids
    assert pub.publish_state_for(db, [ids[5]])[ids[5]]["previous_batch_id"] == batch


def test_unknown_attempt_blocks_future_claims_and_negative_resolution_preserves_approvals(selection, monkeypatch):
    db, batch, ids = selection
    _omit(db, batch, 1)
    attempt = pub.claim_next(db).attempt_id
    pub.capture_attempt(db, attempt, title="Original", tier="paid")
    pub.report_attempt(db, attempt, "unknown_after_publish", draft_url=DRAFT)
    monkeypatch.setattr(pub, "_clock", lambda: NOW + timedelta(days=1))
    with pytest.raises(pub.PublishingError, match="not_due"):
        pub.claim_next(db)
    returned = pub.resolve_needs_check(db, batch, expected_attempt_id=attempt, published=False)
    assert returned.status == pub.DRAFT and returned.queue_position is None
    with pytest.raises(pub.PublishingError, match="nothing_ready"):
        pub.claim_next(db)
    assert pub.publish_state_for(db, [ids[0]])[ids[0]]["approved"]
    assert not db.get(pub.PublishUpload, attempt).archived
    pub.mark_ready(db, batch)
    retried = pub.claim_next(db)
    assert retried.draft_url == DRAFT
    with pytest.raises(pub.PublishingError, match="draft_check_required"):
        pub.capture_attempt(db, retried.attempt_id, title="Original", tier="paid")
    with pytest.raises(pub.PublishingError, match="post_draft_mismatch"):
        pub.capture_attempt(db, retried.attempt_id, title="Original", tier="paid",
                            draft_url="https://patreon.com/posts/2/edit")
    assert pub.capture_attempt(db, retried.attempt_id, title="Original", tier="paid",
                               draft_url=DRAFT).draft_url == DRAFT
    with pytest.raises(pub.PublishingError, match="post_draft_mismatch"):
        pub.report_attempt(db, retried.attempt_id, "published", post_url="https://patreon.com/posts/2")


def test_confirmed_post_without_upload_record_defers_membership(selection):
    db, batch, ids = selection
    claim = pub.claim_next(db)
    done = pub.report_attempt(db, claim.attempt_id, "published", post_url=POST)
    assert done.status == pub.PUBLISHED and done.membership_pending
    state = pub.publish_state_for(db, ids)[ids[0]]
    assert state["batch_id"] == batch and not state["published"] and state["verification_pending"]


def test_post_only_evidence_binds_owner_confirmation_and_later_editor(selection, monkeypatch):
    db, batch, _ = selection
    first = pub.claim_next(db).attempt_id
    pub.report_attempt(db, first, pub.OUTCOME_UNKNOWN,
                       post_url="https://patreon.com/creator/posts/slug-42?pr=true")
    with pytest.raises(pub.PublishingError, match="post_draft_mismatch"):
        pub.resolve_needs_check(db, batch, expected_attempt_id=first, published=True,
                                post_url="https://patreon.com/creator/posts/43")
    pub.resolve_needs_check(db, batch, expected_attempt_id=first, published=False)
    pub.mark_ready(db, batch)
    monkeypatch.setattr(pub, "_clock", lambda: NOW + timedelta(days=1))
    retried = pub.claim_next(db)
    assert retried.draft_url == DRAFT
    with pytest.raises(pub.PublishingError, match="post_draft_mismatch"):
        pub.capture_attempt(db, retried.attempt_id, title="Original", tier="paid",
                            draft_url="https://patreon.com/posts/43/edit")


def test_resolved_post_identity_cannot_be_reused_in_a_different_batch(selection):
    db, batch, _ = selection
    other = pub.create_batch(db, "Earlier")
    then = NOW - timedelta(days=4)
    db.add(pub.PublishAttempt(batch_id=other.id, started_at=then, finished_at=then,
                              outcome=pub.OUTCOME_UNKNOWN, resolved_published=True,
                              post_url="https://patreon.com/posts/another-slug-42?pr=true"))
    db.commit()
    active = pub.claim_next(db).attempt_id
    pub.capture_attempt(db, active, title="Original", tier="paid")
    with pytest.raises(pub.PublishingError, match="post_already_bound"):
        pub.bind_draft(db, active, DRAFT)
    with pytest.raises(pub.PublishingError, match="post_already_bound"):
        pub.report_attempt(db, active, pub.OUTCOME_PUBLISHED, post_url=POST)
    pub.report_attempt(db, active, pub.OUTCOME_UNKNOWN)
    with pytest.raises(pub.PublishingError, match="post_already_bound"):
        pub.resolve_needs_check(db, batch, expected_attempt_id=active, published=True, post_url=POST)
    assert db.get(pub.PublishBatch, batch).status == pub.NEEDS_CHECK


def test_existing_draft_destination_must_still_be_a_draft_at_approval(selection):
    db, batch, ids = selection
    with pytest.raises(pub.PublishingError, match="batch_locked"):
        pub.approve_into_draft(db, [ids[-1]], "web", batch_id=batch, new_batch_name=None)
    assert pub.publish_state_for(db, ids)[ids[-1]]["batch_id"] is None
    pub.append_to_batch(db, batch, [ids[-1]])
    assert pub.publish_state_for(db, ids)[ids[-1]]["batch_id"] == batch


def test_claim_rejects_legacy_editor_already_used_by_another_batch(selection):
    db, batch, _ = selection
    other = pub.create_batch(db, "Earlier")
    other.status, other.post_url = pub.PUBLISHED, "https://patreon.com/posts/first-42"
    then = NOW - timedelta(days=2)
    db.add(pub.PublishAttempt(batch_id=batch, started_at=then, finished_at=then,
                              outcome=pub.OUTCOME_FAILED, draft_url=DRAFT))
    db.commit()
    with pytest.raises(pub.PublishingError, match="post_already_bound"):
        pub.claim_next(db)
    assert db.get(pub.PublishBatch, batch).status == pub.READY
    assert pub.get_settings(db).active_attempt_id is None


def test_configured_but_unadopted_tree_keeps_legacy_claim_available_after_rollback(selection, monkeypatch, tmp_path):
    db, batch, ids = selection
    pub.get_settings(db).folders_activated = None
    db.commit()
    monkeypatch.setattr(get_settings(), "publishing_dir", str(tmp_path / "not-yet-adopted"))
    with pytest.raises(pub.PublishingError, match="folder_unavailable"):
        pub.claim_next(db)
    with pytest.raises(pub.PublishingError, match="folder_unavailable"):
        pub.append_to_batch(db, batch, [ids[-1]])
    with pytest.raises(pub.PublishingError, match="folder_unavailable"):
        pub.retry_folders(db, batch)
    assert not pub.get_settings(db).folders_activated
    assert db.query(pub.PublishAttempt).count() == 0
    monkeypatch.setattr(get_settings(), "publishing_dir", "")
    assert len(pub.claim_next(db).files) == 10


def test_lost_folder_configuration_never_resumes_uploads_from_gallery(selection, monkeypatch):
    db, batch, _ = selection
    monkeypatch.setattr(get_settings(), "publishing_dir", "")
    with pytest.raises(pub.PublishingError, match="folder_unavailable"):
        pub.claim_next(db)
    assert db.get(pub.PublishBatch, batch).status == "ready"


def test_returning_to_draft_before_capture_cancels_authorization(selection):
    db, batch, _ = selection
    claim = pub.claim_next(db)
    assert pub.mark_draft(db, batch).status == "draft"
    with pytest.raises(pub.PublishingError, match="attempt_not_open"):
        pub.capture_attempt(db, claim.attempt_id, title=claim.title, tier=claim.tier)
    assert pub.get_settings(db).active_attempt_id is None


def test_competing_working_edit_during_scan_reloads_before_capture(selection, monkeypatch):
    from app.services import publishing_files
    db, batch, ids = selection
    attempt = pub.claim_next(db).attempt_id
    capture = publishing_files.capture
    scans = []

    def concurrent_edit(*args):
        result = capture(*args)
        scans.append(result["image_ids"])
        if len(scans) == 1:
            with database.SessionLocal() as editor:
                pub.set_batch_images(editor, batch, list(reversed(ids[:10])))
        return result

    monkeypatch.setattr(publishing_files, "capture", concurrent_edit)
    upload = pub.capture_attempt(db, attempt, title="Original", tier="paid")
    assert scans == [ids[:10], list(reversed(ids[:10]))]
    assert upload.image_ids == scans[-1]
    pub.withdraw_approval(db, ids[2])
    assert pub.capture_attempt(db, attempt, title="Original", tier="paid") == upload


def test_local_archive_retry_does_not_republish_or_lose_later_work(selection, monkeypatch):
    from app.services import publishing_files
    db, batch, ids = selection
    attempt = pub.claim_next(db).attempt_id
    _omit(db, batch, 2)
    upload = pub.capture_attempt(db, attempt, title="Original", tier="paid")

    def unavailable(*args):
        raise publishing_files.FolderError("folder_unavailable", "Check local access.")

    with monkeypatch.context() as patch:
        patch.setattr(publishing_files, "archive", unavailable)
        pub.report_attempt(db, attempt, "published", post_url=POST)
    assert db.get(pub.PublishUpload, attempt).archive_error == "folder_unavailable"
    assert pub.publish_state_for(db, ids)[ids[0]]["published"]
    pub.approve_images(db, [ids[1]], "test")
    pub.update_batch(db, batch, name="Edited")
    pub.retry_folders(db, batch)
    pub.retry_archive(db, attempt)
    recorded = db.get(pub.PublishUpload, attempt)
    assert recorded.archived and not recorded.archive_error
    assert recorded.manifest["files"] == upload.files
    assert pub.publish_state_for(db, ids)[ids[1]]["approved"]
    assert db.query(pub.PublishAttempt).count() == 1
    assert db.get(pub.PublishBatch, batch).name == "Edited"


@pytest.mark.parametrize("action", ["create", "append", "set_images"])
def test_move_reports_source_capture_even_if_folder_sync_is_pending(client, selection, monkeypatch, action):
    from app.services import publishing_files

    db, source, ids = selection
    destination = pub.create_batch(db, "Second").id
    attempt = pub.claim_next(db).attempt_id
    pub.capture_attempt(db, attempt, title="Original", tier="paid")

    def unavailable(*args):
        raise OSError("private path")

    monkeypatch.setattr(publishing_files, "sync", unavailable)
    url = "/api/publishing/batches"
    if action != "create":
        url += f"/{destination}/images"
    send = client.put if action == "set_images" else client.post
    response = send(url, json={"image_ids": [ids[6], ids[-1]]})
    result = response.json()
    assert result["image_ids"] == [ids[6], ids[-1]]
    assert result.get("captured_batches") == {str(source): "2026-12-17T09:00:00+08:00"}
    assert result["folder_error"] == "folder_unavailable"
    assert "private path" not in response.text


def test_failed_approvals_copy_remains_recoverable_without_resubmission(selection, monkeypatch):
    from app.services import publishing_files
    db, batch, ids = selection

    def unavailable(*args):
        raise publishing_files.FolderError("folder_conflict", "Review pending file conflicts.")

    with monkeypatch.context() as patch:
        patch.setattr(publishing_files, "sync", unavailable)
        pub.append_to_batch(db, batch, [ids[-1]])
    assert pub.get_settings(db).folder_error == "folder_conflict"
    assert pub.publish_state_for(db, ids)[ids[-1]]["batch_id"] == batch
    pub.retry_folders(db, batch)
    assert not pub.get_settings(db).folder_error
    assert len(list(_folder(db, batch).glob("*.png"))) == 11


def test_pre_cutover_publication_preserves_members_when_owner_edits(selection):
    db, batch, ids = selection
    existing = db.get(pub.PublishBatch, batch)
    existing.status = pub.PUBLISHED
    existing.post_url = POST
    db.add(pub.PublishAttempt(batch_id=batch, started_at=NOW, finished_at=NOW,
                              claimed_tier="paid", outcome=pub.OUTCOME_PUBLISHED, post_url=POST))
    db.commit()
    assert pub.publish_state_for(db, ids)[ids[0]]["published"]
    pub.update_batch(db, batch, name="Renamed")
    assert pub.publish_state_for(db, ids)[ids[0]]["published"]
    pub.withdraw_approval(db, ids[0])
    pub.approve_images(db, [ids[0]], "test")
    pub.set_batch_images(db, batch, list(reversed(ids[:10])))
    states = pub.publish_state_for(db, ids)
    assert not states[ids[0]]["published"] and states[ids[0]]["previous_batch_id"] == batch
    assert all(states[i]["published"] for i in ids[1:10])
    assert db.query(pub.PublishAttempt).one().claimed_title == "Original"


def test_failed_upload_keeps_approvals_and_allows_explicit_same_day_retry(selection):
    db, batch, ids = selection
    _omit(db, batch, 1)
    attempt = pub.claim_next(db).attempt_id
    pub.capture_attempt(db, attempt, title="Original", tier="paid")
    pub.update_batch(db, batch, name="Later")
    pub.report_attempt(db, attempt, "failed_before_publish", error_code="layout_changed")
    assert pub.publish_state_for(db, ids)[ids[0]]["approved"]
    assert not db.get(pub.PublishUpload, attempt).archived
    assert pub.retry_batch(db, batch, attempt).name == "Later"
    assert pub.claim_next(db).batch_id == batch


def test_claims_advance_after_a_verified_folder_post_before_legacy_publish_time(client, selection):
    db, batch, _ = selection
    pub.update_settings(db, publish_time="23:59")
    local = TestClient(client.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    prefix = "/api/publishing"
    before = local.get(prefix + "/state").json()["next_run"]
    assert before == {"time": "2026-12-17T23:59", "batch_id": batch}
    attempt = pub.claim_next(db, codex_head=before["batch_id"]).attempt_id
    pub.capture_attempt(db, attempt, title="Original", tier="paid")
    pub.bind_draft(db, attempt, DRAFT)
    pub.report_attempt(db, attempt, "published", post_url=POST, published_at=NOW.replace(tzinfo=pub.TAIPEI))
    more = _approved_images(db, range(11, 21))
    second = pub.create_batch(db, "Next", more).id
    pub.mark_ready(db, second)
    assert local.get(prefix + "/state").json()["next_run"] == {"time": before["time"], "batch_id": second}
    result = local.post(prefix + "/claims")
    assert result.is_success, result.text
    assert result.json()["batch_id"] == second and result.json()["capture_required"]
    assert db.get(pub.PublishBatch, batch).status == pub.PUBLISHED


def test_folder_claim_keeps_its_full_lease_across_taipei_midnight(selection, monkeypatch):
    db, batch, _ = selection
    start = NOW.replace(hour=23, minute=59)
    claim = pub.claim_next(db, start, codex_head=batch)
    monkeypatch.setattr(pub, "_clock", lambda: start + timedelta(minutes=29))
    saved = pub.capture_attempt(db, claim.attempt_id, title=claim.title, tier=claim.tier)
    assert saved.publish_before == claim.publish_before == datetime(2026, 12, 18, 0, 29, tzinfo=pub.TAIPEI)
    assert pub.active_capture(db, claim.attempt_id) == saved
    monkeypatch.setattr(pub, "_clock", lambda: start + timedelta(minutes=30))
    with pytest.raises(pub.PublishingError, match="attempt_not_open"):
        pub.active_capture(db, claim.attempt_id)


def test_codex_can_claim_a_requeued_batch_after_a_failed_folder_run(selection):
    db, batch, _ = selection
    attempt = pub.claim_next(db).attempt_id
    pub.report_attempt(db, attempt, "failed_before_publish", error_code="login_required")
    pub.retry_batch(db, batch, attempt)
    next_claim = pub.claim_next(db, codex_head=batch)
    assert next_claim.attempt_id != attempt and next_claim.batch_id == batch
    assert next_claim.capture_required


def test_codex_uses_captured_files_even_when_the_gallery_count_differs(selection):
    db, batch, ids = selection
    _omit(db, batch, 2)
    claim = pub.claim_next(db, codex_head=batch)
    upload = pub.capture_attempt(db, claim.attempt_id, title=claim.title, tier=claim.tier)
    assert len(db.get(pub.PublishBatch, batch).members) == 10
    assert upload.image_ids == [ids[0], *ids[2:10]]
    assert len(upload.files) == 9
    assert pub.active_capture(db, claim.attempt_id) == upload


def test_local_publisher_checks_saved_editor_identity_and_hides_media_from_cross_site_requests(client, selection):
    client = TestClient(client.app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    db, batch, _ = selection
    prefix = "/api/publishing"
    claim = client.post(f"{prefix}/claims").json()
    base = f"{prefix}/attempts/{claim['attempt_id']}"
    assert client.post(base + "/capture", json={"title": claim["title"], "tier": claim["tier"]}).is_success
    assert client.get(base + "/capture", headers={"Origin": "https://example.com"}).status_code == 403
    assert client.post(base + "/draft", json={"draft_url": DRAFT}).is_success
    other = client.post(base + "/draft", json={"draft_url": "https://patreon.com/posts/99/edit"})
    assert other.json()["error"]["code"] == "post_draft_mismatch"
    saved = client.get(base + "/capture").json()
    assert saved["draft_url"] == DRAFT and len(saved["files"]) == 10
    assert client.post(base + "/report", json={"outcome": "published", "post_url": POST}).is_success
    assert not client.get(base + "/capture").is_success
    state = client.get(f"{prefix}/state").json()
    assert state["batches"][0]["upload"]["confirmed"]
    assert "files" not in state["batches"][0]["upload"]
    assert client.get(f"{prefix}/attempts").json()[0]["upload_count"] == 10
