"""Workbench series previews, idempotent admission and durable progress."""
from __future__ import annotations

import hashlib
import json
import secrets
from collections import Counter
from functools import lru_cache
from pathlib import Path
from typing import TYPE_CHECKING, Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictFloat, StrictInt, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session, load_only

from app.api.gallery import _artifact_local_path, _artifact_url
from app.api import prompt_recipes
from app.api.prompt_recipes import RecipeRepository, RecipeRoute
from app.db.database import get_db
from app.db.models import GeneratedArtifact
from app.db.series import DiscordSeries, SeriesAttempt, SeriesItem, SeriesRun
from app.schemas.prompt_recipes import FixedSeed, ImageRecipe, RecipeId, RecipeSampling, RecipeSelection
from app.services.prompt_recipes import RecipeError, render_recipe_lane
from app.services.series_binding import prepare
from app.services.series_prompts import compose_series_image
from app.services.series_selection import MAX_SERIES_IMAGES, EntryId, Selection, select_entries, validated_entries

if TYPE_CHECKING:
    from app.api.series_discord import DiscordInput

router = APIRouter(prefix="/api/series", tags=["Series"], route_class=RecipeRoute)
RUN_HISTORY_PAGE_SIZE = 50


class SamplingOverrides(BaseModel):
    """Only the sampling fields may change, and only in the frozen run."""
    model_config = ConfigDict(extra="forbid")
    seed_policy: Literal["random", "fixed"] = "random"
    seed: FixedSeed | None = None
    sampler_name: str | None = None
    scheduler: str | None = None
    steps: StrictInt | None = None
    cfg: StrictFloat | None = None
    denoise: StrictFloat | None = None
    width: StrictInt | None = None
    height: StrictInt | None = None

    def resolve(self, original: RecipeSampling) -> RecipeSampling:
        values = original.model_dump() | self.model_dump(exclude_none=True)
        if self.seed_policy == "random":
            if self.seed is not None:
                raise RecipeError("recipe_invalid_seed")
            values["seed"] = None
        elif values["seed"] is None:
            raise RecipeError("recipe_invalid_seed")
        try:
            return RecipeSampling.model_validate(values)
        except ValidationError:
            raise RecipeError("recipe_invalid", hint="請確認本次取樣設定與尺寸範圍。") from None


class SeriesSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    recipe_id: RecipeId
    selection: Selection | None
    images_per_group: StrictInt = Field(default=1, ge=1, le=MAX_SERIES_IMAGES)

    def group_count(self) -> int:
        count = self.selection.count if self.selection else 1
        if count * self.images_per_group > MAX_SERIES_IMAGES:
            raise _error("series_image_limit", f"每個系列最多 {MAX_SERIES_IMAGES} 張。", "請減少組合數或每組張數。", 422)
        return count


class PreviewRequest(SeriesSettings):
    subject: str = Field(min_length=1, max_length=32768)
    overrides: SamplingOverrides = Field(default_factory=SamplingOverrides)


class SelectedEntry(BaseModel):
    id: EntryId | None
    revision: StrictInt | None
    a: str
    b: str
    c: str
    d: str
    e: str
    source_row: int | None
    positive_prompt: str


class Preview(PreviewRequest):
    revision: int
    etag: str
    matching: int
    issues: list[str]
    items: list[SelectedEntry] = Field(max_length=MAX_SERIES_IMAGES)
    negative_prompt: str
    template: str
    sampling: RecipeSampling
    original_sampling: RecipeSampling | None = None  # Older pending requests may still be replayed.
    resource_selection: RecipeSelection
    digest: str = ""


class StartRequest(BaseModel):
    request_key: str = Field(min_length=1, max_length=128, pattern=r"^[a-zA-Z0-9_-]+$")
    preview: Preview


def _digest(value) -> str:
    data = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def _error(code, message, hint, status=409):
    return HTTPException(status, {"code": code, "message": message, "hint": hint})


def _stale():
    return _error("series_preview_stale", "選取內容或配方已變更。", "重新預覽後再按生成。")


def _render(body: PreviewRequest, stored, rows, matching, issues) -> Preview:
    recipe = stored.model
    if not isinstance(recipe, ImageRecipe) or recipe.archived:
        raise RecipeError("recipe_archived" if recipe.archived else "recipe_incomplete")
    sampling = body.overrides.resolve(recipe.sampling)
    items = []
    if body.selection is None:
        image = compose_series_image(recipe, body.subject, None)
        items.append(SelectedEntry(
            id=None, revision=None, a="", b="", c="", d="", e="", source_row=None,
            positive_prompt=render_recipe_lane(image.positive),
        ))
    for row in rows:
        image = compose_series_image(recipe, body.subject, row["e"])
        items.append(SelectedEntry(**row, positive_prompt=render_recipe_lane(image.positive)))
    result = Preview(
        recipe_id=recipe.id, subject=body.subject, selection=body.selection,
        images_per_group=body.images_per_group, overrides=body.overrides,
        revision=recipe.revision, etag=stored.etag, matching=matching, issues=issues, items=items,
        negative_prompt=render_recipe_lane(recipe.negative), template=recipe.template,
        original_sampling=recipe.sampling, sampling=sampling, resource_selection=recipe.resource_selection,
    )
    result.digest = _digest(result.model_dump(mode="json", exclude={"digest", "matching"}))
    return result


@router.post("/preview")
def preview(body: PreviewRequest, store: RecipeRepository, db: Session = Depends(get_db)) -> Preview:
    return render_selection(body, store.read(body.recipe_id), db)


def render_selection(body: PreviewRequest, stored, db) -> Preview:
    body.group_count()
    if body.selection is None:
        return _render(body, stored, [], 0, [])
    selected = select_entries(db, body.selection)
    return _render(body, stored, selected["items"], selected["matching"], selected["issues"])


def _replay(db, key, request_hash):
    existing = db.scalar(select(SeriesRun).where(SeriesRun.request_key == key))
    if existing and existing.request_hash != request_hash:
        raise _error("series_request_conflict", "此請求識別碼已用於其他內容。", "重新預覽後建立新的系列。")
    return existing


def _check_rows(db, view):
    if len(view.items) != view.group_count() or view.issues:
        raise _error("series_incomplete", "預覽尚未湊齊指定組合數。", "請調整組合數或篩選條件。")
    if view.selection is None:
        return []
    if any(item.id is None for item in view.items):
        raise _stale()
    try:
        rows = validated_entries(db, view.selection, [item.id for item in view.items])
    except HTTPException:
        raise _stale() from None
    if [(r["id"], r["revision"]) for r in rows] != [(i.id, i.revision) for i in view.items]:
        raise _stale()
    return rows


@router.post("/start")
def start(body: StartRequest, store: RecipeRepository, db: Session = Depends(get_db)):
    return _describe(db, admit(body, store, db))


def admit(body: StartRequest, store, db, *, origin: DiscordInput | None = None, scope: str = ""):
    """Commit the frozen images and, for the bot, their delivery destination atomically."""
    view = body.preview
    # Keep the exact fingerprint for a lost response from the previous release.
    new_fields = {"overrides", "images_per_group", "original_sampling"}
    legacy = not new_fields.intersection(view.model_fields_set)
    fingerprint = _digest(view.model_dump(mode="json", exclude=new_fields if legacy else set()))
    key = body.request_key
    if origin is not None:
        # A period is outside the public Workbench key alphabet.
        key = "discord." + _digest([scope, key])
        fingerprint = _digest([fingerprint, origin.model_dump(mode="json")])
    existing = _replay(db, key, fingerprint)
    if existing:
        return existing
    if legacy:
        raise _stale()
    try:
        stored = store.read(view.recipe_id)
    except RecipeError as exc:
        if exc.detail["code"] == "recipe_not_found":
            raise _stale() from None
        raise
    if stored.etag != view.etag or stored.model.revision != view.revision:
        raise _stale()
    if origin is not None:
        origin.check(db, scope, stored.model, view)
    rows = _check_rows(db, view)
    current = _render(view, stored, rows, view.matching, [])
    if current != view:
        raise _stale()
    style = stored.model.model_copy(update={"sampling": current.sampling})
    first = compose_series_image(style, view.subject, rows[0]["e"] if rows else None)
    _, binding = prepare(first, db, inventory=prompt_recipes._shared_style_inventory() if origin is not None else None)
    db.rollback()  # End the read snapshot before taking the writer locks.
    with store.locked_read(view.recipe_id) as locked:
        db.execute(text("BEGIN IMMEDIATE"))
        run = _replay(db, key, fingerprint)
        if not run:
            if locked.etag != stored.etag or locked.model.revision != style.revision:
                raise _stale()
            _check_rows(db, view)
            if origin is not None:
                origin.check(db, scope, locked.model, view)
            run = SeriesRun(
                request_key=key, request_hash=fingerprint,
                subject=view.subject, recipe_id=style.id, recipe=style.model_dump(mode="json"),
                binding=binding,
            )
            db.add(run)
            db.flush()
            if origin is not None:
                db.add(DiscordSeries(run_id=run.id, scope=scope,
                                     settings=origin.model_dump(mode="json", exclude={"subject"})))
            total = len(current.items) * current.images_per_group
            if style.sampling.seed_policy == "fixed":
                seeds = [style.sampling.seed] * total
            else:
                seeds = secrets.SystemRandom().sample(range(2**63 - 1), total)
            for pos, seed in enumerate(seeds):
                entry = current.items[pos // current.images_per_group]
                db.add(SeriesItem(
                    run_id=run.id, position=pos, entry=entry.model_dump(mode="json"),
                    seed=str(seed),
                ))
        db.commit()
    return run


def _find(db, run_id):
    run = db.get(SeriesRun, run_id)
    if run is None:
        raise _error("series_not_found", "找不到此系列。", "請重新整理系列列表。", 404)
    return run


# Keep a full history page hot even when Discord polls another page concurrently.
@lru_cache(maxsize=2 * RUN_HISTORY_PAGE_SIZE * MAX_SERIES_IMAGES)
def _original_digest(path, identity):
    # Polling shouldn't reread each PNG when its file identity hasn't changed.
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def _verified_url(row, record):
    relative = f"series/{row.job_id}.png"
    if record.gallery_path != relative or record.artifact_job != row.job_id:
        return None
    try:
        path = Path(_artifact_local_path(relative))
        stat = path.stat()
        if path.is_file() and _original_digest(path, (stat.st_ino, stat.st_size, stat.st_mtime_ns)) == record.png_sha256:
            return _artifact_url(relative)
    except OSError:
        pass
    return None


def _rows(db, run_ids, *, detail):
    stmt = (
        select(SeriesItem, SeriesAttempt.image_id, SeriesAttempt.artifact_id, SeriesAttempt.png_sha256,
               GeneratedArtifact.gallery_path, GeneratedArtifact.job_id.label("artifact_job"))
        .outerjoin(SeriesAttempt, SeriesAttempt.job_id == SeriesItem.job_id)
        .outerjoin(GeneratedArtifact, GeneratedArtifact.id == SeriesAttempt.artifact_id)
        .where(SeriesItem.run_id.in_(run_ids)).order_by(SeriesItem.run_id, SeriesItem.position)
    )
    if not detail:
        stmt = stmt.options(load_only(SeriesItem.run_id, SeriesItem.job_id, SeriesItem.status, SeriesItem.error))
    return db.execute(stmt)


def _describe(db, run, *, summary_rows=None, include_checksums=False):
    detail = summary_rows is None
    counts = Counter()
    items = []
    for record in _rows(db, [run.id], detail=True) if detail else summary_rows:
        row = record.SeriesItem
        state, error, url = row.status, row.error, None
        if state == "completed":
            url = _verified_url(row, record)
            if not url:
                state, error = "needs_review", "已完成的原圖遺失或與紀錄不符，請核對 Gallery。"
        counts[state] += 1
        if detail:
            items.append(dict(
                position=row.position, entry=row.entry, seed=row.seed, status=state, error=error,
                job_id=row.job_id, image_id=record.image_id,
                artifact_id=record.artifact_id, original_url=url,
            ))
            if include_checksums:
                items[-1]["png_sha256"] = record.png_sha256 if url else None
    result = progress(run, counts)
    if detail:
        style = ImageRecipe.model_validate(run.recipe)
        # Each selected ID occurs in exactly one group, including the lone subject-only group.
        copies = sum(item["entry"]["id"] == items[0]["entry"]["id"] for item in items)
        result.update(items=items, images_per_group=copies, sampling=style.sampling,
                      negative_prompt=render_recipe_lane(style.negative))
    return result


def progress(run, counts):
    outstanding = counts["pending"] + counts["queued"] + counts["running"]
    if not outstanding:
        state = "partial" if counts["failed"] + counts["needs_review"] else "completed"
    elif run.paused:
        state = "paused"
    else:
        state = "running" if counts["running"] or counts["completed"] else "queued"
    return dict(
        id=run.id, subject=run.subject, recipe_id=run.recipe_id, status=state,
        total=sum(counts.values()), completed=counts["completed"], failed=counts["failed"],
        needs_review=counts["needs_review"], outstanding=outstanding, error=run.error,
    )


@router.get("/runs")
def runs(offset: int = 0, db: Session = Depends(get_db)):
    return {"items": summaries(db, select(SeriesRun), max(offset, 0), RUN_HISTORY_PAGE_SIZE)}


def summaries(db, query, offset: int, limit: int):
    query = query.options(load_only(
        SeriesRun.subject, SeriesRun.recipe_id, SeriesRun.paused, SeriesRun.error
    )).order_by(SeriesRun.id.desc()).offset(offset).limit(limit)
    page = list(db.scalars(query))
    rows = {run.id: [] for run in page}
    for record in _rows(db, list(rows), detail=False):
        rows[record.SeriesItem.run_id].append(record)
    return [_describe(db, run, summary_rows=rows[run.id]) for run in page]


@router.get("/runs/{run_id}")
def detail(run_id: int, db: Session = Depends(get_db)):
    return _describe(db, _find(db, run_id))


def _pause(db, run_id, paused):
    db.execute(text("BEGIN IMMEDIATE"))
    run = _find(db, run_id)
    run.paused = paused
    if not paused:
        run.error = None
    db.commit()
    return _describe(db, run)


@router.post("/runs/{run_id}/pause")
def pause(run_id: int, db: Session = Depends(get_db)):
    return _pause(db, run_id, True)


@router.post("/runs/{run_id}/resume")
def resume(run_id: int, db: Session = Depends(get_db)):
    return _pause(db, run_id, False)


@router.post("/runs/{run_id}/items/{position}/retry")
def retry(run_id: int, position: int, db: Session = Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    run = _find(db, run_id)
    item = db.scalar(select(SeriesItem).filter_by(run_id=run_id, position=position))
    if item is None or item.status != "failed":
        raise _error("series_retry_unsafe", "只有確定失敗的項目可以重試。", "請先檢查既有結果。")
    item.status, item.job_id, item.error = "pending", None, None
    DiscordSeries.changed(db, run_id)
    db.commit()
    return _describe(db, run)
