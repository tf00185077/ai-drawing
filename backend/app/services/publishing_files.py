"""Independent working, upload and confirmed copies for Patreon publishing."""
from __future__ import annotations

from functools import lru_cache
import hashlib
import os
from pathlib import Path
import re
import shutil
import stat
from tempfile import TemporaryDirectory
from uuid import uuid4

from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.db.models import PublishApproval, PublishBatch, PublishSettings
from app.db.retouch import RetouchState
from app.services.publishing_inventory import (
    EXTENSIONS, POOL, POSTED, PRIVATE, WORK, FolderError, Inventory, batch_name, checked,
    conflict, copy_bytes, digest, is_link, publishing_root, reserve, safe_component,
    safe_errors, signature,
)


@safe_errors
def initialize(db: Session) -> bool:
    """Only a previously empty installation can start without an explicit backfill."""
    reserve(db)
    root = publishing_root(db)
    if db.query(PublishBatch.id).first() or db.query(PublishApproval.image_id).first():
        return False
    if not root.exists() or not any(root.iterdir()):
        Inventory(root, create=True)
        return True
    if not checked(root, root / PRIVATE / "inventory.json").is_file():
        return False
    inventory = Inventory(root)
    # An aborted first edit may leave only the initial empty layout behind.
    return (inventory.data == {"batches": {}, "images": {}, "archives": {}, "pending": None}
            and set(root.iterdir()) == {root / WORK, root / POSTED, inventory.private}
            and set(inventory.private.iterdir()) == {inventory.file}
            and set(inventory.path(WORK).iterdir()) == {root / WORK / POOL}
            and not any(inventory.path(WORK, POOL).iterdir())
            and not any(inventory.path(POSTED).iterdir()))


@safe_errors
def sync(db: Session) -> None:
    """Apply accepted changes. The caller commits or rolls back its SQLite reservation."""
    reserve(db)
    Inventory(publishing_root(db)).reconcile(db)


def _order(path: Path):
    return ([int(part) if part.isdecimal() else part
             for part in re.split(r"(\d+)", path.name.casefold())], path.name)


def _candidates(inventory: Inventory, batch: PublishBatch | None, excluded: list[str]):
    key = str(batch.id) if batch is not None else None
    folder = inventory.directory(key)
    aliases = inventory.batches[key].get("delivery_names", {}) if key else {}
    managed = {aliases.get(file["name"].casefold(), file["name"]).casefold(): (int(image_id), file)
               for image_id, file in inventory.images.items() if file["batch"] == key}
    entries = sorted(folder.iterdir(), key=_order)
    present = {entry.name.casefold() for entry in entries}
    if len(present) != len(entries):
        raise conflict()
    missing = managed.keys() - present
    excluded.extend(f"{name} (missing)" for name in sorted(missing))
    for entry in entries:
        try:
            info = entry.lstat()
        except OSError:
            excluded.append(f"{entry.name} (unavailable)")
            continue
        if (entry.name.startswith(".") or not safe_component(entry.name)
                or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_HIDDEN
                or is_link(info) or not stat.S_ISREG(info.st_mode)
                or entry.suffix.lower() not in EXTENSIONS):
            excluded.append(f"{entry.name} (excluded)")
            continue
        image_id, record = managed.get(entry.name.casefold(), (None, {}))
        yield entry, image_id, record.get("hash")


def _still(path: Path) -> bool:
    """Recognize partial editor writes separately from a complete but undecodable image."""
    with path.open("rb") as stream:
        header = stream.read(12)
        if len(header) < 12:
            return False
        if header.startswith(b"\x89PNG\r\n\x1a\n"):
            stream.seek(-12, os.SEEK_END)
            if b"IEND" not in stream.read():
                return False
        elif header.startswith(b"\xff\xd8"):
            stream.seek(-min(4096, path.stat().st_size), os.SEEK_END)
            if b"\xff\xd9" not in stream.read():
                return False
        elif header[:4] == b"RIFF" and header[8:] == b"WEBP":
            if int.from_bytes(header[4:8], "little") + 8 > path.stat().st_size:
                return False
        else:
            return False
    try:
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as image:
            if getattr(image, "is_animated", False):
                return False
            image.verify()
        with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError) as exc:
        raise FolderError(
            "image_decode_error", "Check the complete image format and decoder before retrying."
        ) from exc
    return True


@lru_cache(maxsize=1024)
def _inspect(path: Path, version: tuple) -> str | None:
    # Cache preview work only. Capture validates and hashes the independent copy.
    if _still(path):
        sha = digest(path)
        if signature(path) == version:
            return sha
    return None


@safe_errors
def inspect_folder(db: Session, batch: PublishBatch) -> dict:
    inventory = Inventory(publishing_root(db))
    key = str(batch.id)
    pending = []
    if inventory.data["pending"]:
        pending.append("Pending file changes")
    files = []
    for path, image_id, baseline in _candidates(inventory, batch, pending):
        try:
            sha = _inspect(path, signature(path))
        except (OSError, FolderError) as exc:
            pending.append(f"{path.name} ({getattr(exc, 'code', 'unavailable')})")
            continue
        if sha:
            files.append(dict(name=path.name, image_id=image_id, path=str(path), hash=sha,
                              modified=bool(baseline and baseline != sha)))
        else:
            pending.append(f"{path.name} (unfinished or unsupported)")
    historical = inventory.data.get("historical", {}).get(key)
    archive = historical or next((record for record in inventory.data["archives"].values()
                                  if record["batch_id"] == batch.id), None)
    return dict(path=str(inventory.directory(key)), files=files, pending=pending,
                archive_path=str(inventory.path(POSTED, archive["name"])) if archive else None,
                archived=inventory.batches[key]["archived"],
                reconstructed=historical is not None)


@safe_errors
def inspect_archive(db: Session, batch: PublishBatch) -> dict:
    """Only known, hash-verified historical files belong to a reconstructed archive."""
    inventory = Inventory(publishing_root(db))
    archive = inventory.data["historical"][str(batch.id)]
    folder = inventory.path(POSTED, archive["name"])
    files, pending = [], []
    for name, saved in sorted(archive["files"].items(), key=lambda item: _order(Path(item[0]))):
        path = inventory.path(folder, name)
        try:
            if _inspect(path, signature(path)) != saved["hash"]:
                raise conflict()
        except (FolderError, OSError):
            pending.append(f"{name} (unverified archive)")
            continue
        files.append(dict(saved, name=name, path=str(path), modified=False))
    return dict(path=str(folder), archive_path=str(folder), archive_name=archive["title"],
                files=files, pending=pending, archived=True, reconstructed=True)


def preview_version(name: str, sha: str) -> str:
    return hashlib.sha256((name + sha).encode()).hexdigest()[:24]


def preview_url(batch_id: int, variant: str, index: int, name: str, sha: str) -> str:
    prefix = f"/api/publishing/batches/{batch_id}/folder/preview/{variant}"
    return f"{prefix}/{index}?v={preview_version(name, sha)}"


@safe_errors
def preview_path(db: Session, batch: PublishBatch, index: int) -> Path:
    if index < 0:
        raise conflict()
    folder = inspect_folder(db, batch)
    path = checked(Path(folder["path"]), Path(folder["files"][index]["path"]))
    signature(path)
    return path


def _scan(inventory: Inventory, batch: PublishBatch):
    excluded = []
    versions = {}
    for path, image_id, _ in _candidates(inventory, batch, excluded):
        try:
            versions[path.name] = (path, image_id, signature(path))
        except (OSError, FolderError):
            excluded.append(f"{path.name} (unavailable or changing)")
    return versions, excluded


def _stable_copies(inventory: Inventory, batch: PublishBatch, scratch: Path, maximum: int, *, enhanced: bool):
    # Re-read the directory after the last copy. An edit to the cover can
    # finish while a much larger image further down the list is being read.
    copies = {}
    versions, excluded = _scan(inventory, batch)
    for attempt in range(3):
        valid = set()
        for name, (source, _, version) in versions.items():
            if name not in copies or copies[name][0] != version:
                copy = scratch / uuid4().hex
                try:
                    sha = copy_bytes(source, copy)
                except (FileNotFoundError, PermissionError, FolderError) as exc:
                    if isinstance(exc, OSError) and exc.filename != str(source):
                        raise
                    continue
                try:
                    complete = _still(copy)
                except FolderError as exc:
                    # A racing editor may replace even a corrupted intermediate.
                    complete = exc
                copies[name] = version, copy, sha, complete
            if copies[name][3] is True:
                valid.add(name)
            if len(valid) > maximum:
                # Only stable files count. Stop early for a large overfull folder.
                current, _ = _scan(inventory, batch)
                valid = {n for n in valid if current.get(n) == versions[n]}
                if len(valid) > maximum:
                    raise FolderError("folder_too_large", f"Keep at most {maximum} usable files and retry.")
        current, excluded = _scan(inventory, batch)
        if enhanced and attempt == 2 and current != versions:
            # The new signatures have no matching frozen copies to resolve for delivery.
            raise FolderError("file_changed", "Refresh the working folder and verify the selection before uploading.")
        if current == versions and all(
            name in copies and copies[name][0] == version
            for name, (_, _, version) in current.items()
        ):
            break
        versions = current

    included = []
    for name, (_, image_id, version) in versions.items():
        if name not in copies or copies[name][0] != version:
            excluded.append(f"{name} (unavailable or changing)")
            continue
        _, copy, sha, complete = copies[name]
        if isinstance(complete, FolderError):
            raise complete
        if not complete:
            excluded.append(f"{name} (unfinished or unsupported)")
            continue
        included.append((copy, name, image_id, sha))
    if not included:
        raise FolderError("folder_empty", "Provide at least one complete still image before uploading.")
    if len(included) > maximum:
        raise FolderError("folder_too_large", f"Keep at most {maximum} usable files and retry.")
    return included, excluded, {name: v[2] for name, v in versions.items()}


def _working_delivery(copy: Path, output: Path, sha: str) -> str:
    """Preserve clean edits byte-for-byte. Remove embedded metadata on the private copy only."""
    with Image.open(copy, formats=("PNG", "JPEG", "WEBP")) as image:
        image.load()
        standard = {"jfif", "jfif_version", "jfif_unit", "jfif_density", "dpi", "transparency",
                    "background", "loop", "timestamp", "duration"}
        if image.info.keys() - standard:
            ImageOps.exif_transpose(image, in_place=True)
            alpha = "A" in image.getbands() or "transparency" in image.info
            clean = image.convert("RGBA" if alpha else "RGB")
            clean.info.clear()
            options = {"quality": 98, "subsampling": 0} if image.format == "JPEG" else {"lossless": True}
            with output.open("xb") as stream:
                clean.save(stream, format=image.format, **options)
                stream.flush()
                os.fsync(stream.fileno())
            return digest(output)
    copy.rename(output)
    return sha


@safe_errors
def capture(db: Session, batch: PublishBatch, attempt_id: int) -> dict:
    """The caller syncs first, then rechecks the working revision before accepting."""
    inventory = Inventory(publishing_root(db))
    if inventory.data["pending"] or inventory.batches[str(batch.id)]["archived"]:
        raise conflict()
    settings = db.get(PublishSettings, 1)
    maximum = settings.max_images if settings else 60
    target = inventory.path(PRIVATE, "uploads", str(attempt_id), uuid4().hex)
    with TemporaryDirectory(dir=inventory.private) as scratch:
        from app.services import retouch_folders
        requires_delivery = retouch_folders.policy(db, batch.id)["enabled"] or db.query(RetouchState.key).filter(
            RetouchState.key.in_([f"pin:{m.image_id}" for m in batch.members])).first() is not None
        included, excluded, signatures = _stable_copies(
            inventory, batch, Path(scratch), maximum, enhanced=requires_delivery)
        deliveries = retouch_folders.deliveries(db, inventory, batch, included)
        enhanced = any(d.status != "off" for d in deliveries)
        if enhanced and shutil.disk_usage(inventory.private).free < sum(
                signature(d.path)[2] for d in deliveries if d.status != "skipped" and d.path):
            raise FolderError("folder_unavailable", "Free space for the private delivery copies before retrying.")
        target.mkdir(parents=True, mode=0o700)
        # Verify even skipped inputs after the unlocked scan. Only delivered
        # sources belong in the ordered manifest used for history and archive.
        result = dict(files=[], names=[], image_ids=[], hashes=[], excluded=excluded,
                      source_names=[], source_hashes=[], selections=[], source_signatures=signatures,
                      scan_hashes={name: sha for _, name, _, sha in included})
        for (copy, source_name, image_id, source_sha), delivery in zip(included, deliveries, strict=True):
            if delivery.status == "skipped":
                excluded.append(f"{source_name} (retouch repair failed)")
                continue
            name = delivery.name
            output = inventory.path(target, name)
            if delivery.path:
                sha = copy_bytes(delivery.path, output)
                if sha != delivery.sha:
                    raise _mismatch()
            elif enhanced:
                sha = _working_delivery(copy, output, source_sha)
            else:
                sha = source_sha
                copy.rename(output)
            result["source_names"].append(source_name)
            result["source_hashes"].append(source_sha)
            result["selections"].append(delivery.selection)
            result["files"].append(str(output))
            result["names"].append(name)
            result["image_ids"].append(image_id)
            result["hashes"].append(sha)
        return result


def _mismatch() -> FolderError:
    return FolderError("capture_mismatch", "Verify the saved upload files and their hashes before continuing.")


def captured_path(db: Session, attempt_id: int, manifest: dict, index: int) -> Path:
    """Only the single recorded file under this attempt's private version can be read."""
    try:
        root = publishing_root(db)
        parent = root / PRIVATE / "uploads" / str(attempt_id)
        path = Path(manifest["files"][index])
        if (type(attempt_id) is not int or attempt_id <= 0
                or index < 0 or path.parent.parent != parent or path.name != manifest["names"][index]
                or not re.fullmatch("[a-f0-9]{32}", path.parent.name)
                or digest(checked(parent, path)) != manifest["hashes"][index]):
            raise _mismatch()
        return path
    except (FolderError, OSError, KeyError, IndexError, ValueError, TypeError) as exc:
        raise _mismatch() from exc


def verify_capture(db: Session, attempt_id: int, manifest: dict) -> None:
    try:
        count = len(manifest["files"])
        if not count or any(len(manifest[k]) != count for k in ("names", "hashes", "image_ids")):
            raise _mismatch()
        for index in range(count):
            captured_path(db, attempt_id, manifest, index)
    except (KeyError, TypeError) as exc:
        raise _mismatch() from exc


@safe_errors
def verify_current_capture(db: Session, batch: PublishBatch, attempt_id: int, manifest: dict) -> None:
    """Close the unlocked copy window before committing this attempt's only upload."""
    uploaded = [signature(Path(p)) for p in manifest["files"]]
    verify_capture(db, attempt_id, manifest)
    inventory = Inventory(publishing_root(db))
    versions, _ = _scan(inventory, batch)
    if (inventory.data["pending"] or {k: v[2] for k, v in versions.items()} != manifest["source_signatures"]
            or any(digest(versions[name][0]) != sha for name, sha in manifest["scan_hashes"].items())
            or _scan(inventory, batch)[0] != versions):
        raise FolderError("file_changed", "Refresh the working folder and verify the selection before uploading.")
    if uploaded != [signature(Path(p)) for p in manifest["files"]]:
        raise _mismatch()
    del manifest["source_signatures"], manifest["scan_hashes"]


def _matches(directory: Path, manifest: dict) -> bool:
    """An extra, unfinished, hidden or changed file keeps the working folder alive."""
    try:
        if set(manifest["names"]) != {item.name for item in directory.iterdir()}:
            return False
        for name, sha in zip(manifest["names"], manifest["hashes"], strict=True):
            path = checked(directory, directory / name)
            if not path.is_file() or digest(path) != sha:
                return False
        return True
    except (OSError, FolderError):
        return False


@safe_errors
def archive(db: Session, batch: PublishBatch, attempt_id: int, manifest: dict) -> None:
    """Archive only confirmed bytes. Retries cannot replace later work."""
    reserve(db)
    inventory = Inventory(publishing_root(db))
    inventory.reconcile(db)
    key = str(attempt_id)
    batch_key = str(batch.id)
    if manifest["batch_id"] != batch.id:
        raise _mismatch()
    archives = inventory.data["archives"]
    name = batch_name(batch.id, manifest["batch_name"], batch.published_at)
    destination = inventory.path(POSTED, name)
    if key not in archives:
        verify_capture(db, attempt_id, manifest)
        prepared = inventory.temporary()
        prepared.mkdir()
        for path, filename, sha in zip(manifest["files"], manifest["names"], manifest["hashes"], strict=True):
            if copy_bytes(checked(inventory.root, Path(path)), prepared / filename) != sha:
                raise _mismatch()
        inventory.move(prepared, destination, "archives", key,
                       {"name": name, "settled": False, "batch_id": batch.id})
    if archives[key]["name"] != name or not _matches(destination, manifest):
        raise conflict()
    if archives[key]["settled"]:
        return
    current = inventory.batches[batch_key]
    working = inventory.directory(batch_key)
    sources = dict(names=manifest.get("source_names", manifest["names"]),
                   hashes=manifest.get("source_hashes", manifest["hashes"]))
    if (not current["archived"] and batch.name == manifest["batch_name"]
            and (batch.working_revision or 0) == (manifest.get("working_revision") or 0)
            and _matches(working, sources)):
        # Retain an independent recovery copy, even for a racing edit during retirement.
        recovery = inventory.temporary("recovery")
        retired = dict(current, name=name, archived=True)
        if sources["names"] != manifest["names"] or sources["hashes"] != manifest["hashes"]:
            aliases = {k.casefold(): v for k, v in zip(sources["names"], manifest["names"], strict=True)}
            retired.update(recovery=recovery.name, delivery_names=aliases)
        inventory.move(working, recovery, "batches", batch_key, retired)
    archives[key]["settled"] = True
    inventory.save()
