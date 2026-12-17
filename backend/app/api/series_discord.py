"""Authenticated bridge for the owner-only Discord series controls."""
import re
import secrets
from collections import Counter
from typing import Annotated

from fastapi import APIRouter, Depends, Header, Path, Query
from pydantic import Field, StrictInt
from sqlalchemy import func, or_, select, text
from sqlalchemy.orm import Session

from app.api import series
from app.api.prompt_recipes import RecipeRepository, RecipeRoute, list_recipes
from app.api.series_catalog import catalog
from app.api.series_presets import check_style, describe, get_preset
from app.config import get_settings
from app.db.database import get_db
from app.db.series import DiscordSeries, SeriesItem, SeriesPreset, SeriesRun
from app.services.prompt_recipes import RecipeError
from app.services.series_selection import EntryId, Selection, pair_counts, validated_entries

router = APIRouter(prefix="/api/series/discord", tags=["Series"], route_class=RecipeRoute)


def _scope(authorization: str = Header(""), x_series_scope: str = Header("")) -> str:
    secret = get_settings().discord_series_token
    if (not secret or not secret.get_secret_value()
            or not secrets.compare_digest(authorization.encode(), ("Bearer " + secret.get_secret_value()).encode())
            or not re.fullmatch(r"[1-9][0-9]{0,19}(:[1-9][0-9]{0,19}){2}", x_series_scope)):
        raise series._error("series_forbidden", "無法存取 Discord 系列。", "請檢查 Bot 與後端的系列設定。", 403)
    return x_series_scope


Scope = Annotated[str, Depends(_scope)]
RunId = Annotated[int, Path(ge=1, lt=2**63)]


def _owned(db, scope, run_id):
    row = db.scalar(select(DiscordSeries).filter_by(run_id=run_id, scope=scope))
    if row is None:
        raise series._error("series_not_found", "找不到此系列。", "請從本頻道的系列紀錄選擇。", 404)
    return row


class DiscordInput(series.SeriesSettings):
    expected_revision: StrictInt = Field(ge=1)
    subject: str = Field(min_length=1, max_length=4000)
    preset_id: EntryId | None = None
    preset_revision: EntryId | None = None
    reuse_run_id: EntryId | None = None

    def _check_mode(self):
        spec = self.selection
        if spec is None:
            return
        actions, outfits = bool(spec.actions), bool(spec.outfits)
        mode = (spec.action_mode, spec.outfit_mode, actions, outfits)
        quick = len(spec.actions) <= 1 and len(spec.outfits) <= 1 and mode in {
            ("open", "open", False, False), ("fixed", "vary", True, False),
            ("vary", "fixed", False, True),
        }
        if spec.manual or spec.locked or spec.b or spec.d or not (quick or spec.pairing):
            raise series._error("series_mode_invalid", "請選擇快速模式或已分享的方案。", "重新開啟 /series。", 422)

    def check(self, db, scope, recipe, view=None):
        self.group_count()
        check_style(recipe, shared=True)
        if self.expected_revision != recipe.revision or recipe.id != self.recipe_id:
            raise RecipeError("recipe_revision_conflict")
        if self.preset_id is not None:
            preset = get_preset(db, self.preset_id, self.preset_revision)
            # The preset fixes the selection. Images per group can vary for this run.
            if (not preset.discord_enabled or preset.recipe_id != self.recipe_id
                    or preset.selection != (self.selection.model_dump(mode="json") if self.selection else None)):
                raise series._error("series_preset_stale", "方案無法使用或已變更。", "請重新選擇方案。")
        else:
            if self.preset_revision is not None:
                raise series._stale()
            self._check_mode()
        if view is not None and (view.subject != self.subject or view.recipe_id != self.recipe_id
                                 or view.selection != self.selection or view.images_per_group != self.images_per_group
                                 or view.overrides != series.SamplingOverrides()):
            raise series._stale()
        if self.reuse_run_id is None:
            return None
        old = _owned(db, scope, self.reuse_run_id)
        # Change only the subject and seeds. Never silently use a newer catalog entry.
        expected = self.model_dump(mode="json", exclude={"subject", "reuse_run_id"})
        if any(old.settings.get(k) != v for k, v in expected.items()):
            raise series._stale()
        if self.selection is None:
            return None
        entries = list(db.scalars(select(SeriesItem.entry).where(
            SeriesItem.run_id == old.run_id).order_by(SeriesItem.position)))[::self.images_per_group]
        if view is not None and [(i.id, i.revision) for i in view.items] != [
                (e["id"], e["revision"]) for e in entries]:
            raise series._stale()
        return entries


class DiscordStart(series.StartRequest):
    input: DiscordInput


@router.get("/options")
def options(scope: Scope, store: RecipeRepository, db: Session = Depends(get_db)):
    styles = list_recipes(store, shared_styles=True, db=db).items
    allowed = {s.id for s in styles}
    presets = db.scalars(select(SeriesPreset).where(SeriesPreset.discord_enabled.is_(True)).order_by(SeriesPreset.id))
    last = db.scalar(select(DiscordSeries).where(DiscordSeries.scope == scope)
                     .order_by(DiscordSeries.run_id.desc()).limit(1))
    catalog_info = catalog(db)
    return {
        "styles": [dict(id=s.id, title=s.title, revision=s.revision) for s in styles],
        "presets": [describe(p) for p in presets if p.recipe_id in allowed],
        "labels": {key: catalog_info["labels"][key] for key in ("a", "c")},
        "max_series_images": catalog_info["max_series_images"],
        "supports_group_counts": True,
        "supports_cross_pairs": catalog_info["supports_cross_pairs"],
        "last_input": last.settings if last and last.settings["recipe_id"] in allowed else None,
    }


@router.post("/pairs")
def pairs(body: Selection, scope: Scope, db: Session = Depends(get_db)):
    if body.b or body.d or body.locked:
        raise series._error("series_mode_invalid", "快速配對僅支援動作和服裝。", "其他條件請使用方案。", 422)
    return pair_counts(db, body)


@router.post("/preview")
def preview(body: DiscordInput, scope: Scope, store: RecipeRepository, db: Session = Depends(get_db)):
    stored = store.read(body.recipe_id)
    entries = body.check(db, scope, stored.model)
    request = series.PreviewRequest(recipe_id=body.recipe_id, subject=body.subject,
                                    selection=body.selection, images_per_group=body.images_per_group)
    if entries is not None:
        rows = validated_entries(db, body.selection, [e["id"] for e in entries])
        if any(row["revision"] != old["revision"] for row, old in zip(rows, entries, strict=True)):
            raise series._stale()
        result = series._render(request, stored, rows, len(rows), [])
    else:
        result = series.render_selection(request, stored, db)
    return {**result.model_dump(mode="json"), "input": body.model_dump(mode="json")}


def _detail(db, source):
    run = db.get(SeriesRun, source.run_id)
    result = series._describe(db, run, include_checksums=True)
    result["input"] = {**source.settings, "subject": run.subject}
    result["notification_revision"] = source.notification_revision
    return result


@router.post("/start")
def start(body: DiscordStart, scope: Scope, store: RecipeRepository, db: Session = Depends(get_db)):
    run = series.admit(body, store, db, origin=body.input, scope=scope)
    return _detail(db, _owned(db, scope, run.id))


def visible_runs(scope, *, include_workbench=True):
    # A Workbench run has no Discord owner. Visibility grants private review only.
    access = DiscordSeries.scope == scope
    if include_workbench:
        access = or_(access, DiscordSeries.run_id.is_(None))
    return select(
        SeriesRun.id, SeriesRun.subject, SeriesRun.recipe_id, SeriesRun.paused, SeriesRun.error,
        DiscordSeries.run_id.label("discord_id"),
    ).outerjoin(DiscordSeries).where(access)


def _progress(db, query):
    # This path never opens originals, even to calculate status or verify digests.
    runs = db.execute(query).all()
    counts = {r.id: Counter() for r in runs}
    for run_id, status, count in db.execute(
        select(SeriesItem.run_id, SeriesItem.status, func.count()).where(SeriesItem.run_id.in_(list(counts)))
        .group_by(SeriesItem.run_id, SeriesItem.status)
    ):
        counts[run_id][status] = count
    return [dict(series.progress(r, counts[r.id]), origin="discord" if r.discord_id else "workbench")
            for r in runs]


@router.get("/runs")
def history(scope: Scope, offset: int = Query(0, ge=0, lt=2**63), include_workbench: bool = False,
            db: Session = Depends(get_db)):
    query = visible_runs(scope, include_workbench=include_workbench)
    return {"items": _progress(db, query.order_by(SeriesRun.id.desc()).offset(offset).limit(10))}


@router.get("/runs/{run_id}/summary")
def summary(run_id: RunId, scope: Scope, db: Session = Depends(get_db)):
    rows = _progress(db, visible_runs(scope).where(SeriesRun.id == run_id))
    if not rows:
        raise series._error("series_not_found", "找不到此系列。", "請從本頻道的系列紀錄選擇。", 404)
    result = rows[0]
    if result["origin"] == "discord":
        result["input"] = {**_owned(db, scope, run_id).settings, "subject": result["subject"]}
    return result


@router.get("/runs/{run_id}")
def detail(run_id: RunId, scope: Scope, db: Session = Depends(get_db)):
    return _detail(db, _owned(db, scope, run_id))


@router.get("/notifications")
def notifications(scope: Scope, after: int = Query(0, ge=0, lt=2**63), db: Session = Depends(get_db)):
    stmt = select(DiscordSeries).where(DiscordSeries.scope == scope, DiscordSeries.notified.is_(False),
                                      DiscordSeries.run_id > after).order_by(DiscordSeries.run_id).limit(10)
    return {"items": [_detail(db, row) for row in db.scalars(stmt)]}


@router.post("/notifications/{run_id}/ack", status_code=204)
def acknowledge(run_id: RunId, scope: Scope, revision: int = Query(ge=1), db: Session = Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    row = _owned(db, scope, run_id)
    if row.notification_revision != revision:
        raise series._error("series_delivery_changed", "回圖項目已更新。", "請重新檢查最新結果。")
    active = db.scalar(select(SeriesItem.id).where(
        SeriesItem.run_id == run_id, SeriesItem.status.in_(("pending", "queued", "running"))))
    if active:
        raise series._error("series_in_progress", "系列仍在生成。", "完成後再確認回圖。")
    row.notified = True
    db.commit()
