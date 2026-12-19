"""Windows publishing tree and write-ahead inventory. Serialize writers through SQLite."""
from __future__ import annotations

from functools import wraps
import hashlib
import json
import os
from pathlib import Path, PureWindowsPath
import re
import stat
from uuid import uuid4

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.gallery_paths import portable_gallery_relative_path
from app.db.models import GeneratedImage, PublishApproval, PublishBatch, PublishBatchMember, PublishSettings


WORK = "發布批次"
POOL = "未建立批次"
POSTED = "已發佈"
PRIVATE = ".private"
EXTENSIONS = {".png", ".jpg", ".jpeg", ".webp"}


class FolderError(Exception):
    def __init__(self, code: str, hint: str):
        super().__init__(code)
        self.code = code
        self.hint = hint


def conflict() -> FolderError:
    return FolderError("folder_conflict", "Resolve the conflicting publishing files and retry.")


def safe_errors(operation):
    @wraps(operation)
    def call(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except (OSError, ValueError, KeyError, TypeError, IndexError) as exc:
            raise FolderError(
                "folder_unavailable", "Check publishing folder access, free space and inventory, then retry."
            ) from exc
    return call


def reserve(db: Session):
    db.execute(text("UPDATE publish_settings SET id = id WHERE 0"))
    db.flush()


def is_link(info: os.stat_result) -> bool:
    return stat.S_ISLNK(info.st_mode) or bool(
        getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    ) or (stat.S_ISREG(info.st_mode) and info.st_nlink > 1)


def safe_component(name: str) -> bool:
    return bool(name and name == name.rstrip(". ") and not PureWindowsPath(name).is_reserved()
                and not re.search(r'[\\/:*?"<>|\x00-\x1f]', name))


def checked(root: Path, path: Path) -> Path:
    """Validate each component before traversing it, including Windows junctions."""
    if not path.is_relative_to(root) or not all(
        safe_component(part) for part in path.relative_to(root).parts
    ):
        raise conflict()
    for item in (*reversed(path.parents), path):
        try:
            if is_link(item.lstat()):
                raise conflict()
        except FileNotFoundError:
            break
    return path


def publishing_root(db: Session) -> Path:
    settings = get_settings()
    root = Path(settings.publishing_dir)
    binding = db.get(PublishSettings, 1)
    if binding and binding.folders_activated and binding.folders_on_gallery_volume:
        # Only an explicit CLI activation can bind a volume. Never accept a path from SQLite.
        try:
            expected = settings.volume_publishing_root()
        except (ValueError, OSError) as exc:
            raise FolderError("folder_unavailable", "Restore the approved Gallery volume.") from exc
        if settings.publishing_dir and root != expected:
            raise conflict()
        root = expected
    if not root.is_absolute() or not root.name or ".." in root.parts:
        raise FolderError("folder_unavailable", "Configure a private publishing directory.")
    return checked(root, root)


def batch_name(batch_id: int, name: str | None, published_at=None) -> str:
    clean = re.sub(r'[\\/:*?"<>|\x00-\x1f]', "_", name or "").strip(" .")
    clean = clean.encode("utf-16-le")[:128].decode("utf-16-le", "ignore").rstrip(" .")
    clean = clean or "未命名批次"
    if PureWindowsPath(clean).is_reserved():
        clean = "_" + clean
    date = f"{published_at:%Y-%m-%d} " if published_at else ""
    return f"{date}{clean} [{batch_id:03d}]"


def original(image_id: int, locator: str | None) -> Path:
    gallery = Path(get_settings().gallery_dir)
    candidate = Path(locator or "")
    if not candidate.is_absolute():
        candidate = gallery / (portable_gallery_relative_path(locator or "") or "")
    try:
        if checked(gallery, candidate).is_file() and candidate.suffix.lower() in EXTENSIONS:
            return candidate
    except (OSError, FolderError):
        pass
    raise FolderError("image_file_missing", f"Restore the supported Gallery file for image {image_id}.")


def signature(path: Path):
    info = path.lstat()
    if is_link(info) or not stat.S_ISREG(info.st_mode):
        raise conflict()
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def copy_bytes(source: Path, destination: Path) -> str:
    """Write only a new private file. An interrupted copy is never a managed destination."""
    before = signature(source)
    sha = hashlib.sha256()
    with source.open("rb") as reader, destination.open("xb") as writer:
        while chunk := reader.read(1024 * 1024):
            sha.update(chunk)
            writer.write(chunk)
        writer.flush()
        os.fsync(writer.fileno())
    if before != signature(source):
        raise FolderError("file_changed", "A publishing image changed during copying. Retry when stable.")
    return sha.hexdigest()


class Inventory:
    """Map each approval to its last applied path, independently of the file's existence.

    Every visible operation is an atomic rename, preceded by one saved intent.
    On recovery the source and target tell us whether the rename happened.
    """

    def __init__(self, root: Path, *, create: bool = False):
        self.root = root
        self.private = self.path(PRIVATE)
        self.file = self.path(PRIVATE, "inventory.json")
        if create:
            if root.exists() and any(root.iterdir()):
                raise conflict()
            root.mkdir(parents=True, exist_ok=True, mode=0o700)
            self.private.mkdir(mode=0o700)
            self.path(WORK, POOL).mkdir(parents=True)
            self.path(POSTED).mkdir()
            self.data = {"batches": {}, "images": {}, "archives": {}, "pending": None}
            self.save()
        else:
            if not self.file.is_file():
                raise FolderError("folder_unavailable", "Verify and activate the publishing backfill first.")
            self.data = json.loads(self.file.read_text(encoding="utf-8"))
        self.batches = self.data["batches"]
        self.images = self.data["images"]

    def path(self, *parts) -> Path:
        return checked(self.root, self.root.joinpath(*parts))

    def temporary(self, category: str = "incoming") -> Path:
        directory = self.path(PRIVATE, category)
        directory.mkdir(exist_ok=True, mode=0o700)
        return directory / uuid4().hex

    def save(self):
        temporary = self.private / (uuid4().hex + ".tmp")
        with temporary.open("x", encoding="utf-8") as stream:
            json.dump(self.data, stream, ensure_ascii=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, self.file)

    def move(self, src: Path, dst: Path, group: str, key: str, record: dict | None):
        if dst.exists():
            raise conflict()
        self.data["pending"] = {
            "src": src.relative_to(self.root).as_posix(), "dst": dst.relative_to(self.root).as_posix(),
            "group": group, "key": key, "record": record,
        }
        self.save()
        self.recover(replay=False)

    def recover(self, *, replay=True):
        pending = self.data["pending"]
        if not pending:
            return
        src, dst = self.path(pending["src"]), self.path(pending["dst"])
        if src.exists():
            if dst.exists():
                raise conflict()
            if replay and pending["group"] == "batches" and dst.parent == self.private / "recovery":
                # The working directory never moved. Drop the stale retirement
                # intent so archive() rechecks current revisions and all bytes.
                self.data["pending"] = None
                self.save()
                return
            src.rename(dst)  # Windows rename fails if a destination appears concurrently.
        elif not dst.exists():
            raise conflict()
        group = self.data[pending["group"]]
        if pending["record"] is None:
            group.pop(pending["key"], None)
        else:
            group[pending["key"]] = pending["record"]
        self.data["pending"] = None
        self.save()

    def directory(self, key: str | None):
        if key is None:
            return self.path(WORK, POOL)
        record = self.batches[key]
        return self.path(POSTED if record["archived"] else WORK, record["name"])

    def image_path(self, image):
        return self.path(self.directory(image["batch"]), image["name"])

    def working_file(self, image):
        # Never use an archive as the source of a destructive rename. A working
        # edit must have forked its own directory first.
        if image["batch"] and self.batches[image["batch"]]["archived"]:
            raise conflict()
        path = self.image_path(image)
        if path.exists() and not path.is_file():
            raise conflict()
        return path

    def _retire_empty_work(self, key: str, archive_name: str):
        """Return an unassigned published batch to its saved archive."""
        current = self.batches[key]
        if current["archived"]:
            return
        if current["name"] != batch_name(int(key), current["title"]):
            raise conflict()
        working = self.directory(key)
        if not self.path(POSTED, archive_name).is_dir():
            return
        try:
            # rmdir is atomic and fails if even a hidden file arrived. A missing
            # directory also covers a restart between removal and inventory save.
            working.rmdir()
        except FileNotFoundError:
            pass
        except OSError:
            # Keep extra files, subdirectories and open working folders in place.
            return
        self.batches[key] = dict(current, name=archive_name, archived=True, empty_working=True)
        self.save()

    def ensure_batch(self, batch: PublishBatch, *, historical=False):
        key = str(batch.id)
        old = self.batches.get(key)
        revision = batch.working_revision or 0
        if old and old["archived"] and (
            old["revision"] == revision and old["title"] == batch.name
        ):
            return
        name = batch_name(batch.id, batch.name, batch.published_at if historical else None)
        new = dict(name=name, title=batch.name, revision=revision, archived=historical)
        target = self.path(POSTED if historical else WORK, name)
        if old is None or old["archived"]:
            src = self.temporary()
            src.mkdir()
            if old and not old.get("empty_working"):
                # Enhanced archives can have different names and pixels. Reopen
                # the working sources, including extras, without double filtering.
                saved = self.path(PRIVATE, "recovery", old["recovery"]) if old.get("recovery") else self.directory(key)
                for item in saved.iterdir():
                    if not checked(self.root, item).is_file():
                        raise conflict()
                    copy_bytes(item, src / item.name)
        else:
            src = self.directory(key)
            if not src.is_dir():
                raise FolderError("folder_unavailable", f"Restore the working folder for batch {key}.")
            if src == target:
                if old != new:
                    self.batches[key] = new
                    self.save()
                return
        self.move(src, target, "batches", key, new)

    def reconcile(self, db: Session, *, historical=False):
        self.recover()
        approvals = {
            str(a.image_id): (a.revision, path, member)
            for a, path, member in (
                db.query(PublishApproval, GeneratedImage.image_path, PublishBatchMember)
                .outerjoin(GeneratedImage, GeneratedImage.id == PublishApproval.image_id)
                .outerjoin(PublishBatchMember, PublishBatchMember.image_id == PublishApproval.image_id)
            )
        }
        # A committed assignment can precede the disk move, including after a restart.
        destinations = {str(member.batch_id) for _, _, member in approvals.values() if member}
        sources = {image["batch"] for image in self.images.values()}
        archives = {key: record["name"] for key, record in self.data.get("historical", {}).items()}
        archives.update({str(record["batch_id"]): record["name"] for record in self.data["archives"].values()
                         if record["settled"]})
        retire = {}
        for batch in db.query(PublishBatch).order_by(PublishBatch.id):
            key = str(batch.id)
            if not historical and batch.status == "published" and key in archives:
                if key not in destinations:
                    retire[key] = archives[key]
                # Previously emptied work may already be gone. Reopen from an empty
                # source only when the owner actually assigns new images to it.
                if (key not in sources and key in self.batches and not self.batches[key]["archived"]
                        and not self.directory(key).exists()):
                    if key not in destinations:
                        continue
                    self.directory(key).mkdir(exist_ok=True)
            self.ensure_batch(batch, historical=historical and batch.status == "published")

        for key, old in list(self.images.items()):
            if key in approvals and old["revision"] == approvals[key][0]:
                continue
            src = self.working_file(old)
            if src.exists():
                recovery = self.temporary("recovery")
                recovery = recovery.with_name(f"{recovery.name}-{old['name']}")
                self.move(src, recovery, "images", key, None)
            else:
                del self.images[key]
                self.save()

        for key, (revision, locator, member) in approvals.items():
            old = self.images.get(key)
            batch = str(member.batch_id) if member else None
            if old and batch and self.batches[batch]["archived"] and old["batch"] == batch:
                continue
            if batch and self.batches[batch]["archived"] and not historical:
                raise conflict()
            prefix = f"{member.position:03d}_" if member else ""
            extension = Path(old["name"] if old else locator or "").suffix.lower()
            name = prefix + key + extension
            if old and old["batch"] == batch and old["name"] == name:
                continue
            target = self.path(self.directory(batch), name)
            if target.exists():
                raise conflict()
            record = dict(batch=batch, name=name, revision=revision)
            if old:
                src = self.working_file(old)
                record["hash"] = old["hash"]
                if not src.exists():
                    # Absence is an intentional omission. Move only its identity.
                    self.images[key] = record
                    self.save()
                    continue
            else:
                src = self.temporary()
                record["hash"] = copy_bytes(original(int(key), locator), src)
            self.move(src, target, "images", key, record)

        # Moving or withdrawing the final member can empty a working copy in this pass.
        for key, name in retire.items():
            self._retire_empty_work(key, name)
