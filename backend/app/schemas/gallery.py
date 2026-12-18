"""
圖庫 API 的 Request/Response 結構
對應 docs/api-contract.md 模組 2
"""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, StrictInt, StrictStr

from app.schemas.execution import ExecutionTarget
from app.schemas.generate import RevisionContext


class GalleryItem(BaseModel):
    """單張圖片記錄，對應 GeneratedImage"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: str | None = None
    revision_context: RevisionContext | None = None
    revision_context_error: str | None = None
    image_path: str
    image_url: str | None = None  # 前端顯示用，/gallery/ 開頭
    retouch: dict[str, str | bool] | None = None
    checkpoint: str | None = None
    lora: str | None = None
    template: str | None = None
    diffusion_model: str | None = None
    text_encoder: str | None = None
    vae: str | None = None
    seed: int | None = None
    steps: int | None = None
    cfg: float | None = None
    prompt: str | None = None
    negative_prompt: str | None = None
    created_at: datetime
    publish_state: dict | None = None  # {approved, batch_id, published}; filled by the list endpoint


class GalleryBatchChoice(BaseModel):
    id: int
    name: str | None
    status: str
    count: int


class GalleryListResponse(BaseModel):
    """GET /api/gallery/ 的 Response"""

    items: list[GalleryItem]
    total: int
    status_counts: dict[str, int] = Field(default_factory=dict)
    folders_enabled: bool = False
    matching_ids: list[int] | None = None
    batches: list[GalleryBatchChoice] = Field(default_factory=list)


class ImageDetail(GalleryItem):
    """GET /api/gallery/{id} 的 Response，與 GalleryItem 同構"""

    pass


class RerunRequest(BaseModel):
    """POST /api/gallery/{id}/rerun 的 Request Body（可選參數）"""

    execution_target: ExecutionTarget = "local"


class RerunResponse(BaseModel):
    """POST /api/gallery/{id}/rerun 的 Response"""

    job_id: str
    status: str = "queued"
    message: str | None = None
    revision_context: RevisionContext | None = None
    revision_context_error: str | None = None


class ArtifactSummary(BaseModel):
    """GeneratedArtifact summary for job status responses."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    job_id: str | None = None
    revision_context: RevisionContext | None = None
    revision_context_error: str | None = None
    artifact_type: str
    mime_type: str | None = None
    gallery_path: str
    artifact_url: str | None = None
    file_size: int | None = None
    source_node_id: str | None = None
    source_node_type: str | None = None
    created_at: datetime


class VideoResourceProvenance(BaseModel):
    resource_id: StrictInt = Field(gt=0)
    sha256: StrictStr = Field(pattern=r"^[0-9a-f]{64}$")


class VideoProvenance(BaseModel):
    """Source and verified resources recorded for a fixed-profile video."""

    phase4_profile: StrictStr = Field(min_length=1)
    source_image_artifact_id: StrictInt = Field(gt=0, lt=2**63)
    execution_target: Literal["local"]
    seed: StrictInt = Field(ge=0)
    resource_bindings: dict[
        Literal["diffusion_model", "text_encoder", "vae", "frame_interpolation"], VideoResourceProvenance
    ]


class ArtifactDetail(ArtifactSummary):
    """GET /api/gallery/artifacts/{id} 的 Response."""

    local_path: str | None = None
    workflow_json: str | None = None
    prompt: str | None = None
    negative_prompt: str | None = None
    metadata_json: str | None = None
    can_save_as_recipe: bool = False
    fps: float | None = None
    frame_count: int | None = None
    duration: float | None = None
    width: int | None = None
    height: int | None = None
    video_provenance: VideoProvenance | None = None
