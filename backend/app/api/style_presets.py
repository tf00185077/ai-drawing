"""Keep the two preset routes used by Discord over migrated recipe records."""

from fastapi import APIRouter, HTTPException

from app.api.prompt_recipes import RecipeRepository, RecipeRoute
from app.core.style_presets import ProfileNotFoundError, build_summary, compose_preset, is_valid_preset_id
from app.schemas.prompt_recipes import MigratedPreset
from app.schemas.style_presets import ComposeRequest, ComposeResponse, StylePresetListResponse, StylePresetSummary
from app.services.prompt_recipes import RecipeError, style_preset_for_recipe


router = APIRouter(prefix="/api/style-presets", tags=["Style presets"], route_class=RecipeRoute)


@router.get("/", response_model=StylePresetListResponse)
def list_style_presets(store: RecipeRepository) -> StylePresetListResponse:
    return StylePresetListResponse(items=[
        StylePresetSummary(**build_summary(style_preset_for_recipe(document)))
        for document in store.list_migrated_presets()
    ])


@router.post("/{preset_id}/compose", response_model=ComposeResponse)
def compose_style_preset(preset_id: str, body: ComposeRequest, store: RecipeRepository) -> ComposeResponse:
    if not is_valid_preset_id(preset_id):
        raise RecipeError("recipe_not_found")
    document = store.read(f"preset-{preset_id}").model
    if not isinstance(document, MigratedPreset) or document.legacy_source.id != preset_id or document.archived:
        raise RecipeError("recipe_not_found")
    try:
        result = compose_preset(style_preset_for_recipe(document), body.content_prompt, body.profile, body.overrides)
    except ProfileNotFoundError as exc:
        raise HTTPException(422, detail=f"Preset {preset_id} has no profile {exc.profile}. Available profiles: {exc.available}.") from None
    return ComposeResponse(preset_id=result.preset_id, profile=result.profile, generation=result.generation)
