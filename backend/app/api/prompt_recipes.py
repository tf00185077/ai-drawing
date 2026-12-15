"""Recipe documents and frozen draft composition."""

from __future__ import annotations

import re
from collections import defaultdict, deque
from collections.abc import Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.routing import APIRoute
from sqlalchemy.orm import Session

from app import config
from app.api.generate import prepare_template_generation, submit_template_generation
from app.api.workflow_catalog import generation_object_info
from app.core import workflow
from app.core.queue import GenerateParams, QueueFullError
from app.core.workflow_form import RECIPE_FIELDS, WorkflowRecipeForm, build_generation_forms
from app.db.database import get_db
from app.db.models import GeneratedArtifact
from app.schemas.generate import GenerateRequest, GenerateResponse
from app.core.prompt_atomic import render_prompt_atom
from app.core.prompt_library_models import PromptFragment
from app.core.prompt_library_store import StoredDocument
from app.services.civitai_generation_data import split_prompt_atoms
from app.services.comfy_workflow_clipboard import export_recipe_workflow
from app.schemas.prompt_recipes import (
    DraftComposeRequest,
    DraftComposition,
    ImageRecipe,
    ImageRecipeInputs,
    RecipeArtifactSave,
    PromptDraft,
    RecipeGenerateRequest,
    RecipeJobSource,
    RecipeResourceHash,
    SavedRecipeSubmit,
    SharedStyleDrawOverrides,
    SharedStyleDrawSubmit,
    StyleReadiness,
    has_ordered_resource_hashes,
    RecipeDocument,
    RecipeId,
    RecipeList,
    RecipeSummary,
    RecipeUpdate,
)
from app.services.prompt_recipes import (
    RecipeError, RecipeStore, compose_draft, recipe_metadata_only, render_recipe_lane,
)
from app.services.recipe_capture import eligible_recipe_source
from app.services.recipe_generation import RecipeResourceError, verify_resource_hash
from app.services.resource_generation import ResourceSelectionError
from app.services.series_prompts import swap_series_subject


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


def _recipe_form(image: ImageRecipeInputs, inventory: dict[str, Any]) -> WorkflowRecipeForm:
    forms = build_generation_forms(
        workflow.WORKFLOWS_DIR, resources={}, object_info=inventory,
        template_id=image.template,
    )
    form = forms.items[0].recipe if forms.items else None
    if form is None or {field.name for field in form.fields} != RECIPE_FIELDS:
        raise RecipeError("recipe_incompatible_template")
    for field in form.fields:
        if field.kind == "select" and getattr(image.sampling, field.name) not in field.options:
            raise RecipeError("recipe_incompatible_template", hint="Reload the workflow and choose a listed sampler and scheduler.")
    if "strength_clip" not in form.lora_strength_fields and any(
        lora.strength_clip is not None for lora in image.resource_selection.loras
    ):
        raise RecipeError("recipe_incompatible_template", hint="Remove CLIP strength from this model-only LoRA template.")
    return form


def _shared_style_inventory() -> dict[str, Any]:
    inventory = generation_object_info(force_refresh=True)
    if not isinstance(inventory, dict) or not inventory:
        raise RecipeError("recipe_inventory_unavailable")
    return inventory


def _required_inputs(inventory: dict[str, Any], node: str) -> dict[str, Any]:
    value: Any = inventory.get(node)
    for key in ("input", "required"):
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, dict) else {}


def _check_live_recipe_inputs(
    params: GenerateParams, form: WorkflowRecipeForm, inventory: dict[str, Any]
) -> None:
    graph = params["resolved_resource_workflow"]
    classes = {node["class_type"] for node in graph.values()}
    binding = params["resource_binding"]
    if "UNETLoader" in classes:
        choices = [
            ("UNETLoader", "unet_name", binding["checkpoint"]["locator"]),
            ("CLIPLoader", "clip_name", form.fixed_components["text_encoder"]),
            ("VAELoader", "vae_name", form.fixed_components["vae"]),
        ]
        lora_loader = "LoraLoaderModelOnly"
    else:
        choices = [("CheckpointLoaderSimple", "ckpt_name", binding["checkpoint"]["locator"])]
        lora_loader = "LoraLoader"
    choices.extend((lora_loader, "lora_name", lora["locator"]) for lora in binding["loras"])
    for node, name, locator in choices:
        field = _required_inputs(inventory, node).get(name)
        values = field[0] if isinstance(field, (list, tuple)) and field else None
        if not isinstance(values, (list, tuple)) or locator not in values:
            raise RecipeResourceError("recipe_resource_mismatch")

    if not classes.issubset(inventory):
        raise RecipeError("recipe_incompatible_template", hint="Check that the local ComfyUI has all workflow nodes.")
    latent = "EmptySD3LatentImage" if "EmptySD3LatentImage" in classes else "EmptyLatentImage"
    dimensions = _required_inputs(inventory, latent)
    for axis in ("width", "height"):
        spec = dimensions.get(axis)
        if not isinstance(spec, (list, tuple)) or len(spec) < 2 or not isinstance(spec[1], dict):
            raise RecipeError("recipe_incompatible_template")
        bounds = spec[1]
        size = params[axis]
        minimum = bounds.get("min", 0)
        maximum = bounds.get("max", 2048)
        step = bounds.get("step", 1)
        if not minimum <= size <= maximum or (step > 1 and (size - minimum) % step):
            raise RecipeError("recipe_incompatible_template", hint="Choose dimensions supported by this workflow.")


def _prepare_image(
    image: ImageRecipeInputs,
    db: Session,
    *,
    measure: bool,
    pins: list[RecipeResourceHash],
    inventory: dict[str, Any] | None = None,
) -> tuple[GenerateParams, RecipeJobSource]:
    selection = image.resource_selection
    if pins and not has_ordered_resource_hashes(image.model_copy(update={"resource_hashes": pins})):
        raise RecipeResourceError("recipe_resource_mismatch")
    expected = {pin.resource_id: pin.sha256 for pin in pins}
    form = _recipe_form(image, inventory if inventory is not None else generation_object_info())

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

    if inventory is not None:
        _check_live_recipe_inputs(params, form, inventory)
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
        replaceable_positions=image.replaceable_positions,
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
    if image.replaceable_positions is not None:
        return swap_series_subject(image, character)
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


def _draw_lane(fragments: list[PromptFragment], edited: str) -> list[PromptFragment]:
    if edited == render_recipe_lane(fragments):
        return fragments
    original: dict[str, deque[PromptFragment]] = defaultdict(deque)
    for fragment in sorted(fragments, key=lambda item: item.order):
        atom = render_prompt_atom(fragment.snapshot, fragment.weight).strip()
        original[atom].append(fragment)
    result = []
    for index, atom in enumerate(split_prompt_atoms(edited)):
        matches = original.get(atom)
        result.append(
            matches.popleft().model_copy(update={"order": index}) if matches
            else PromptFragment(kind="literal", snapshot=atom, order=index)
        )
    return result


def _with_draw_overrides(image: ImageRecipe, draw: SharedStyleDrawOverrides) -> ImageRecipe:
    positive = _draw_lane(image.positive, draw.positive_prompt)
    return image.model_copy(update={
        "positive": positive,
        "negative": _draw_lane(image.negative, draw.negative_prompt),
        "replaceable_snapshots": _kept_replaceable(image, positive),
        # A free-form Discord edit carries no fragment identities.
        "replaceable_positions": image.replaceable_positions if positive is image.positive else None,
        "sampling": image.sampling.model_copy(update={
            "width": draw.width, "height": draw.height, "seed_policy": "random", "seed": None,
        }),
    })


def _style_readiness(
    image: ImageRecipe, db: Session, inventory: dict[str, Any] | RecipeError | None,
) -> StyleReadiness:
    try:
        if image.archived:
            raise RecipeError("recipe_archived")
        if isinstance(inventory, RecipeError):
            raise inventory
        _prepare_image(image, db, measure=False, pins=image.resource_hashes, inventory=inventory)
    except (RecipeError, RecipeResourceError) as error:
        return StyleReadiness(ready=False, code=error.detail["code"], hint=error.detail["hint"])
    return StyleReadiness(ready=True)


@router.get("", response_model=RecipeList)
def list_recipes(
    store: RecipeRepository, shared_styles: bool = False, include_style_readiness: bool = False,
    db: Session = Depends(get_db),
) -> RecipeList:
    documents = store.list()
    active_styles = [doc for doc in documents if isinstance(doc, ImageRecipe) and doc.shared_style and not doc.archived]
    inventory = None
    if shared_styles or (include_style_readiness and active_styles):
        try:
            inventory = _shared_style_inventory()
        except RecipeError as error:
            if shared_styles:
                raise
            inventory = error

    items = []
    for document in active_styles if shared_styles else documents:
        shared = isinstance(document, ImageRecipe) and document.shared_style
        readiness = None
        if shared and (shared_styles or include_style_readiness):
            readiness = _style_readiness(document, db, inventory)
            if shared_styles and not readiness.ready:
                continue
        items.append(RecipeSummary(
            id=document.id, kind=document.kind, revision=document.revision, title=document.title,
            archived=document.archived, next_action=getattr(document, "next_action", None),
            shared_style=shared, style_readiness=readiness,
        ))
    return RecipeList(items=items)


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
    inventory = None
    count = 1
    if isinstance(request, (SavedRecipeSubmit, SharedStyleDrawSubmit)):
        image = store.read(request.recipe_id).model
        if image.archived:
            raise RecipeError("recipe_archived")
        if not isinstance(image, ImageRecipe):
            raise RecipeError("recipe_incomplete")
        if isinstance(request, SharedStyleDrawSubmit):
            if not image.shared_style:
                raise RecipeError("recipe_unshared")
            draw = request.draw_overrides
            if image.revision != draw.expected_revision:
                raise RecipeError("recipe_revision_conflict", hint="Reopen /draw and select the style again.")
            image = _with_draw_overrides(image, draw)
            inventory = _shared_style_inventory()
            count = draw.count
        elif request.character is not None:
            image = _with_character(image, request.character)
    else:
        image = request.draft
        count = request.count
        if count > 1 and image.sampling.seed_policy != "random":
            raise RecipeError("recipe_invalid", hint="Use a random seed to generate more than one image.")
    params, source = _prepare_image(image, db, measure=False, pins=image.resource_hashes, inventory=inventory)
    params["prompt_recipe_source"] = source.model_dump(mode="json")
    return submit_template_generation(params, shared_style_count=count)


@router.post("/workflow-clipboard")
def copy_workflow_from_recipe(draft: ImageRecipeInputs, db: Session = Depends(get_db)) -> dict[str, Any]:
    inventory = _shared_style_inventory()
    params, _ = _prepare_image(draft, db, measure=False, pins=draft.resource_hashes, inventory=inventory)
    return export_recipe_workflow(params)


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
        shared_style=body.shared_style,
    )
    return _with_etag(response, store.create(document))


@router.delete("/{recipe_id}", status_code=204)
def delete_recipe(
    recipe_id: RecipeId, store: RecipeRepository,
    if_match: Annotated[list[str] | None, Header()] = None,
) -> Response:
    match = _STRONG_ETAG.fullmatch(if_match[0]) if if_match and len(if_match) == 1 else None
    if match is None:
        raise RecipeError("recipe_revision_conflict")
    store.delete_archived(recipe_id, match[1])
    return Response(status_code=204)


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
        if isinstance(old, ImageRecipe) and old.replaceable_positions is not None:
            if document.replaceable_snapshots:
                raise RecipeError("recipe_invalid", hint="Keep the character split by position.")
            if document.replaceable_positions is None:
                if old.replaceable_positions and document.positive != old.positive:
                    raise RecipeError("recipe_invalid", hint="Include character positions for the edited fragments.")
                document = document.model_copy(update={"replaceable_positions": old.replaceable_positions})
        elif document.replaceable_positions is None and "replaceable_snapshots" not in document.model_fields_set:
            document = document.model_copy(update={
                "replaceable_snapshots": _kept_replaceable(old, document.positive),
            })
        if isinstance(old, ImageRecipe) and "shared_style" not in document.model_fields_set:
            document = document.model_copy(update={"shared_style": old.shared_style})
        metadata_only = (
            isinstance(old, ImageRecipe)
            and recipe_metadata_only(old, document)
            and not body.rebind_resources
        )
        if not metadata_only:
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


@router.post("/{recipe_id}/compose", response_model=DraftComposition)
def compose_recipe(
    recipe_id: RecipeId, store: RecipeRepository,
    body: DraftComposeRequest | None = None,
) -> DraftComposition:
    document = store.read(recipe_id).model
    if isinstance(document, ImageRecipe) and not (body and body.variables):
        return DraftComposition(
            positive_prompt=render_recipe_lane(document.positive),
            negative_prompt=render_recipe_lane(document.negative),
        )
    if not isinstance(document, PromptDraft):
        raise RecipeError("recipe_kind_unsupported")
    return compose_draft(document, body.variables if body else {})
