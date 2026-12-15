"""Typed documents for the checkout-backed prompt recipe collection."""

from __future__ import annotations

import re
from typing import Annotated, Literal

from pydantic import (
    AfterValidator,
    BeforeValidator,
    Field,
    RootModel,
    StrictBool,
    StrictInt,
    StrictStr,
    StringConstraints,
    model_serializer,
    model_validator,
)

from pydantic_core import PydanticCustomError

from app.core.prompt_library_models import (
    CombinationId,
    PromptFragment,
    StrictModel,
    validate_combination_id,
)
from app.schemas.resource_selection import ResourceLoraSelection, ResourceSelection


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
RecipeKind = Literal["draft", "image"]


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
            raise PydanticCustomError("recipe_invalid_seed", "only a fixed seed policy requires a seed")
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


class RecipeLoraSelection(ResourceLoraSelection):
    strength_clip: float | None = Field(default=None, ge=0, le=2)

    @model_validator(mode="before")
    @classmethod
    def default_clip_to_model(cls, raw):
        # Preserve absence for model-only templates. The ordinary binder
        # applies the CLIP default when a template actually uses that input.
        return raw


class RecipeSelection(ResourceSelection):
    loras: list[RecipeLoraSelection]
    apply_trigger_words: Literal[False] = False
    apply_recommended_parameters: Literal[False] = False


class RecipePrompts(StrictModel):
    positive: list[PromptFragment] = Field(default_factory=list)
    negative: list[PromptFragment] = Field(default_factory=list)
    positive_prompt: str = ""
    negative_prompt: str = ""

    @model_validator(mode="after")
    def validate_atoms(self) -> RecipePrompts:
        if any("," in fragment.snapshot for fragment in (*self.positive, *self.negative)):
            raise ValueError("recipe fragments must contain one comma-free atom")
        return self


class PromptDraft(RecipeBase, RecipePrompts):
    kind: Literal["draft"]
    legacy_source: LegacyCombinationSource | None = None
    next_action: str = "Choose a workflow and bind resources and generation settings."


class ImageRecipeInputs(RecipePrompts):
    template: str = Field(min_length=1)
    resource_selection: RecipeSelection
    resource_hashes: list[RecipeResourceHash] = Field(default_factory=list)
    sampling: RecipeSampling
    # Exact positive fragment snapshots that form the character part; a
    # generation with ``character`` substitutes them and keeps the rest.
    replaceable_snapshots: list[str] | None = None
    # Zero-based occurrences in stable render order. An empty list means the
    # last subject fragment was removed, never a fallback to text matching.
    replaceable_positions: list[StrictInt] | None = None

    @model_validator(mode="after")
    def validate_character_positions(self) -> ImageRecipeInputs:
        positions = self.replaceable_positions
        if positions is not None:
            if self.replaceable_snapshots:
                raise ValueError("use either character positions or legacy snapshots")
            if positions != sorted(set(positions)) or any(i < 0 or i >= len(self.positive) for i in positions):
                raise ValueError("character positions must be unique ordered positive fragment indices")
        return self

    @model_serializer(mode="wrap")
    def serialize_positions(self, handler):
        # Older strict recipe readers reject even a null unknown field.
        data = handler(self)
        if self.replaceable_positions is None:
            data.pop("replaceable_positions", None)
        return data


class ImageRecipe(RecipeBase, ImageRecipeInputs):
    kind: Literal["image"]
    shared_style: StrictBool = False
    legacy_source: LegacyCombinationSource | None = None
    source_artifact_id: StrictInt | None = Field(default=None, gt=0)


def _validate_character(value: str | None) -> str | None:
    if value is not None and not value.strip():
        raise ValueError("character must not be blank")
    return value


class SavedRecipeSubmit(StrictModel):
    recipe_id: RecipeId
    character: Annotated[str | None, AfterValidator(_validate_character)] = None


class DraftRecipeSubmit(StrictModel):
    draft: ImageRecipeInputs
    count: StrictInt = Field(default=1, ge=1, le=8)


class SharedStyleDrawOverrides(StrictModel):
    expected_revision: StrictInt = Field(ge=1)
    positive_prompt: StrictStr
    negative_prompt: StrictStr
    width: StrictInt = Field(ge=256, le=2048)
    height: StrictInt = Field(ge=256, le=2048)
    count: StrictInt = Field(ge=1, le=8)


class SharedStyleDrawSubmit(StrictModel):
    recipe_id: RecipeId
    draw_overrides: SharedStyleDrawOverrides


RecipeGenerateRequest = SavedRecipeSubmit | DraftRecipeSubmit | SharedStyleDrawSubmit


class RecipeJobSource(ImageRecipeInputs):
    recipe_id: RecipeId | None = None
    recipe_revision: StrictInt | None = Field(default=None, ge=1)

    @model_validator(mode="after")
    def validate_provenance(self) -> RecipeJobSource:
        if (self.recipe_id is None) != (self.recipe_revision is None):
            raise ValueError("saved recipe source requires both ID and revision")
        if not has_ordered_resource_hashes(self):
            raise ValueError("recipe source requires matching resource hashes")
        return self


def has_ordered_resource_hashes(recipe: ImageRecipeInputs) -> bool:
    selection = recipe.resource_selection
    selected_ids = [selection.checkpoint_id, *(item.resource_id for item in selection.loras)]
    return [pin.resource_id for pin in recipe.resource_hashes] == selected_ids


RecipeDocument = Annotated[
    PromptDraft | ImageRecipe, Field(discriminator="kind")
]


class RecipeFile(RootModel[RecipeDocument]):
    """Validate one complete tagged document with the shared file store."""

    @model_validator(mode="after")
    def validate_resource_hashes(self) -> RecipeFile:
        if isinstance(self.root, ImageRecipe) and not has_ordered_resource_hashes(self.root):
            raise ValueError("stored image recipe requires matching resource hashes")
        return self


class StyleReadiness(StrictModel):
    ready: bool
    code: str | None = None
    hint: str | None = None


class RecipeSummary(RecipeBase):
    kind: RecipeKind
    next_action: str | None = None
    shared_style: bool = False
    style_readiness: StyleReadiness | None = None


class RecipeList(StrictModel):
    items: list[RecipeSummary]


class RecipeUpdate(StrictModel):
    document: RecipeDocument
    expected_revision: StrictInt = Field(ge=1)
    rebind_resources: StrictBool = False


class RecipeArtifactSave(StrictModel):
    id: RecipeId
    title: str = Field(min_length=1)
    source_artifact_id: StrictInt = Field(gt=0, lt=2**63)
    shared_style: StrictBool = False


class DraftComposeRequest(StrictModel):
    variables: dict[str, StrictStr] = Field(default_factory=dict)


class DraftComposition(StrictModel):
    positive_prompt: str
    negative_prompt: str
    variables: list[str] = Field(default_factory=list)
