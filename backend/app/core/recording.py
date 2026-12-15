"""
自動記錄 Pipeline
每次生成後寫入參數，圖片存至結構化資料夾。
生圖完成後、LoRA 訓練完成產圖後，呼叫 save() 寫入 GeneratedImage。
"""
import json
from typing import Any

from sqlalchemy.orm import Session

from app.db.models import GeneratedArtifact, GeneratedImage
from app.core.revision_context import canonical_snapshot
from app.schemas.prompt_recipes import RecipeJobSource
from app.services.recipe_capture import RECIPE_SOURCE_KEY, snapshot_recipe_source
from app.services.resource_generation import binding_snapshot


def _json_or_none(value: dict[str, Any] | str | None) -> str | None:
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return value


def _reject_recipe_metadata(value: dict[str, Any] | str | None) -> None:
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except ValueError:
            return
    if isinstance(value, dict) and RECIPE_SOURCE_KEY in value:
        raise ValueError(f"{RECIPE_SOURCE_KEY} is a reserved artifact metadata key")


def save_artifact(
    *,
    gallery_path: str,
    artifact_type: str,
    mime_type: str | None = None,
    job_id: str | None = None,
    source_node_id: str | None = None,
    source_node_type: str | None = None,
    file_size: int | None = None,
    workflow_json: dict[str, Any] | str | None = None,
    prompt: str | None = None,
    negative_prompt: str | None = None,
    metadata: dict[str, Any] | str | None = None,
    fps: float | None = None,
    frame_count: int | None = None,
    duration: float | None = None,
    width: int | None = None,
    height: int | None = None,
    db: Session,
    commit: bool = True,
) -> GeneratedArtifact:
    """Write a generic generated artifact record, optionally in the caller's transaction."""
    _reject_recipe_metadata(metadata)
    record = GeneratedArtifact(
        job_id=job_id,
        artifact_type=artifact_type,
        gallery_path=gallery_path,
        mime_type=mime_type,
        source_node_id=source_node_id,
        source_node_type=source_node_type,
        file_size=file_size,
        workflow_json=_json_or_none(workflow_json),
        prompt=prompt,
        negative_prompt=negative_prompt,
        metadata_json=_json_or_none(metadata),
        fps=fps,
        frame_count=frame_count,
        duration=duration,
        width=width,
        height=height,
    )
    db.add(record)
    if commit:
        db.commit()
        db.refresh(record)
    return record


def save(
    image_path: str,
    *,
    job_id: str | None = None,
    checkpoint: str | None = None,
    lora: str | None = None,
    template: str | None = None,
    diffusion_model: str | None = None,
    text_encoder: str | None = None,
    vae: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    prompt: str | None = None,
    negative_prompt: str | None = None,
    workflow_json: dict[str, Any] | str | None = None,
    source_image: str | None = None,
    source_mask: str | None = None,
    artifact_mime_type: str | None = "image/png",
    artifact_source_node_id: str | None = None,
    artifact_source_node_type: str | None = None,
    artifact_file_size: int | None = None,
    artifact_metadata: dict[str, Any] | str | None = None,
    revision_context: dict[str, Any] | None = None,
    resource_binding: dict[str, Any] | None = None,
    prompt_recipe_source: RecipeJobSource | None = None,
    commit: bool = True,
    db: Session,
) -> GeneratedImage:
    """
    寫入 GeneratedImage 至資料庫。
    圖片檔必須已存至 gallery_dir。
    workflow_json 為實際送出的 ComfyUI workflow（dict 會序列化為 JSON 字串），供忠實重生。

    Returns:
        新增的 GeneratedImage 實例
    """
    _reject_recipe_metadata(artifact_metadata)
    workflow_json = _json_or_none(workflow_json)
    context = canonical_snapshot(revision_context)
    # The reserved key comes only from validated canonical context. Preserve all
    # unrelated metadata; legacy callers without context retain their exact value.
    if context is not None:
        metadata = json.loads(artifact_metadata) if isinstance(artifact_metadata, str) else dict(artifact_metadata or {})
        if not isinstance(metadata, dict):
            raise ValueError("artifact metadata must be an object")
        metadata["revision_context"] = context
        artifact_metadata = metadata
    elif artifact_metadata:
        metadata = json.loads(artifact_metadata) if isinstance(artifact_metadata, str) else artifact_metadata
        if isinstance(metadata, dict) and "revision_context" in metadata:
            raise ValueError("revision_context is a reserved artifact metadata key")
    binding = binding_snapshot(resource_binding)
    if binding is not None:
        metadata = json.loads(artifact_metadata) if isinstance(artifact_metadata, str) else dict(artifact_metadata or {})
        metadata["resource_binding"] = binding
        artifact_metadata = metadata
    elif artifact_metadata:
        metadata = json.loads(artifact_metadata) if isinstance(artifact_metadata, str) else artifact_metadata
        if isinstance(metadata, dict) and "resource_binding" in metadata:
            raise ValueError("resource_binding is a reserved artifact metadata key")
    recipe = None
    if prompt_recipe_source is not None:
        recipe = snapshot_recipe_source(prompt_recipe_source)
        if (
            recipe.sampling.seed_policy != "fixed"
            or (artifact_mime_type, artifact_source_node_type) != ("image/png", "SaveImage")
        ):
            raise ValueError("A recipe source requires a completed canonical PNG and its fixed seed.")
        metadata = json.loads(artifact_metadata) if isinstance(artifact_metadata, str) else artifact_metadata
        if metadata is not None and not isinstance(metadata, dict):
            raise ValueError("artifact metadata must be an object")
        artifact_metadata = {**(metadata or {}), RECIPE_SOURCE_KEY: recipe.model_dump(mode="json")}

    record = GeneratedImage(
        image_path=image_path,
        job_id=job_id,
        checkpoint=checkpoint,
        lora=lora,
        template=template,
        diffusion_model=diffusion_model,
        text_encoder=text_encoder,
        vae=vae,
        seed=seed,
        steps=steps,
        cfg=cfg,
        prompt=prompt,
        negative_prompt=negative_prompt,
        workflow_json=workflow_json,
        source_image=source_image,
        source_mask=source_mask,
        revision_context_json=_json_or_none(context),
    )
    try:
        db.add(record)
        db.flush()
        db.add(
            GeneratedArtifact(
                job_id=job_id,
                artifact_type="image",
                gallery_path=image_path,
                mime_type=artifact_mime_type,
                source_node_id=artifact_source_node_id,
                source_node_type=artifact_source_node_type,
                file_size=artifact_file_size,
                workflow_json=workflow_json,
                prompt=prompt,
                negative_prompt=negative_prompt,
                metadata_json=_json_or_none(artifact_metadata),
            )
        )
        if commit:
            db.commit()
        else:
            db.flush()
    except Exception:
        db.rollback()
        raise
    db.refresh(record)
    return record
