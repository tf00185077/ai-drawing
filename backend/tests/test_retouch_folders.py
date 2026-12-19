"""Publishing selects private retouches without modifying the approved working copies."""
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from PIL.PngImagePlugin import PngInfo

from app.config import get_settings
from app.db import database
from app.db.models import GeneratedImage, PublishApproval, PublishSentImage, PublishUpload
from app.db.retouch import RetouchJob, RetouchState
from app.schemas.retouch import Preset
from app.services import publishing as pub, publishing_files as files


def _write(path, color):
    Image.new("RGB", (12, 18), (color, 30, 60)).save(path)
    return files.digest(path)


@pytest.fixture
def selection(tmp_path, monkeypatch):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    monkeypatch.setattr(get_settings(), "gallery_dir", str(gallery))
    monkeypatch.setattr(get_settings(), "publishing_dir", str(tmp_path / "publishing"))
    with database.SessionLocal() as db:
        pub.update_settings(db, default_tier="gold")
        for i in range(1, 12):
            path = gallery / (f"{i}.jpg" if i == 2 else f"{i}.png")
            _write(path, i * 10)
            db.add(GeneratedImage(id=i, image_path=path.name))
        db.commit()
        pub.approve_images(db, list(range(1, 12)), "gallery")
        batch = pub.create_batch(db, "First", range(1, 11))
        work = Path(files.inspect_folder(db, batch)["path"])
        yield db, batch, work


def _capture(db, claim):
    return pub.capture_attempt(db, claim.attempt_id, title=claim.title, tier=claim.tier)


@pytest.mark.parametrize("changed", ["working", "upload"])
def test_last_instant_replacement_cannot_commit_a_stale_upload(selection, monkeypatch, changed):
    db, batch, work = selection
    pub.mark_ready(db, batch.id)
    claim = pub.claim_next(db)
    capture = files.capture

    def raced(*args):
        manifest = capture(*args)
        path = work / manifest["names"][0] if changed == "working" else Path(manifest["files"][0])
        _write(path, 190)
        return manifest

    monkeypatch.setattr(files, "capture", raced)
    with pytest.raises(pub.PublishingError, match="file_changed|capture_mismatch"):
        _capture(db, claim)
    assert db.get(PublishUpload, claim.attempt_id) is None


def _policy(db, batch=None, **changes):
    from app.services import retouch_folders as folders
    current = folders.policy(db, batch)
    value = dict(current, enabled=True, inherit=False,
                 preset_id=changes.get("preset_id") or current["preset_id"] or _preset(db), preset_revision=1)
    folders.set_policy(db, batch, value | changes)


def test_existing_ready_head_needs_explicit_adoption_and_keeps_its_position(selection):
    db, batch, _ = selection
    pub.mark_ready(db, batch.id)
    position, revision = batch.queue_position, batch.working_revision
    _policy(db)
    from app.services import retouch_folders as folders
    assert not folders.policy(db, batch.id)["enabled"]
    assert folders.policy(db, 0)["enabled"]
    _policy(db, include_ready=True)
    assert folders.policy(db, batch.id)["enabled"]
    with pytest.raises(pub.PublishingError, match="retouch_pending"):
        pub.claim_next(db, codex_head=batch.id)
    assert batch.working_revision > revision
    assert batch.status == "ready" and batch.queue_position == position
    assert pub.get_settings(db).active_attempt_id is None
    assert not db.query(PublishUpload).count()
    _policy(db, enabled=False, include_ready=False)
    assert folders.policy(db, batch.id)["enabled"]
    _policy(db, batch.id, enabled=False)
    assert pub.claim_next(db).batch_id == batch.id


def test_external_edit_decision_is_bound_to_the_approved_bytes_across_moves(selection):
    db, batch, work = selection
    _policy(db)
    from app.services import retouch_folders as folders
    edited = _write(work / "002_2.jpg", 144)
    item = folders.view(db, batch.id)["items"][1]
    assert item["modified"] and item["status"] == "blocked"
    folders.apply_action(db, item["key"], "use_working")
    pub.set_batch_images(db, batch.id, [1, *range(3, 11)])
    entry = folders.view(db, 0)["items"][0]
    assert entry["status"] == "ready"
    assert files.digest(folders.working_path(db, 2)) == edited
    _write(folders.working_path(db, 2), 215)
    with pytest.raises(pub.PublishingError, match="selection_changed"):
        folders.apply_action(db, entry["key"], "retouch")
    entry = folders.view(db, 0)["items"][0]
    assert entry["status"] == "blocked"
    folders.apply_action(db, entry["key"], "retouch")
    assert folders.view(db, 0)["items"][0]["status"] == "pending"
    pub.withdraw_approval(db, 2)
    pub.approve_images(db, [2], "discord")
    _write(folders.working_path(db, 2), 215)
    assert folders.view(db, 0)["items"][0]["status"] == "blocked"


def _preset(db, **settings):
    from app.services import retouch
    result = retouch.save_preset(db, Preset(
        name="Print", settings={"ai": 0, "long_edge": 0, "brightness": 105, **settings},
    ))
    db.commit()
    return result["id"]


def _finish(db):
    from app.services import retouch_worker
    for _ in range(20):
        db.expire_all()
        if not db.query(RetouchJob).filter_by(status="queued").count():
            return
        retouch_worker.tick()
    pytest.fail("retouch did not finish")


def test_reconciliation_reuses_results_and_only_retries_the_failed_delivery(selection):
    db, batch, work = selection
    _policy(db, batch.id)
    from app.services import retouch_folders as folders
    (work / "010_10.png").rename(work.parent / "omitted.png")
    _write(work / "extra.webp", 43)
    pub.mark_ready(db, batch.id)
    folders.tick()
    folders.tick()
    assert db.query(RetouchJob).count() == 10
    failed = db.query(RetouchJob).filter_by(image_id=None).one()
    failed.status, failed.error = "failed", "render_failed"
    db.commit()
    _finish(db)
    folders.tick()
    with pytest.raises(pub.PublishingError, match="retouch_failed"):
        pub.claim_next(db)
    item = folders.view(db, batch.id)["items"][-1]
    assert item["status"] == "failed"
    folders.apply_action(db, item["key"], "retry")
    assert db.query(RetouchJob).filter_by(status="queued").one().id == failed.id
    _finish(db)
    pub.set_batch_images(db, batch.id, list(reversed(range(1, 11))))
    folders.tick()
    assert db.query(RetouchJob).count() == 10
    claim = pub.claim_next(db)
    upload = _capture(db, claim)
    assert upload.image_ids == [*range(9, 0, -1), None]
    assert upload.names[0] == "002_9.png" and upload.names[-1] == "extra.png"
    assert len(upload.excluded) == 1
    assert upload.hashes == [files.digest(Path(p)) for p in upload.files]
    later = _write(work / "002_9.png", 210)
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1234")
    assert db.get(PublishApproval, 10) is None
    assert files.digest(work / "002_9.png") == later != upload.hashes[0]
    assert db.get(PublishUpload, claim.attempt_id).archived


def test_enhanced_archive_retires_only_working_bytes_and_reopens_the_original_sources(selection):
    db, batch, work = selection
    _policy(db, batch.id)
    from app.services import retouch_folders as folders
    before = [entry["hash"] for entry in files.inspect_folder(db, batch)["files"]]
    folders.tick()
    _finish(db)
    pub.mark_ready(db, batch.id)
    claim = pub.claim_next(db)
    upload = _capture(db, claim)
    manifest = db.get(PublishUpload, claim.attempt_id).manifest
    assert manifest["source_hashes"] == before
    assert manifest["source_names"][1] == "002_2.jpg" and upload.names[1] == "002_2.png"
    assert all(f["job_id"] and f["preset_revision"] == 1 for f in manifest["selections"])
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1234")
    assert not work.exists()
    archive = Path(files.inspect_folder(db, batch)["archive_path"])
    assert [files.digest(archive / n) for n in upload.names] == upload.hashes != before
    pub.set_batch_images(db, batch.id, list(range(1, 11))[::-1])
    assert [item["hash"] for item in files.inspect_folder(db, batch)["files"]] == before[::-1]
    assert [files.digest(archive / n) for n in upload.names] == upload.hashes


def test_deleted_published_work_does_not_block_automatic_retouch_and_capture(selection):
    from app.services import retouch_folders as folders

    db, posted, work = selection
    pub.mark_ready(db, posted.id)
    first = _capture(db, pub.claim_next(db))
    pub.report_attempt(db, first.attempt_id, "published", post_url="https://patreon.com/posts/1234")
    archive = files.inspect_folder(db, posted)["archive_path"]

    other = pub.create_batch(db, "Next", [1])
    edit = work / "extra.png"
    sha = _write(edit, 193)
    pub.append_to_batch(db, other.id, list(range(2, 11)))
    assert files.digest(edit) == sha
    _policy(db, other.id)
    pub.mark_ready(db, other.id)
    edit.rename(work.parent / "saved.png")
    work.rmdir()

    folders.tick()
    _finish(db)
    upload = _capture(db, pub.claim_next(db, codex_head=other.id))
    completed = {job.image_id: job.output_hash for job in db.query(RetouchJob).filter_by(status="completed")}
    assert upload.image_ids == first.image_ids
    assert upload.hashes == [completed[i] for i in upload.image_ids]
    assert not work.exists() and not pub.get_settings(db).folder_error
    current = files.inspect_folder(db, posted)
    assert current["archived"] and current["path"] == archive
    assert [files.digest(Path(archive) / n) for n in first.names] == first.hashes


def test_manual_pin_wins_while_automatic_is_off_and_conflicts_block_capture(selection):
    db, batch, work = selection
    from app.services import retouch, retouch_folders as folders
    settings = retouch.get_preset(db, _preset(db))["settings"]
    job = retouch.enqueue(db, image_id=1, path=work / "001_1.png", settings=settings,
                          run_id="hand-finished", source="working")
    db.commit()
    _finish(db)
    retouch.set_pin(db, 1, job.id)
    db.commit()
    pub.set_batch_images(db, batch.id, list(reversed(range(1, 11))))
    assert folders.view(db, batch.id)["items"][-1]["pinned"]
    pub.mark_ready(db, batch.id)
    claim = pub.claim_next(db)
    _write(work / "010_1.png", 211)
    with pytest.raises(pub.PublishingError, match="retouch_blocked"):
        _capture(db, claim)
    assert db.get(PublishUpload, claim.attempt_id) is None


def test_duplicate_delivery_names_block_the_whole_batch(selection):
    db, batch, work = selection
    from app.services import retouch_folders as folders
    _policy(db, batch.id)
    _write(work / "002_2.webp", 18)
    pub.mark_ready(db, batch.id)
    folders.tick()
    _finish(db)
    with pytest.raises(pub.PublishingError, match="retouch_blocked"):
        pub.claim_next(db)


def test_missing_pin_reuses_the_exact_edit_source_with_automatic_preset_off(selection):
    db, batch, work = selection
    from app.services import retouch, retouch_folders as folders
    settings = {"ai": 0, "long_edge": 0, "brightness": 126}
    first = retouch.enqueue(db, path=work / "001_1.png", image_id=1, source="working",
                            settings=settings, run_id="initial")
    db.commit()
    _finish(db)
    job = retouch.enqueue(db, path=retouch.job_path(first), image_id=1, source=first.id,
                          root_hash=first.root_hash, settings=settings, run_id="second-pass")
    db.commit()
    _finish(db)
    retouch.set_pin(db, 1, job.id)
    db.commit()
    pub.mark_ready(db, batch.id)
    expected = job.output_hash
    output = retouch.job_path(job)
    output.rename(output.with_suffix(".missing"))
    assert folders.view(db, batch.id)["items"][0]["status"] == "pending"
    folders.tick()
    folders.tick()
    repair = db.query(RetouchJob).filter_by(status="queued").one()
    assert repair.image_id == 1 and repair.source_hash == first.output_hash
    with pytest.raises(pub.PublishingError, match="retouch_pending"):
        pub.claim_next(db)
    assert batch.status == "ready" and not pub.get_settings(db).active_attempt_id
    _finish(db)
    cover = folders.view(db, batch.id)["items"][0]
    assert cover["pinned"] and cover["status"] == "ready"
    upload = _capture(db, pub.claim_next(db))
    assert upload.hashes[0] == expected != files.digest(work / "001_1.png")


def test_periodic_scan_repairs_a_damaged_automatic_version_before_the_next_claim(selection):
    db, batch, _ = selection
    from app.services import retouch, retouch_folders as folders
    _policy(db, batch.id)
    pub.mark_ready(db, batch.id)
    folders.tick()
    _finish(db)
    folders.tick()  # The background scan has already seen the intact version.
    original = db.query(RetouchJob).filter_by(image_id=2).one()
    expected = original.output_hash
    retouch.job_path(original).write_bytes(b"broken")
    folders.tick()
    folders.tick()
    repair = db.query(RetouchJob).filter_by(status="queued").one()
    assert repair.image_id == 2 and repair.render_key == original.render_key
    _finish(db)
    folders.tick()
    assert db.query(RetouchJob).count() == 11
    upload = _capture(db, pub.claim_next(db))
    assert upload.image_ids == list(range(1, 11))
    assert upload.hashes[1] == expected and not upload.excluded


def _fail_repairs(db, monkeypatch):
    from app.services import retouch_folders as folders, retouch_render

    def unavailable(*args, **kwargs):
        raise ValueError("repair failed")

    folders.tick()
    with monkeypatch.context() as patch:
        patch.setattr(retouch_render, "render", unavailable)
        _finish(db)
    folders.tick()
    db.expire_all()
    assert not db.query(RetouchJob).filter_by(status="queued").count()


def test_failed_repairs_skip_only_damaged_versions_and_promote_next_cover(selection, monkeypatch):
    db, batch, _ = selection
    from app.services import retouch, retouch_folders as folders
    _policy(db, batch.id)
    pub.mark_ready(db, batch.id)
    folders.tick()
    _finish(db)
    rendered = {j.image_id: j.output_hash for j in db.query(RetouchJob)}
    for job in db.query(RetouchJob).filter(RetouchJob.image_id.in_([1, 3])):
        retouch.job_path(job).write_bytes(b"damaged")
    assert folders.view(db, batch.id)["summary"]["pending"] == 2
    _fail_repairs(db, monkeypatch)
    view = folders.view(db, batch.id)
    assert view["summary"]["skipped"] == 2 and view["summary"]["ready"] == 8
    assert [i["image_id"] for i in view["items"] if i["status"] == "skipped"] == [1, 3]
    assert db.query(RetouchJob).count() == 12
    claim = pub.claim_next(db)
    upload = _capture(db, claim)
    expected = [2, *range(4, 11)]
    assert upload.image_ids == expected and upload.names[0] == "002_2.png"
    assert upload.hashes == [rendered[i] for i in expected]
    assert len(upload.excluded) == 2
    pub.report_attempt(db, claim.attempt_id, "published", post_url="https://patreon.com/posts/1234")
    history = db.query(PublishSentImage).order_by(PublishSentImage.position)
    assert [(row.position, row.image_id) for row in history] == list(enumerate(expected, 1))
    archive = Path(files.inspect_folder(db, batch)["archive_path"])
    assert {p.name: files.digest(p) for p in archive.iterdir()} == dict(zip(upload.names, upload.hashes))


def test_all_skipped_cannot_claim_until_one_explicit_retry_succeeds(selection, monkeypatch):
    db, batch, work = selection
    from app.services import retouch, retouch_folders as folders
    for path in work.iterdir():
        if path.name != "001_1.png":
            path.rename(work.parent / path.name)
    _policy(db, batch.id)
    pub.mark_ready(db, batch.id)
    folders.tick()
    _finish(db)
    retouch.job_path(db.query(RetouchJob).one()).write_bytes(b"damaged")
    _fail_repairs(db, monkeypatch)
    with pytest.raises(pub.PublishingError, match="retouch_failed"):
        pub.claim_next(db)
    assert batch.status == "ready" and not pub.get_settings(db).active_attempt_id
    item, = folders.view(db, batch.id)["items"]
    assert item["status"] == "skipped" and not item["url"]
    folders.apply_action(db, item["key"], "retry")
    _finish(db)
    assert _capture(db, pub.claim_next(db)).image_ids == [1]


def test_working_exception_keeps_pixels_without_private_metadata(selection):
    db, batch, work = selection
    from app.services import retouch_folders as folders
    private = PngInfo()
    private.add_text("workflow", "private metadata")
    path = work / "001_1.png"
    Image.new("RGBA", (10, 10), (54, 84, 151, 140)).save(path, pnginfo=private)
    for other in work.iterdir():
        if other != path:
            other.rename(work.parent / other.name)
    _policy(db, batch.id)
    item, = folders.view(db, batch.id)["items"]
    folders.apply_action(db, item["key"], "use_working")
    pub.mark_ready(db, batch.id)
    upload = _capture(db, pub.claim_next(db))
    with Image.open(path) as source, Image.open(upload.files[0]) as delivery:
        assert source.info["workflow"] and "workflow" not in delivery.info
        assert source.tobytes() == delivery.tobytes()


def test_dry_run_previews_effective_settings_and_deactivation_without_writing(selection):
    db, batch, _ = selection
    from app.services import retouch_folders as folders
    proposed = dict(folders.policy(db, None), enabled=True, preset_id=_preset(db), preset_revision=1)
    active = folders.view(db, None, proposed)
    assert active["summary"]["rerender"] == 11
    assert active["summary"]["estimated_bytes"] == 11 * 12 * 18 * 4
    assert not db.query(RetouchJob).count() and not folders.policy(db, None)["enabled"]
    folders.set_policy(db, None, proposed)
    _policy(db, batch.id, enabled=False)
    _policy(db, preset_id=_preset(db, brightness=125), include_ready=True)
    assert not folders.policy(db, batch.id)["enabled"]
    with pytest.raises(pub.PublishingError, match="selection_changed"):
        folders.set_policy(db, None, proposed)


def test_explicit_carry_to_first_approval_does_not_survive_withdrawal(selection):
    db, _, _ = selection
    from app.services import retouch
    pub.withdraw_approval(db, 11)
    path = Path(get_settings().gallery_dir) / "11.png"
    job = retouch.enqueue(db, image_id=11, path=path, settings={"ai": 0, "long_edge": 0},
                          run_id="manual-first", source="original")
    retouch.set_pin(db, 11, job.id, allow_pending=True)
    db.commit()
    pub.approve_images(db, [11], "discord")
    approval = db.get(PublishApproval, 11)
    assert retouch.get_pin(db, 11, approval.revision, files.digest(path)).id == job.id
    pub.withdraw_approval(db, 11)
    assert db.get(RetouchState, "pin:11") is None
    pub.approve_images(db, [11], "gallery")
    assert retouch.get_pin(db, 11, db.get(PublishApproval, 11).revision, files.digest(path)) is None


def test_automatic_admission_failure_is_visible_and_needs_one_explicit_retry(selection, monkeypatch):
    db, _, _ = selection
    from app.services import retouch, retouch_folders as folders
    _policy(db, 0)
    with monkeypatch.context() as patch:
        def unavailable(*args, **kwargs):
            raise OSError("private storage unavailable")
        patch.setattr(retouch, "enqueue", unavailable)
        folders.tick()
    folders.tick()
    item, = folders.view(db, 0)["items"]
    assert item["status"] == "failed" and item["reason"]
    assert not db.query(RetouchJob).count()
    folders.apply_action(db, item["key"], "retry")
    folders.tick()
    assert db.query(RetouchJob).one().image_id == 11


def test_local_working_previews_expire_when_the_edit_changes(selection):
    db, batch, work = selection
    from app.main import app
    owner = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1234))
    endpoint = f"/api/retouch/folders?batch_id={batch.id}"
    assert owner.get(endpoint, headers={"origin": "https://example.com"}).status_code == 403
    report = owner.get(endpoint)
    assert report.is_success, report.text
    item = report.json()["items"][0]
    assert item["url"] and owner.get(item["url"]).is_success
    _write(work / "001_1.png", 248)
    assert owner.get(item["url"]).status_code == 404


def test_dispatch_follows_latest_approval_and_destination_including_extra_files(selection):
    db, batch, work = selection
    from app.services import retouch, retouch_folders as folders
    _policy(db)
    pool = folders.working_path(db, 11).parent
    _write(pool / "extra.png", 185)
    folders.tick()
    automatic = db.query(RetouchJob).filter_by(image_id=11).one()
    extra = db.query(RetouchJob).filter_by(image_id=None).one()
    pub.append_to_batch(db, batch.id, [11])
    (pool / "extra.png").rename(work / "renamed.png")
    assert folders.required(db, automatic) and folders.required(db, extra)
    _policy(db, batch.id, enabled=False)
    assert not folders.required(db, automatic) and not folders.required(db, extra)
    retouch.set_pin(db, 11, automatic.id, allow_pending=True)
    db.commit()
    assert folders.required(db, automatic)
    _write(folders.working_path(db, 11), 188)
    assert not folders.required(db, automatic)
    (work / "renamed.png").rename(pool / "extra.png")
    assert folders.required(db, extra)
    _write(pool / "extra.png", 227)
    assert not folders.required(db, extra)


def test_periodic_scan_recovers_an_approval_committed_before_inventory_sync(selection):
    db, _, _ = selection
    from app.services import retouch_folders as folders
    _policy(db, 0)
    pub.withdraw_approval(db, 11)
    pub.approve_pool_in_transaction(db, [11], "discord")
    db.commit()
    assert folders.working_path(db, 11) is None
    folders.tick()
    assert db.query(RetouchJob).one().image_id == 11


def test_cover_is_rechecked_after_verifying_the_last_working_digest(selection, monkeypatch):
    db, batch, work = selection
    pub.mark_ready(db, batch.id)
    claim = pub.claim_next(db)
    saved_digest = files.digest

    def late_cover(path):
        value = saved_digest(path)
        if path == work / "010_10.png":
            _write(work / "001_1.png", 208)
        return value

    monkeypatch.setattr(files, "digest", late_cover)
    with pytest.raises(pub.PublishingError, match="file_changed"):
        _capture(db, claim)
    assert not db.query(PublishUpload).count()


def test_enhanced_capture_cannot_skip_a_cover_replaced_through_the_last_scan(selection, monkeypatch):
    from app.services import retouch_folders as folders
    db, batch, work = selection
    _policy(db, batch.id)
    folders.tick()
    _finish(db)
    pub.mark_ready(db, batch.id)
    claim = pub.claim_next(db)
    copy = files.copy_bytes
    cover = work / "001_1.png"
    colors = iter((122, 150, 194))

    def replace_cover(source, target):
        sha = copy(source, target)
        if source == cover:
            _write(cover, next(colors))
        return sha

    monkeypatch.setattr(files, "copy_bytes", replace_cover)
    with pytest.raises(pub.PublishingError, match="file_changed"):
        _capture(db, claim)
    assert not db.query(PublishUpload).count()
