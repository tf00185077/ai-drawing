"""Closed resource selectors and Backend-owned generation provenance."""
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictInt, model_validator

from app.schemas.resources import PublicName, RecommendationSourceField
from app.services.civitai_sampling import SamplerName, SchedulerName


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
    apply_trigger_words: StrictBool = True
    apply_recommended_parameters: StrictBool = True


class AppliedTrigger(ClosedResourceValue):
    resource_id: StrictInt = Field(gt=0)
    word: PublicName


class RecommendationSource(ClosedResourceValue):
    resource_id: StrictInt = Field(gt=0)
    source_field: RecommendationSourceField


class AppliedRecommendation(ClosedResourceValue):
    sources: list[RecommendationSource] = Field(min_length=1, max_length=4)


class AppliedSampler(AppliedRecommendation):
    parameter: Literal['sampler_name']
    value: SamplerName


class AppliedScheduler(AppliedRecommendation):
    parameter: Literal['scheduler']
    value: SchedulerName


class AppliedSteps(AppliedRecommendation):
    parameter: Literal['steps']
    value: StrictInt = Field(ge=1, le=150)


class AppliedCfg(AppliedRecommendation):
    parameter: Literal['cfg']
    value: float = Field(ge=1, le=30)


class AppliedWidth(AppliedRecommendation):
    parameter: Literal['width']
    value: StrictInt = Field(ge=256, le=2048)


class AppliedHeight(AppliedRecommendation):
    parameter: Literal['height']
    value: StrictInt = Field(ge=256, le=2048)


AppliedParameter = Annotated[
    AppliedSampler | AppliedScheduler | AppliedSteps | AppliedCfg | AppliedWidth | AppliedHeight,
    Field(discriminator='parameter'),
]
ApplicationParameter = Literal['trigger_words', 'sampler_name', 'scheduler', 'steps', 'cfg', 'width', 'height', 'clip_skip']


class SkippedDefault(ClosedResourceValue):
    parameter: ApplicationParameter
    resource_id: StrictInt = Field(gt=0)
    reason: Literal['disabled', 'workflow_defaults', 'caller_override', 'conflict',
                    'unsupported_value', 'unsupported_parameter']


class ResourceApplication(ClosedResourceValue):
    apply_trigger_words: StrictBool
    apply_recommended_parameters: StrictBool
    trigger_words: list[AppliedTrigger] = Field(max_length=64)
    parameters: list[AppliedParameter] = Field(max_length=6)
    skipped: list[SkippedDefault] = Field(max_length=32)

    @model_validator(mode='after')
    def unique_parameters(self):
        if len({item.parameter for item in self.parameters}) != len(self.parameters):
            raise ValueError('duplicate applied parameter')
        return self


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
    application: ResourceApplication | None = None
