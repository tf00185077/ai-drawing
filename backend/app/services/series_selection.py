"""Select real catalog entries. Start validates the preview without sampling again."""

from typing import Annotated, Literal

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.series_catalog import SeriesEntry as Entry, SeriesImport
from app.services.series_workbook import MAX_LABEL, MAX_ROWS


MAX_SERIES_IMAGES = 100
Mode = Literal["open", "fixed", "vary"]
Label = Annotated[StrictStr, Field(max_length=MAX_LABEL)]
EntryId = Annotated[StrictInt, Field(ge=1, lt=2**63)]
SourceRow = Annotated[StrictInt, Field(ge=2, le=MAX_ROWS + 1)]


class Selection(BaseModel):
    model_config = ConfigDict(extra="forbid")

    count: StrictInt = Field(default=3, ge=1, le=MAX_SERIES_IMAGES)
    action_mode: Mode = "vary"
    outfit_mode: Mode = "fixed"
    actions: list[Label] = Field(default_factory=list, max_length=512)
    outfits: list[Label] = Field(default_factory=list, max_length=512)
    b: Label | None = None
    d: Label | None = None
    entry_ids: list[EntryId] = Field(default_factory=list, max_length=MAX_SERIES_IMAGES)
    row_start: SourceRow | None = None
    row_end: SourceRow | None = None
    locked: dict[int, EntryId] = Field(default_factory=dict, max_length=MAX_SERIES_IMAGES)

    @property
    def manual(self):
        return bool(self.entry_ids) or self.row_start is not None or self.row_end is not None


def catalog_error(code: str, message: str, hint: str, status: int = 409) -> HTTPException:
    return HTTPException(status, detail={"code": code, "message": message, "hint": hint})


def active_import(db: Session) -> str:
    key = db.scalar(select(SeriesImport.id).where(SeriesImport.active.is_(True)))
    if not key:
        raise catalog_error("series_catalog_required", "尚未建立組合清單。", "請先匯入 XLSX。")
    return key


def entry_data(row: Entry) -> dict:
    return {key: getattr(row, key) for key in ("id", "revision", "a", "b", "c", "d", "e", "source_row", "deleted")}


def _conditions(db: Session, spec: Selection) -> list:
    conditions = [Entry.import_id == active_import(db), Entry.deleted.is_(False)]
    if spec.actions:
        conditions.append(Entry.a.in_(spec.actions))
    if spec.outfits:
        conditions.append(Entry.c.in_(spec.outfits))
    if spec.b:
        conditions.append(Entry.b == spec.b)
    if spec.d:
        conditions.append(Entry.d == spec.d)
    if not spec.manual:
        conditions.extend(getattr(Entry, name) != "" for name in "abcd")
    return conditions


def _manual_rows(spec: Selection) -> list[int]:
    if spec.entry_ids:
        if spec.row_start is not None or spec.row_end is not None:
            raise catalog_error("series_selection_invalid", "手選和列號不能同時使用。", "請選擇一種指定方式。", 422)
        return spec.entry_ids
    if spec.row_start is None or spec.row_end is None or not 0 <= spec.row_end - spec.row_start < MAX_SERIES_IMAGES:
        raise catalog_error("series_range_invalid", "列號範圍無效。", f"請按順序選取 1 至 {MAX_SERIES_IMAGES} 列。", 422)
    return list(range(spec.row_start, spec.row_end + 1))


def _axes(spec: Selection) -> tuple[str, str]:
    """Names of fixed group columns and distinct columns, respectively."""
    if (spec.action_mode, spec.outfit_mode) == ("open", "open"):
        return "", "e"
    if (spec.action_mode, spec.outfit_mode) == ("vary", "fixed"):
        return "bcd", "a"
    modes = {"a": spec.action_mode, "c": spec.outfit_mode}
    fixed = "".join(key for key, mode in modes.items() if mode == "fixed")
    varying = "".join(key for key, mode in modes.items() if mode == "vary")
    return fixed, varying


def _conforms(items: list[Entry], fixed: str, varying: str) -> bool:
    return (
        len({row.id for row in items}) == len(items)
        and all(len({getattr(row, k) for row in items}) <= 1 for k in fixed)
        and all(len({getattr(row, k) for row in items}) == len(items) for k in varying)
    )


def _ordered(db: Session, conditions: list, ids: list[int]) -> list[Entry]:
    if not ids or any(not 0 < entry_id < 2**63 for entry_id in ids):
        return []
    rows = db.scalars(select(Entry).where(*conditions, Entry.id.in_(ids)))
    by_id = {item.id: item for item in rows}
    return [by_id[i] for i in ids if i in by_id]


def validated_entries(db: Session, selection: Selection, ids: list[int]) -> list[dict]:
    """Recheck under the caller's transaction. The caller also checks the revisions."""
    conditions = _conditions(db, selection)
    rows = _ordered(db, conditions, ids)
    valid = len(rows) == selection.count == len(ids) == len(set(ids))
    valid = valid and all(0 <= pos < len(ids) and ids[pos] == i for pos, i in selection.locked.items())
    if selection.manual:
        keys = ids if selection.entry_ids else [row.source_row for row in rows]
        valid = valid and keys == _manual_rows(selection)
    else:
        valid = valid and _conforms(rows, *_axes(selection))
    if not valid:
        raise catalog_error("series_selection_changed", "預覽的組合不符合目前選項。", "請更新預覽並確認選項。")
    return [entry_data(row) for row in rows]


def _sample(db: Session, spec: Selection, conditions: list, issues: list[str]) -> list[Entry]:
    fixed, varying = _axes(spec)
    locked = _ordered(db, conditions, list(spec.locked.values()))
    if (any(not 0 <= pos < spec.count for pos in spec.locked)
            or len(locked) != len(spec.locked) or not _conforms(locked, fixed, varying)):
        issues.append("鎖定的組合已刪除、重複或不符合篩選條件，請調整或解除鎖定。")
        return []

    # A fixed group is chosen once, preferring a group that can fill the request.
    if fixed:
        columns = [getattr(Entry, key) for key in fixed]
        if locked:
            group = [getattr(locked[0], key) for key in fixed]
        else:
            size = func.count(getattr(Entry, varying).distinct()) if varying else func.count()
            query = select(*columns).where(*conditions).group_by(*columns)
            group = db.execute(query.order_by(func.min(size, spec.count).desc(), func.random()).limit(1)).first()
            if group is None:
                return []
        conditions.extend(col == value for col, value in zip(columns, group))

    positions = dict(spec.locked)
    remaining = [pos for pos in range(spec.count) if pos not in positions]
    if remaining:
        # Stream only identity and the varying columns. A greedy draw can be short
        # when both axes vary. The preview reports the actual draw, never a maximum.
        used = {key: {getattr(row, key) for row in locked} for key in varying}
        columns = [getattr(Entry, key) for key in varying]
        query = select(Entry.id, *columns).where(*conditions, Entry.id.not_in(list(positions.values())))
        candidates = db.execute(query.order_by(func.random()).execution_options(yield_per=128))
        try:
            for entry_id, *values in candidates:
                if any(value in used[key] for key, value in zip(varying, values)):
                    continue
                for key, value in zip(varying, values):
                    used[key].add(value)
                positions[remaining.pop(0)] = entry_id
                if not remaining:
                    break
        finally:
            candidates.close()
    return _ordered(db, conditions, [positions[pos] for pos in sorted(positions)])


def select_entries(db: Session, selection: Selection) -> dict:
    conditions = _conditions(db, selection)
    issues = []
    if selection.manual:
        requested = _manual_rows(selection)
        key = Entry.id if selection.entry_ids else Entry.source_row
        found = db.scalars(select(Entry).where(*conditions, key.in_(requested)))
        by_key = {getattr(row, key.key): row for row in found}
        missing = [str(n) for n in requested if n not in by_key]
        if missing:
            label = "ID" if selection.entry_ids else "列號"
            issues.append(f"{label} {', '.join(missing)} 不存在、已刪除或不符合篩選條件。")
        if len(set(requested)) != len(requested):
            issues.append("請勿重複指定同一筆組合。")
        rows = [by_key[n] for n in dict.fromkeys(requested) if n in by_key]
        matching = len(rows)
    else:
        matching = db.scalar(select(func.count()).select_from(Entry).where(*conditions))
        rows = _sample(db, selection, conditions, issues)
    if len(rows) != selection.count:
        issues.append(f"本次選出 {len(rows)} 組，需求 {selection.count} 組。請調整組合數、篩選條件或重新抽選。")
    return {"items": [entry_data(row) for row in rows], "matching": matching, "issues": issues}
