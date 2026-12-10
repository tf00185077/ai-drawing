"""Recipe documents and frozen draft composition."""

from __future__ import annotations

import re
from collections.abc import Callable
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from pydantic import ConfigDict
from sqlalchemy.orm import Session

from app import config
from app.api.generate import prepare_template_generation, submit_template_generation
from app.api.workflow_catalog import generation_object_info
from app.core import workflow
from app.core.queue import GenerateParams, QueueFullError, submit_saved_workflow
from app.core.style_presets import DEFAULT_AGENT_DIR, ProfileNotFoundError, compose_preset
from app.core.workflow_form import RECIPE_FIELDS, build_generation_forms
from app.db.database import get_db
from app.db.models import GeneratedArtifact
from app.schemas.generate import GenerateRequest, GenerateResponse
from app.core.prompt_library_models import PromptFragment
from app.core.prompt_library_store import StoredDocument
from app.services.civitai_generation_data import split_prompt_atoms
from app.schemas.prompt_recipes import (
    DraftComposeRequest,
    DraftComposition,
    ImageRecipe,
    ImageRecipeInputs,
    MigratedPreset,
    RecipeArtifactSave,
    RecipeReplayRequest,
    PromptDraft,
    RecipeGenerateRequest,
    RecipeJobSource,
    RecipeResourceHash,
    SavedRecipeSubmit,
    has_ordered_resource_hashes,
    RecipeDocument,
    RecipeId,
    RecipeList,
    RecipeUpdate,
)
from app.schemas.style_presets import ComposeRequest, ComposeResponse
from app.services.prompt_recipes import RecipeError, RecipeStore, compose_draft, render_recipe_lane, style_preset_for_recipe
from app.services.recipe_capture import eligible_recipe_source
from app.services.style_preset_workflows import StylePresetWorkflowError, load_recipe_preset_workflow
from app.services.recipe_generation import RecipeResourceError, verify_resource_hash
from app.services.resource_generation import ResourceSelectionError


_STRONG_ETAG = re.compile(r'"([0-9a-f]{64})"')


def recipe_http_error(error: RecipeError | RecipeResourceError) -> HTTPException:
    return HTTPException(status_code=error.status, detail=error.detail)


class RecipeRoute(APIRoute):
    def get_route_handler(self) -> Callable:
        handler = super().get_route_handler()

        async def route_handler(request: Request) -> Response:
            try:
                return await handler(request)
            except (RecipeError, RecipeResourceError) as error:
                raise recipe_http_error(error) from None
            except RequestValidationError as error:
                invalid_seed = any(
                    issue["type"] == "recipe_invalid_seed"
                    or issue["loc"][-1:] in {("seed",), ("seed_policy",)}
                    for issue in error.errors()
                )
                code = "recipe_invalid_seed" if invalid_seed else "recipe_invalid"
                raise recipe_http_error(RecipeError(code)) from None
            except QueueFullError:
                raise HTTPException(503, detail={
                    "code": "queue_full",
                    "message": "The local generation queue is full.",
                    "hint": "Wait for an existing job to finish and submit again.",
                }) from None

        return route_handler


router = APIRouter(prefix="/api/recipes", tags=["Recipes"], route_class=RecipeRoute)


def get_recipe_store() -> RecipeStore:
    return RecipeStore(config._PROJECT_ROOT / "prompt_library" / "recipes")


RecipeRepository = Annotated[RecipeStore, Depends(get_recipe_store)]


def _with_etag(response: Response, stored: StoredDocument[RecipeDocument]) -> RecipeDocument:
    response.headers["ETag"] = f'"{stored.etag}"'
    return stored.model


def _prepare_image(
    image: ImageRecipeInputs,
    db: Session,
    *,
    measure: bool,
    pins: list[RecipeResourceHash],
) -> tuple[GenerateParams, RecipeJobSource]:
    selection = image.resource_selection
    if pins:
        if not has_ordered_resource_hashes(image.model_copy(update={"resource_hashes": pins})):
            raise RecipeResourceError("recipe_resource_mismatch")
    expected = {pin.resource_id: pin.sha256 for pin in pins}

    forms = build_generation_forms(
        workflow.WORKFLOWS_DIR, resources={}, object_info=generation_object_info(),
        template_id=image.template,
    )
    form = forms.items[0].recipe if forms.items else None
    if form is None or {field.name for field in form.fields} != RECIPE_FIELDS:
        raise RecipeError("recipe_incompatible_template")
    for field in form.fields:
        if field.kind == "select" and getattr(image.sampling, field.name) not in field.options:
            raise RecipeError("recipe_incompatible_template", hint="Reload the workflow and choose a listed sampler and scheduler.")
    if "strength_clip" not in form.lora_strength_fields and any(
        lora.strength_clip is not None for lora in selection.loras
    ):
        raise RecipeError("recipe_incompatible_template", hint="Remove CLIP strength from this model-only LoRA template.")

    positive = render_recipe_lane(image.positive)
    negative = render_recipe_lane(image.negative)
    if not positive.strip():
        raise RecipeError("recipe_incomplete", hint="Add at least one positive prompt fragment before generating.")
    sampling = image.sampling.model_dump()
    sampling["seed_mode"] = sampling.pop("seed_policy")
    if sampling["seed"] is not None:
        sampling["seed"] = int(sampling["seed"].lstrip("0") or "0")
    request = GenerateRequest(
        template=image.template,
        resource_selection=selection.model_dump(exclude_none=True),
        prompt=positive,
        negative_prompt=negative,
        batch_size=1,
        execution_target="local",
        **sampling,
    )

    def verify(row, projected, path):
        return verify_resource_hash(row, projected, path, measure=measure, expected_sha256=expected.get(row.id))

    try:
        params = prepare_template_generation(request, db, verify_resource=verify)
    except ResourceSelectionError as error:
        if error.detail["code"] in {"resource_not_found", "resource_unavailable"}:
            raise RecipeResourceError("recipe_resource_mismatch") from None
        raise RecipeError("recipe_incompatible_template") from None

    binding = params["resource_binding"]
    bound_loras = binding["loras"]
    if "strength_clip" in form.lora_strength_fields:
        selection = selection.model_copy(update={
            "loras": [
                lora.model_copy(update={"strength_clip": applied["strength_clip"]})
                for lora, applied in zip(selection.loras, bound_loras, strict=True)
            ],
        })
    bound = [binding["checkpoint"], *bound_loras]
    applied_pins = [
        RecipeResourceHash(resource_id=row["resource_id"], sha256=row["sha256"])
        for row in bound
    ]
    if pins and pins != applied_pins:
        raise RecipeResourceError("recipe_resource_mismatch")
    source = RecipeJobSource(
        positive=image.positive,
        negative=image.negative,
        positive_prompt=positive,
        negative_prompt=negative,
        template=image.template,
        resource_selection=selection,
        resource_hashes=applied_pins,
        sampling=image.sampling,
        replaceable_snapshots=image.replaceable_snapshots,
        recipe_id=image.id if isinstance(image, ImageRecipe) and not measure else None,
        recipe_revision=image.revision if isinstance(image, ImageRecipe) and not measure else None,
    )
    return params, source


def _kept_replaceable(old: RecipeDocument, positive: list[PromptFragment]) -> list[str] | None:
    """Keep the stored character split, limited to snapshots still in the edited lane."""
    stored = old.replaceable_snapshots if isinstance(old, ImageRecipe) else None
    if stored is None:
        return None
    present = {fragment.snapshot for fragment in positive}
    return [snapshot for snapshot in stored if snapshot in present]


def _with_character(image: ImageRecipe, character: str) -> ImageRecipe:
    """Swap the replaceable positive fragments for the character atoms, in place."""
    replaceable = set(image.replaceable_snapshots or ())
    removed = [index for index, fragment in enumerate(image.positive) if fragment.snapshot in replaceable]
    if not removed:
        raise RecipeError("recipe_has_no_replaceable_part")
    atoms = [atom for atom in split_prompt_atoms(character) if atom.strip()]
    if not atoms:
        raise RecipeError("recipe_invalid", hint="Provide at least one character prompt atom.")
    first = removed[0]
    order = image.positive[first].order
    inserted = [PromptFragment(kind="literal", snapshot=atom, order=order) for atom in atoms]
    kept = [fragment for fragment in image.positive if fragment.snapshot not in replaceable]
    return image.model_copy(update={
        "positive": [*kept[:first], *inserted, *kept[first:]],
        "replaceable_snapshots": atoms,
    })


@router.get("", response_model=RecipeList)
def list_recipes(store: RecipeRepository) -> RecipeList:
    return RecipeList(items=store.list())


@router.get("/{recipe_id}", response_model=RecipeDocument)
def read_recipe(recipe_id: RecipeId, response: Response, store: RecipeRepository) -> RecipeDocument:
    return _with_etag(response, store.read(recipe_id))


@router.post("", response_model=RecipeDocument, status_code=201)
def create_recipe(
    document: RecipeDocument, response: Response, store: RecipeRepository,
    db: Session = Depends(get_db),
) -> RecipeDocument:
    if isinstance(document, ImageRecipe):
        if document.legacy_source is not None or document.source_artifact_id is not None:
            raise RecipeError("recipe_invalid", hint="Use Save as recipe with a completed artifact to preserve its source.")
        _, prepared = _prepare_image(document, db, measure=True, pins=document.resource_hashes)
        document = document.model_copy(update={
            "resource_selection": prepared.resource_selection,
            "resource_hashes": prepared.resource_hashes,
        })
    elif not isinstance(document, PromptDraft):
        raise RecipeError("recipe_kind_unsupported")
    elif document.legacy_source is not None:
        raise RecipeError("recipe_invalid", hint="Choose a new draft without legacy migration provenance.")
    return _with_etag(response, store.create(document))


@router.post("/generate", response_model=GenerateResponse, status_code=201)
def generate_from_recipe(
    request: RecipeGenerateRequest, store: RecipeRepository, db: Session = Depends(get_db),
) -> GenerateResponse:
    if isinstance(request, SavedRecipeSubmit):
        image = store.read(request.recipe_id).model
        if image.archived:
            raise RecipeError("recipe_archived")
        if not isinstance(image, ImageRecipe):
            raise RecipeError("recipe_incomplete")
        if request.character is not None:
            image = _with_character(image, request.character)
    else:
        image = request.draft
    params, source = _prepare_image(image, db, measure=False, pins=image.resource_hashes)
    params["prompt_recipe_source"] = source.model_dump(mode="json")
    return submit_template_generation(params)


@router.post("/from-artifact", response_model=ImageRecipe, status_code=201)
def save_from_artifact(
    body: RecipeArtifactSave, response: Response, store: RecipeRepository,
    db: Session = Depends(get_db),
) -> RecipeDocument:
    row = db.get(GeneratedArtifact, body.source_artifact_id)
    source = eligible_recipe_source(row) if row is not None else None
    if source is None:
        raise RecipeError("recipe_source_unavailable")
    document = ImageRecipe(
        **source.model_dump(exclude={"recipe_id", "recipe_revision"}),
        kind="image", id=body.id, title=body.title, source_artifact_id=body.source_artifact_id,
    )
    return _with_etag(response, store.create(document))


@router.put("/{recipe_id}", response_model=RecipeDocument)
def update_recipe(
    recipe_id: RecipeId,
    body: RecipeUpdate,
    response: Response,
    store: RecipeRepository,
    if_match: Annotated[list[str] | None, Header()] = None,
    db: Session = Depends(get_db),
) -> RecipeDocument:
    match = _STRONG_ETAG.fullmatch(if_match[0]) if if_match and len(if_match) == 1 else None
    if match is None:
        raise RecipeError("recipe_revision_conflict")
    document = body.document
    current = store.read(recipe_id)
    if current.etag != match[1] or current.model.revision != body.expected_revision:
        raise RecipeError("recipe_revision_conflict")
    if document.id != current.model.id:
        raise RecipeError("recipe_invalid")
    if isinstance(document, ImageRecipe):
        old = current.model
        if "replaceable_snapshots" not in document.model_fields_set:
            document = document.model_copy(update={
                "replaceable_snapshots": _kept_replaceable(old, document.positive),
            })
        archive_only = (
            isinstance(old, ImageRecipe)
            and document.model_dump(exclude={"archived"}) == old.model_dump(exclude={"archived"})
            and not body.rebind_resources
        )
        if not archive_only:
            if not isinstance(old, (PromptDraft, ImageRecipe)):
                raise RecipeError("recipe_kind_unsupported")
            pins = old.resource_hashes if isinstance(old, ImageRecipe) and not body.rebind_resources else []
            _, prepared = _prepare_image(document, db, measure=True, pins=pins)
            document = document.model_copy(update={
                "resource_selection": prepared.resource_selection,
                "resource_hashes": prepared.resource_hashes,
                "legacy_source": old.legacy_source,
                "source_artifact_id": old.source_artifact_id if isinstance(old, ImageRecipe) else None,
            })
            return _with_etag(response, store.update(
                recipe_id, document, body.expected_revision, match[1], prepared_image=True
            ))
    elif body.rebind_resources:
        raise RecipeError("recipe_incomplete")
    elif isinstance(document, PromptDraft) and isinstance(current.model, PromptDraft):
        document = document.model_copy(update={"legacy_source": current.model.legacy_source})
    return _with_etag(response, store.update(recipe_id, document, body.expected_revision, match[1]))


class RecipePresetCompose(ComposeRequest):
    model_config = ConfigDict(extra="forbid")


@router.post("/{recipe_id}/compose", response_model=DraftComposition | ComposeResponse)
def compose_recipe(
    recipe_id: RecipeId, store: RecipeRepository,
    body: DraftComposeRequest | RecipePresetCompose | None = None,
) -> DraftComposition | ComposeResponse:
    document = store.read(recipe_id).model
    if isinstance(document, MigratedPreset):
        if not isinstance(body, RecipePresetCompose):
            raise RecipeError("recipe_invalid", hint="Provide content_prompt and an optional preset profile.")
        try:
            result = compose_preset(
                style_preset_for_recipe(document), body.content_prompt, body.profile, body.overrides
            )
        except ProfileNotFoundError:
            raise RecipeError("recipe_invalid", hint="Choose a profile listed on the migrated preset.") from None
        return ComposeResponse(preset_id=result.preset_id, profile=result.profile, generation=result.generation)
    if isinstance(body, RecipePresetCompose):
        raise RecipeError("recipe_invalid", hint="Use variables only on a migrated template draft.")
    if isinstance(document, ImageRecipe) and not (body and body.variables):
        return DraftComposition(
            positive_prompt=render_recipe_lane(document.positive),
            negative_prompt=render_recipe_lane(document.negative),
        )
    if not isinstance(document, PromptDraft):
        raise RecipeError("recipe_kind_unsupported")
    return compose_draft(document, body.variables if body else {})


@router.post("/{recipe_id}/replay", response_model=GenerateResponse, status_code=202)
def replay_recipe(
    recipe_id: RecipeId, store: RecipeRepository, body: RecipeReplayRequest | None = None
) -> GenerateResponse:
    document = store.read(recipe_id).model
    if document.archived:
        raise RecipeError("recipe_archived")
    if not isinstance(document, MigratedPreset):
        raise RecipeError("recipe_kind_unsupported")
    try:
        graph = load_recipe_preset_workflow(
            DEFAULT_AGENT_DIR, style_preset_for_recipe(document), body.profile if body else None
        )
    except StylePresetWorkflowError as error:
        raise HTTPException(status_code=error.status_code, detail=error.detail()) from None
    return GenerateResponse(job_id=submit_saved_workflow(graph, execution_target="local"))
