"""Approvals, batches, the publish queue and publish runs for daily Patreon publishing."""
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Iterable

from sqlalchemy import update
from sqlalchemy.orm import Session

from app.config import get_settings as get_app_settings
from app.db.models import (
    GeneratedImage,
    PublishApproval,
    PublishAttempt,
    PublishBatch,
    PublishBatchMember,
    PublishSettings,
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


def get_settings(db: Session) -> PublishSettings:
    settings = db.get(PublishSettings, 1)
    if settings is None:
        settings = PublishSettings(id=1, publish_time="20:00", min_images=10, max_images=60, paused=False)
        db.add(settings)
        db.commit()
    return settings


def update_settings(db: Session, **fields: Any) -> PublishSettings:
    settings = get_settings(db)
    allowed = {"publish_time", "default_tier", "min_images", "max_images", "paused"}
    unknown = set(fields) - allowed
    if unknown:
        raise ValueError(f"unknown publish settings: {sorted(unknown)}")
    for key, value in fields.items():
        setattr(settings, key, value)
    db.commit()
    return settings


def _get_batch(db: Session, batch_id: int) -> PublishBatch:
    batch = db.get(PublishBatch, batch_id)
    if batch is None:
        raise PublishingError("batch_not_found", "List batches and pick an existing batch id.")
    return batch


def _editable_batch(db: Session, batch_id: int) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    if batch.status not in EDITABLE:
        raise PublishingError(
            "batch_locked",
            f"Batch {batch.id} is {batch.status} and can no longer be edited.",
        )
    return batch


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
        if other.status == PUBLISHED:
            raise PublishingError("image_already_published", f"Image {image_id} is already published.")
        if other.status not in EDITABLE:
            raise PublishingError(
                "batch_locked", f"Image {image_id} is in batch {other.id}, which is {other.status}."
            )
        db.delete(member)
        touched[other.id] = other
    return list(touched.values())


def _write_members(db: Session, batch: PublishBatch, image_ids: list[int]) -> None:
    """Replace the batch membership with image_ids in order (images already validated)."""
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
    db.commit()
    db.refresh(batch)
    return batch


def approve_images(db: Session, image_ids: list[int], via: str) -> list[int]:
    ids = _unique(image_ids)
    for image_id in ids:
        if db.get(GeneratedImage, image_id) is None:
            raise PublishingError("image_not_found", f"Image {image_id} does not exist in the Gallery.")
    for image_id in ids:
        if db.get(PublishApproval, image_id) is None:
            db.add(PublishApproval(image_id=image_id, approved_via=via, approved_at=datetime.utcnow()))
    db.commit()
    return ids


def withdraw_approval(db: Session, image_id: int) -> None:
    member = db.get(PublishBatchMember, image_id)
    batch = db.get(PublishBatch, member.batch_id) if member else None
    if batch is not None:
        if batch.status == PUBLISHED:
            raise PublishingError(
                "image_already_published", f"Image {image_id} is already published and stays approved."
            )
        if batch.status not in EDITABLE:
            raise PublishingError(
                "batch_locked", f"Image {image_id} is in batch {batch.id}, which is {batch.status}."
            )
        db.delete(member)
    approval = db.get(PublishApproval, image_id)
    if approval is not None:
        db.delete(approval)
    if batch is not None:
        _demote_if_small(db, batch)
        _renumber_queue(db)
    db.commit()


def create_batch(db: Session, name: str | None = None, image_ids: Iterable[int] = ()) -> PublishBatch:
    ids = _unique(image_ids)
    _check_approved(db, ids)
    batch = PublishBatch(name=name, status=DRAFT)
    db.add(batch)
    db.flush()
    others = _release(db, ids, None)
    _write_members(db, batch, ids)
    return _finish(db, batch, others)


def append_to_batch(db: Session, batch_id: int, image_ids: list[int]) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    current = [m.image_id for m in batch.members]
    ids = current + [i for i in _unique(image_ids) if i not in current]
    return set_batch_images(db, batch_id, ids)


def set_batch_images(db: Session, batch_id: int, image_ids: list[int]) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    ids = _unique(image_ids)
    _check_approved(db, ids)
    others = _release(db, ids, batch.id)
    _write_members(db, batch, ids)
    return _finish(db, batch, others)


def update_batch(db: Session, batch_id: int, *, name: Any = UNSET, tier_override: Any = UNSET) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    if name is not UNSET:
        batch.name = name
    if tier_override is not UNSET:
        batch.tier_override = tier_override
    if batch.status == READY and not (batch.tier_override or get_settings(db).default_tier):
        _demote(batch)
        _renumber_queue(db)
    db.commit()
    db.refresh(batch)
    return batch


def mark_ready(db: Session, batch_id: int) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    settings = get_settings(db)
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
        batch.status = READY
        batch.last_error_code = None
    _renumber_queue(db)
    db.commit()
    db.refresh(batch)
    return batch


def mark_draft(db: Session, batch_id: int) -> PublishBatch:
    batch = _editable_batch(db, batch_id)
    _demote(batch)
    _renumber_queue(db)
    db.commit()
    db.refresh(batch)
    return batch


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
    db.commit()


def publish_state_for(db: Session, image_ids: list[int]) -> dict[int, dict]:
    ids = _unique(image_ids)
    approved = {
        row[0] for row in db.query(PublishApproval.image_id).filter(PublishApproval.image_id.in_(ids))
    }
    members = {
        image_id: (batch_id, status)
        for image_id, batch_id, status in db.query(
            PublishBatchMember.image_id, PublishBatchMember.batch_id, PublishBatch.status
        )
        .join(PublishBatch, PublishBatch.id == PublishBatchMember.batch_id)
        .filter(PublishBatchMember.image_id.in_(ids))
    }
    return {
        image_id: {
            "approved": image_id in approved,
            "batch_id": members[image_id][0] if image_id in members else None,
            "published": image_id in members and members[image_id][1] == PUBLISHED,
        }
        for image_id in ids
    }


# ---------------------------------------------------------------------------
# Publish runs: claims, reports, expiry and notifications.
# "Today" is the local date of the `now` argument; callers pass host local time.
# ---------------------------------------------------------------------------


@dataclass
class Claim:
    attempt_id: int
    batch_id: int
    title: str
    tier: str
    files: list[str]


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


def _record_skip(
    db: Session, now: datetime, outcome: str, batch_id: int | None = None, error_code: str | None = None
) -> None:
    if _attempts_today(db, now, outcome).first() is None:
        db.add(
            PublishAttempt(
                batch_id=batch_id, started_at=now, finished_at=now, outcome=outcome, error_code=error_code
            )
        )
        db.commit()


def _resolve_files(db: Session, batch: PublishBatch) -> list[str]:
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


def claim_next(db: Session, now: datetime) -> Claim:
    expire_stale_claims(db, now)
    settings = get_settings(db)
    if now.strftime("%H:%M") < settings.publish_time:
        raise PublishingError("not_due", f"Publishing starts at {settings.publish_time} local time.")
    if settings.active_attempt_id is not None:
        raise PublishingError("not_due", "Another publish run is open; wait for its report or lease expiry.")
    if _attempts_today(db, now, OUTCOME_PUBLISHED, OUTCOME_UNKNOWN).first() is not None:
        raise PublishingError(
            "not_due", "Today already has a post (or one that needs checking); the next claim is tomorrow."
        )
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
    tier = batch.tier_override or settings.default_tier
    if not tier:
        _record_skip(db, now, OUTCOME_SKIPPED_BLOCKED, batch.id, "tier_not_set")
        raise PublishingError(
            "tier_not_set", "Set a default tier in publishing settings or a tier override on the batch."
        )
    try:
        files = _resolve_files(db, batch)
    except PublishingError as exc:
        _record_skip(db, now, OUTCOME_SKIPPED_BLOCKED, batch.id, exc.code)
        raise
    batch_id, title = batch.id, batch.name or now.strftime("%Y-%m-%d")

    attempt = PublishAttempt(batch_id=batch_id, started_at=now)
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
    db.commit()
    return Claim(attempt_id=attempt.id, batch_id=batch_id, title=title, tier=tier, files=files)


def _release_lock(db: Session, attempt_id: int) -> None:
    db.execute(
        update(PublishSettings)
        .where(PublishSettings.id == 1, PublishSettings.active_attempt_id == attempt_id)
        .values(active_attempt_id=None)
    )


def report_attempt(
    db: Session,
    attempt_id: int,
    outcome: str,
    *,
    post_url: str | None = None,
    error_code: str | None = None,
    draft_url: str | None = None,
) -> PublishBatch:
    attempt = db.get(PublishAttempt, attempt_id)
    if attempt is None or attempt.batch_id is None or attempt.finished_at is not None:
        raise PublishingError(
            "attempt_not_open", "Claim the next batch again; this attempt is unknown or already reported."
        )
    if outcome not in REPORTABLE:
        raise PublishingError("invalid_outcome", f"Report one of: {', '.join(REPORTABLE)}.")
    if outcome == OUTCOME_PUBLISHED and not post_url:
        raise PublishingError("post_url_required", "Report the Patreon post URL with a published outcome.")
    batch = _get_batch(db, attempt.batch_id)
    attempt.outcome = outcome
    attempt.finished_at = datetime.now()
    attempt.error_code = error_code
    attempt.post_url = post_url
    attempt.draft_url = draft_url
    if outcome == OUTCOME_PUBLISHED:
        batch.status = PUBLISHED
        batch.post_url = post_url
        batch.published_at = datetime.utcnow()
        batch.queue_position = None
        batch.last_error_code = None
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
    db.commit()
    db.refresh(batch)
    return batch


def expire_stale_claims(db: Session, now: datetime, lease: timedelta = timedelta(minutes=30)) -> list[int]:
    stale = (
        db.query(PublishAttempt)
        .filter(
            PublishAttempt.finished_at.is_(None),
            PublishAttempt.batch_id.isnot(None),
            PublishAttempt.started_at <= now - lease,
        )
        .order_by(PublishAttempt.id)
        .all()
    )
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
        db.commit()
    return [a.id for a in stale]


def retry_batch(db: Session, batch_id: int) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    if batch.status != FAILED:
        raise PublishingError(
            "batch_not_failed", f"Batch {batch.id} is {batch.status}; only failed batches can be retried."
        )
    batch.status = READY
    batch.last_error_code = None
    db.commit()
    db.refresh(batch)
    return batch


def resolve_needs_check(
    db: Session, batch_id: int, *, published: bool, post_url: str | None = None
) -> PublishBatch:
    batch = _get_batch(db, batch_id)
    if batch.status != NEEDS_CHECK:
        raise PublishingError(
            "batch_not_needs_check", f"Batch {batch.id} is {batch.status}, not waiting for a manual check."
        )
    if published:
        if not post_url:
            raise PublishingError("post_url_required", "Give the Patreon post URL when the post exists.")
        batch.status = PUBLISHED
        batch.post_url = post_url
        batch.published_at = datetime.utcnow()
        batch.queue_position = None
    else:
        batch.status = READY
        batch.queue_position = 0  # renumbering puts it first
    batch.last_error_code = None
    _renumber_queue(db)
    db.commit()
    db.refresh(batch)
    return batch


def pending_notifications(db: Session) -> list[PublishAttempt]:
    return (
        db.query(PublishAttempt)
        .filter(PublishAttempt.finished_at.isnot(None), PublishAttempt.notified_at.is_(None))
        .order_by(PublishAttempt.id)
        .all()
    )


def ack_notification(db: Session, attempt_id: int) -> None:
    attempt = db.get(PublishAttempt, attempt_id)
    if attempt is None:
        raise PublishingError("attempt_not_found", "List pending notifications and use an existing attempt id.")
    if attempt.notified_at is None:
        attempt.notified_at = datetime.utcnow()
        db.commit()
