"""Typed documents for the checkout-backed prompt recipe collection."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
    JsonValue,
    RootModel,
    StrictInt,
    StrictStr,
    StringConstraints,
    model_validator,
)

from app.core.prompt_library_models import (
    CombinationId,
    PromptFragment,
    StrictModel,
    validate_combination_id,
)
from app.schemas.resource_selection import ResourceSelection


_RESERVED_WINDOWS_NAME = re.compile(r"(?i:CON|PRN|AUX|NUL|COM[1-9¹²³]|LPT[1-9¹²³])")
_MAX_COMPONENT_LENGTH = 255
_MAX_SEED = "9223372036854775807"


def validate_recipe_id(value: object) -> str:
    normalized = validate_combination_id(value)
    filename = f"{normalized}.json"
    if (
        _RESERVED_WINDOWS_NAME.fullmatch(normalized)
        or len(filename.encode("utf-8")) > _MAX_COMPONENT_LENGTH
        or len(filename.encode("utf-16-le")) // 2 > _MAX_COMPONENT_LENGTH
    ):
        raise ValueError("recipe ID is not a portable filename")
    return normalized


def _validate_fixed_seed(value: str) -> str:
    if not (value.isascii() and value.isdecimal()):
        raise ValueError("fixed seed must be an ASCII decimal string")
    magnitude = value.lstrip("0") or "0"
    if len(magnitude) > len(_MAX_SEED) or (
        len(magnitude) == len(_MAX_SEED) and magnitude > _MAX_SEED
    ):
        raise ValueError("fixed seed exceeds the signed 64-bit range")
    return magnitude


RecipeId = Annotated[str, BeforeValidator(validate_recipe_id)]
FixedSeed = Annotated[StrictStr, AfterValidator(_validate_fixed_seed)]
ResourceDigest = Annotated[str, StringConstraints(strict=True, pattern=r"^[0-9a-f]{64}$")]
RecipeKind = Literal["draft", "image", "preset"]


class LegacyCombinationSource(StrictModel):
    kind: Literal["combination"]
    id: CombinationId
    legacy_template: bool
    positive_prompt_snapshot: str
    negative_prompt_snapshot: str
    description_zh: str | None = None
    aliases: list[str] = Field(default_factory=list)
    keywords: list[str] = Field(default_factory=list)
    order: int | None = None


class LegacyPresetSource(StrictModel):
    kind: Literal["preset"]
    id: str


class RecipeSampling(StrictModel):
    seed_policy: Literal["fixed", "random"]
    seed: FixedSeed | None = None
    sampler_name: str = Field(min_length=1)
    scheduler: str = Field(min_length=1)
    steps: StrictInt = Field(ge=1, le=150)
    cfg: float = Field(ge=1, le=30)
    denoise: float = Field(ge=0, le=1)
    width: StrictInt = Field(ge=256, le=2048)
    height: StrictInt = Field(ge=256, le=2048)

    @model_validator(mode="after")
    def validate_seed_policy(self) -> RecipeSampling:
        if (self.seed_policy == "fixed") != (self.seed is not None):
            raise ValueError("only the fixed seed policy requires a seed")
        return self


class RecipeResourceHash(StrictModel):
    resource_id: StrictInt = Field(gt=0)
    sha256: ResourceDigest


class RecipeBase(StrictModel):
    schema_version: Literal[1] = 1
    id: RecipeId
    revision: StrictInt = Field(default=1, ge=1)
    title: str = Field(min_length=1)
    archived: bool = False


class RecipePrompts(RecipeBase):
    positive: list[PromptFragment] = Field(default_factory=list)
    negative: list[PromptFragment] = Field(default_factory=list)
    positive_prompt: str = ""
    negative_prompt: str = ""

    @model_validator(mode="after")
    def validate_atoms(self) -> RecipePrompts:
        if any("," in fragment.snapshot for fragment in (*self.positive, *self.negative)):
            raise ValueError("recipe fragments must contain one comma-free atom")
        return self


class PromptDraft(RecipePrompts):
    kind: Literal["draft"]
    legacy_source: LegacyCombinationSource | None = None
    next_action: str = "Choose a workflow and bind resources and generation settings."


class ImageRecipe(RecipePrompts):
    kind: Literal["image"]
    template: str = Field(min_length=1)
    resource_selection: ResourceSelection
    resource_hashes: list[RecipeResourceHash]
    sampling: RecipeSampling
    source_artifact_id: StrictInt | None = Field(default=None, gt=0)


class MigratedPreset(RecipeBase):
    kind: Literal["preset"]
    legacy_source: LegacyPresetSource
    preset: dict[str, JsonValue]
    next_action: str = "Bind the preset to resources and generation settings to create an image recipe."


RecipeDocument = Annotated[
    PromptDraft | ImageRecipe | MigratedPreset, Field(discriminator="kind")
]


class RecipeFile(RootModel[RecipeDocument]):
    """Validate one complete tagged document with the shared file store."""


class RecipeSummary(RecipeBase):
    kind: RecipeKind
    next_action: str | None = None


class RecipeList(StrictModel):
    items: list[RecipeSummary]


class RecipeUpdate(StrictModel):
    document: RecipeDocument
    expected_revision: StrictInt = Field(ge=1)


class DraftComposeRequest(StrictModel):
    variables: dict[str, StrictStr] = Field(default_factory=dict)


class DraftComposition(StrictModel):
    positive_prompt: str
    negative_prompt: str
    variables: list[str] = Field(default_factory=list)
