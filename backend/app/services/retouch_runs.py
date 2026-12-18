"""Owner operations on durable Gallery edits and selections."""
from datetime import timezone
from uuid import uuid4

from sqlalchemy import String, case, cast, exists, select, update

from app.db.models import GeneratedImage, PublishApproval
from app.db.retouch import RetouchJob as Job, RetouchState as State
from app.services import retouch as service, retouch_render as renderer


def badge_expressions():
    # Correlate only the indexed latest version, before Gallery pagination.
    latest = select(Job.status).where(
        Job.image_id == GeneratedImage.id, Job.preview.is_(False),
        Job.status.notin_(("superseded", "canceled")),
    ).order_by(Job.created_at.desc(), Job.id.desc()).limit(1).correlate(GeneratedImage).scalar_subquery()
    status = case((latest.is_(None), "none"), (latest == "completed", "completed"),
                  (latest.in_(("failed", "uncertain")), "failed"), else_="pending")
    pinned = exists().where(State.key == "pin:" + cast(GeneratedImage.id, String))
    return status, pinned


def badges(db, ids):
    if not ids:
        return {}
    return {key: dict(status=status, pinned=pinned) for key, status, pinned in db.execute(
        select(GeneratedImage.id, *badge_expressions()).filter(GeneratedImage.id.in_(ids))
    )}


def describe(db, jobs):
    ids = {f"pin:{j.image_id}" for j in jobs if j.image_id}
    pins = {v["job_id"] for v in db.scalars(select(State.value).where(State.key.in_(ids)))}
    return [
        dict(id=j.id, run_id=j.run_id, image_id=j.image_id, status=j.status, source_hash=j.source_hash,
             settings=j.settings, preview=j.preview, pinned=j.id in pins,
             url=service.job_url(j) if j.status == "completed" else None, width=j.width,
             height=j.height, error=j.error, created_at=j.created_at.replace(tzinfo=timezone.utc), source=j.source,
             **j.provenance)
        for j in jobs
    ]


def run_info(db, run_id):
    jobs = list(db.scalars(select(Job).filter_by(run_id=run_id).order_by(Job.created_at, Job.id)))
    if not jobs or run_id.startswith("auto-"):
        raise ValueError("Open automatic jobs from the folder panel or refresh your manual run.")
    return dict(run_id=run_id, jobs=describe(db, jobs))


def accept(db, data):
    """Must run inside the same SQLite reservation as the Gallery scope check."""
    receipt_key = f"request:{data.request_id}"
    digest = service.fingerprint(data.model_dump(exclude={"selection"} if data.selection is None else None))
    receipt = db.get(State, receipt_key)
    if receipt:
        if receipt.value["digest"] != digest:
            raise ValueError("This request ID was already used for different settings.")
        return run_info(db, receipt.value["run_id"])

    from app.api.publishing import _selection
    _selection(db, data.image_ids, data.expected_scope)
    if data.pin and not data.selection:
        raise ValueError("Review the selected images before choosing publishing versions.")
    if data.selection:
        if [item.image_id for item in data.selection] != data.image_ids or data.expected_hash:
            raise ValueError("Selection changed. Reopen the batch.")
        if data.pin and any(item.pin_token != service.pin_token(db, item.image_id) for item in data.selection):
            raise ValueError("Approval or pinned version changed. Reopen the batch before publishing.")
    run_id, multiple = uuid4().hex, len(data.image_ids) > 1
    settings = renderer.normalize(data.settings)
    preset = None
    if data.preset_id:
        service.get_preset(db, data.preset_id, data.preset_revision)
        preset = dict(id=data.preset_id, revision=data.preset_revision)
    variants = [settings]
    for edge in data.extra_edges:
        variant = {**settings, "size_mode": "long", "long_edge": edge}
        if variant not in variants:
            variants.append(variant)
    if data.preview:
        db.execute(update(Job).where(Job.preview.is_(True), Job.status == "queued",
                                     Job.image_id == data.image_ids[0]).values(status="superseded"))
    service.space_for(0)
    for position, image_id in enumerate(data.image_ids):
        source = data.source
        approved = db.get(PublishApproval, image_id)
        if source == "working" and not approved:
            source = "original"
        path = service.source_path(db, image_id, source)
        prior = db.get(Job, source) if source not in ("working", "original") else None
        for index, variant in enumerate(variants):
            job = service.enqueue(
                db, path=path, image_id=image_id, settings=variant, run_id=run_id,
                source=source, priority=0 if data.preview else (20 if multiple else 10),
                preview=data.preview, root_hash=prior.root_hash if prior else None,
                crop=data.crop.model_dump() if data.crop else None, preset=preset,
                expected_hash=data.selection[position].expected_hash if data.selection else data.expected_hash,
            )
            if data.pin and index == 0 and (not multiple or approved):
                service.set_pin(db, image_id, job.id, allow_pending=True)
    service.put_state(db, receipt_key, dict(digest=digest, run_id=run_id), 0)
    return run_info(db, run_id)


def change(db, run_id, action):
    if run_id.startswith("auto-"):
        raise ValueError("Use the publishing folder controls for automatic work.")
    for job in db.scalars(select(Job).filter_by(run_id=run_id)):
        if action == "retry" and job.status == "failed":
            service.retry_job(db, job)
        elif action == "pause" and job.status == "queued":
            job.status = "paused"
        elif action == "resume" and job.status == "paused":
            job.status = "queued"
        elif action == "cancel" and job.status in ("queued", "paused"):
            # Keep an explicit delivery requirement blocked until its owner unpins it.
            job.status = "canceled"
    db.flush()
    return run_info(db, run_id)
