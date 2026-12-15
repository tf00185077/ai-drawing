"""Reusable Workbench selection rules, shared with Discord only on explicit opt-in."""
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from pydantic import Field, StrictBool, StrictInt, field_validator
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.api import prompt_recipes
from app.api.prompt_recipes import RecipeRepository, RecipeRoute, _style_readiness
from app.api.series import SeriesSettings, _error
from app.db.database import get_db
from app.db.series import SeriesPreset
from app.schemas.prompt_recipes import ImageRecipe
from app.services.prompt_recipes import RecipeError
from app.services.series_selection import select_entries

router = APIRouter(prefix="/api/series/presets", tags=["Series"], route_class=RecipeRoute)
PresetId = Annotated[int, Path(ge=1, lt=2**63)]


class PresetInput(SeriesSettings):
    name: str = Field(min_length=1, max_length=60)
    discord_enabled: StrictBool = False

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value):
        if not isinstance(value, str) or not value.strip().isprintable():
            raise ValueError("Use a single line for the preset name.")
        return value.strip()


class PresetUpdate(PresetInput):
    revision: StrictInt = Field(ge=1)


def describe(row: SeriesPreset):
    return dict(id=row.id, revision=row.revision, name=row.name, recipe_id=row.recipe_id,
                selection=row.selection, images_per_group=row.images_per_group,
                discord_enabled=row.discord_enabled)


def get_preset(db, preset_id, revision):
    row = db.get(SeriesPreset, preset_id, populate_existing=True)
    if not row or row.revision != revision:
        raise _error("series_preset_stale", "方案已變更或刪除。", "請重新載入方案。")
    return row


def check_style(style, *, shared=False):
    if not isinstance(style, ImageRecipe):
        raise RecipeError("recipe_incomplete")
    if style.archived:
        raise RecipeError("recipe_archived")
    if shared and not style.shared_style:
        raise RecipeError("recipe_unshared")


def _save(body, store, db, preset_id=None):
    body.group_count()
    stored = store.read(body.recipe_id)
    check_style(stored.model, shared=body.discord_enabled)
    if body.discord_enabled:
        readiness = _style_readiness(stored.model, db, prompt_recipes._shared_style_inventory())
        if not readiness.ready:
            raise _error("series_style_unavailable", "共用風格尚未就緒。", "請確認工作流與模型資源。")
    values = body.model_dump(mode="json", exclude={"revision"})
    if body.selection is not None:
        # A preview lock holds a transient draw, never part of a reusable filter.
        values["selection"]["locked"] = {}
    db.rollback()
    with store.locked_read(body.recipe_id) as locked:
        if locked.etag != stored.etag:
            raise RecipeError("recipe_revision_conflict")
        db.execute(text("BEGIN IMMEDIATE"))
        row = get_preset(db, preset_id, body.revision) if preset_id is not None else SeriesPreset()
        conflict = db.scalar(select(SeriesPreset.id).where(SeriesPreset.name == body.name))
        if conflict is not None and conflict != preset_id:
            raise _error("series_preset_duplicate", "方案名稱已使用。", "請換一個名稱，或更新原方案。")
        if body.selection and body.selection.manual:
            selected = select_entries(db, body.selection)
            if selected["issues"]:
                raise _error("series_preset_incomplete", selected["issues"][0], "請檢查手選組合或列號。")
        for key, value in values.items():
            setattr(row, key, value)
        if preset_id is not None:
            row.revision += 1
        db.add(row)
        db.flush()
        result = describe(row)
        db.commit()
    return result


@router.get("")
def presets(db: Session = Depends(get_db)):
    return {"items": [describe(row) for row in db.scalars(select(SeriesPreset).order_by(SeriesPreset.id))]}


@router.post("", status_code=201)
def create(body: PresetInput, store: RecipeRepository, db: Session = Depends(get_db)):
    return _save(body, store, db)


@router.put("/{preset_id}")
def update(preset_id: PresetId, body: PresetUpdate, store: RecipeRepository, db: Session = Depends(get_db)):
    return _save(body, store, db, preset_id)


@router.delete("/{preset_id}", status_code=204)
def delete(preset_id: PresetId, revision: int = Query(ge=1), db: Session = Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    db.delete(get_preset(db, preset_id, revision))
    db.commit()
