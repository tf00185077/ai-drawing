"""Closed MCP input shape; Backend alone resolves resource identity and binding."""
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator


class SelectionValue(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True, allow_inf_nan=False)


class ResourceLoraSelection(SelectionValue):
    resource_id: StrictInt = Field(gt=0)
    strength_model: float = Field(default=1.0, ge=0, le=2)
    strength_clip: float = Field(default=1.0, ge=0, le=2)

    @model_validator(mode='before')
    @classmethod
    def default_clip_to_model(cls, raw):
        if isinstance(raw, dict) and 'strength_clip' not in raw:
            return {**raw, 'strength_clip': raw.get('strength_model', 1.0)}
        return raw


class ResourceSelection(SelectionValue):
    checkpoint_id: StrictInt = Field(gt=0)
    loras: list[ResourceLoraSelection] = Field(max_length=1)
    apply_trigger_words: StrictBool = True
    apply_recommended_parameters: StrictBool = True
