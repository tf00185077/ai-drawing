"""
模組 2：圖庫 API
參數與圖片記錄、Gallery 瀏覽、一鍵重現、匯出
契約：docs/api-contract.md
"""
import csv
import io
import json
from datetime import datetime
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Body, Depends, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.gallery_paths import portable_gallery_relative_path
from app.core.queue import QueueFullError, submit, submit_custom
from app.db.database import get_db
from app.core.revision_context import project_context
from app.db.models import GeneratedArtifact, GeneratedImage, PublishApproval, PublishBatch, PublishBatchMember
from app.services import publishing
from app.services.recipe_capture import eligible_recipe_source, public_artifact_metadata
from app.schemas.gallery import (
    ArtifactDetail,
    GalleryItem,
    GalleryListResponse,
    ImageDetail,
    RerunRequest,
    RerunResponse,
    VideoProvenance,
)

router = APIRouter(prefix="/api/gallery", tags=["圖庫"])


def _to_image_url(path: str) -> str:
    """將 image_path 轉為 /gallery/xxx 格式供前端顯示"""
    local_path = _artifact_local_path(path)
    if not local_path:
        return ""
    relative = portable_gallery_relative_path(path)
    if relative is not None:
        return "/gallery/" + relative
    gallery_dir = Path(get_settings().gallery_dir).resolve()
    try:
        resolved = Path(local_path).resolve()
        return "/gallery/" + resolved.relative_to(gallery_dir).as_posix()
    except (ValueError, OSError, RuntimeError):
        return ""


def _artifact_url(path: str) -> str:
    return _to_image_url(path)


def _artifact_local_path(path: str) -> str:
    if not path:
        return ""
    p = Path(path)
    if p.is_absolute():
        return str(p)
    relative = portable_gallery_relative_path(path)
    if relative is None:
        return ""
    gallery_dir = Path(get_settings().gallery_dir).resolve()
    try:
        resolved = (gallery_dir / relative).resolve()
        return str(resolved) if resolved.is_relative_to(gallery_dir) else ""
    except (ValueError, OSError, RuntimeError):
        return ""


def _artifact_to_detail(row: GeneratedArtifact) -> ArtifactDetail:
    metadata = public_artifact_metadata(row.metadata_json)
    video_fields = {}
    if row.artifact_type == "video" and metadata:
        try:
            video_fields["video_provenance"] = VideoProvenance.model_validate_json(metadata)
        except ValueError:
            pass
    return ArtifactDetail(
        id=row.id,
        job_id=row.job_id,
        **project_context(row.metadata_json, artifact=True),
        artifact_type=row.artifact_type,
        mime_type=row.mime_type,
        gallery_path=portable_gallery_relative_path(row.gallery_path) or row.gallery_path,
        artifact_url=_artifact_url(row.gallery_path) or None,
        local_path=_artifact_local_path(row.gallery_path) or None,
        file_size=row.file_size,
        source_node_id=row.source_node_id,
        source_node_type=row.source_node_type,
        workflow_json=row.workflow_json,
        prompt=row.prompt,
        negative_prompt=row.negative_prompt,
        metadata_json=metadata,
        can_save_as_recipe=eligible_recipe_source(row) is not None,
        fps=row.fps,
        frame_count=row.frame_count,
        duration=row.duration,
        width=row.width,
        height=row.height,
        created_at=row.created_at,
        **video_fields,
    )


def _image_to_item(row: GeneratedImage) -> GalleryItem:
    """GeneratedImage 轉 GalleryItem"""
    return GalleryItem(
        id=row.id,
        job_id=row.job_id,
        **project_context(row.revision_context_json),
        image_path=portable_gallery_relative_path(row.image_path) or row.image_path,
        image_url=_to_image_url(row.image_path) or None,
        checkpoint=row.checkpoint,
        lora=row.lora,
        template=row.template,
        diffusion_model=row.diffusion_model,
        text_encoder=row.text_encoder,
        vae=row.vae,
        seed=row.seed,
        steps=row.steps,
        cfg=row.cfg,
        prompt=row.prompt,
        negative_prompt=row.negative_prompt,
        created_at=row.created_at,
    )


def _filter_publication(db: Session, query, status: str, batch_id: int | None):
    """Count each original once, independently of the grid's page and chosen batch."""
    sent = publishing.published_members(db)
    member = PublishBatchMember
    group = case(
        (sent.c.image_id.is_not(None), "published"),
        (member.image_id.is_not(None), "batched"),
        (PublishApproval.image_id.is_not(None), "approved"),
        else_="unapproved",
    ).label("publication_group")
    batch = func.coalesce(sent.c.batch_id, member.batch_id).label("publication_batch")
    query = (query.outerjoin(PublishApproval, PublishApproval.image_id == GeneratedImage.id)
             .outerjoin(member, member.image_id == GeneratedImage.id)
             .outerjoin(sent, sent.c.image_id == GeneratedImage.id))
    grouped = query.with_entities(group, batch, func.count()).group_by(group, batch)
    counts = dict(all=0, unapproved=0, approved=0, batched=0, published=0)
    per_batch = {}
    for kind, assigned, count in grouped:
        counts[kind] += count
        counts["all"] += count
        if assigned is not None and status in ("all", kind):
            per_batch[assigned] = per_batch.get(assigned, 0) + count

    options = []
    if status in ("batched", "published"):
        batches = db.query(PublishBatch).order_by(PublishBatch.id.desc()).all()
        posts = (publishing.latest_batch_attempts(db, [b.id for b in batches if b.status == publishing.PUBLISHED])
                 if status == "published" else {})
        for row in batches:
            # An already published batch may also have newer working members.
            if (row.status == publishing.PUBLISHED) != (status == "published") and row.id not in per_batch:
                continue
            title = posts[row.id].claimed_title if row.id in posts else None
            options.append(dict(id=row.id, name=title or row.name, status=row.status, count=per_batch.get(row.id, 0)))
    if status != "all":
        query = query.filter(group == status)
    if batch_id is not None:
        query = query.filter(batch == batch_id)
    total = counts[status] if batch_id is None else per_batch.get(batch_id, 0)
    return query, total, counts, options


@router.get("/", response_model=GalleryListResponse)
async def list_images(
    checkpoint: str | None = Query(None, description="篩選 checkpoint"),
    lora: str | None = Query(None, description="篩選 LoRA"),
    from_date: str | None = Query(None, description="ISO 日期起"),
    to_date: str | None = Query(None, description="ISO 日期迄"),
    publish_status: Literal["all", "unapproved", "approved", "batched", "published"] = "all",
    retouch_status: Literal["all", "none", "completed", "pending", "failed", "pinned"] = "all",
    batch_id: int | None = Query(None, ge=1),
    checked_ids: str | None = Query(None, pattern=r"^[1-9][0-9]{0,17}(,[1-9][0-9]{0,17})*$"),
    image_id: int | None = Query(None, description="依圖片 ID 精確查詢"),
    image_name: str | None = Query(None, description="依圖片路徑/檔名關鍵字模糊查詢"),
    limit: int = Query(20, ge=1, le=100),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """圖庫列表，支援篩選"""
    q = db.query(GeneratedImage)

    if image_id is not None:
        q = q.filter(GeneratedImage.id == image_id)
    if image_name and image_name.strip():
        q = q.filter(GeneratedImage.image_path.ilike(f"%{image_name.strip()}%"))
    if checkpoint:
        q = q.filter(GeneratedImage.checkpoint.ilike(f"%{checkpoint}%"))
    if lora:
        q = q.filter(GeneratedImage.lora.ilike(f"%{lora}%"))
    if from_date:
        try:
            dt = datetime.fromisoformat(from_date.split("T")[0])
            q = q.filter(GeneratedImage.created_at >= dt)
        except ValueError:
            pass
    if to_date:
        try:
            dt = datetime.fromisoformat(to_date.split("T")[0])
            dt = dt.replace(hour=23, minute=59, second=59, microsecond=999999)
            q = q.filter(GeneratedImage.created_at <= dt)
        except ValueError:
            pass

    from app.services.retouch_runs import badge_expressions, badges
    if retouch_status != "all":
        status, pinned = badge_expressions()
        q = q.filter(pinned if retouch_status == "pinned" else status == retouch_status)
    q, total, counts, choices = _filter_publication(db, q, publish_status, batch_id)
    matches = None
    if checked_ids:
        checked = [int(value) for value in checked_ids.split(",")]
        matches = [row[0] for row in q.with_entities(GeneratedImage.id).filter(GeneratedImage.id.in_(checked))]
    rows = q.order_by(GeneratedImage.created_at.desc(), GeneratedImage.id.desc()).offset(offset).limit(limit).all()

    items = [_image_to_item(r) for r in rows]
    states = publishing.publish_state_for(db, [r.id for r in rows])
    retouches = badges(db, [r.id for r in rows])
    for item in items:
        item.publish_state = states.get(item.id)
        item.retouch = retouches.get(item.id)
    return GalleryListResponse(items=items, total=total, status_counts=counts, batches=choices,
                               folders_enabled=publishing.folders_enabled(db), matching_ids=matches)


@router.get("/artifacts/{artifact_id}", response_model=ArtifactDetail, response_model_exclude_unset=True)
async def get_artifact_detail(artifact_id: int, db: Session = Depends(get_db)):
    """取得單一生成 artifact 的完整 metadata（含影片）。"""
    row = db.query(GeneratedArtifact).filter(GeneratedArtifact.id == artifact_id).first()
    if not row:
        raise HTTPException(404, {"error": "artifact_not_found", "artifact_id": artifact_id})
    return _artifact_to_detail(row)


@router.get("/{image_id}", response_model=ImageDetail)
async def get_image_detail(image_id: int, db: Session = Depends(get_db)):
    """取得單張圖片完整參數"""
    row = db.query(GeneratedImage).filter(GeneratedImage.id == image_id).first()
    if not row:
        raise HTTPException(404, "找不到該圖片")
    return _image_to_item(row)


@router.post("/{image_id}/rerun", response_model=RerunResponse, status_code=202)
async def rerun_image(
    image_id: int,
    body: RerunRequest = Body(default=RerunRequest()),
    db: Session = Depends(get_db),
):
    """一鍵重現：載入參數再次生成。

    有存完整 workflow（workflow_json）者走 custom 路徑忠實重現：重新上傳 source_image/
    source_mask 並重注入，沿用 workflow 內 baked 的 seed（不重新隨機）。
    舊資料（無 workflow_json）退回原本依欄位重建、走 template 路徑。
    """
    row = db.query(GeneratedImage).filter(GeneratedImage.id == image_id).first()
    if not row:
        raise HTTPException(404, "找不到該圖片")

    if row.workflow_json:
        try:
            wf = json.loads(row.workflow_json)
        except (TypeError, ValueError):
            wf = None
        if wf:
            gallery_dir = Path(get_settings().gallery_dir).resolve()

            def _require_source(rel: str, label: str) -> None:
                if not (gallery_dir / rel).resolve().is_file():
                    raise HTTPException(409, f"無法重現：{label} 來源檔已不存在（{rel}）")

            params: dict = {"workflow": wf, "prompt": row.prompt or "", "execution_target": body.execution_target}
            params["revision_context"] = project_context(row.revision_context_json)["revision_context"]
            if row.source_image:
                _require_source(row.source_image, "image")
                params["image"] = row.source_image
            if row.source_mask:
                _require_source(row.source_mask, "mask")
                params["mask"] = row.source_mask
            try:
                job_id = submit_custom(params)
                return RerunResponse(**project_context(row.revision_context_json), job_id=job_id, status="queued", message="已加入生圖佇列（忠實重現）")
            except QueueFullError as e:
                raise HTTPException(503, str(e))

    # Legacy 路徑：依欄位重建、走 template
    params = {
        "checkpoint": row.checkpoint,
        "revision_context": project_context(row.revision_context_json)["revision_context"],
        "lora": row.lora,
        "prompt": row.prompt or "",
        "negative_prompt": row.negative_prompt,
        "seed": row.seed,
        "steps": row.steps,
        "cfg": row.cfg,
        "execution_target": body.execution_target,
    }
    # 帶回模板與 diffusion-model 元件，確保 Anima 等非傳統 checkpoint 也能重生
    if row.template:
        params["template"] = row.template
    if row.diffusion_model:
        params["diffusion_model"] = row.diffusion_model
    if row.text_encoder:
        params["text_encoder"] = row.text_encoder
    if row.vae:
        params["vae"] = row.vae
    try:
        job_id = submit(params)
        return RerunResponse(**project_context(row.revision_context_json), job_id=job_id, status="queued", message="已加入生圖佇列")
    except QueueFullError as e:
        raise HTTPException(503, str(e))


@router.get("/{image_id}/export")
async def export_params(
    image_id: int,
    format: str = Query("json", description="json 或 csv"),
    db: Session = Depends(get_db),
):
    """匯出參數（JSON / CSV）"""
    row = db.query(GeneratedImage).filter(GeneratedImage.id == image_id).first()
    if not row:
        raise HTTPException(404, "找不到該圖片")

    fmt = format.lower().strip()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id", "image_path", "checkpoint", "lora", "template",
            "diffusion_model", "text_encoder", "vae", "seed", "steps", "cfg",
            "prompt", "negative_prompt", "created_at",
        ])
        created = row.created_at.isoformat() if row.created_at else ""
        writer.writerow([
            row.id, row.image_path or "", row.checkpoint or "", row.lora or "",
            row.template or "", row.diffusion_model or "", row.text_encoder or "",
            row.vae or "", row.seed or "", row.steps or "", row.cfg or "",
            row.prompt or "", row.negative_prompt or "", created,
        ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": f'attachment; filename="gallery_{image_id}.csv"'},
        )

    item = _image_to_item(row)
    return item
