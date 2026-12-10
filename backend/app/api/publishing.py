"""Daily Patreon publishing API: approvals, batches, queue, claims and notifications."""
from datetime import datetime, timedelta
from typing import Callable

from fastapi import APIRouter, Depends, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import GeneratedImage, PublishApproval, PublishBatch, PublishBatchMember
from app.schemas.publishing import (
    ApprovalsIn,
    ApprovalsOut,
    BatchCreate,
    BatchOut,
    BatchPatch,
    ClaimOut,
    ImageIdsIn,
    JobImageOut,
    NextRun,
    NotificationOut,
    QueueIn,
    ReportIn,
    ResolveIn,
    SettingsOut,
    SettingsPatch,
    StateOut,
)
from app.services import publishing as pub


class PublishingRoute(APIRoute):
    """Turn PublishingError into the standard {"error": {code, message, hint}} body."""

    def get_route_handler(self) -> Callable:
        original = super().get_route_handler()

        async def handler(request: Request) -> Response:
            try:
                return await original(request)
            except pub.PublishingError as exc:
                status = 404 if exc.code.endswith("_not_found") else 409
                return JSONResponse(
                    status_code=status,
                    content={"error": {"code": exc.code, "message": str(exc), "hint": exc.hint}},
                )

        return handler


router = APIRouter(prefix="/api/publishing", tags=["publishing"], route_class=PublishingRoute)


def tx_db():
    """Service functions commit on success; whatever is left uncommitted (errors) is rolled back."""
    gen = get_db()
    db = next(gen)
    try:
        yield db
    finally:
        db.rollback()
        gen.close()


def _now() -> datetime:
    return datetime.now()


def _batch_out(db: Session, batch: PublishBatch) -> BatchOut:
    tier = batch.tier_override or pub.get_settings(db).default_tier
    return BatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        queue_position=batch.queue_position,
        tier=tier,
        image_ids=[m.image_id for m in sorted(batch.members, key=lambda m: m.position)],
        post_url=batch.post_url,
        last_error_code=batch.last_error_code,
    )


def _settings_out(settings) -> SettingsOut:
    return SettingsOut(
        publish_time=settings.publish_time,
        default_tier=settings.default_tier,
        min_images=settings.min_images,
        max_images=settings.max_images,
        paused=settings.paused,
    )


@router.get("/state", response_model=StateOut)
def get_state(db: Session = Depends(tx_db)):
    now = _now()
    pub.expire_stale_claims(db, now)
    db.commit()
    settings = pub.get_settings(db)
    batched = db.query(PublishBatchMember.image_id)
    pool = [
        row[0]
        for row in db.query(PublishApproval.image_id)
        .filter(PublishApproval.image_id.notin_(batched))
        .order_by(PublishApproval.image_id)
    ]
    batches = (
        db.query(PublishBatch)
        .order_by(PublishBatch.queue_position.is_(None), PublishBatch.queue_position, PublishBatch.id)
        .all()
    )
    head = next((b for b in batches if b.status == pub.READY), None)
    posted_today = pub._attempts_today(db, now, pub.OUTCOME_PUBLISHED, pub.OUTCOME_UNKNOWN).first() is not None
    run_day = now.date() + timedelta(days=1) if posted_today else now.date()
    return StateOut(
        settings=_settings_out(settings),
        pool=pool,
        batches=[_batch_out(db, b) for b in batches],
        next_run=NextRun(time=f"{run_day.isoformat()}T{settings.publish_time}", batch_id=head.id if head else None),
    )


@router.post("/approvals", response_model=ApprovalsOut)
def approve(body: ApprovalsIn, db: Session = Depends(tx_db)):
    return ApprovalsOut(image_ids=pub.approve_images(db, body.image_ids, body.via))


@router.delete("/approvals/{image_id}", status_code=204)
def withdraw(image_id: int, db: Session = Depends(tx_db)):
    pub.withdraw_approval(db, image_id)
    return Response(status_code=204)


@router.post("/batches", response_model=BatchOut)
def create_batch(body: BatchCreate, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.create_batch(db, name=body.name, image_ids=body.image_ids))


@router.patch("/batches/{batch_id}", response_model=BatchOut)
def patch_batch(batch_id: int, body: BatchPatch, db: Session = Depends(tx_db)):
    fields = body.model_dump(exclude_unset=True)
    return _batch_out(db, pub.update_batch(db, batch_id, **fields))


@router.post("/batches/{batch_id}/images", response_model=BatchOut)
def append_images(batch_id: int, body: ImageIdsIn, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.append_to_batch(db, batch_id, body.image_ids))


@router.put("/batches/{batch_id}/images", response_model=BatchOut)
def set_images(batch_id: int, body: ImageIdsIn, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.set_batch_images(db, batch_id, body.image_ids))


@router.post("/batches/{batch_id}/ready", response_model=BatchOut)
def ready(batch_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.mark_ready(db, batch_id))


@router.post("/batches/{batch_id}/draft", response_model=BatchOut)
def draft(batch_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.mark_draft(db, batch_id))


@router.post("/batches/{batch_id}/retry", response_model=BatchOut)
def retry(batch_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.retry_batch(db, batch_id))


@router.post("/batches/{batch_id}/resolve", response_model=BatchOut)
def resolve(batch_id: int, body: ResolveIn, db: Session = Depends(tx_db)):
    return _batch_out(
        db, pub.resolve_needs_check(db, batch_id, published=body.published, post_url=body.post_url)
    )


@router.put("/queue", response_model=list[BatchOut])
def put_queue(body: QueueIn, db: Session = Depends(tx_db)):
    pub.reorder_queue(db, body.batch_ids)
    queued = (
        db.query(PublishBatch)
        .filter(PublishBatch.status.in_(pub.QUEUED))
        .order_by(PublishBatch.queue_position, PublishBatch.id)
        .all()
    )
    return [_batch_out(db, b) for b in queued]


@router.patch("/settings", response_model=SettingsOut)
def patch_settings(body: SettingsPatch, db: Session = Depends(tx_db)):
    return _settings_out(pub.update_settings(db, **body.model_dump(exclude_unset=True)))


@router.post("/claims", response_model=ClaimOut)
def claim(db: Session = Depends(tx_db)):
    claimed = pub.claim_next(db, _now())
    return ClaimOut(
        attempt_id=claimed.attempt_id,
        batch_id=claimed.batch_id,
        title=claimed.title,
        tier=claimed.tier,
        files=claimed.files,
    )


@router.post("/attempts/{attempt_id}/report", response_model=BatchOut)
def report(attempt_id: int, body: ReportIn, db: Session = Depends(tx_db)):
    batch = pub.report_attempt(
        db,
        attempt_id,
        body.outcome,
        post_url=body.post_url,
        error_code=body.error_code,
        draft_url=body.draft_url,
    )
    return _batch_out(db, batch)


@router.get("/job-images/{job_id}", response_model=list[JobImageOut])
def job_images(job_id: str, db: Session = Depends(tx_db)):
    rows = db.query(GeneratedImage).filter(GeneratedImage.job_id == job_id).order_by(GeneratedImage.id).all()
    states = pub.publish_state_for(db, [r.id for r in rows])
    return [
        JobImageOut(
            image_id=r.id,
            gallery_path=r.image_path.replace("\\", "/"),
            publish_state=states[r.id],
        )
        for r in rows
    ]


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(db: Session = Depends(tx_db)):
    return [
        NotificationOut(
            attempt_id=a.id,
            batch_id=a.batch_id,
            outcome=a.outcome,
            error_code=a.error_code,
            post_url=a.post_url,
            draft_url=a.draft_url,
            started_at=a.started_at,
            finished_at=a.finished_at,
        )
        for a in pub.pending_notifications(db)
    ]


@router.post("/notifications/{attempt_id}/ack", status_code=204)
def ack(attempt_id: int, db: Session = Depends(tx_db)):
    pub.ack_notification(db, attempt_id)
    return Response(status_code=204)
