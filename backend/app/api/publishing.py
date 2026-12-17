"""Daily Patreon publishing API: approvals, batches, queue, claims and notifications."""
from datetime import datetime, timedelta
from ipaddress import ip_address
from typing import Callable
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.db.models import GeneratedImage, PublishApproval, PublishBatch, PublishBatchMember, PublishUpload
from app.schemas.publishing import (
    ApprovalsIn,
    ApprovalsOut,
    BatchCreate,
    BatchOut,
    BatchPatch,
    CaptureIn,
    ClaimOut,
    DraftIn,
    ImageIdsIn,
    BatchImagesIn,
    JobImageOut,
    NextRun,
    NotificationOut,
    QueueIn,
    ReportIn,
    ResolveIn,
    RetryIn,
    SelectionIn,
    SelectionScope,
    SettingsOut,
    SettingsPatch,
    StateOut,
    UploadOut,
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


def _local(host: str | None) -> bool:
    if host == "localhost":
        return True
    try:
        return ip_address(host or "").is_loopback
    except ValueError:
        return False


def require_local_publisher(request: Request) -> None:
    """The owner UI and daily publisher may access local media from this host only."""
    origin = request.headers.get("origin")
    try:
        allowed = (request.client and (
                       (_local(request.client.host) and _local(request.url.hostname))
                       or (request.client.host == "testclient" and request.url.hostname == "testserver")
                   )
                   and request.headers.get("sec-fetch-site") != "cross-site"
                   and (not origin or _local(urlsplit(origin).hostname))
                   and all(_local(ip.strip()) for header in request.headers.getlist("x-forwarded-for")
                           for ip in header.split(",")))
    except ValueError:
        allowed = False
    if not allowed:
        raise HTTPException(status_code=403, detail="Local publisher access required.")


_LOCAL = [Depends(require_local_publisher)]


def tx_db():
    """Service functions commit on success; whatever is left uncommitted (errors) is rolled back."""
    gen = get_db()
    db = next(gen)
    try:
        yield db
    finally:
        db.rollback()
        gen.close()


def _batch_out(
    db: Session, batch: PublishBatch, settings=None, attempts=None, *, captured: dict[int, str] | None = None,
) -> BatchOut:
    settings = settings if settings is not None else pub.get_settings(db)
    if attempts is None:
        attempts = pub.latest_batch_attempts(db, [batch.id])
    attempt = attempts.get(batch.id)
    upload = db.get(PublishUpload, attempt.id) if attempt and attempt.folder_mode else None
    tier = batch.tier_override or settings.default_tier
    if attempt and batch.status in (pub.PUBLISHING, pub.PUBLISHED, pub.NEEDS_CHECK, pub.FAILED):
        tier = attempt.claimed_tier
    return BatchOut(
        id=batch.id,
        name=batch.name,
        status=batch.status,
        queue_position=batch.queue_position,
        tier=tier,
        working_tier=batch.tier_override or settings.default_tier,
        captured_batches=captured or None,
        folder_error=settings.folder_error if pub.folders_enabled() else None,
        membership_pending=bool(batch.membership_pending),
        active_attempt_id=attempt.id if attempt and batch.status == pub.PUBLISHING else None,
        upload=UploadOut(
            attempt_id=upload.attempt_id, captured_at=upload.captured_at.replace(tzinfo=pub.TAIPEI),
            confirmed=upload.confirmed, archived=upload.archived, archive_error=upload.archive_error,
            title=upload.manifest["title"], tier=upload.manifest["tier"], names=upload.manifest["names"],
            image_ids=upload.manifest["image_ids"], hashes=upload.manifest["hashes"],
            excluded=upload.manifest["excluded"],
        ) if upload else None,
        tier_override=batch.tier_override,
        recovery_attempt_id=attempt.id if attempt and batch.status in (pub.NEEDS_CHECK, pub.FAILED) else None,
        image_ids=[m.image_id for m in sorted(batch.members, key=lambda m: m.position)],
        post_url=batch.post_url,
        last_error_code=batch.last_error_code,
        last_error_hint=pub.error_hint(batch.last_error_code),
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
    pub.expire_stale_claims(db)
    now = datetime.now(pub.TAIPEI).replace(tzinfo=None)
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
    attempts = pub.latest_batch_attempts(db, [b.id for b in batches])
    posted_today = pub.day_blocked(db, now)
    run_day = now.date() + timedelta(days=1) if posted_today else now.date()
    return StateOut(
        folders_enabled=pub.folders_enabled(),
        folder_error=settings.folder_error,
        settings=_settings_out(settings),
        pool=pool,
        batches=[_batch_out(db, b, settings, attempts) for b in batches],
        next_run=NextRun(time=f"{run_day.isoformat()}T{settings.publish_time}", batch_id=head.id if head else None),
    )


def _selection(db: Session, image_ids: list[int], scope: SelectionScope | None = None) -> dict[int, str]:
    """Check the selected originals under the same SQLite writer as the ensuing change."""
    if not image_ids or (not scope and not pub.folders_enabled()):
        return {}
    pub._reserve(db)
    captured = {}
    for state in pub.publish_state_for(db, image_ids).values():
        batch_id = state["batch_id"]
        if state.get("captured_at") and batch_id is not None:
            captured[batch_id] = state["captured_at"]
        if scope:
            if state["published"]:
                status = "published"
            elif batch_id is not None:
                status = "batched"
            else:
                status = "approved" if state["approved"] else "unapproved"
            if scope.publish_status != status or (scope.batch_id is not None and scope.batch_id != batch_id):
                raise pub.PublishingError("selection_changed", "Refresh Gallery and select the matching images again.")
    return captured


def _approval_result(db: Session, ids: list[int], captured: dict[int, str], batch=None):
    output = ApprovalsOut(image_ids=ids)
    if batch is not None:
        output.batch = _batch_out(db, batch)
    if captured:
        output.captured_batches = captured
    if pub.folders_enabled() and (error := pub.get_settings(db).folder_error):
        output.folder_error = error
    return output


@router.post("/approvals", response_model=ApprovalsOut, response_model_exclude_unset=True)
def approve(body: ApprovalsIn, db: Session = Depends(tx_db)):
    captured = _selection(db, body.image_ids, body.expected_scope)
    if body.batch_id is None and body.new_batch_name is None:
        return _approval_result(db, pub.approve_images(db, body.image_ids, body.via), captured)
    ids, batch = pub.approve_into_draft(db, body.image_ids, body.via,
                                        batch_id=body.batch_id, new_batch_name=body.new_batch_name)
    return _approval_result(db, ids, captured, batch)


@router.post("/approvals/withdraw", response_model=ApprovalsOut, response_model_exclude_unset=True)
def withdraw_many(body: SelectionIn, db: Session = Depends(tx_db)):
    captured = _selection(db, body.image_ids, body.expected_scope)
    return _approval_result(db, pub.withdraw_approvals(db, body.image_ids), captured)


@router.delete("/approvals/{image_id}", status_code=204)
def withdraw(image_id: int, db: Session = Depends(tx_db)):
    pub.withdraw_approval(db, image_id)
    return Response(status_code=204)


@router.post("/batches", response_model=BatchOut)
def create_batch(body: BatchCreate, db: Session = Depends(tx_db)):
    captured = _selection(db, body.image_ids)
    batch = pub.create_batch(db, name=body.name, image_ids=body.image_ids)
    return _batch_out(db, batch, captured=captured)


@router.patch("/batches/{batch_id}", response_model=BatchOut)
def patch_batch(batch_id: int, body: BatchPatch, db: Session = Depends(tx_db)):
    fields = body.model_dump(exclude_unset=True)
    return _batch_out(db, pub.update_batch(db, batch_id, **fields))


@router.post("/batches/{batch_id}/images", response_model=BatchOut)
def append_images(batch_id: int, body: ImageIdsIn, db: Session = Depends(tx_db)):
    captured = _selection(db, body.image_ids)
    batch = pub.append_to_batch(db, batch_id, body.image_ids)
    return _batch_out(db, batch, captured=captured)


@router.put("/batches/{batch_id}/images", response_model=BatchOut)
def set_images(batch_id: int, body: BatchImagesIn, db: Session = Depends(tx_db)):
    captured = _selection(db, body.image_ids)
    batch = pub.set_batch_images(db, batch_id, **body.model_dump())
    return _batch_out(db, batch, captured=captured)


@router.post("/batches/{batch_id}/ready", response_model=BatchOut)
def ready(batch_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.mark_ready(db, batch_id))


@router.post("/batches/{batch_id}/draft", response_model=BatchOut)
def draft(batch_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.mark_draft(db, batch_id))


@router.post("/batches/{batch_id}/retry", response_model=BatchOut)
def retry(batch_id: int, body: RetryIn | None = None, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.retry_batch(db, batch_id, body.expected_attempt_id if body else None))


@router.post("/batches/{batch_id}/resolve", response_model=BatchOut)
def resolve(batch_id: int, body: ResolveIn, db: Session = Depends(tx_db)):
    return _batch_out(
        db, pub.resolve_needs_check(db, batch_id, **body.model_dump())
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
    settings = pub.get_settings(db)
    attempts = pub.latest_batch_attempts(db, [b.id for b in queued])
    return [_batch_out(db, b, settings, attempts) for b in queued]


@router.patch("/settings", response_model=SettingsOut)
def patch_settings(body: SettingsPatch, db: Session = Depends(tx_db)):
    return _settings_out(pub.update_settings(db, **body.model_dump(exclude_unset=True)))


@router.post("/claims", response_model=ClaimOut, dependencies=_LOCAL)
def claim(db: Session = Depends(tx_db), codex_head: int | None = Query(None, gt=0)):
    return pub.claim_next(db, codex_head=codex_head)


@router.post("/attempts/{attempt_id}/capture", response_model=ClaimOut, dependencies=_LOCAL)
def capture(attempt_id: int, body: CaptureIn, db: Session = Depends(tx_db)):
    return pub.capture_attempt(db, attempt_id, **body.model_dump())


@router.get("/attempts/{attempt_id}/capture", response_model=ClaimOut, dependencies=_LOCAL)
def active_capture(attempt_id: int, response: Response, db: Session = Depends(tx_db)):
    response.headers["Cache-Control"] = "private, no-store"
    return pub.active_capture(db, attempt_id)


@router.post("/attempts/{attempt_id}/draft", status_code=204, dependencies=_LOCAL)
def bind_draft(attempt_id: int, body: DraftIn, db: Session = Depends(tx_db)):
    pub.bind_draft(db, attempt_id, body.draft_url)
    return Response(status_code=204)


@router.post("/attempts/{attempt_id}/archive", response_model=BatchOut, dependencies=_LOCAL)
def retry_archive(attempt_id: int, db: Session = Depends(tx_db)):
    return _batch_out(db, pub.retry_archive(db, attempt_id))


@router.post("/attempts/{attempt_id}/report", response_model=BatchOut, dependencies=_LOCAL)
def report(attempt_id: int, body: ReportIn, db: Session = Depends(tx_db)):
    batch = pub.report_attempt(
        db,
        attempt_id,
        body.outcome,
        post_url=body.post_url,
        error_code=body.error_code,
        draft_url=body.draft_url,
        published_at=body.published_at,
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


def _attempt_out(db: Session, a) -> NotificationOut:
    upload = db.get(PublishUpload, a.id) if a.folder_mode else None
    return NotificationOut(
        claimed_title=a.claimed_title,
        captured_at=upload.captured_at.replace(tzinfo=pub.TAIPEI) if upload else None,
        upload_count=len(upload.manifest["files"]) if upload else None,
        archive_pending=bool(upload and upload.confirmed and not upload.archived),
        attempt_id=a.id,
        batch_id=a.batch_id,
        claimed_tier=a.claimed_tier,
        outcome=a.outcome,
        error_code=a.error_code,
        error_hint=pub.error_hint(a.error_code),
        post_url=a.post_url,
        draft_url=a.draft_url,
        started_at=a.started_at.replace(tzinfo=pub.TAIPEI),
        finished_at=a.finished_at.replace(tzinfo=pub.TAIPEI) if a.finished_at else None,
        published_at=a.published_at.replace(tzinfo=pub.TAIPEI) if a.published_at else None,
        resolved_published=a.resolved_published,
    )


@router.get("/notifications", response_model=list[NotificationOut])
def notifications(db: Session = Depends(tx_db)):
    pub.expire_stale_claims(db)
    return [_attempt_out(db, a) for a in pub.pending_notifications(db)]


@router.get("/attempts", response_model=list[NotificationOut])
def attempts(limit: int = Query(50, ge=1, le=100), db: Session = Depends(tx_db)):
    return [_attempt_out(db, a) for a in pub.recent_attempts(db, limit)]


@router.post("/notifications/{attempt_id}/ack", status_code=204)
def ack(attempt_id: int, db: Session = Depends(tx_db)):
    pub.ack_notification(db, attempt_id)
    return Response(status_code=204)
