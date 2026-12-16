"""One-time local catalog initialization and revision-checked Workbench edits."""

import hashlib
import json
from threading import Lock
from uuid import uuid4

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, StrictInt, field_validator
from sqlalchemy import delete, func, insert, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from starlette.concurrency import run_in_threadpool

from app.db.database import get_db
from app.db.series_catalog import SeriesEntry as Entry, SeriesEntryRevision, SeriesImport
from app.services.series_selection import (
    MAX_SERIES_IMAGES, Selection, active_import, catalog_error, entry_data, pair_counts, select_entries, validated_entries,
)
from app.services.series_workbook import (
    MAX_LABEL, MAX_TEXT, MAX_UPLOAD, SHEET, WorkbookError, literal_prompt, read_catalog,
)

__all__ = ["router", "Selection", "select_entries", "validated_entries"]
router = APIRouter(prefix="/api/series/catalog", tags=["Series"])
_upload_lock = Lock()


def _current(db: Session) -> str | None:
    return db.scalar(select(SeriesImport.id).where(SeriesImport.active.is_(True)))


@router.get("")
def catalog(db: Session = Depends(get_db)):
    import_id = _current(db)
    labels = {key: [] for key in "abcd"}
    total = 0
    if import_id:
        filters = Entry.import_id == import_id, Entry.deleted.is_(False)
        total = db.scalar(select(func.count()).select_from(Entry).where(*filters))
        for key in labels:
            col = getattr(Entry, key)
            labels[key] = list(db.scalars(select(col).distinct().where(*filters, col != "").order_by(col)))
    return {"initialized": bool(import_id), "total": total, "labels": labels,
            "supports_variants": True, "supports_presets": True, "supports_cross_pairs": True,
            "max_series_images": MAX_SERIES_IMAGES}


@router.post("/pairs")
def pairs(body: Selection, db: Session = Depends(get_db)):
    return pair_counts(db, body)


def _already_initialized():
    return catalog_error("series_import_closed", "組合清單已啟用。", "請到組合管理編輯現有清單。")


def _discard(db: Session, import_id: str):
    # Acquire the writer lock before deciding whether these rows are still private.
    db.execute(text("BEGIN IMMEDIATE"))
    stage = db.get(SeriesImport, import_id)
    if stage is not None:
        if stage.active:
            raise _already_initialized()
        db.execute(delete(Entry).where(Entry.import_id == import_id))
        db.delete(stage)
    db.commit()


def _discard_unselected(engine):
    # After the winning commit no other staged rows can ever be selected.
    # Keep this out of the activation lock and within the admitted HTTP task.
    with Session(engine) as db:
        tokens = db.scalars(select(SeriesImport.id).where(
            SeriesImport.active.is_(None), SeriesImport.accepted.is_not(None),
        )).all()
        for token in tokens:
            _discard(db, token)


def _stage(db: Session, data: bytes) -> dict:
    if _current(db):
        raise _already_initialized()
    try:
        parsed = read_catalog(data)
    except WorkbookError as error:
        raise catalog_error("series_workbook_invalid", str(error), "請確認檔案格式、工作表及欄名。", 422) from None
    result = {"rows": parsed.rows, "accepted": len(parsed.entries), "issues": parsed.issues}
    if not parsed.entries:
        error = catalog_error("series_import_empty", "沒有可用的提示詞。", "請檢查 E 欄與公式快取後重試。", 422)
        error.detail.update(result)
        raise error
    # Only one upload runs in this Backend. A stage without its final count
    # belongs to an interrupted upload and was never offered for activation.
    interrupted = db.scalars(select(SeriesImport.id).where(
        SeriesImport.active.is_(None), SeriesImport.accepted.is_(None),
    )).all()
    for stale in interrupted:
        _discard(db, stale)
    token = uuid4().hex
    db.add(SeriesImport(id=token, sha256=hashlib.sha256(data).hexdigest(), sheet=SHEET))
    try:
        db.flush()
        for start in range(0, len(parsed.entries), 2000):
            batch = parsed.entries[start:start + 2000]
            db.execute(insert(Entry).values(import_id=token), batch)
            db.commit()
        db.execute(text("BEGIN IMMEDIATE"))
        if _current(db):
            raise _already_initialized()
        db.get(SeriesImport, token).accepted = len(parsed.entries)
        db.commit()
    except Exception:
        db.rollback()
        _discard(db, token)
        raise
    return {"id": token, **result}


@router.post("/import")
async def stage_import(request: Request, db: Session = Depends(get_db)):
    if not _upload_lock.acquire(blocking=False):
        raise catalog_error("series_import_busy", "另一份活頁簿正在上傳。", "請稍後再試。")
    try:
        data = bytearray()
        async for chunk in request.stream():
            if len(data) + len(chunk) > MAX_UPLOAD:
                raise catalog_error("series_upload_limit", "檔案過大。", "請提供不超過 16 MiB 的 XLSX。", 413)
            data.extend(chunk)
        result = await run_in_threadpool(_stage, db, bytes(data))
        if await request.is_disconnected():
            await run_in_threadpool(_discard, db, result["id"])
        return result
    finally:
        _upload_lock.release()


@router.post("/import/{import_id}/activate")
def activate(import_id: str, tasks: BackgroundTasks, db: Session = Depends(get_db)):
    db.execute(text("BEGIN IMMEDIATE"))
    active = _current(db)
    if active and active != import_id:
        raise _already_initialized()
    stage = db.get(SeriesImport, import_id)
    if not stage or not stage.accepted:
        raise catalog_error("series_import_missing", "找不到可啟用的匯入資料。", "請重新上傳。", 404)
    stage.active = True
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise _already_initialized() from None
    tasks.add_task(_discard_unselected, db.get_bind())
    return {"initialized": True}


@router.delete("/import/{import_id}", status_code=204)
def cancel_import(import_id: str, db: Session = Depends(get_db)) -> Response:
    _discard(db, import_id)
    return Response(status_code=204)


class EntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    a: str = Field(max_length=MAX_LABEL)
    b: str = Field(max_length=MAX_LABEL)
    c: str = Field(max_length=MAX_LABEL)
    d: str = Field(max_length=MAX_LABEL)
    e: str = Field(min_length=1, max_length=MAX_TEXT)

    @field_validator("a", "b", "c", "d")
    @classmethod
    def trim_label(cls, value: str) -> str:
        return value.strip()

    @field_validator("e")
    @classmethod
    def check_prompt(cls, value: str) -> str:
        return literal_prompt(value)


class EntryEdit(EntryInput):
    revision: StrictInt = Field(ge=1)


@router.get("/entries")
def entries(
    db: Session = Depends(get_db), offset: int = Query(0, ge=0, lt=2**63),
    limit: int = Query(25, ge=1, le=100), q: str = "", a: str = "", b: str = "",
    c: str = "", d: str = "", deleted: bool = False,
):
    conditions = [Entry.import_id == active_import(db), Entry.deleted.is_(deleted)]
    if q:
        conditions.append(Entry.e.icontains(q, autoescape=True))
    for name, value in zip("abcd", (a, b, c, d)):
        if value:
            conditions.append(getattr(Entry, name) == value)
    total = db.scalar(select(func.count()).select_from(Entry).where(*conditions))
    items = db.scalars(select(Entry).where(*conditions).order_by(Entry.id).offset(offset).limit(limit))
    return {"total": total, "items": [entry_data(row) for row in items]}


def _entry(db: Session, entry_id: int) -> Entry:
    if 0 < entry_id < 2**63:
        row = db.get(Entry, entry_id)
        if row and row.import_id == active_import(db):
            return row
    raise catalog_error("series_entry_missing", "找不到組合。", "請重新整理清單。", 404)


@router.get("/entries/{entry_id}")
def read_entry(entry_id: int, db: Session = Depends(get_db)):
    return entry_data(_entry(db, entry_id))


@router.post("/entries", status_code=201)
def create_entry(body: EntryInput, db: Session = Depends(get_db)):
    row = Entry(import_id=active_import(db), **body.model_dump())
    db.add(row)
    db.flush()
    result = entry_data(row)
    db.commit()
    return result


def _change(db: Session, entry_id: int, revision: int, *, values: dict, was_deleted: bool = False):
    db.execute(text("BEGIN IMMEDIATE"))
    row = _entry(db, entry_id)
    if row.revision != revision or row.deleted != was_deleted:
        raise catalog_error("series_entry_stale", "組合已變更。", "請重新載入該筆組合後再編輯。")
    db.add(SeriesEntryRevision(
        entry_id=row.id, revision=row.revision, snapshot=json.dumps(entry_data(row), ensure_ascii=False),
    ))
    for field, value in values.items():
        setattr(row, field, value)
    row.revision += 1
    result = entry_data(row)
    db.commit()
    return result


@router.put("/entries/{entry_id}")
def edit_entry(entry_id: int, body: EntryEdit, db: Session = Depends(get_db)):
    return _change(db, entry_id, body.revision, values=body.model_dump(exclude={"revision"}))


@router.delete("/entries/{entry_id}")
def delete_entry(entry_id: int, revision: int, db: Session = Depends(get_db)):
    return _change(db, entry_id, revision, values={"deleted": True})


@router.post("/entries/{entry_id}/restore")
def restore_entry(entry_id: int, revision: int, db: Session = Depends(get_db)):
    return _change(db, entry_id, revision, was_deleted=True, values={"deleted": False})
