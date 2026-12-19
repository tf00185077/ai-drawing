"""Business rules for working copies, upload bytes and the initial cutover."""
from datetime import datetime
from pathlib import Path

from PIL import Image
import pytest

from app.config import get_settings
from app.db import database
from app.db.models import (
    GeneratedImage, PublishApproval, PublishAttempt, PublishBatch, PublishBatchMember, PublishSettings,
)
from app.services import publishing_files as folders
from app.services.publishing_backfill import backfill


@pytest.fixture
def workspace(tmp_path, monkeypatch):
    gallery = tmp_path / "gallery"
    gallery.mkdir()
    root = tmp_path / "publishing"
    monkeypatch.setattr(get_settings(), "gallery_dir", str(gallery))
    monkeypatch.setattr(get_settings(), "publishing_dir", str(root))
    with database.SessionLocal() as db:
        yield db, root, gallery


def _image(path, color="blue"):
    Image.new("RGB", (10, 20), color).save(path)
    return path.read_bytes()


def _approve(db, gallery, i, batch=None):
    source = gallery / f"album-{i}.png"
    _image(source)
    db.add(GeneratedImage(id=i, image_path=source.name))
    db.add(PublishApproval(image_id=i, approved_via="gallery"))
    if batch:
        db.add(PublishBatchMember(image_id=i, batch_id=batch.id, position=i))
    db.commit()
    return source


def _batch(db, name=None, **kwargs):
    batch = PublishBatch(name=name, **kwargs)
    db.add(batch)
    db.commit()
    return batch


def _working(db, batch):
    return Path(folders.inspect_folder(db, batch)["path"])


def test_only_a_fresh_empty_inventory_initializes_without_backfill(workspace):
    db, root, gallery = workspace
    assert folders.initialize(db) is True
    assert folders.initialize(db) is True
    _image(root / "發布批次" / "未建立批次" / "unmanaged.png")
    assert folders.initialize(db) is False
    _approve(db, gallery, 1)
    assert folders.initialize(db) is False


@pytest.mark.parametrize("change", ["none", "approval", "source", "copy", "attempt"])
def test_recheck_renamed_backfill_before_recovering_activation(workspace, monkeypatch, change):
    db, root, gallery = workspace
    original = _approve(db, gallery, 1)

    def interrupted():
        raise OSError("interrupted after rename, before marker commit")

    with monkeypatch.context() as patch:
        patch.setattr(db, "commit", interrupted)
        with pytest.raises(folders.FolderError):
            backfill(db, activate=True)
    db.rollback()
    assert root.is_dir()
    if change == "none":
        assert not backfill(db)["activated"]
        assert backfill(db, activate=True)["activated"]
        assert db.get(PublishSettings, 1).folders_activated
        return
    if change == "approval":
        _approve(db, gallery, 2)
    elif change == "source":
        _image(original, "green")
    elif change == "copy":
        _image(root / "發布批次" / "未建立批次" / "1.png", "green")
    else:
        db.add(PublishAttempt(started_at=datetime(2026, 12, 15, 8)))
        db.commit()
    with pytest.raises(folders.FolderError, match="folder_conflict"):
        backfill(db, activate=True)
    assert not db.get(PublishSettings, 1)


def test_case_only_extension_change_keeps_the_assigned_identity(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    path = _working(db, batch) / "001_1.png"
    path.rename(path.with_suffix(".tmp")).rename(path.with_suffix(".PNG"))
    assert folders.inspect_folder(db, batch)["files"][0]["image_id"] == 1
    assert folders.capture(db, batch, 1)["image_ids"] == [1]


def test_ambiguous_windows_filenames_cannot_claim_the_same_identity(workspace, monkeypatch):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    folder = _working(db, batch)
    iterdir = Path.iterdir

    def case_sensitive_directory(path):
        yield from iterdir(path)
        if path == folder:
            yield path / "001_1.PNG"

    monkeypatch.setattr(Path, "iterdir", case_sensitive_directory)
    with pytest.raises(folders.FolderError, match="folder_conflict"):
        folders.capture(db, batch, 1)


@pytest.mark.parametrize("continuous", [False, True])
def test_capture_rechecks_files_after_later_copies(workspace, monkeypatch, continuous):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    _approve(db, gallery, 2, batch)
    folders.sync(db)
    folder = _working(db, batch)
    first = folder / "001_1.png"
    copy = folders.copy_bytes
    changes = []

    def retouch(source, target):
        value = copy(source, target)
        if not changes and source.name == "002_2.png":
            _image(folder / "extra.png")
            changes.append(_image(first, "red"))
        elif changes and continuous and source == first:
            changes.append(_image(first, "yellow" if len(changes) % 2 else "red"))
        return value

    monkeypatch.setattr(folders, "copy_bytes", retouch)
    result = folders.capture(db, batch, 1)
    if continuous:
        assert result["image_ids"] == [2, None]
        assert "001_1.png" in " ".join(result["excluded"])
    else:
        assert result["image_ids"] == [1, 2, None]
        assert Path(result["files"][0]).read_bytes() == changes[-1]


def test_interrupted_archive_never_retires_a_newer_edit(workspace, monkeypatch):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    folder = _working(db, batch)
    manifest = dict(folders.capture(db, batch, 1), batch_name=None, batch_id=batch.id)
    batch.status = "published"
    db.commit()
    rename = Path.rename

    def interrupted(src, dst):
        if src == folder:
            raise OSError("working folder still in use")
        return rename(src, dst)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "rename", interrupted)
        with pytest.raises(folders.FolderError):
            folders.archive(db, batch, 1, manifest)
    newer = _image(folder / "001_1.png", "green")
    folders.sync(db)
    folders.archive(db, batch, 1, manifest)
    assert _working(db, batch) == folder
    assert (folder / "001_1.png").read_bytes() == newer


def test_pool_retouch_survives_reordering_renaming_and_moves(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    a = _batch(db)
    b = _batch(db, "CON.:" + "海" * 240)
    original = _approve(db, gallery, 1)
    _approve(db, gallery, 2, a)
    folders.sync(db)
    pool = root / "發布批次" / "未建立批次"
    replacement = _image(pool / "1.png", "red")
    assert original.read_bytes() != replacement
    assert _working(db, a).name == "未命名批次 [001]"
    assert _working(db, b).name.endswith("[002]")
    db.add(PublishBatchMember(image_id=1, batch_id=a.id, position=1))
    db.commit()
    folders.sync(db)
    assert (_working(db, a) / "001_1.png").read_bytes() == replacement
    a.name = "A*B"
    db.get(PublishBatchMember, 1).position = 2
    db.get(PublishBatchMember, 2).position = 1
    db.commit()
    folders.sync(db)
    assert (_working(db, a) / "002_1.png").read_bytes() == replacement
    assert folders.inspect_folder(db, a)["files"][1]["modified"]
    db.get(PublishBatchMember, 1).batch_id = b.id
    db.get(PublishBatchMember, 1).position = 1
    db.commit()
    folders.sync(db)
    assert (_working(db, b) / "001_1.png").read_bytes() == replacement
    db.delete(db.get(PublishBatchMember, 1))
    db.commit()
    folders.sync(db)
    assert (pool / "1.png").read_bytes() == replacement


def test_withdrawal_retains_retouch_but_reapproval_starts_fresh(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    original = _approve(db, gallery, 1)
    folders.sync(db)
    copy = root / "發布批次" / "未建立批次" / "1.png"
    retouch = _image(copy, "red")
    db.delete(db.get(PublishApproval, 1))
    db.commit()
    folders.sync(db)
    assert not copy.exists()
    assert any(p.read_bytes() == retouch for p in (root / ".private").rglob("*.png"))
    db.add(PublishApproval(image_id=1, approved_via="test"))
    db.commit()
    folders.sync(db)
    assert copy.read_bytes() == original.read_bytes() != retouch


def test_capture_only_uses_current_stable_top_level_images_in_natural_order(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    _approve(db, gallery, 2, batch)
    folders.sync(db)
    folder = _working(db, batch)
    (folder / "001_1.png").unlink()
    edited = _image(folder / "002_2.png", "red")
    _image(folder / "extra10.jpg")
    _image(folder / "extra2.webp")
    _image(folder / ".hidden.png")
    (folder / "partial.png").write_bytes(edited[:40])
    (folder / "extra.txt").write_text("notes")
    (folder / "nested").mkdir()
    _image(folder / "nested" / "photo.png")
    folders.sync(db)
    capture = folders.capture(db, batch, 9)
    assert capture["names"] == ["002_2.png", "extra2.webp", "extra10.jpg"]
    assert capture["image_ids"] == [2, None, None]
    assert "partial.png" in " ".join(capture["excluded"])
    assert "001_1.png" in " ".join(capture["excluded"])
    assert not (folder / "001_1.png").exists()
    _image(folder / "002_2.png", "green")
    assert folders.captured_path(db, 9, capture, 0).read_bytes() == edited
    assert folders.preview_path(db, batch, 0).read_bytes() != edited
    folders.verify_capture(db, 9, capture)
    Path(capture["files"][0]).write_bytes(b"changed")
    with pytest.raises(folders.FolderError, match="capture_mismatch"):
        folders.verify_capture(db, 9, capture)


def test_archive_replay_keeps_later_retouch_and_original_attempt(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db, "Beach")
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    folder = _working(db, batch)
    edit = _image(folder / "001_1.png", "red")
    manifest = dict(folders.capture(db, batch, 1), batch_name=batch.name, batch_id=batch.id)
    later = _image(folder / "001_1.png", "green")
    batch.status = "published"
    batch.published_at = datetime(2026, 12, 15, 8)
    db.commit()
    folders.archive(db, batch, 1, manifest)
    archive = root / "已發佈" / "2026-12-15 Beach [001]" / "001_1.png"
    folders.archive(db, batch, 1, manifest)
    assert archive.read_bytes() == edit
    assert (folder / "001_1.png").read_bytes() == later


def test_first_edit_after_archive_forks_new_working_copy(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db, "Day")
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    folder = _working(db, batch)
    edit = _image(folder / "001_1.png", "red")
    manifest = dict(folders.capture(db, batch, 1), batch_name=batch.name, batch_id=batch.id)
    batch.status = "published"
    db.commit()
    folders.archive(db, batch, 1, manifest)
    archive = _working(db, batch)
    assert archive.parent == root / "已發佈" and not folder.exists()
    batch.name = "Evening"
    db.commit()
    folders.sync(db)
    new = _working(db, batch) / "001_1.png"
    assert new.parent.name == "Evening [001]" and new.read_bytes() == edit
    _image(new, "green")
    assert (archive / new.name).read_bytes() == edit


def test_explicit_volume_binding_survives_a_new_service_session_without_env(workspace, monkeypatch):
    from app.services import publishing as pub
    db, root, gallery = workspace
    batch = _batch(db, "Bound")
    _approve(db, gallery, 1, batch)
    batch_id = batch.id
    monkeypatch.setattr(type(get_settings()), "volume_publishing_root", lambda self: root)
    assert not backfill(db, bind_volume=True)["activated"]
    assert backfill(db, activate=True, bind_volume=True)["activated"]
    edit = _image(_working(db, batch) / "001_1.png", "red")
    db.close()
    monkeypatch.setattr(get_settings(), "publishing_dir", "")
    with database.SessionLocal() as service:
        assert pub.folders_enabled(service)
        batch = service.get(PublishBatch, batch_id)
        assert folders.preview_path(service, batch, 0).read_bytes() == edit
        assert backfill(service, activate=True, bind_volume=True)["copied"] == 0
        monkeypatch.setattr(get_settings(), "publishing_dir", str(root.parent / "other"))
        with pytest.raises(folders.FolderError, match="folder_conflict"):
            folders.inspect_folder(service, batch)


def test_staged_backfill_replays_and_labels_reconstructed_publications(workspace):
    db, root, gallery = workspace
    empty = _batch(db)
    posted = _batch(db, "Beach", status="published")
    original = _approve(db, gallery, 1, posted)
    _approve(db, gallery, 2)
    staged = backfill(db)
    assert not root.exists() and staged["copied"] == 2
    assert backfill(db)["copied"] == 0
    assert backfill(db, activate=True)["activated"]
    assert db.get(PublishSettings, 1).folders_activated
    assert _working(db, empty).is_dir()
    assert (_working(db, posted) / "001_1.png").read_bytes() == original.read_bytes()
    assert folders.inspect_folder(db, posted)["reconstructed"]
    pooled = root / "發布批次" / "未建立批次" / "2.png"
    edit = _image(pooled, "green")
    assert backfill(db, activate=True)["copied"] == 0
    assert pooled.read_bytes() == edit
    assert posted.status == "published" and db.query(PublishApproval).count() == 2
    posted.name = "New"
    db.commit()
    folders.sync(db)
    assert folders.inspect_folder(db, posted)["reconstructed"]
    assert not folders.inspect_folder(db, posted)["archived"]
    history = folders.inspect_archive(db, posted)
    assert history["archive_name"] == "Beach"
    assert history["files"][0]["image_id"] == 1
    assert _working(db, posted) != Path(history["path"])


def test_empty_published_work_retires_without_repopulating_future_edits(workspace):
    from app.services import publishing as pub

    db, root, gallery = workspace
    posted = _batch(db, "Beach", status="published")
    original = _approve(db, gallery, 1, posted)
    _approve(db, gallery, 2)
    backfill(db, activate=True)
    archive = folders.inspect_archive(db, posted)
    work = root / "發布批次" / Path(archive["path"]).name

    other = pub.create_batch(db, "Beach", [1])
    assert (_working(db, other) / "001_1.png").read_bytes() == original.read_bytes()
    current = folders.inspect_folder(db, posted)
    assert current["archived"] and current["path"] == archive["path"]
    assert not work.exists()

    pub.set_batch_images(db, posted.id, [2])
    assert [p.name for p in work.iterdir()] == ["001_2.png"]
    assert folders.inspect_archive(db, posted) == archive


def test_interrupted_assignment_into_empty_published_work_resumes(workspace, monkeypatch):
    from app.services import publishing as pub

    db, root, gallery = workspace
    posted = _batch(db, "Beach", status="published")
    _approve(db, gallery, 1, posted)
    incoming = _approve(db, gallery, 2)
    backfill(db, activate=True)
    pub.set_batch_images(db, posted.id, [])
    move = folders.Inventory.move

    def interrupt(self, src, dst, group, key, record):
        if group == "images" and key == "2":
            raise OSError("interrupted after creating the working folder")
        return move(self, src, dst, group, key, record)

    with monkeypatch.context() as patch:
        patch.setattr(folders.Inventory, "move", interrupt)
        pub.append_to_batch(db, posted.id, [2])
    assert pub.get_settings(db).folder_error == "folder_unavailable"
    pub.retry_folders(db, posted.id)
    assert not pub.get_settings(db).folder_error
    assert (_working(db, posted) / "001_2.png").read_bytes() == incoming.read_bytes()


def test_backfill_blocks_activation_on_missing_source_or_staged_conflict(workspace):
    db, root, gallery = workspace
    original = _approve(db, gallery, 1)
    original.rename(gallery / "moved.png")
    with pytest.raises(folders.FolderError, match="image_file_missing"):
        backfill(db, activate=True)
    assert not root.exists()
    _image(original)
    staged = backfill(db)
    copy = Path(staged["stage"]) / "發布批次" / "未建立批次" / "1.png"
    edit = _image(copy, "red")
    with pytest.raises(folders.FolderError, match="folder_conflict"):
        backfill(db, activate=True)
    assert copy.read_bytes() == edit and not root.exists()


def test_empty_backfill_cannot_replace_an_unmanaged_destination(workspace):
    db, root, gallery = workspace
    staged = backfill(db)
    assert staged["copied"] == 0 and not root.exists()
    root.mkdir()
    edit = _image(root / "edit.png")
    with pytest.raises(folders.FolderError, match="folder_conflict"):
        backfill(db, activate=True)
    assert (root / "edit.png").read_bytes() == edit
    assert Path(staged["stage"]).is_dir()


def test_interrupted_move_recovers_new_destination_edit_without_recopying(workspace, monkeypatch):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1)
    folders.sync(db)
    db.add(PublishBatchMember(image_id=1, batch_id=batch.id, position=1))
    db.commit()
    target = _working(db, batch) / "001_1.png"
    rename = Path.rename

    def interrupted(src, dst):
        result = rename(src, dst)
        if dst == target:
            raise OSError("interrupted after successful rename")
        return result

    with monkeypatch.context() as patch:
        patch.setattr(Path, "rename", interrupted)
        with pytest.raises(folders.FolderError):
            folders.sync(db)
    edit = _image(target, "green")
    folders.sync(db)
    assert target.read_bytes() == edit
    assert folders.capture(db, batch, 1)["image_ids"] == [1]


def test_assignment_conflict_preserves_both_files_and_retries(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1)
    folders.sync(db)
    pooled = root / "發布批次" / "未建立批次" / "1.png"
    edit = _image(pooled, "red")
    other = _working(db, batch) / "001_1.png"
    unmanaged = _image(other, "green")
    db.add(PublishBatchMember(image_id=1, batch_id=batch.id, position=1))
    db.commit()
    with pytest.raises(folders.FolderError, match="folder_conflict"):
        folders.sync(db)
    assert pooled.read_bytes() == edit and other.read_bytes() == unmanaged
    other.rename(other.parent / "extra.png")
    folders.sync(db)
    assert other.read_bytes() == edit
    assert folders.capture(db, batch, 1)["image_ids"] == [1, None]


def test_excludes_files_linked_to_an_original(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    folders.sync(db)
    folder = _working(db, batch)
    original = gallery / "outside.png"
    _image(original)
    try:
        (folder / "linked.png").hardlink_to(original)
    except PermissionError:
        pytest.skip("This sandbox denies hardlink creation.")
    _image(folder / "valid.png")
    assert folders.capture(db, batch, 1)["names"] == ["valid.png"]


def test_no_empty_upload_and_no_truncation(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    db.add(PublishSettings(id=1, max_images=10))
    db.commit()
    folders.sync(db)
    folder = _working(db, batch)
    with pytest.raises(folders.FolderError, match="folder_empty"):
        folders.capture(db, batch, 1)
    for i in range(11):
        _image(folder / f"test{i}.png")
    with pytest.raises(folders.FolderError, match="folder_too_large"):
        folders.capture(db, batch, 2)


def test_large_retouch_is_sent_byte_for_byte_and_decoder_errors_stop_capture(workspace):
    db, root, gallery = workspace
    folders.initialize(db)
    batch = _batch(db)
    _approve(db, gallery, 1, batch)
    folders.sync(db)
    working = _working(db, batch) / "001_1.png"
    Image.new("1", (4001, 4001)).save(working)
    saved = folders.capture(db, batch, 1)
    assert folders.captured_path(db, 1, saved, 0).read_bytes() == working.read_bytes()
    # A complete image with a failed CRC must never be treated as an omission.
    corrupt = bytearray(working.read_bytes())
    corrupt[corrupt.index(b"IDAT") + 4] ^= 1
    working.write_bytes(corrupt)
    with pytest.raises(folders.FolderError, match="image_decode_error"):
        folders.capture(db, batch, 2)
