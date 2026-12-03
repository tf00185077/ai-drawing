"""Closed resource selectors and Backend-owned generation provenance."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, StrictInt, model_validator


class ClosedResourceValue(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)


class ResourceLoraSelection(ClosedResourceValue):
    resource_id: StrictInt = Field(gt=0)
    strength_model: float = Field(default=1.0, ge=0, le=2)
    strength_clip: float = Field(default=1.0, ge=0, le=2)

    @model_validator(mode='before')
    @classmethod
    def default_clip_to_model(cls, raw):
        if isinstance(raw, dict) and 'strength_clip' not in raw:
            return {**raw, 'strength_clip': raw.get('strength_model', 1.0)}
        return raw


class ResourceSelection(ClosedResourceValue):
    checkpoint_id: StrictInt = Field(gt=0)
    loras: list[ResourceLoraSelection] = Field(max_length=1)


class BoundResource(ClosedResourceValue):
    resource_id: StrictInt = Field(gt=0)
    locator: str
    sha256: str | None = Field(pattern=r'^[0-9a-f]{64}$')
    sha256_verified: bool | None


class BoundLora(BoundResource):
    strength_model: float = Field(ge=0, le=2)
    strength_clip: float = Field(ge=0, le=2)


class ResourceBinding(ClosedResourceValue):
    schema_version: Literal[1] = 1
    template: Literal['default', 'default_lora']
    model_family: Literal['sdxl']
    checkpoint: BoundResource
    loras: list[BoundLora] = Field(max_length=1)
