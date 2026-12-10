"""Approvals, batches and the publish queue for daily Patreon publishing."""
from datetime import datetime
from typing import Any, Iterable

from sqlalchemy.orm import Session

from app.db.models import (
    GeneratedImage,
    PublishApproval,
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
