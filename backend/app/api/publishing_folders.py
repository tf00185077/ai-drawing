"""Loopback-only owner views. No directory serving or client-supplied filenames."""
import hashlib
import io
from pathlib import Path
from threading import BoundedSemaphore

from fastapi import APIRouter, Depends, HTTPException, Response
from PIL import Image, ImageOps
from sqlalchemy.orm import Session

from app.api.publishing import PublishingRoute, require_local_publisher, tx_db
from app.db.models import PublishBatch, PublishUpload
from app.services import publishing as pub, publishing_files as files
from app.services.publishing_inventory import digest, signature


def _private(response: Response) -> None:
    response.headers["Cache-Control"] = "private, no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"


router = APIRouter(prefix="/api/publishing", tags=["publishing"], route_class=PublishingRoute,
                   dependencies=[Depends(require_local_publisher), Depends(_private)])
# Limit concurrent full-resolution PNG decodes even when the browser requests the entire grid.
_preview_slots = BoundedSemaphore(2)


def _version(name: str, sha: str) -> str:
    return hashlib.sha256((name + sha).encode()).hexdigest()[:24]


def _media(batch_id: int, variant: str, entries: list[dict]) -> list[dict]:
    prefix = f"/api/publishing/batches/{batch_id}/folder/preview/{variant}"
    return [
        dict(name=item["name"], image_id=item["image_id"], modified=item.get("modified", False),
             url=f"{prefix}/{i}?v={_version(item['name'], item['hash'])}")
        for i, item in enumerate(entries)
    ]


def _snapshot(batch: PublishBatch, upload: PublishUpload) -> dict:
    saved = upload.manifest
    entries = [dict(name=name, image_id=image_id, hash=sha)
               for name, image_id, sha in zip(saved["names"], saved["image_ids"], saved["hashes"], strict=True)]
    return dict(attempt_id=upload.attempt_id, captured_at=upload.captured_at.replace(tzinfo=pub.TAIPEI),
                title=saved["title"], tier=saved["tier"], excluded=saved["excluded"],
                files=_media(batch.id, str(upload.attempt_id), entries),
                post_url=batch.post_url if upload.confirmed else None,
                archive_pending=upload.confirmed and not upload.archived)


def _folder(db: Session, batch: PublishBatch) -> dict:
    result = dict(enabled=pub.folders_enabled(db), path=None, files=[], pending=[], captured=None,
                  history=[], reconstructed=False, archived=False)
    if not result["enabled"]:
        return result
    error = pub.get_settings(db).folder_error
    if error:
        result["pending"].append(error)
    latest = pub.latest_batch_attempts(db, [batch.id]).get(batch.id)
    uploads = db.query(PublishUpload).filter_by(batch_id=batch.id).order_by(PublishUpload.attempt_id.desc())
    for upload in uploads:
        if upload.confirmed:
            result["history"].append(_snapshot(batch, upload))
        elif latest and upload.attempt_id == latest.id:
            result["captured"] = _snapshot(batch, upload)
        if upload.archive_error:
            result["pending"].append(upload.archive_error)
    try:
        current = files.inspect_folder(db, batch)
        result.update(path=current["path"], files=_media(batch.id, "working", current["files"]),
                      reconstructed=current["reconstructed"], archived=current["archived"])
        result["pending"].extend(current["pending"])
        if current["reconstructed"]:
            archive = files.inspect_archive(db, batch)
            result["history"].append(dict(
                reconstructed=True, attempt_id=latest.id if latest else 0, captured_at=None,
                title=(latest and latest.claimed_title) or archive["archive_name"] or "未命名批次",
                tier=(latest and latest.claimed_tier) or "", post_url=batch.post_url,
                files=_media(batch.id, "reconstructed", archive["files"]),
                excluded=archive["pending"], archive_pending=False,
            ))
    except files.FolderError as exc:
        if exc.code not in result["pending"]:
            result["pending"].append(exc.code)
    return result


@router.get("/batches/{batch_id}/folder")
def get_folder(batch_id: int, db: Session = Depends(tx_db)):
    return _folder(db, pub._get_batch(db, batch_id))


@router.post("/batches/{batch_id}/folder/retry")
def retry_folder(batch_id: int, db: Session = Depends(tx_db)):
    batch = pub._get_batch(db, batch_id)
    pub.retry_folders(db, batch_id)
    return _folder(db, batch)


@router.post("/folder/retry", status_code=204)
def retry_all(db: Session = Depends(tx_db)):
    pub.retry_folders(db)


def _preview_source(db: Session, batch: PublishBatch, variant: str, index: int) -> Path:
    if variant == "working":
        return files.preview_path(db, batch, index)
    if variant == "reconstructed":
        return Path(files.inspect_archive(db, batch)["files"][index]["path"])
    if variant.isdecimal() and len(variant) <= 18:
        upload = db.get(PublishUpload, int(variant))
        if upload and upload.batch_id == batch.id:
            return files.captured_path(db, upload.attempt_id, upload.manifest, index)
    raise HTTPException(404)


@router.get("/batches/{batch_id}/folder/preview/{variant}/{index}")
def preview(batch_id: int, variant: str, index: int, v: str, db: Session = Depends(tx_db)):
    if not pub.folders_enabled(db) or index < 0:
        raise HTTPException(404)
    batch = pub._get_batch(db, batch_id)
    try:
        with _preview_slots:
            path = _preview_source(db, batch, variant, index)
            before = signature(path)
            if _version(path.name, digest(path)) != v:
                raise HTTPException(404)
            with Image.open(path, formats=["PNG", "JPEG", "WEBP"]) as image:
                image.draft("RGB", (480, 480))
                image.thumbnail((480, 480))
                thumb = ImageOps.exif_transpose(image).convert("RGB")
                output = io.BytesIO()
                thumb.save(output, format="JPEG", quality=85)
            if signature(path) != before:
                raise HTTPException(404)
    except (files.FolderError, IndexError, OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise HTTPException(404) from None
    response = Response(output.getvalue(), media_type="image/jpeg")
    _private(response)
    return response
