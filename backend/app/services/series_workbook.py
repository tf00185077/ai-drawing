"""Read the five catalog columns from a bounded XLSX. No calculation or link resolution."""

from collections import defaultdict
from dataclasses import dataclass
from io import BytesIO
import posixpath
import re
from xml.etree import ElementTree as ET
from zipfile import BadZipFile, ZIP_DEFLATED, ZIP_STORED, ZipFile
import zlib

from app.core.prompt_atomic import atomize_nonblank


SHEET = "全部組合"
MAX_UPLOAD = 16 * 1024**2
MAX_EXPANDED = 96 * 1024**2
MAX_ROWS = 100_000
MAX_TEXT = 32_767
MAX_LABEL = 512


class WorkbookError(ValueError):
    pass


def literal_prompt(value: str) -> str:
    # Composition ignores separators at block boundaries. Store the original E.
    atomize_nonblank(value.strip(" ,\r\n\t"))
    return value


@dataclass
class CatalogRows:
    rows: int
    entries: list[dict]
    issues: dict[str, list[int]]


def _xml(book: ZipFile, name: str, limit: int = MAX_EXPANDED) -> bytes:
    if book.getinfo(name).file_size > limit:
        raise WorkbookError("工作表超過匯入大小限制。")
    raw = book.read(name)
    # Only UTF-8 XML is supported. Exclude DTDs, including UTF-16/32 encodings.
    if b"\0" in raw or b"<!DOCTYPE" in raw or b"<!ENTITY" in raw:
        raise WorkbookError("活頁簿含不支援的 XML 宣告。")
    raw.decode("utf-8-sig")
    return raw


def _sheet_path(book: ZipFile) -> str:
    workbook = ET.fromstring(_xml(book, "xl/workbook.xml", 1024**2))
    sheets = [s for s in workbook.findall("./{*}sheets/{*}sheet") if s.get("name") == SHEET]
    if len(sheets) != 1:
        raise WorkbookError(f"請提供一個「{SHEET}」工作表。")
    relation = next((v for k, v in sheets[0].attrib.items() if k.endswith("}id")), None)
    links = ET.fromstring(_xml(book, "xl/_rels/workbook.xml.rels", 1024**2))
    for link in links:
        if relation and link.get("Id") == relation and link.get("TargetMode", "Internal") == "Internal":
            path = posixpath.normpath(posixpath.join("xl", link.get("Target", ""))).lstrip("/")
            if path.startswith("xl/worksheets/") and path.endswith(".xml"):
                return path
    raise WorkbookError("無法定位工作表。")


def _text(cell: ET.Element) -> str:
    # Concatenate inline and rich text runs, excluding phonetic annotations.
    return cell.findtext("{*}t", "") + "".join(
        run.text or "" for run in cell.findall("./{*}r/{*}t")
    )


def _strings(book: ZipFile) -> list[str]:
    strings = []
    if "xl/sharedStrings.xml" in book.namelist():
        for _, item in ET.iterparse(BytesIO(_xml(book, "xl/sharedStrings.xml"))):
            if item.tag.rsplit("}", 1)[-1] == "si":
                text = _text(item)
                if len(text) > MAX_TEXT or len(strings) >= MAX_ROWS * 5 + 10_000:
                    raise WorkbookError("活頁簿的字串數量或長度超出限制。")
                strings.append(text)
                item.clear()
    return strings


def _value(cell: ET.Element, strings: list[str], problems: set[str]) -> str:
    kind = cell.get("t")
    raw = cell.findtext("{*}v", "")
    if cell.find("{*}f") is not None and not raw:
        problems.add("missing_result")
    elif kind == "s":
        if raw.isdecimal() and len(raw) <= 7 and int(raw) < len(strings):
            return strings[int(raw)]
        problems.add("cell_error")
    elif kind == "str":
        return raw
    elif kind == "inlineStr":
        inline = cell.find("{*}is")
        return _text(inline) if inline is not None else ""
    elif raw or kind == "e":
        problems.add("cell_error")
    return ""


def _read(book: ZipFile) -> CatalogRows:
    members = book.infolist()
    if (len(members) > 2048 or len(set(book.namelist())) != len(members)
            or sum(info.file_size for info in members) > MAX_EXPANDED):
        raise WorkbookError("活頁簿名稱重複或解壓後超過匯入限制。")
    if any(info.compress_type not in (ZIP_DEFLATED, ZIP_STORED) or info.flag_bits & 1 for info in members):
        raise WorkbookError("請提供未加密且使用標準壓縮格式的 XLSX。")
    sheet = _sheet_path(book)
    strings = _strings(book)
    entries = []
    issues = defaultdict(list)
    prompts = set()
    previous = rows = characters = 0
    for _, row in ET.iterparse(BytesIO(_xml(book, sheet))):
        if row.tag.rsplit("}", 1)[-1] != "row":
            continue
        number = int(row.get("r", previous + 1))
        if not previous < number <= MAX_ROWS + 1:
            raise WorkbookError("工作表列號無效或超過 100,000 筆。")
        if not previous and number != 1:
            raise WorkbookError("E1 欄名必須是 prompt。")
        previous = number
        problems = set()
        values = {}
        for cell in row.findall("{*}c"):
            match = re.fullmatch(r"([A-E])([0-9]+)", cell.get("r", ""))
            if not match:
                continue
            col = match[1].lower()
            if int(match[2]) != number or col in values:
                raise WorkbookError("儲存格列號或欄位重複。")
            value = _value(cell, strings, problems)
            if len(value) > (MAX_TEXT if col == "e" else MAX_LABEL):
                raise WorkbookError(f"第 {number} 列的儲存格過長。")
            characters += len(value)
            if characters > 24_000_000:
                raise WorkbookError("工作表文字總量超出限制。")
            values[col] = value if col == "e" else value.strip()
        row.clear()
        prompt = values.get("e", "")
        if number == 1:
            if prompt != "prompt":
                raise WorkbookError("E1 欄名必須是 prompt。")
            continue
        if not values and not problems:
            continue
        rows += 1
        labels = {col: values.get(col, "") for col in "abcd"}
        if not all(labels.values()):
            problems.add("missing_label")
        if not prompt.strip():
            problems.add("blank_prompt")
        else:
            try:
                literal_prompt(prompt)
            except ValueError:
                problems.add("invalid_prompt")
            else:
                if prompt in prompts:
                    problems.add("duplicate_prompt")
                prompts.add(prompt)
                entries.append({**labels, "source_row": number, "e": prompt, "original_e": prompt})
        for reason in problems:
            issues[reason].append(number)
    return CatalogRows(rows, entries, dict(issues))


def read_catalog(data: bytes) -> CatalogRows:
    if len(data) > MAX_UPLOAD:
        raise WorkbookError("XLSX 檔案超過 16 MiB。")
    try:
        with ZipFile(BytesIO(data)) as book:
            return _read(book)
    except WorkbookError:
        raise
    except (BadZipFile, ET.ParseError, LookupError, ValueError, RuntimeError, OSError,
            zlib.error, EOFError, OverflowError) as exc:
        raise WorkbookError("請選擇有效的 XLSX 活頁簿。") from exc
