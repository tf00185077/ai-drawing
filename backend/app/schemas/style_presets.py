"""
風格預設目錄 API 的 Request/Response 結構
對應 docs/api-contract.md 模組「Style Preset Catalog」
"""
from typing import Any

from pydantic import BaseModel, Field


class StylePresetSummary(BaseModel):
    """list 端點的輕量 preset 條目（不含完整 prompt / 參數）。"""

    id: str
    name: str
    chinese_name: str | None = None
    profiles: list[str] = Field(default_factory=list)
    note_path: str | None = None
    template: str | None = None
    checkpoint: str | None = None
    lora: str | None = None
    loras: list[dict[str, Any]] = Field(default_factory=list)
    diffusion_model: str | None = None


class StylePresetListResponse(BaseModel):
    """GET /api/style-presets/ 的 Response"""

    items: list[StylePresetSummary]


class ComposeRequest(BaseModel):
    """POST /api/style-presets/{preset_id}/compose 的 Request"""

    content_prompt: str = Field(..., min_length=1, description="使用者想在這張圖中呈現的內容")
    profile: str | None = None
    overrides: dict[str, Any] = Field(default_factory=dict)


class ComposeResponse(BaseModel):
    """compose 的 Response：可直接交給 generate_image 的 generation payload。"""

    preset_id: str
    profile: str | None = None
    generation: dict[str, Any]
