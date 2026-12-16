"""Verified, page-local images for the private series picker."""

import hashlib
import re
from functools import lru_cache
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.gallery import _artifact_local_path
from app.db.models import GeneratedArtifact, GeneratedImage
from app.db.series import SeriesAttempt, SeriesItem
from app.services.series_selection import MAX_SERIES_IMAGES, catalog_error


_WIDTH, _HEIGHT, _CAPTION = 320, 352, 44
_BACKGROUND = "#181b23"
_JOB = re.compile(r"[0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12}")


def _records(db, run_id, positions=None):
    """Resolve only metadata. Both Gallery identities must belong to this item's completed attempt."""
    stmt = (
        select(SeriesItem.position, SeriesItem.job_id, SeriesAttempt.image_id,
               SeriesAttempt.png_sha256, GeneratedArtifact.gallery_path)
        .join_from(SeriesItem, SeriesAttempt, SeriesItem.job_id == SeriesAttempt.job_id)
        .join(GeneratedArtifact, GeneratedArtifact.id == SeriesAttempt.artifact_id)
        .join(GeneratedImage, GeneratedImage.id == SeriesAttempt.image_id)
        .where(
            SeriesItem.run_id == run_id,
            SeriesItem.status == "completed", SeriesAttempt.state == "completed",
            SeriesAttempt.item_id == SeriesItem.id, GeneratedArtifact.artifact_type == "image",
            GeneratedImage.job_id == SeriesItem.job_id, GeneratedArtifact.job_id == SeriesItem.job_id,
            GeneratedImage.image_path == GeneratedArtifact.gallery_path,
        )
    )
    if positions is not None:
        stmt = stmt.where(SeriesItem.position.in_(positions))
    for row in db.execute(stmt):
        if (_JOB.fullmatch(row.job_id) and row.gallery_path == f"series/{row.job_id}.png"
                and re.fullmatch("[0-9a-f]{64}", row.png_sha256 or "")):
            yield row


def eligible(db: Session, run_id: int) -> dict[int, int]:
    return {row.position: row.image_id for row in _records(db, run_id)}


def _sources(db, run_id, positions):
    return {row.position: (Path(path), row.png_sha256)
            for row in _records(db, run_id, positions) if (path := _artifact_local_path(row.gallery_path))}


def _unavailable():
    return catalog_error("series_original_unavailable", "原圖尚未完成或無法核對。", "請更新系列或檢查圖庫原圖。")


def _identity(path):
    stat = path.stat()
    return stat.st_ino, stat.st_size, stat.st_mtime_ns


def verify(db: Session, run_id: int, positions: list[int]) -> None:
    """Recheck just the final selection using the same file identity cache as Workbench."""
    from app.api.series import _original_digest

    sources = _sources(db, run_id, positions)
    if not sources or len(sources) != len(positions):
        raise _unavailable()
    try:
        for path, digest in sources.values():
            if not path.is_file() or _original_digest(path, _identity(path)) != digest:
                raise _unavailable()
    except OSError:
        raise _unavailable() from None


def _read(path, digest):
    data = path.read_bytes()
    if hashlib.sha256(data).hexdigest() != digest or not data.startswith(b"\x89PNG\r\n\x1a\n"):
        raise ValueError("Invalid series original")
    return data


def original(db: Session, run_id: int, position: int) -> bytes:
    source = _sources(db, run_id, [position]).get(position)
    if source:
        try:
            return _read(*source)
        except (OSError, ValueError):
            pass
    raise _unavailable()


@lru_cache(maxsize=72)
def _thumbnail(path, digest, identity):
    # Cache only downsampled pixels. A replaced file or changed receipt misses the cache.
    with Image.open(BytesIO(_read(path, digest)), formats=("PNG",)) as image:
        image.thumbnail((_WIDTH - 6, _HEIGHT - 6), Image.Resampling.LANCZOS)
        return image.convert("RGBA").tobytes(), image.size


def _tile(source):
    if source:
        path, digest = source
        try:
            data, size = _thumbnail(path, digest, _identity(path))
            return Image.frombytes("RGBA", size, data)
        except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
            pass
    return None


def sheet(db: Session, run_id: int, positions: list[int]) -> bytes:
    """Positions are zero-based in storage. Captions match Discord's one-based numbering."""
    if not 1 <= len(positions) <= 9 or any(not 0 <= pos < MAX_SERIES_IMAGES for pos in positions):
        raise catalog_error("series_page_invalid", "縮圖頁面無效。", "每頁請選擇一至九張圖片。", 422)
    sources = _sources(db, run_id, positions)
    height = _HEIGHT + _CAPTION
    page = Image.new("RGB", (3 * _WIDTH, ((len(positions) + 2) // 3) * height), _BACKGROUND)
    draw = ImageDraw.Draw(page)
    try:
        font = ImageFont.load_default(size=34)
    except TypeError:  # Pillow 10.0 only provides a bitmap font.
        font = ImageFont.load_default()
    for index, position in enumerate(positions):
        x, y = (index % 3) * _WIDTH, (index // 3) * height
        tile = _tile(sources.get(position))
        if tile is None:
            cx, cy = x + _WIDTH // 2, y + _HEIGHT // 2
            for delta in (-20, 20):
                draw.line((cx - 20, cy + delta, cx + 20, cy - delta), "#85899a", width=5)
        else:
            page.paste(tile, (x + (_WIDTH - tile.width) // 2, y + (_HEIGHT - tile.height) // 2), tile)
        draw.text((x + _WIDTH // 2, y + _HEIGHT + _CAPTION // 2),
                  f"{position + 1:03}", fill="white", font=font, anchor="mm")
    output = BytesIO()
    page.save(output, "JPEG", quality=88)
    return output.getvalue()
