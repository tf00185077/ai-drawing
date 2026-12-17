"""Approvals, batches, the publish queue and publish runs for daily Patreon publishing."""
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from functools import wraps
from itertools import chain
import re
from pathlib import Path
from typing import Any, Iterable
from urllib.parse import unquote, urlsplit

from sqlalchemy import and_, func, or_, select, text, update
from sqlalchemy.dialects.sqlite import insert
from sqlalchemy.orm import Session

from app.config import get_settings as get_app_settings
from app.db.models import (
    GeneratedImage,
    PublishApproval,
    PublishAttempt,
    PublishBatch,
    PublishBatchMember,
    PublishSentImage,
    PublishSettings,
    PublishUpload,
)

DRAFT = "draft"
READY = "ready"
PUBLISHING = "publishing"
PUBLISHED = "published"
FAILED = "failed"
NEEDS_CHECK = "needs_check"

OUTCOME_PUBLISHED = "published"
OUTCOME_FAILED = "failed_before_publish"
OUTCOME_UNKNOWN = "unknown_after_publish"
OUTCOME_SKIPPED_NOTHING = "skipped_nothing_ready"
OUTCOME_SKIPPED_PAUSED = "skipped_paused"
OUTCOME_SKIPPED_BLOCKED = "skipped_blocked"
REPORTABLE = (OUTCOME_PUBLISHED, OUTCOME_FAILED, OUTCOME_UNKNOWN)

EDITABLE = (DRAFT, READY, FAILED)
QUEUED = (READY, FAILED)

UNSET: Any = object()


class PublishingError(Exception):
    """Business-rule failure with a stable code and a recovery hint."""

    def __init__(self, code: str, hint: str, message: str | None = None):
        super().__init__(message or code)
        self.code = code
        self.hint = hint


def _unique(ids: Iterable[int]) -> list[int]:
    return list(dict.fromkeys(ids))


# Taiwan uses UTC+08:00 year-round, including Windows without an IANA database.
TAIPEI = timezone(timedelta(hours=8), "Asia/Taipei")
LEASE = timedelta(minutes=30)


def _clock() -> datetime:
    return datetime.now(TAIPEI)


def _wall(value: datetime) -> datetime:
    return value.astimezone(TAIPEI).replace(tzinfo=None) if value.tzinfo else value


def folders_enabled(db: Session) -> bool:
    if get_app_settings().publishing_dir:
        return True
    settings = db.get(PublishSettings, 1)
    return bool(settings and settings.folders_activated and settings.folders_on_gallery_volume)


def _reserve(db: Session) -> None:
    # Reserve SQLite's writer even with no settings row or an existing transaction.
    db.execute(text("UPDATE publish_settings SET id = id WHERE 0"))
    db.flush()
    db.expire_all()


def _mutation(operation):
    @wraps(operation)
    def run(db: Session, *args, **kwargs):
        try:
            _reserve(db)
            result = operation(db, *args, **kwargs)
            db.commit()
            return result
        except Exception:
            db.rollback()
            raise
    return run


def initialize_folders(db: Session) -> None:
    """Initialize only an empty inventory. Existing selections need verified backfill."""
    if folders_enabled(db) and not get_settings(db).folders_activated:
        from app.services import publishing_files as files
        try:
            if not files.initialize(db):
                raise PublishingError("folder_unavailable", "Verify and activate the publishing backfill first.")
            get_settings(db).folders_activated = True
        except files.FolderError as exc:
            raise PublishingError(exc.code, exc.hint) from exc


def _working_edit(operation):
    @_mutation
    @wraps(operation)
    def edit(db, *args, **kwargs):
        initialize_folders(db)
        return operation(db, *args, **kwargs)

    @wraps(operation)
    def run(db, *args, **kwargs):
        result = edit(db, *args, **kwargs)
        sync_folders(db)
        return result
    return run


@_mutation
def _sync_inventory(db: Session) -> str | None:
    from app.services import publishing_files as files
    settings = get_settings(db)
    if not settings.folders_activated:
        raise PublishingError("folder_unavailable", "Verify and activate the publishing backfill first.")
    try:
        files.sync(db)
        settings.folder_error = None
    except files.FolderError as exc:
        settings.folder_error = exc.code
    except OSError:
        settings.folder_error = "folder_unavailable"
    return settings.folder_error


def sync_folders(db: Session) -> None:
    """Apply committed inventory only. A failed copy leaves a durable, retryable warning."""
    if folders_enabled(db):
        _sync_inventory(db)


@_mutation
def retry_archive(db: Session, attempt_id: int) -> PublishBatch:
    from app.services import publishing_files as files
    upload = db.get(PublishUpload, attempt_id)
    if not folders_enabled(db) or not get_settings(db).folders_activated or not upload or not upload.confirmed:
        raise PublishingError("archive_unavailable", "Check the confirmed post and its saved upload first.")
    batch = _get_batch(db, upload.batch_id)
    if not upload.archived:
        try:
            files.archive(db, batch, attempt_id, upload.manifest)
            upload.archived = True
            upload.archive_error = None
        except files.FolderError as exc:
            upload.archive_error = exc.code
        except OSError:
            upload.archive_error = "folder_unavailable"
    return batch


def retry_folders(db: Session, batch_id: int | None = None) -> None:
    """Local retry only, never claims or submits a post."""
    if not folders_enabled(db):
        return
    sync_folders(db)
    pending = db.query(PublishUpload.attempt_id).filter_by(confirmed=True, archived=False)
    if batch_id is not None:
        pending = pending.filter_by(batch_id=batch_id)
    for attempt_id, in pending.all():
        retry_archive(db, attempt_id)


def _settlement(operation):
    settle = _mutation(operation)

    @wraps(operation)
    def run(db, *args, **kwargs):
        batch = settle(db, *args, **kwargs)
        if folders_enabled(db) and batch.status == PUBLISHED and get_settings(db).folders_activated:
            retry_folders(db, batch.id)
        return batch
    return run


def get_settings(db: Session) -> PublishSettings:
    settings = db.get(PublishSettings, 1)
    if settings is None:
        db.execute(insert(PublishSettings).values(id=1).on_conflict_do_nothing(index_elements=["id"]))
        settings = db.get(PublishSettings, 1)
    return settings


def _check_bounds(minimum, maximum) -> None:
    if type(minimum) is not int or type(maximum) is not int or not 10 <= minimum <= maximum <= 60:
        raise PublishingError("invalid_settings", "Set 10 <= min_images <= max_images <= 60.")


@_mutation
def update_settings(db: Session, **fields: Any) -> PublishSettings:
    settings = get_settings(db)
    allowed = {"publish_time", "default_tier", "min_images", "max_images", "paused"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"unknown publish settings: {sorted(unknown)}")
    minimum = fields.get("min_images", settings.min_images)
    maximum = fields.get("max_images", settings.max_images)
    _check_bounds(minimum, maximum)
    publish_time = fields.get("publish_time", settings.publish_time)
    if not isinstance(publish_time, str) or not re.fullmatch(r"(?:[01][0-9]|2[0-3]):[0-5][0-9]", publish_time):
        raise PublishingError("invalid_settings", "Set a publish time in HH:MM.")
    if type(fields.get("paused", settings.paused)) is not bool:
        raise PublishingError("invalid_settings", "Set paused to true or false.")
    for key, value in fields.items():
        setattr(settings, key, value)
    return settings


def _get_batch(db: Session, batch_id: int) -> PublishBatch:
    batch = db.get(PublishBatch, batch_id)
    if batch is None:
        raise PublishingError("batch_not_found", "List batches and pick an existing batch id.")
    return batch


def _editable_batch(db: Session, batch_id: int) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    if batch.status not in EDITABLE and not folders_enabled(db):
        raise PublishingError(
            "batch_locked",
            f"Batch {batch.id} is {batch.status} and can no longer be edited.",
        )
    return batch


def _members_at_capture(db: Session, batch: PublishBatch) -> list[dict]:
    rows = db.query(PublishBatchMember, PublishApproval.revision).join(
        PublishApproval, PublishApproval.image_id == PublishBatchMember.image_id,
    ).filter(PublishBatchMember.batch_id == batch.id).order_by(PublishBatchMember.position)
    return [dict(image_id=m.image_id, approval_revision=revision, assignment_revision=m.revision)
            for m, revision in rows]


def _touch_working(db: Session, batch: PublishBatch) -> None:
    # Pre-cutover published batches used their working members as the post history.
    # Preserve that evidence before the first edit, including a move out of the batch.
    if batch.status == PUBLISHED and not batch.history_saved and not batch.membership_pending:
        attempt = latest_batch_attempts(db, [batch.id]).get(batch.id)
        if attempt and not attempt.claimed_title:
            attempt.claimed_title = batch.name or attempt.started_at.date().isoformat()
        for position, member in enumerate(_members_at_capture(db, batch), 1):
            db.add(PublishSentImage(batch_id=batch.id, attempt_id=attempt.id if attempt else None,
                                    position=position, **member))
        batch.history_saved = True
    batch.working_revision = (batch.working_revision or 0) + 1


def _renumber_queue(db: Session) -> None:
    db.flush()
    queued = (
        db.query(PublishBatch)
        .filter(PublishBatch.status.in_(QUEUED))
        .order_by(PublishBatch.queue_position.is_(None), PublishBatch.queue_position, PublishBatch.id)
        .all()
    )
    for index, batch in enumerate(queued, start=1):
        batch.queue_position = index


def _demote(batch: PublishBatch) -> None:
    batch.status = DRAFT
    batch.queue_position = None


def _demote_if_small(db: Session, batch: PublishBatch) -> None:
    db.flush()
    db.refresh(batch)
    if batch.status == READY and len(batch.members) < get_settings(db).min_images:
        _demote(batch)


def _check_approved(db: Session, image_ids: list[int]) -> None:
    for image_id in image_ids:
        if db.get(GeneratedImage, image_id) is None:
            raise PublishingError("image_not_found", f"Image {image_id} does not exist in the Gallery.")
        if db.get(PublishApproval, image_id) is None:
            raise PublishingError(
                "image_not_approved", f"Approve image {image_id} before adding it to a batch."
            )


def _release(db: Session, image_ids: list[int], keep_batch_id: int | None) -> list[PublishBatch]:
    """Detach images from any other batch; return the editable batches that lost members."""
    touched: dict[int, PublishBatch] = {}
    for image_id in image_ids:
        member = db.get(PublishBatchMember, image_id)
        if member is None or member.batch_id == keep_batch_id:
            continue
        other = db.get(PublishBatch, member.batch_id)
        if not folders_enabled(db) and other.status == PUBLISHED:
            raise PublishingError("image_already_published", f"Image {image_id} is already published.")
        if not folders_enabled(db) and other.status not in EDITABLE:
            raise PublishingError(
                "batch_locked", f"Image {image_id} is in batch {other.id}, which is {other.status}."
            )
        if other.id not in touched:
            _touch_working(db, other)
        db.delete(member)
        touched[other.id] = other
    return list(touched.values())


def _write_members(db: Session, batch: PublishBatch, image_ids: list[int]) -> None:
    """Replace the batch membership with image_ids in order (images already validated)."""
    if [member.image_id for member in batch.members] == image_ids:
        return
    _touch_working(db, batch)
    keep = set(image_ids)
    for member in list(batch.members):
        if member.image_id not in keep:
            db.delete(member)
    db.flush()
    existing = {m.image_id: m for m in batch.members}
    for position, image_id in enumerate(image_ids, start=1):
        member = existing.get(image_id)
        if member is not None:
            member.position = position
        else:
            db.add(PublishBatchMember(batch_id=batch.id, image_id=image_id, position=position))
    db.flush()
    db.refresh(batch)


def _finish(db: Session, batch: PublishBatch, others: list[PublishBatch]) -> PublishBatch:
    _demote_if_small(db, batch)
    for other in others:
        _demote_if_small(db, other)
    _renumber_queue(db)
    return batch


def approve_pool_in_transaction(db: Session, image_ids: list[int], via: str) -> list[int]:
    ids = _unique(image_ids)
    for image_id in ids:
        if db.get(GeneratedImage, image_id) is None:
            raise PublishingError("image_not_found", f"Image {image_id} does not exist in the Gallery.")
    for image_id in ids:
        if db.get(PublishApproval, image_id) is None:
            db.add(PublishApproval(image_id=image_id, approved_via=via, approved_at=datetime.utcnow()))
    db.flush()
    return ids


@_working_edit
def approve_images(db: Session, image_ids: list[int], via: str) -> list[int]:
    return approve_pool_in_transaction(db, image_ids, via)


@_working_edit
def approve_into_draft(db: Session, image_ids: list[int], via: str, *,
                       batch_id: int | None, new_batch_name: str | None):
    return approve_in_transaction(db, image_ids, via, batch_id=batch_id, new_batch_name=new_batch_name)


def approve_in_transaction(db: Session, image_ids: list[int], via: str, *,
                           batch_id: int | None, new_batch_name: str | None):
    """Append without moving any image from a different batch. The caller owns the transaction."""
    if (batch_id is None) == (new_batch_name is None):
        raise PublishingError("invalid_destination", "Choose either an existing draft or one new draft.")
    if batch_id is not None:
        batch = _get_batch(db, batch_id)
        if batch.status != DRAFT:
            raise PublishingError("batch_locked", "Select a draft batch for the approved images.")
    else:
        batch = PublishBatch(name=new_batch_name, status=DRAFT)
        db.add(batch)
        db.flush()
    ids = approve_pool_in_transaction(db, image_ids, via)
    for image_id in ids:
        member = db.get(PublishBatchMember, image_id)
        if member is not None and member.batch_id != batch.id:
            raise PublishingError("image_in_other_batch", f"Image {image_id} already belongs to batch {member.batch_id}. Review that batch first.")
    current = [member.image_id for member in batch.members]
    _write_members(db, batch, _unique(current + ids))
    return ids, batch


def withdraw_approval(db: Session, image_id: int) -> None:
    withdraw_approvals(db, [image_id])


@_working_edit
def withdraw_approvals(db: Session, image_ids: list[int]) -> list[int]:
    ids = _unique(image_ids)
    for image_id in ids:
        _withdraw_one(db, image_id)
    _renumber_queue(db)
    return ids


def _withdraw_one(db: Session, image_id: int) -> None:
    member = db.get(PublishBatchMember, image_id)
    batch = db.get(PublishBatch, member.batch_id) if member else None
    if batch is not None:
        if not folders_enabled(db) and batch.status == PUBLISHED:
            raise PublishingError(
                "image_already_published", f"Image {image_id} is already published and stays approved."
            )
        if not folders_enabled(db) and batch.status not in EDITABLE:
            raise PublishingError(
                "batch_locked", f"Image {image_id} is in batch {batch.id}, which is {batch.status}."
            )
        _touch_working(db, batch)
        db.delete(member)
    approval = db.get(PublishApproval, image_id)
    if approval is not None:
        db.delete(approval)
    if batch is not None:
        _demote_if_small(db, batch)


@_working_edit
def create_batch(db: Session, name: str | None = None, image_ids: Iterable[int] = ()) -> PublishBatch:
    ids = _unique(image_ids)
    _check_approved(db, ids)
    batch = PublishBatch(name=name, status=DRAFT)
    db.add(batch)
    db.flush()
    others = _release(db, ids, None)
    _write_members(db, batch, ids)
    return _finish(db, batch, others)


@_working_edit
def append_to_batch(db: Session, batch_id: int, image_ids: list[int]) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    current = [m.image_id for m in batch.members]
    ids = current + [i for i in _unique(image_ids) if i not in current]
    return _set_batch_images(db, batch, ids)


@_working_edit
def set_batch_images(
    db: Session, batch_id: int, image_ids: list[int], *,
    expected_image_ids: list[int] | None = None, expected_sources: dict[int, int | None] | None = None,
) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    if expected_image_ids is not None and [member.image_id for member in batch.members] != expected_image_ids:
        raise PublishingError("batch_members_changed", "Refresh the batches before changing the image order.")
    for image_id, expected_batch in (expected_sources or {}).items():
        member = db.get(PublishBatchMember, image_id)
        if (member.batch_id if member else None) != expected_batch:
            raise PublishingError("batch_members_changed", f"Image {image_id} moved. Refresh its batch before moving it again.")
    return _set_batch_images(db, batch, image_ids)


def _set_batch_images(db: Session, batch: PublishBatch, image_ids: list[int]) -> PublishBatch:
    ids = _unique(image_ids)
    _check_approved(db, ids)
    others = _release(db, ids, batch.id)
    _write_members(db, batch, ids)
    return _finish(db, batch, others)


@_working_edit
def update_batch(db: Session, batch_id: int, *, name: Any = UNSET, tier_override: Any = UNSET) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    if ((name is not UNSET and batch.name != name)
            or (tier_override is not UNSET and batch.tier_override != tier_override)):
        _touch_working(db, batch)
    if name is not UNSET:
        batch.name = name
    if tier_override is not UNSET:
        batch.tier_override = tier_override
    if batch.status == READY and not (batch.tier_override or get_settings(db).default_tier):
        _demote(batch)
        _renumber_queue(db)
    return batch


def _check_ready(batch: PublishBatch, settings: PublishSettings) -> None:
    _check_bounds(settings.min_images, settings.max_images)
    count = len(batch.members)
    if count < settings.min_images:
        raise PublishingError(
            "batch_too_small", f"Add images until the batch has at least {settings.min_images}."
        )
    if count > settings.max_images:
        raise PublishingError(
            "batch_too_large", f"Remove images until the batch has at most {settings.max_images}."
        )
    if not (batch.tier_override or settings.default_tier):
        raise PublishingError(
            "tier_not_set", "Set a default tier in publishing settings or a tier override on the batch."
        )


@_mutation
def mark_ready(db: Session, batch_id: int) -> PublishBatch:
    return ready_in_transaction(db, batch_id)


def ready_in_transaction(db: Session, batch_id: int) -> PublishBatch:
    """Validate and enqueue under the writer lock held by the caller."""
    batch = _editable_batch(db, batch_id)
    if batch.status not in EDITABLE or batch.post_url:
        raise PublishingError("batch_locked", "Only an unpublished draft can enter the queue.")
    settings = get_settings(db)
    _check_ready(batch, settings)
    if batch.status == DRAFT:
        batch.status = READY
        batch.last_error_code = None
        last = (
            db.query(PublishBatch.queue_position)
            .filter(PublishBatch.status.in_(QUEUED), PublishBatch.queue_position.isnot(None))
            .order_by(PublishBatch.queue_position.desc())
            .first()
        )
        batch.queue_position = (last[0] if last else 0) + 1
    elif batch.status == FAILED:
        raise PublishingError("attempt_id_required", "Read the failed batch recovery_attempt_id and retry that attempt.")
    _renumber_queue(db)
    return batch


@_mutation
def mark_draft(db: Session, batch_id: int) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    if batch.status == PUBLISHING:
        settings = get_settings(db)
        attempt = db.get(PublishAttempt, settings.active_attempt_id) if settings.active_attempt_id else None
        now = _wall(_clock())
        if (not attempt or not attempt.folder_mode or attempt.batch_id != batch_id
                or now >= attempt.started_at + LEASE or db.get(PublishUpload, attempt.id)):
            raise PublishingError("batch_locked", "Check the existing upload before changing the queue.")
        attempt.outcome = OUTCOME_FAILED
        attempt.finished_at = now
        attempt.error_code = "returned_to_draft"
        _release_lock(db, attempt.id)
    elif batch.status not in EDITABLE or batch.post_url:
        raise PublishingError("batch_locked", "This batch cannot be queued again.")
    _demote(batch)
    _renumber_queue(db)
    return batch


@_mutation
def reorder_queue(db: Session, batch_ids: list[int]) -> None:
    ids = _unique(batch_ids)
    for batch_id in ids:
        batch = _get_batch(db, batch_id)
        if batch.status not in QUEUED:
            raise PublishingError(
                "batch_locked", f"Batch {batch.id} is {batch.status} and is not in the queue."
            )
    queued = db.query(PublishBatch).filter(PublishBatch.status.in_(QUEUED)).all()
    by_id = {b.id: b for b in queued}
    rest = sorted((b for b in queued if b.id not in ids), key=lambda b: (b.queue_position or 0, b.id))
    for position, batch in enumerate([by_id[i] for i in ids] + rest, start=1):
        batch.queue_position = position


def published_members(db: Session):
    """Gallery badges use only confirmed records with the same approval and assignment."""
    m, a, b, sent = PublishBatchMember, PublishApproval, PublishBatch, PublishSentImage
    current = (
        select(m.image_id, m.batch_id)
        .join(a, a.image_id == m.image_id)
        .join(b, b.id == m.batch_id)
        .outerjoin(sent, and_(sent.image_id == m.image_id, sent.batch_id == m.batch_id))
        .where(
            b.status == PUBLISHED,
            b.membership_pending.is_not(True),
            or_(
                b.history_saved.is_not(True),  # untouched pre-cutover publication
                and_(sent.image_id.is_not(None),
                     sent.approval_revision.is_not_distinct_from(a.revision),
                     sent.assignment_revision.is_not_distinct_from(m.revision)),
            ),
        )
    )
    return current.subquery()


def publish_state_for(db: Session, image_ids: list[int]) -> dict[int, dict]:
    ids = _unique(image_ids)
    approved = {
        row[0] for row in db.query(PublishApproval.image_id).filter(PublishApproval.image_id.in_(ids))
    }
    results = {i: dict(approved=i in approved, batch_id=None, published=False) for i in ids}
    current = published_members(db)
    m, b = PublishBatchMember, PublishBatch
    members = (db.query(m.image_id, m.batch_id, current.c.image_id, b.membership_pending, b.status)
               .join(b, b.id == m.batch_id)
               .outerjoin(current, current.c.image_id == m.image_id)
               .filter(m.image_id.in_(ids))).all()
    active = [bid for _, bid, _, _, status in members if status in (PUBLISHING, NEEDS_CHECK, PUBLISHED)]
    captured = {}
    if active:
        latest = latest_batch_attempts(db, active)
        captured = dict(db.query(PublishUpload.batch_id, PublishUpload.captured_at).filter(
            PublishUpload.attempt_id.in_([a.id for a in latest.values()])).all())
    for image_id, batch_id, sent_id, pending, _ in members:
        state = results[image_id]
        state.update(batch_id=batch_id, published=sent_id is not None)
        if pending:
            state["verification_pending"] = True
        if batch_id in captured:
            state["captured_at"] = captured[batch_id].replace(tzinfo=TAIPEI).isoformat()
    previous = db.query(PublishSentImage.image_id, PublishSentImage.batch_id).filter(
        PublishSentImage.image_id.in_(ids)).order_by(PublishSentImage.attempt_id.desc())
    for image_id, batch_id in previous:
        if not results[image_id]["published"]:
            results[image_id].setdefault("previous_batch_id", batch_id)
    return results


# ---------------------------------------------------------------------------
# Publish runs: claims, reports, expiry and notifications.
# Stored attempt times are Asia/Taipei wall time. Wire timestamps include the offset.
# ---------------------------------------------------------------------------


@dataclass
class Claim:
    attempt_id: int
    batch_id: int
    title: str
    tier: str
    files: list[str]
    publish_before: datetime
    capture_required: bool = False
    draft_url: str | None = None
    captured_at: datetime | None = None
    image_ids: list[int | None] = field(default_factory=list)
    names: list[str] = field(default_factory=list)
    hashes: list[str] = field(default_factory=list)
    excluded: list[str] = field(default_factory=list)


def _day_bounds(now: datetime) -> tuple[datetime, datetime]:
    start = datetime(now.year, now.month, now.day)
    return start, start + timedelta(days=1)


def _attempts_today(db: Session, now: datetime, *outcomes: str):
    start, end = _day_bounds(now)
    return db.query(PublishAttempt).filter(
        PublishAttempt.started_at >= start,
        PublishAttempt.started_at < end,
        PublishAttempt.outcome.in_(outcomes),
    )


def day_blocked(db: Session, now: datetime) -> bool:
    today, tomorrow = _day_bounds(now)
    if folders_enabled(db):
        # A failed upload still used today's single run. Unknown attempts block all
        # subsequent dates until explicitly reconciled against the same post.
        if _attempts_today(db, now, OUTCOME_FAILED, OUTCOME_UNKNOWN, OUTCOME_PUBLISHED).first():
            return True
        if db.query(PublishBatch.id).filter_by(status=NEEDS_CHECK).first():
            return True
    # A verified post consumes its actual date, even if the claim began on
    # the other side of midnight. Unverified results use the time at risk.
    if db.query(PublishAttempt.id).filter(
        PublishAttempt.published_at >= today, PublishAttempt.published_at < tomorrow
    ).first():
        return True
    recent = db.query(PublishAttempt).filter(
        PublishAttempt.started_at >= today - LEASE, PublishAttempt.started_at < tomorrow,
        PublishAttempt.published_at.is_(None),
        PublishAttempt.outcome.in_((OUTCOME_PUBLISHED, OUTCOME_UNKNOWN)),
    )
    for attempt in recent:
        if attempt.started_at >= today:
            return True
        possible_end = attempt.started_at + LEASE
        if attempt.outcome == OUTCOME_PUBLISHED:
            possible_end = min(possible_end, attempt.finished_at or now)
        if possible_end >= today and attempt.resolved_published is not False:
            return True
    # A lost/ambiguous overnight claim holds further publishing until the
    # owner checks the exact attempt, even several days later.
    unresolved = db.query(PublishAttempt.started_at).join(PublishBatch).filter(
        PublishAttempt.outcome == OUTCOME_UNKNOWN, PublishAttempt.resolved_published.is_(None),
        PublishBatch.status == NEEDS_CHECK,
    )
    return any((started + LEASE).date() > started.date() for started, in unresolved)


def _record_skip(
    db: Session, now: datetime, outcome: str, batch_id: int | None = None, error_code: str | None = None
) -> None:
    if _attempts_today(db, now, outcome).first() is None:
        db.add(
            PublishAttempt(
                batch_id=batch_id, started_at=now, finished_at=now, outcome=outcome, error_code=error_code
            )
        )


def resolve_files(db: Session, batch: PublishBatch) -> list[str]:
    root = Path(get_app_settings().gallery_dir).resolve()
    files: list[str] = []
    for member in batch.members:
        image = db.get(GeneratedImage, member.image_id)
        path = (root / image.image_path).resolve() if image is not None else None
        if path is None or not path.is_relative_to(root) or not path.is_file():
            raise PublishingError(
                "image_file_missing",
                f"Image {member.image_id} has no file inside the Gallery folder; "
                "restore it or remove the image from the batch.",
            )
        files.append(str(path))
    return files


def _claimable_batch(db: Session, settings: PublishSettings, now: datetime, codex_head: int | None):
    if bool(settings.folders_activated) != folders_enabled(db):
        raise PublishingError("folder_unavailable", "Restore or activate the verified publishing root before claiming.")
    if settings.active_attempt_id is not None:
        raise PublishingError("not_due", "Another publish run is open; wait for its report or lease expiry.")
    if codex_head is None:
        # Polling clients rely on server-side daily scheduling.
        if now.strftime("%H:%M") < settings.publish_time:
            raise PublishingError("not_due", f"Publishing starts at {settings.publish_time} local time.")
        if day_blocked(db, now):
            raise PublishingError(
                "not_due", "Check unresolved overnight attempts or wait for the next eligible publishing day."
            )
    elif db.query(PublishBatch.id).filter_by(status=NEEDS_CHECK).first():
        raise PublishingError("not_due", "Resolve the uncertain post before starting another run.")
    if settings.paused:
        _record_skip(db, now, OUTCOME_SKIPPED_PAUSED)
        raise PublishingError("paused", "Publishing is paused; resume it in publishing settings.")
    batch = (
        db.query(PublishBatch)
        .filter(PublishBatch.status == READY)
        .order_by(PublishBatch.queue_position.is_(None), PublishBatch.queue_position, PublishBatch.id)
        .first()
    )
    if batch is None:
        _record_skip(db, now, OUTCOME_SKIPPED_NOTHING)
        raise PublishingError("nothing_ready", "Mark a batch ready to queue it for publishing.")
    # A Codex run can claim only the ready head it observed, even on replay.
    if codex_head is not None and batch.id != codex_head:
        raise PublishingError("queue_changed", "The first ready batch changed. Stop this run.")
    if batch.post_url:
        raise PublishingError("batch_locked", "Check the already recorded post before claiming.")
    try:
        _check_ready(batch, settings)
        files = [] if folders_enabled(db) else resolve_files(db, batch)
    except PublishingError as exc:
        _record_skip(db, now, OUTCOME_SKIPPED_BLOCKED, batch.id, exc.code)
        raise
    return batch, files


@_mutation
def claim_next(db: Session, now: datetime | None = None, *, codex_head: int | None = None) -> Claim:
    now = _wall(now or _clock())
    _expire_stale(db, now, LEASE)
    settings = get_settings(db)
    try:
        batch, files = _claimable_batch(db, settings, now, codex_head)
    except PublishingError:
        # Expiry and skipped runs are durable even when no claim is granted.
        db.commit()
        raise
    tier = batch.tier_override or settings.default_tier
    batch_id, title = batch.id, batch.name or now.strftime("%Y-%m-%d")

    draft_url = _check_remote_identity(db, batch_id)
    attempt = PublishAttempt(batch_id=batch_id, started_at=now, claimed_tier=tier, claimed_title=title,
                             folder_mode=folders_enabled(db), draft_url=draft_url)
    db.add(attempt)
    db.flush()
    locked = db.execute(
        update(PublishSettings)
        .where(PublishSettings.id == 1, PublishSettings.active_attempt_id.is_(None))
        .values(active_attempt_id=attempt.id)
    )
    if locked.rowcount != 1:
        db.rollback()
        raise PublishingError("not_due", "Another publish run is open; wait for its report or lease expiry.")
    batch.status = PUBLISHING
    batch.queue_position = None
    _renumber_queue(db)
    deadline = min(now + LEASE, _day_bounds(now)[1]).replace(tzinfo=TAIPEI)
    return Claim(attempt_id=attempt.id, batch_id=batch_id, title=title, tier=tier, files=files,
                 publish_before=deadline, capture_required=bool(attempt.folder_mode), draft_url=draft_url)


def _release_lock(db: Session, attempt_id: int) -> None:
    db.execute(
        update(PublishSettings)
        .where(PublishSettings.id == 1, PublishSettings.active_attempt_id == attempt_id)
        .values(active_attempt_id=None)
    )


def _live_attempt(db: Session, attempt_id: int) -> tuple[PublishAttempt, PublishBatch, datetime]:
    attempt = db.get(PublishAttempt, attempt_id)
    settings = db.get(PublishSettings, 1)
    if (not folders_enabled(db) or not attempt or not attempt.folder_mode or attempt.finished_at
            or not settings or not settings.folders_activated or settings.active_attempt_id != attempt_id):
        raise PublishingError("attempt_not_open", "Review the active publishing attempt.")
    deadline = min(attempt.started_at + LEASE, _day_bounds(attempt.started_at)[1])
    batch = _get_batch(db, attempt.batch_id)
    if batch.status != PUBLISHING or _wall(_clock()) >= deadline:
        raise PublishingError("attempt_not_open", "Do not publish after the claim deadline.")
    if settings.paused:
        raise PublishingError("paused", "Publishing is paused. Do not upload or click publish.")
    return attempt, batch, deadline.replace(tzinfo=TAIPEI)


def _authorization(db: Session, attempt: PublishAttempt, batch: PublishBatch, title: str, tier: str) -> None:
    settings = get_settings(db)
    _check_bounds(settings.min_images, settings.max_images)
    if not tier or not tier.strip() or (batch.tier_override or settings.default_tier) != tier:
        raise PublishingError("authorization_changed", "Verify the current paid tier before capture.")
    if (batch.name or attempt.started_at.date().isoformat()) != title:
        raise PublishingError("authorization_changed", "Repeat the duplicate check with the current title.")


def _captured_claim(attempt: PublishAttempt, upload: PublishUpload, deadline: datetime) -> Claim:
    saved = upload.manifest
    return Claim(attempt_id=attempt.id, batch_id=attempt.batch_id, publish_before=deadline,
                 captured_at=upload.captured_at.replace(tzinfo=TAIPEI), draft_url=attempt.draft_url,
                 title=saved["title"], tier=saved["tier"], files=saved["files"],
                 names=saved["names"], hashes=saved["hashes"], image_ids=saved["image_ids"],
                 excluded=saved["excluded"])


def active_capture(db: Session, attempt_id: int) -> Claim:
    """Read-only final verification against the saved bytes, never the working list."""
    from app.services import publishing_files as files
    _live_attempt(db, attempt_id)
    upload = db.get(PublishUpload, attempt_id)
    if not upload:
        raise PublishingError("capture_required", "Save the upload before continuing.")
    try:
        files.verify_capture(db, attempt_id, upload.manifest)
    except files.FolderError as exc:
        raise PublishingError(exc.code, exc.hint) from exc
    # Verification of many large files may span a pause, report or lease deadline.
    db.expire_all()
    attempt, _, deadline = _live_attempt(db, attempt_id)
    return _captured_claim(attempt, upload, deadline)


@_mutation
def capture_attempt(db: Session, attempt_id: int, *, title: str, tier: str, draft_url: str | None = None) -> Claim:
    """Release SQLite's writer during the file scan, then check for concurrent edits."""
    from app.services import publishing_files as files
    for _ in range(3):
        attempt, batch, _ = _live_attempt(db, attempt_id)
        if db.get(PublishUpload, attempt_id):
            db.commit()
            return active_capture(db, attempt_id)
        if bool(attempt.draft_url) != bool(draft_url):
            raise PublishingError("draft_check_required", "Verify the existing Patreon draft and its media before recovery.")
        if draft_url:
            _match_post_to_draft(_patreon_url(draft_url, draft=True), _patreon_url(attempt.draft_url, draft=True))
        _authorization(db, attempt, batch, title, tier)
        try:
            files.sync(db)
        except files.FolderError as exc:
            get_settings(db).folder_error = exc.code
            db.commit()
            raise PublishingError(exc.code, exc.hint) from exc
        get_settings(db).folder_error = None
        revision = batch.working_revision
        db.commit()
        scan_error = None
        try:
            manifest = files.capture(db, batch, attempt_id)
        except files.FolderError as exc:
            scan_error = exc
        _reserve(db)
        attempt, batch, deadline = _live_attempt(db, attempt_id)
        if db.get(PublishUpload, attempt_id):
            db.commit()
            return active_capture(db, attempt_id)
        _authorization(db, attempt, batch, title, tier)
        if revision != batch.working_revision:
            continue
        if scan_error:
            raise PublishingError(scan_error.code, scan_error.hint) from scan_error
        if not manifest["files"]:
            raise PublishingError("folder_empty", "Provide at least one complete still image.")
        if len(manifest["files"]) > get_settings(db).max_images:
            raise PublishingError("folder_too_large", "Reduce the working folder to the configured maximum.")
        manifest.update(batch_id=batch.id, batch_name=batch.name, title=title, tier=tier,
                        working_revision=revision, original_members=_members_at_capture(db, batch))
        upload = PublishUpload(attempt_id=attempt.id, batch_id=batch.id, captured_at=_wall(_clock()),
                               manifest=manifest)
        db.add(upload)
        attempt.claimed_title, attempt.claimed_tier = title, tier
        return _captured_claim(attempt, upload, deadline)
    raise PublishingError("batch_members_changed", "The selection changed repeatedly. Review it before capture.")


@_mutation
def bind_draft(db: Session, attempt_id: int, draft_url: str) -> None:
    attempt, _, _ = _live_attempt(db, attempt_id)
    if not db.get(PublishUpload, attempt.id):
        raise PublishingError("capture_required", "Save the upload before binding its editor.")
    attempt.draft_url = _check_remote_identity(db, attempt.batch_id, draft_url=draft_url)


def _patreon_url(value: str | None, *, draft: bool = False) -> tuple[str, str | None] | None:
    if value is None:
        return
    # A numeric post ID or a title slug followed by that ID, optionally under
    # the creator path. Patreon adds ?pr=true after a successful publish.
    post_id = r"(?P<post_id>[1-9][0-9]*)"
    post_segment = post_id if draft else rf"(?:[\w.-]+-)?{post_id}"
    pattern = rf"/(?:(?P<creator>[\w.-]+)/)?posts/{post_segment}" + ("/edit" if draft else "") + "/?"
    try:
        url = urlsplit(value)
        path = unquote(url.path, errors="strict")
        match = re.fullmatch(pattern, path)
        valid = (
            url.scheme == "https" and url.netloc.lower() in {"patreon.com", "www.patreon.com"}
            and match
            and not re.search(r"[\s\x00-\x1f\x7f\\]", value)
            and not re.search(r"%2f|%5c", url.path, re.I)
            and not any(piece in (".", "..") for piece in path.split("/"))
        )
    except (ValueError, UnicodeError):
        valid = False
    if not valid:
        kind = "draft" if draft else "post"
        raise PublishingError(f"invalid_{kind}_url", f"Use the HTTPS Patreon {kind} URL for this attempt.")
    return match["post_id"], match["creator"]


def _match_post_to_draft(post: tuple[str, str | None] | None, draft: tuple[str, str | None] | None) -> None:
    if post and draft:
        if post[0] != draft[0] or (post[1] and draft[1] and post[1].casefold() != draft[1].casefold()):
            raise PublishingError("post_draft_mismatch", "Check the Patreon post ID and creator against the draft URL for this attempt.")


def _check_remote_identity(db: Session, batch_id: int, *, post_url: str | None = None,
                           draft_url: str | None = None) -> str | None:
    """Under the writer lock, reserve one numeric Patreon ID for exactly one batch.

    Read all earlier outcomes, including negative resolutions. A post-only report
    still identifies the editor to recover on a subsequent authorized run.
    """
    known = _patreon_url(post_url)
    prior = db.query(PublishAttempt.post_url, PublishAttempt.draft_url).filter(
        PublishAttempt.batch_id == batch_id,
        or_(PublishAttempt.post_url.is_not(None), PublishAttempt.draft_url.is_not(None)),
    ).order_by(PublishAttempt.id.desc())
    editor = None
    for post, draft in chain(prior, [(None, draft_url)]):
        for identity in (_patreon_url(post), _patreon_url(draft, draft=True)):
            if identity:
                _match_post_to_draft(identity, known)
                if not known or identity[1]:
                    known = identity
        editor = editor or draft
    if not known:
        return None
    other_attempts = db.query(PublishAttempt.post_url, PublishAttempt.draft_url).filter(
        PublishAttempt.batch_id != batch_id,
        or_(PublishAttempt.post_url.is_not(None), PublishAttempt.draft_url.is_not(None)),
    )
    other_batches = db.query(PublishBatch.post_url).filter(
        PublishBatch.id != batch_id, PublishBatch.post_url.is_not(None))
    for post, draft in chain(other_attempts, ((url, None) for url, in other_batches)):
        for identity in (_patreon_url(post), _patreon_url(draft, draft=True)):
            if identity and identity[0] == known[0]:
                raise PublishingError("post_already_bound", "Check the batch that already owns this Patreon post ID.")
    if editor:
        return editor
    creator = f"/{known[1]}" if known[1] else ""
    return f"https://www.patreon.com{creator}/posts/{known[0]}/edit"


def _publication_evidence(
    published: bool, post_url: str | None, published_at: datetime | None, started: datetime, now: datetime,
    draft_url: str | None,
) -> datetime | None:
    if published and not post_url:
        raise PublishingError("post_url_required", "Give the verified Patreon post URL.")
    post = _patreon_url(post_url)
    draft = _patreon_url(draft_url, draft=True)
    _match_post_to_draft(post, draft)
    if published_at is not None:
        if not published or published_at.utcoffset() is None:
            raise PublishingError("invalid_published_at", "Use an offset-aware timestamp from the verified Patreon post.")
        reported = _wall(published_at)
        if not started.date() <= reported.date() <= now.date():
            raise PublishingError("invalid_published_at", "Check the date against the claimed post on Patreon.")
        return reported
    return None


def _confirm_publication(db: Session, batch: PublishBatch, attempt: PublishAttempt) -> None:
    batch.status = PUBLISHED
    batch.post_url = attempt.post_url
    batch.published_at = attempt.published_at
    batch.queue_position = None
    batch.last_error_code = None
    if not attempt.folder_mode:
        return
    upload = db.get(PublishUpload, attempt.id)
    if not upload:
        # The remote post still consumes this batch. Never guess who was sent.
        batch.membership_pending = True
        return
    originals = {m["image_id"]: m for m in upload.manifest["original_members"]}
    for position, image_id in enumerate(upload.manifest["image_ids"], 1):
        if image_id is None:
            continue
        member = originals.pop(image_id)
        db.add(PublishSentImage(batch_id=batch.id, attempt_id=attempt.id, position=position, **member))
    for image_id, saved in originals.items():
        member = db.get(PublishBatchMember, image_id)
        approval = db.get(PublishApproval, image_id)
        if (member and approval and member.batch_id == batch.id
                and member.revision == saved["assignment_revision"]
                and approval.revision == saved["approval_revision"]):
            db.delete(member)
            db.delete(approval)
    batch.history_saved = True
    upload.confirmed = True


@_settlement
def report_attempt(
    db: Session,
    attempt_id: int,
    outcome: str,
    *,
    post_url: str | None = None,
    error_code: str | None = None,
    draft_url: str | None = None,
    published_at: datetime | None = None,
) -> PublishBatch:
    now = _wall(_clock())
    attempt = db.get(PublishAttempt, attempt_id)
    if (attempt is None or attempt.batch_id is None or attempt.finished_at is not None
            or get_settings(db).active_attempt_id != attempt_id):
        raise PublishingError(
            "attempt_not_open", "Inspect the existing attempt and its Patreon post. Resolve the batch if it needs checking."
        )
    if _expire_stale(db, now, LEASE, attempt_id=attempt_id):
        # An expired publisher can no longer settle a claim. Preserve the
        # uncertainty even when refusing its late report.
        db.commit()
        raise PublishingError("attempt_not_open", "Check the expired attempt on Patreon and resolve its batch.")
    if outcome not in REPORTABLE:
        raise PublishingError("invalid_outcome", f"Report one of: {', '.join(REPORTABLE)}.")
    _check_remote_identity(db, attempt.batch_id, post_url=post_url, draft_url=draft_url)
    recorded_time = _publication_evidence(
        outcome == OUTCOME_PUBLISHED, post_url, published_at, attempt.started_at, now, attempt.draft_url or draft_url
    )
    batch = _get_batch(db, attempt.batch_id)
    attempt.outcome = outcome
    attempt.finished_at = now
    attempt.published_at = recorded_time
    attempt.error_code = error_code
    attempt.post_url = post_url
    attempt.draft_url = attempt.draft_url or draft_url
    if outcome == OUTCOME_PUBLISHED:
        _confirm_publication(db, batch, attempt)
    elif outcome == OUTCOME_FAILED:
        batch.status = FAILED
        batch.last_error_code = error_code
        batch.queue_position = 0  # renumbering puts it first
    else:
        batch.status = NEEDS_CHECK
        batch.queue_position = None
        batch.last_error_code = error_code
    _release_lock(db, attempt_id)
    _renumber_queue(db)
    return batch


@_mutation
def expire_stale_claims(db: Session, now: datetime | None = None, lease: timedelta = LEASE) -> list[int]:
    return _expire_stale(db, _wall(now or _clock()), lease)


def _expire_stale(db: Session, now: datetime, lease: timedelta, attempt_id: int | None = None) -> list[int]:
    pending = (
        db.query(PublishAttempt)
        .filter(
            PublishAttempt.finished_at.is_(None),
            PublishAttempt.batch_id.isnot(None),
            PublishAttempt.started_at <= now - lease,
        )
    )
    if attempt_id is not None:
        pending = pending.filter(PublishAttempt.id == attempt_id)
    stale = pending.order_by(PublishAttempt.id).all()
    for attempt in stale:
        attempt.outcome = OUTCOME_UNKNOWN
        attempt.error_code = "claim_lost"
        attempt.finished_at = now
        batch = db.get(PublishBatch, attempt.batch_id)
        batch.status = NEEDS_CHECK
        batch.queue_position = None
        batch.last_error_code = "claim_lost"
        _release_lock(db, attempt.id)
    if stale:
        _renumber_queue(db)
    return [a.id for a in stale]


def latest_batch_attempts(db: Session, batch_ids: list[int]) -> dict[int, PublishAttempt]:
    ids = db.query(func.max(PublishAttempt.id)).filter(
        PublishAttempt.batch_id.in_(batch_ids),
        or_(PublishAttempt.outcome.is_(None), PublishAttempt.outcome.in_(REPORTABLE)),
    ).group_by(PublishAttempt.batch_id)
    return {a.batch_id: a for a in db.query(PublishAttempt).filter(PublishAttempt.id.in_(ids))}


def _actionable_attempt(db: Session, batch_id: int, expected_id: int | None) -> PublishAttempt:
    if type(expected_id) is not int or expected_id <= 0:
        raise PublishingError("attempt_id_required", "Refresh the batch and supply its positive recovery_attempt_id as expected_attempt_id.")
    latest = latest_batch_attempts(db, [batch_id]).get(batch_id)
    if latest is None or latest.id != expected_id:
        raise PublishingError("attempt_mismatch", "Refresh the batch and check its latest attempt before acting.")
    return latest



@_mutation
def retry_batch(db: Session, batch_id: int, expected_attempt_id: int | None = None) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    attempt = _actionable_attempt(db, batch_id, expected_attempt_id)
    if batch.status != FAILED or attempt.outcome != OUTCOME_FAILED:
        raise PublishingError(
            "batch_not_failed", f"Batch {batch.id} is {batch.status}; only failed batches can be retried."
        )
    batch.status = READY
    batch.last_error_code = None
    return batch


@_settlement
def resolve_needs_check(
    db: Session, batch_id: int, *, published: bool, post_url: str | None = None,
    published_at: datetime | None = None, expected_attempt_id: int | None = None,
) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    attempt = _actionable_attempt(db, batch_id, expected_attempt_id)
    if batch.status != NEEDS_CHECK:
        raise PublishingError(
            "batch_not_needs_check", f"Batch {batch.id} is {batch.status}, not waiting for a manual check."
        )
    if attempt.outcome != OUTCOME_UNKNOWN or attempt.resolved_published is not None:
        raise PublishingError("attempt_mismatch", "Review the latest attempt before settling this batch.")
    _check_remote_identity(db, batch_id, post_url=post_url)
    recorded_time = _publication_evidence(
        published, post_url, published_at, attempt.started_at, _wall(_clock()), attempt.draft_url
    )
    attempt.resolved_published = published
    attempt.published_at = recorded_time
    if published or (post_url and not attempt.post_url):
        attempt.post_url = post_url
    if published:
        _confirm_publication(db, batch, attempt)
    elif attempt.folder_mode:
        _demote(batch)
    else:
        batch.status = READY
        batch.queue_position = 0  # renumbering puts it first
    batch.last_error_code = None
    _renumber_queue(db)
    return batch


def error_hint(code: str | None) -> str | None:
    if not code:
        return None
    hints = {
        "folder_empty": "Provide a complete still image in the working folder.",
        "folder_too_large": "Reduce the working folder to the configured maximum.",
        "folder_unavailable": "Restore access to the publishing root and retry local synchronization.",
        "folder_conflict": "Review the conflicting files and retry local synchronization.",
        "capture_mismatch": "Check the saved upload before any further publishing.",
        "returned_to_draft": "The owner returned the selection to draft before upload.",
        "batch_too_small": "Add approved images or lower the configured minimum.",
        "batch_too_large": "Remove images or raise the configured maximum.",
        "image_file_missing": "Restore the missing Gallery file or remove its image from the batch.",
        "tier_not_set": "Choose a paid tier for this batch or set a default tier.",
        "claim_lost": "Check Patreon for this post before resolving the attempt.",
        "login_required": "Sign in to the publisher Chrome profile, then retry.",
        "layout_changed": "Review the Patreon editor controls before retrying.",
    }
    return hints.get(code, "Check the attempt and its Patreon draft or post before retrying.")


def recent_attempts(db: Session, limit: int) -> list[PublishAttempt]:
    return db.query(PublishAttempt).order_by(PublishAttempt.id.desc()).limit(limit).all()


def pending_notifications(db: Session) -> list[PublishAttempt]:
    return (
        db.query(PublishAttempt)
        .filter(PublishAttempt.finished_at.isnot(None), PublishAttempt.notified_at.is_(None))
        .order_by(PublishAttempt.id)
        .all()
    )


@_mutation
def ack_notification(db: Session, attempt_id: int) -> None:
    attempt = db.get(PublishAttempt, attempt_id)
    if attempt is None:
        raise PublishingError("attempt_not_found", "List pending notifications and use an existing attempt id.")
    if attempt.notified_at is None:
        attempt.notified_at = _wall(_clock())
