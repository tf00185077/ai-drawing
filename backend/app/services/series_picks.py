"""Durable, owner-scoped selections. Public numbers start at one, DB positions at zero."""
import hashlib
import json

from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.db.models import PublishBatch
from app.db.series import SeriesItem, SeriesPicks
from app.services import publishing as pub, series_picker_media as media
from app.services.series_selection import catalog_error


def _changed():
    return catalog_error("series_picker_changed", "選圖已變更。", "請從系列紀錄重新開啟選圖。")


def _unavailable():
    return catalog_error("series_picker_unavailable", "選取的圖片有異動或已分批。", "請更新系列後重新檢查。")


def _limit():
    return catalog_error("series_picker_limit", "超過發布批次張數上限。", "請調整選取或改用新草稿。")


def _draft_changed():
    return catalog_error("series_picker_draft_changed", "批次或發布設定已變更。", "請核對最新草稿。")


def _draft_info(batch, settings):
    tier = batch.tier_override or settings.default_tier
    members = [m.image_id for m in batch.members]
    # The final confirmation covers the exact title, membership, order, tier and bounds.
    data = [batch.id, batch.name, tier, members, settings.min_images, settings.max_images]
    version = hashlib.sha256(json.dumps(data).encode()).hexdigest()
    return dict(id=batch.id, name=batch.name, count=len(members), tier=tier, version=version)


def _draft(db, batch_id, version, settings):
    batch = db.get(PublishBatch, batch_id)
    if (not batch or batch.status != pub.DRAFT
            or _draft_info(batch, settings)["version"] != version):
        raise _draft_changed()
    return batch


def _candidates(db, run_id):
    images = media.eligible(db, run_id)
    states = pub.publish_state_for(db, list(images.values()))
    return {pos + 1: (image, states[image]) for pos, image in images.items()}


def state(db, scope, run_id):
    picks = db.get(SeriesPicks, (scope, run_id))
    stored = picks.picks if picks else {}
    groups = dict(available=[], published=[], batched=[], approved=[])
    for number, (image, status) in sorted(_candidates(db, run_id).items()):
        if status["batch_id"] is not None:
            groups["published" if status["published"] else "batched"].append(number)
        elif stored.get(str(number), image) == image:
            groups["available"].append(number)
            if status["approved"]:
                groups["approved"].append(number)
    settings = pub.get_settings(db)
    drafts = [_draft_info(batch, settings) for batch in db.scalars(
        select(PublishBatch).where(PublishBatch.status == pub.DRAFT)
        .options(selectinload(PublishBatch.members)).order_by(PublishBatch.id.desc())
    )]
    recent = (picks.receipt or {}).get("saved") if picks else None
    if recent and recent["batch"] and recent["batch"] not in drafts:
        recent = None
    total = db.scalar(select(func.count()).select_from(SeriesItem).filter_by(run_id=run_id))
    return dict(total=total, selected=sorted(map(int, stored)), revision=picks.revision if picks else 0,
                max_images=settings.max_images, min_images=settings.min_images, default_tier=settings.default_tier,
                drafts=drafts, last_saved=recent, **groups)


def _selection(db, scope, run_id, revision):
    current = db.get(SeriesPicks, (scope, run_id))
    if (current.revision if current else 0) != revision:
        raise _changed()
    return current


def replace(db, scope, run_id, body):
    picks = _selection(db, scope, run_id, body.revision)
    if picks is None:
        picks = SeriesPicks(scope=scope, run_id=run_id, revision=0, picks={})
        db.add(picks)
    requested = sorted(set(body.numbers))
    if len(requested) > pub.get_settings(db).max_images and not set(requested) < set(map(int, picks.picks)):
        raise _limit()
    candidates = _candidates(db, run_id)
    updated = {}
    for number in requested:
        key = str(number)
        # Keep existing identity until explicitly deselected. Never swap in a replacement.
        if key in picks.picks:
            updated[key] = picks.picks[key]
        elif number in candidates and candidates[number][1]["batch_id"] is None:
            updated[key] = candidates[number][0]
        else:
            raise _unavailable()
    picks.revision += 1
    picks.picks, picks.receipt = updated, None
    db.flush()
    return state(db, scope, run_id)


def save(db, scope, run_id, body):
    picks = _selection(db, scope, run_id, body.revision)
    if picks is None or not picks.picks:
        raise _changed()
    settings = pub.get_settings(db)
    numbers = sorted(map(int, picks.picks))
    candidates = _candidates(db, run_id)
    ids = []
    for number in numbers:
        image, status = candidates.get(number, (None, None))
        if image != picks.picks[str(number)] or status["batch_id"] is not None:
            raise _unavailable()
        ids.append(image)
    existing = _draft(db, body.batch_id, body.batch_version, settings) if body.batch_id else None
    if len(ids) + (len(existing.members) if existing else 0) > settings.max_images:
        raise _limit()
    media.verify(db, run_id, [n - 1 for n in numbers])
    batch = None
    if existing or body.new_batch_name:
        _, batch = pub.approve_in_transaction(db, ids, "discord", batch_id=body.batch_id,
                                               new_batch_name=body.new_batch_name)
    else:
        pub.approve_pool_in_transaction(db, ids, "discord")
    selected = picks.picks
    picks.picks = {}
    picks.revision += 1
    saved = dict(revision=picks.revision, count=len(ids), min_images=settings.min_images,
                 max_images=settings.max_images, batch=_draft_info(batch, settings) if batch else None)
    picks.receipt = {"saved": saved, "selected": selected}
    return saved


def enqueue(db, scope, run_id, body):
    picks = _selection(db, scope, run_id, body.revision)
    saved = (picks.receipt or {}).get("saved", {}).get("batch") if picks else None
    if not saved or saved["id"] != body.batch_id:
        raise _changed()
    current = _draft(db, body.batch_id, saved["version"], pub.get_settings(db))
    selected = picks.receipt["selected"]
    eligible = media.eligible(db, run_id)
    if any(eligible.get(int(n) - 1) != image for n, image in selected.items()):
        raise _unavailable()
    media.verify(db, run_id, [int(n) - 1 for n in selected])
    if not pub.folders_enabled(db):
        pub.resolve_files(db, current)
    batch = pub.ready_in_transaction(db, body.batch_id)
    picks.receipt = None
    picks.revision += 1
    return {"position": batch.queue_position}
