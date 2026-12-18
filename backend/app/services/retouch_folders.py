"""Resolve the current publishing inventory against pinned and automatic retouches.

Selections follow approvals and exact working bytes. Jobs are immutable render
identities, so moving a file does not require moving or rewriting a job.
"""
from collections import Counter
from dataclasses import dataclass
from functools import wraps
from itertools import islice
from pathlib import Path
from uuid import uuid4

from PIL import Image
from sqlalchemy.orm import Session

from app.db import database
from app.db.models import PublishApproval, PublishBatch, PublishBatchMember, PublishSettings
from app.db.retouch import RetouchJob, RetouchState
from app.services import publishing as pub, publishing_files as files, retouch
from app.services.publishing_inventory import FolderError, Inventory, checked, conflict, publishing_root, signature
from app.services.retouch_controls import output_size

_OFF = dict(enabled=False, preset_id=None, preset_revision=None, include_ready=False)
_EXT = {"png": ".png", "jpeg": ".jpg", "webp": ".webp"}
_REPAIR = "auto-repair-"


def _owner_errors(operation):
    @wraps(operation)
    def run(*args, **kwargs):
        try:
            return operation(*args, **kwargs)
        except FolderError as exc:
            raise pub.PublishingError(exc.code, exc.hint) from exc
        except (OSError, KeyError, TypeError, Image.DecompressionBombError) as exc:
            raise pub.PublishingError("folder_unavailable", pub.error_hint("folder_unavailable")) from exc
        except ValueError as exc:
            raise pub.PublishingError("retouch_blocked", pub.error_hint("retouch_blocked")) from exc
    return run


def _inventory(db: Session) -> Inventory:
    settings = db.get(PublishSettings, 1)
    if not settings or not settings.folders_activated or not pub.folders_enabled(db):
        raise FolderError("folder_unavailable", "Activate verified publishing folders before enabling retouch.")
    inventory = Inventory(publishing_root(db))
    if inventory.data["pending"] or settings.folder_error:
        raise conflict()
    return inventory


def working_path(db: Session, image_id: int) -> Path | None:
    approval = db.get(PublishApproval, image_id)
    if not approval:
        return None
    try:
        inventory = _inventory(db)
        record = inventory.images.get(str(image_id))
        member = db.get(PublishBatchMember, image_id)
        if (not record or record["revision"] != approval.revision
                or record["batch"] != (str(member.batch_id) if member else None)):
            return None
        path = inventory.working_file(record)
        signature(path)
        return path
    except (FolderError, OSError, ValueError, KeyError, TypeError):
        return None


def _key(batch_id):
    return f"folder:{batch_id}" if batch_id is not None else "folder:default"


def policy(db: Session, batch_id: int | None) -> dict:
    row = db.get(RetouchState, _key(batch_id))
    if batch_id is None:
        return dict(row.value if row else _OFF, inherit=False, revision=row.revision if row else 0)
    batch = pub._get_batch(db, batch_id) if batch_id else None
    if row and (not row.value["inherit"] or (batch and batch.status != pub.DRAFT)):
        return dict(row.value, revision=row.revision)
    return dict(policy(db, None), inherit=True, include_ready=False, revision=row.revision if row else 0)


def _save(db, batch_id, value):
    retouch.put_state(db, _key(batch_id), {k: v for k, v in value.items() if k != "revision"})


def freeze(db: Session, batch: PublishBatch) -> None:
    """Snapshot the inherited revision when its owner marks a draft ready."""
    if db.get(RetouchState, _key(None)):
        current = policy(db, batch.id)
        if current["inherit"]:
            _save(db, batch.id, current)


def _editable(db, batch_id):
    if not batch_id:
        return None
    batch = pub._get_batch(db, batch_id)
    if batch.status not in pub.EDITABLE or batch.post_url:
        raise pub.PublishingError("batch_locked", "Select an unpublished, inactive batch.")
    return batch


def _proposal(db, batch_id, proposed):
    current = policy(db, batch_id)
    if proposed["revision"] != current["revision"]:
        raise pub.PublishingError("selection_changed", "Refresh the folder policy before saving.")
    _editable(db, batch_id)
    if batch_id is None and db.query(PublishBatch.id).filter(
            PublishBatch.status.in_((pub.PUBLISHING, pub.NEEDS_CHECK))).first():
        raise pub.PublishingError("batch_locked", "Resolve open and uncertain attempts before changing defaults.")
    if batch_id is not None and proposed["inherit"]:
        proposed = dict(policy(db, None), inherit=True, include_ready=False, revision=current["revision"])
    else:
        proposed = dict(proposed, inherit=False, include_ready=batch_id is None and proposed["include_ready"])
    if proposed["enabled"]:
        if not proposed["preset_id"] or not proposed["preset_revision"]:
            raise pub.PublishingError("retouch_blocked", "Select a saved preset version.")
        settings = _settings(db, proposed)
        retouch.render_key("0" * 64, settings)
    return proposed


def _follows(batch: PublishBatch | None, current, proposed) -> bool:
    return current["inherit"] and (not batch or batch.status == pub.DRAFT
                                   or batch.status == pub.READY and proposed["include_ready"])


def _batches(db, batch_id):
    if batch_id is not None:
        yield _editable(db, batch_id)
        return
    yield None
    yield from db.query(PublishBatch).filter(
        PublishBatch.status.in_(pub.EDITABLE), PublishBatch.post_url.is_(None)
    ).order_by(PublishBatch.queue_position.is_(None), PublishBatch.queue_position, PublishBatch.id)


@pub._mutation
@_owner_errors
def set_policy(db: Session, batch_id: int | None, proposed: dict) -> None:
    _inventory(db)
    proposed = _proposal(db, batch_id, proposed)
    for batch in _batches(db, batch_id):
        scope = batch.id if batch else 0
        current = policy(db, scope)
        if batch_id is None:
            if not _follows(batch, current, proposed):
                # A pre-existing ready or failed batch may predate any policy rows.
                if not current["revision"]:
                    _save(db, scope, current)
                continue
            selected = dict(proposed, inherit=True, include_ready=False)
        else:
            selected = proposed
        _save(db, scope, selected)
        if batch and any(selected[k] != current[k] for k in ("enabled", "preset_id", "preset_revision", "inherit")):
            pub._touch_working(db, batch)
    if batch_id is None:
        _save(db, None, proposed)


def _settings(db, rule):
    preset = retouch.get_preset(db, rule["preset_id"], rule["preset_revision"])
    settings = preset["settings"]
    if settings.get("mask_id"):
        raise ValueError("Image masks are not portable.")
    retouch.assets_for(settings)
    return settings


@dataclass
class Entry:
    path: Path
    image_id: int | None
    sha: str
    batch: PublishBatch | None
    approval: str | None
    modified: bool

    @property
    def scope(self):
        return self.batch.id if self.batch else 0

    @property
    def choice(self):
        binding = ([self.image_id, self.approval] if self.image_id is not None
                   else ["extra", self.scope, self.path.name])
        return "choice:" + retouch.fingerprint([binding, self.sha])


def _entry(inventory, batch, path, image_id, sha):
    record = inventory.images[str(image_id)] if image_id is not None else {}
    return Entry(path, image_id, sha, batch, record.get("revision"),
                 bool(record and record["hash"] != sha))


@files.safe_errors
def _entries(inventory, batch, excluded, *, only_job=None):
    entries = []
    for path, image_id, _ in files._candidates(inventory, batch, excluded):
        if only_job is not None and image_id != only_job.image_id:
            continue
        try:
            sha = files._inspect(path, signature(path))
        except OSError:
            sha = None
        if sha:
            entries.append(_entry(inventory, batch, path, image_id, sha))
        else:
            excluded.append(f"{path.name} (unfinished or unavailable)")
    return entries


@dataclass
class Delivery:
    entry: Entry
    name: str
    key: str
    status: str
    selection: dict
    reason: str | None = None
    job: RetouchJob | None = None
    repair_of: RetouchJob | None = None
    path: Path | None = None
    sha: str | None = None
    settings: dict | None = None
    estimate: int = 0

    def block(self, reason):
        self.status, self.reason = "blocked", reason
        return self

    @property
    def admission_key(self):
        return "admission:" + retouch.fingerprint([self.entry.choice, self.selection["render_key"]])


def _match(db, entry, identity):
    jobs = db.query(RetouchJob).filter_by(render_key=identity, source_hash=entry.sha,
                                          image_id=entry.image_id, preview=False)
    # Manual versions are eligible for reuse only when complete. Never start,
    # retry or cancel an unrelated interactive run from the publishing page.
    for job in jobs.order_by(RetouchJob.created_at.desc()):
        if job.status == "completed":
            return job
        # A failed repair belongs only to the exact delivery that lost its bytes.
        if (job.run_id.startswith("auto-") and not job.run_id.startswith(_REPAIR)
                and job.status not in ("superseded", "canceled")):
            return job
    return None


def _resolve(db, entry, rule, *, background_scan=False):
    choice = db.get(RetouchState, entry.choice)
    action = choice.value["action"] if choice else None
    revision = choice.revision if choice else 0
    pin = db.get(RetouchState, f"pin:{entry.image_id}") if entry.image_id else None
    key = retouch.fingerprint([entry.choice, entry.scope, entry.path.name, rule["revision"],
                              entry.batch.working_revision if entry.batch else None, revision,
                              pin.value["job_id"] if pin else None])
    selection = dict(kind="working", job_id=None, preset_id=None, preset_revision=None,
                     policy_revision=rule["revision"], choice_revision=revision)
    delivery = Delivery(entry, entry.path.name, key, "off", selection)
    if entry.image_id is not None:
        try:
            delivery.job = retouch.get_pin(db, entry.image_id, entry.approval, entry.sha)
        except ValueError:
            selection["kind"] = "pin"
            return delivery.block("鎖定的版本與工作檔不符，請重新選擇或解除鎖定。")
    if delivery.job:
        selection["kind"] = "pin"
        settings = delivery.job.settings
    elif not rule["enabled"]:
        return delivery
    elif action == "use_working":
        selection["kind"] = "use_working"
        with Image.open(entry.path, formats=("PNG", "JPEG", "WEBP")) as image:
            extension = _EXT[image.format.lower()]
            if entry.path.suffix.lower() != extension and not (extension == ".jpg" and entry.path.suffix.lower() == ".jpeg"):
                delivery.name = entry.path.with_suffix(extension).name
        delivery.status = "ready"
        return delivery
    elif entry.modified and action != "retouch":
        return delivery.block("工作檔已由外部修改，請選擇直接使用或修圖。")
    else:
        selection.update(kind="preset", preset_id=rule["preset_id"], preset_revision=rule["preset_revision"])
        try:
            settings = delivery.settings = _settings(db, rule)
            selection["render_key"] = retouch.render_key(entry.sha, settings)
            delivery.job = _match(db, entry, selection["render_key"])
        except (FolderError, ValueError, OSError):
            return delivery.block("預設、參考素材或模型無法使用，請檢查後重新整理。")
    job = delivery.job
    delivery.name = entry.path.with_suffix(_EXT[settings["format"]]).name
    delivery.status = "pending"
    if not job:
        if db.get(RetouchState, delivery.admission_key):
            delivery.status, delivery.reason = "failed", "無法準備來源副本，請檢查儲存空間和檔案後重試。"
            return delivery
        try:
            with Image.open(entry.path, formats=("PNG", "JPEG", "WEBP")) as image:
                width, height = output_size(image.size, settings)
                if image.width * image.height > 70_000_000:
                    raise ValueError("Input too large")
                delivery.estimate = width * height * 4
        except (OSError, ValueError, Image.DecompressionBombError):
            return delivery.block("輸入或輸出尺寸過大，請選擇較小的尺寸。")
        return delivery
    return _resolve_job(db, delivery, background_scan)


def _resolve_job(db, delivery, background_scan):
    # Follow a damaged version's own repair, including when the owner pinned
    # a manual edit. Reads never queue work. A confirmed failure persists
    # across scans and restarts until the owner explicitly retries it.
    job = delivery.job
    while job.status == "completed":
        try:
            delivery.path = retouch.job_path(job, background_scan=background_scan)
            delivery.sha, delivery.status = job.output_hash, "ready"
            delivery.reason = None
            break
        except retouch.DamagedOutput:
            delivery.repair_of = job
            delivery.reason = "修圖檔遺失或損壞，等待自動重修。"
            job = db.query(RetouchJob).filter_by(run_id=_REPAIR + job.id).filter(
                RetouchJob.status != "superseded").one_or_none()
            delivery.job = job
            if job is None:
                return delivery
        except (ValueError, OSError, FolderError):
            return delivery.block("無法安全讀取修圖檔，請檢查儲存位置和權限。")
    delivery.selection.update(job_id=job.id, render_key=job.render_key)
    if job.status == "failed":
        if delivery.repair_of:
            delivery.status = "skipped"
            delivery.reason = "自動重修失敗，本次上傳將略過這張圖。" + (job.error or "")
        else:
            delivery.status, delivery.reason = "failed", job.error or "修圖失敗，請檢查後重試。"
    elif job.status in ("canceled", "superseded", "uncertain", "paused"):
        return delivery.block("工作已暫停、取消或狀態不明，請至修圖工作確認。")
    return delivery


def _resolve_all(db, entries, rule):
    choices = [_resolve(db, entry, rule) for entry in entries]
    counts = Counter(d.name.casefold() for d in choices if d.status != "skipped")
    for d in choices:
        if d.status != "skipped" and (counts[d.name.casefold()] > 1 or not files.safe_component(d.name)):
            d.block("交付檔名重複或無效，請修改工作檔名。")
    return choices


def _require_ready(choices):
    statuses = {d.status for d in choices}
    if statuses == {"skipped"}:
        raise FolderError("retouch_failed", "All repairs failed. Retry at least one image before publishing.")
    for status in ("blocked", "failed", "pending"):
        if status in statuses:
            code = "retouch_" + status
            raise FolderError(code, pub.error_hint(code))


@_owner_errors
def check_claim(db: Session, batch: PublishBatch):
    """Inspect the head without starting work or acquiring a publishing lease."""
    rule = policy(db, batch.id)
    if not rule["enabled"] and not db.query(RetouchState.key).filter(
            RetouchState.key.in_([f"pin:{m.image_id}" for m in batch.members])).first():
        return
    files.sync(db)
    db.get(PublishSettings, 1).folder_error = None
    entries = _entries(_inventory(db), batch, [])
    _require_ready(_resolve_all(db, entries, rule))


def deliveries(db: Session, inventory: Inventory, batch: PublishBatch, included):
    """The stable working copies, not a cached preview or Gallery page, define membership."""
    folder = inventory.directory(str(batch.id))
    entries = [_entry(inventory, batch, folder / name, image_id, sha)
               for _, name, image_id, sha in included]
    choices = _resolve_all(db, entries, policy(db, batch.id))
    _require_ready(choices)
    return choices


def _item(d: Delivery, index: int):
    entry = d.entry
    size = signature(d.path or entry.path)[2] if d.status in ("ready", "off") else None
    url = None
    if size:
        if d.job:
            url = retouch.job_url(d.job)
        elif entry.batch:
            url = files.preview_url(entry.scope, "working", index, entry.path.name, entry.sha)
        elif entry.image_id:
            url = f"/api/retouch/images/{entry.image_id}/source?source=working"
    return dict(key=d.key, name=entry.path.name, delivery_name=d.name, image_id=entry.image_id,
                batch_id=entry.scope or None, batch_status=entry.batch.status if entry.batch else None,
                preset_id=d.selection["preset_id"], preset_revision=d.selection["preset_revision"],
                modified=entry.modified, pinned=d.selection["kind"] == "pin",
                use_working=d.selection["kind"] == "use_working",
                status=d.status, reason=d.reason, bytes=size, url=url)


@_owner_errors
def view(db: Session, batch_id: int | None = None, proposed: dict | None = None):
    """Dry run only. No admission or changes to publishing state from previews."""
    inventory = _inventory(db)
    selected = _proposal(db, batch_id, proposed) if proposed else policy(db, batch_id)
    choices, items, excluded = [], [], []
    ready_batches = 0
    for batch in _batches(db, batch_id):
        rule = policy(db, batch.id if batch else 0)
        affected = batch_id is not None or _follows(batch, rule, selected)
        if affected:
            if proposed:
                rule = selected
            if batch and batch.status == pub.READY:
                ready_batches += 1
        entries = _entries(inventory, batch, excluded)
        group = _resolve_all(db, entries, rule)
        items.extend(_item(d, i) for i, d in enumerate(group))
        choices.extend(group)
    counts = Counter(item["status"] for item in items)
    summary = {key: counts[key] for key in ("ready", "pending", "failed", "blocked", "skipped")}
    summary.update(total=len(items), excluded=len(excluded), ready_batches=ready_batches,
                   rerender=sum(d.status == "pending" and not d.job for d in choices),
                   estimated_bytes=sum(d.estimate for d in choices))
    return dict(policy=selected, summary=summary, items=items, excluded=excluded)


def _enqueue(db, delivery, run_id):
    entry = delivery.entry
    checked(publishing_root(db), entry.path)
    if delivery.repair_of:
        # Use the original frozen input, including intermediate versions,
        # masks and settings. Keep the old completion receipt and pin intact.
        original = delivery.repair_of
        db.add(RetouchJob(
            id=uuid4().hex, run_id=_REPAIR + original.id, image_id=original.image_id,
            source=original.source, source_hash=original.source_hash, root_hash=entry.sha,
            render_key=original.render_key, settings=original.settings, priority=30,
            status="queued", provenance={**original.provenance, "repair_of": original.id},
        ))
        db.flush()
        return
    retouch.space_for(signature(entry.path)[2])
    preset = dict(id=delivery.selection["preset_id"], revision=delivery.selection["preset_revision"])
    job = retouch.enqueue(db, path=entry.path, image_id=entry.image_id, settings=delivery.settings,
                          run_id=run_id, source="working", preset=preset)
    if job.source_hash != entry.sha:
        raise FolderError("file_changed", pub.error_hint("file_changed"))


@pub._mutation
@_owner_errors
def apply_action(db: Session, key: str, action: str):
    inventory = _inventory(db)
    for batch in _batches(db, None):
        rule = policy(db, batch.id if batch else 0)
        for entry in _entries(inventory, batch, []):
            delivery = _resolve(db, entry, rule)
            if delivery.key != key:
                continue
            if action == "retry":
                if delivery.status not in ("failed", "skipped"):
                    raise pub.PublishingError("retouch_blocked", "Only failed retouches can be retried.")
                if delivery.job is None:
                    db.delete(db.get(RetouchState, delivery.admission_key))
                else:
                    retouch.retry_job(db, delivery.job)
                return
            if action not in ("reset", "use_working", "retouch"):
                raise ValueError("Unknown choice")
            if delivery.selection["kind"] == "pin":
                retouch.set_pin(db, entry.image_id, None)
            elif batch:
                pub._touch_working(db, batch)
            retouch.put_state(db, entry.choice, dict(action=None if action == "reset" else action))
            return
    raise pub.PublishingError("selection_changed", "Refresh the folder before changing this delivery.")


def _pending(db, inventory, pinned):
    pin_scopes = {record["batch"] for image_id, record in inventory.images.items() if image_id in pinned}
    for batch in _batches(db, None):
        rule = policy(db, batch.id if batch else 0)
        if not rule["enabled"] and (str(batch.id) if batch else None) not in pin_scopes:
            continue
        try:
            entries = _entries(inventory, batch, [])
        except FolderError:
            continue
        for entry in entries:
            delivery = _resolve(db, entry, rule, background_scan=True)
            if delivery.status == "pending" and not delivery.job:
                yield delivery


def required(db: Session, job: RetouchJob) -> bool:
    """Recheck demand under the worker's dispatch reservation, never mid-render."""
    if not job.run_id.startswith("auto-"):
        return True
    try:
        inventory = _inventory(db)
        if job.image_id is not None:
            record = inventory.images.get(str(job.image_id))
            approval = db.get(PublishApproval, job.image_id)
            member = db.get(PublishBatchMember, job.image_id)
            if (not record or not approval or record["revision"] != approval.revision
                    or record["batch"] != (str(member.batch_id) if member else None)):
                return False
            scopes = [db.get(PublishBatch, member.batch_id) if member else None]
        else:
            # Extras sharing the same bytes may still need a result after a move.
            scopes = _batches(db, None)
        for batch in scopes:
            if batch and (batch.status not in pub.EDITABLE or batch.post_url):
                continue
            rule = policy(db, batch.id if batch else 0)
            if not rule["enabled"] and job.image_id is None:
                continue
            for entry in _entries(inventory, batch, [], only_job=job):
                if entry.sha != job.root_hash:
                    continue
                delivery = _resolve(db, entry, rule)
                if (delivery.status == "pending" and delivery.job and delivery.job.id == job.id
                        and files.digest(checked(inventory.root, entry.path)) == entry.sha):
                    return True
    except (OSError, FolderError, ValueError, KeyError):
        # A later reconciliation can admit a fresh job if the file becomes usable.
        return False
    return False


def tick():
    """Bound admission per background pass. Never render inside a publishing transaction."""
    from app.services import retouch_worker
    with database.SessionLocal() as db:
        if not (retouch_worker.permit("generation") and retouch_worker.permit("publishing")):
            return
        if not pub.folders_enabled(db):
            return
        policies = db.query(RetouchState).filter(RetouchState.key.startswith("folder:"))
        pins = db.query(RetouchState.key).filter(RetouchState.key.startswith("pin:"))
        pinned = {key.removeprefix("pin:") for key, in pins}
        if not pinned and not any(row.value["enabled"] for row in policies):
            return
        # Resume committed approvals after a stop between the DB commit and inventory sync.
        pub.sync_folders(db)
        inventory = _inventory(db)
        run_id = "auto-" + uuid4().hex
        for candidate in islice(_pending(db, inventory, pinned), 16):
            if not retouch_worker.permit("generation") or not retouch_worker.permit("publishing"):
                break
            try:
                pub._reserve(db)
                entry = candidate.entry
                if entry.batch and entry.batch.status not in pub.EDITABLE:
                    continue
                current = _resolve(db, entry, policy(db, entry.scope))
                if current.key != candidate.key or current.job or current.status != "pending":
                    continue
                try:
                    with db.begin_nested():
                        _enqueue(db, current, run_id)
                except (ValueError, FolderError, OSError, Image.DecompressionBombError):
                    # Stable admission failures stay visible and require owner
                    # retry. A replacement or move will be scanned independently.
                    if not current.repair_of and files.digest(checked(inventory.root, entry.path)) == entry.sha:
                        retouch.put_state(db, current.admission_key, {"failed": True})
                db.commit()
            except (FolderError, FileNotFoundError, PermissionError):
                continue
            finally:
                db.rollback()
