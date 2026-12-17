"""Private previews and explicit publication actions for accessible series."""
from typing import Annotated

from fastapi import APIRouter, Depends, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr, model_validator
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.api.series_discord import RunId, Scope, visible_runs
from app.db.database import get_db
from app.db.series import SeriesRun
from app.services import publishing, series_picker_media as media, series_picks
from app.services.series_selection import MAX_SERIES_IMAGES, EntryId, catalog_error

router = APIRouter(prefix="/api/series/discord/runs/{run_id}/picker", tags=["Series"])
Number = Annotated[StrictInt, Field(ge=1, le=MAX_SERIES_IMAGES)]
_PRIVATE = {"Cache-Control": "private, no-store"}


class Page(BaseModel):
    model_config = ConfigDict(extra="forbid")
    numbers: list[Number] = Field(min_length=1, max_length=9)


class Change(BaseModel):
    model_config = ConfigDict(extra="forbid")
    revision: StrictInt = Field(ge=0)


class Picks(Change):
    numbers: list[Number] = Field(max_length=MAX_SERIES_IMAGES)


class Destination(Change):
    batch_id: EntryId | None = None
    batch_version: StrictStr | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    new_batch_name: StrictStr | None = Field(default=None, min_length=1, max_length=256)

    @model_validator(mode="after")
    def check_target(self):
        if (self.batch_id is None) != (self.batch_version is None):
            raise ValueError("An existing draft requires its version.")
        if self.new_batch_name is not None and (self.batch_id or not self.new_batch_name.strip()):
            raise ValueError("Choose a single destination and a nonempty draft name.")
        return self


class Enqueue(Change):
    batch_id: EntryId


def _readable(db, scope, run_id):
    if db.execute(visible_runs(scope).where(SeriesRun.id == run_id)).first() is None:
        raise catalog_error("series_not_found", "找不到此系列。", "請從本頻道的系列紀錄選擇。", 404)


def _write(db, scope, run_id, action, body):
    # Validate the picker revision, draft and approval in the same writer transaction.
    db.execute(text("BEGIN IMMEDIATE"))
    try:
        _readable(db, scope, run_id)
        if action is series_picks.save:
            publishing.initialize_folders(db)
        result = action(db, scope, run_id, body)
        db.commit()
        if action is series_picks.save:
            publishing.sync_folders(db)
        return result
    except publishing.PublishingError as exc:
        db.rollback()
        raise catalog_error(exc.code, "無法完成發布操作。", exc.hint) from exc
    except Exception:
        db.rollback()
        raise


@router.get("")
def picker(run_id: RunId, scope: Scope, db: Session = Depends(get_db)):
    _readable(db, scope, run_id)
    return series_picks.state(db, scope, run_id)


@router.post("/sheet")
def sheet(run_id: RunId, scope: Scope, body: Page, db: Session = Depends(get_db)):
    _readable(db, scope, run_id)
    data = media.sheet(db, run_id, [n - 1 for n in body.numbers])
    return Response(data, media_type="image/jpeg", headers=_PRIVATE)


@router.post("/original")
def original(run_id: RunId, scope: Scope, body: Page, db: Session = Depends(get_db)):
    _readable(db, scope, run_id)
    if len(body.numbers) != 1:
        raise catalog_error("series_page_invalid", "請選擇一張原圖。", "請重新選擇。", 422)
    data = media.original(db, run_id, body.numbers[0] - 1)
    return Response(data, media_type="image/png", headers=_PRIVATE)


@router.post("")
def update(run_id: RunId, scope: Scope, body: Picks, db: Session = Depends(get_db)):
    return _write(db, scope, run_id, series_picks.replace, body)


@router.post("/save")
def save(run_id: RunId, scope: Scope, body: Destination, db: Session = Depends(get_db)):
    return _write(db, scope, run_id, series_picks.save, body)


@router.post("/queue")
def queue(run_id: RunId, scope: Scope, body: Enqueue, db: Session = Depends(get_db)):
    return _write(db, scope, run_id, series_picks.enqueue, body)
