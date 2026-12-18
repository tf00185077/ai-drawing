"""Bounded inputs for the host-local Gallery editor."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.schemas.publishing import SelectionScope

Token = Annotated[str, Field(pattern=r"^[a-zA-Z0-9_-]{1,80}$")]
Digest = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]
AssetKind = Literal["mask", "background", "reference", "lut"]
Settings = Annotated[dict[str, str | int | float | bool | None], Field(max_length=180)]
ImageId = Annotated[int, Field(gt=0, lt=2**63)]
ImageIds = Annotated[list[ImageId], Field(min_length=1, max_length=500)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


class Source(Input):
    source: Token = "original"
    expected_hash: Digest | None = None


class Draft(Source):
    revision: int = Field(ge=0)
    settings: Settings


class Preset(Input):
    name: str = Field(min_length=1, max_length=80)
    settings: Settings
    id: Token | None = None
    revision: int | None = Field(None, ge=1)


class Pin(Input):
    job_id: Token | None
    pin_token: Digest | None = None


class Crop(Input):
    x: float = Field(ge=0, lt=1)
    y: float = Field(ge=0, lt=1)
    width: float = Field(gt=0, le=1)
    height: float = Field(gt=0, le=1)

    @model_validator(mode="after")
    def bounds(self):
        if self.x + self.width > 1.0000001 or self.y + self.height > 1.0000001:
            raise ValueError("The crop must be inside the source image.")
        return self


class Selection(Input):
    image_ids: ImageIds
    source: Literal["original", "working"] = "original"


class SelectedImage(Input):
    image_id: ImageId
    expected_hash: Digest
    pin_token: Digest


class Run(Source):
    request_id: Token
    image_ids: ImageIds
    selection: list[SelectedImage] | None = Field(None, min_length=1, max_length=500)
    settings: Settings
    preview: bool = False
    crop: Crop | None = None
    pin: bool = False
    extra_edges: list[Literal[2048, 4096, 8192]] = Field(default_factory=list, max_length=3)
    expected_scope: SelectionScope | None = None
    preset_id: Token | None = None
    preset_revision: int | None = Field(None, ge=1)

    @model_validator(mode="after")
    def scope(self):
        if len(set(self.image_ids)) != len(self.image_ids):
            raise ValueError("Select each image once.")
        if self.crop and not self.preview:
            raise ValueError("Only previews may use a test crop.")
        if self.preview and (self.pin or self.extra_edges or len(self.image_ids) != 1):
            raise ValueError("Preview a single image and size before saving.")
        if len(self.image_ids) > 1 and (self.settings.get("mask_id") or self.source not in ("original", "working")):
            raise ValueError("Use portable settings and sources for a batch.")
        if bool(self.preset_id) != bool(self.preset_revision):
            raise ValueError("Supply the selected preset and revision together.")
        return self
