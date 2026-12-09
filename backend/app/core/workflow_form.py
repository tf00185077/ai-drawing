"""Describe text-only workflows as generation forms for UI and agents."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.workflow_manifest import WorkflowManifest, load_manifests
from app.services.resource_generation import recipe_graph_nodes

EXTERNAL_IO = {"image_ref", "pose_ref", "mask", "first_frame", "last_frame", "video_ref", "audio_ref"}
EXTERNAL_CONDITIONING = {"controlnet_pose", "pose_transfer"}
RECIPE_FIELDS = {"seed", "steps", "cfg", "sampler_name", "scheduler", "denoise", "width", "height"}


class WorkflowParameterDescriptor(BaseModel):
    name: str
    kind: Literal["number", "select", "lora_list", "seed"]
    default: Any | None = None
    defaults: list[Any] = Field(default_factory=list)
    options: list[str] = Field(default_factory=list)
    minimum: float | None = None
    maximum: float | None = None
    step: float | None = None
    slot_count: int | None = None


class WorkflowRecipeForm(BaseModel):
    fields: list[WorkflowParameterDescriptor]
    min_loras: int
    max_loras: int | None
    lora_strength_fields: list[Literal["strength_model", "strength_clip"]]
    fixed_components: dict[Literal["text_encoder", "vae"], str]


class WorkflowGenerationForm(BaseModel):
    id: str
    display_name: str
    description: str
    model_family: str
    modality: Literal["txt2img"] = "txt2img"
    io: list[str]
    fields: list[WorkflowParameterDescriptor]
    recipe: WorkflowRecipeForm | None = None


class GenerationFormsResponse(BaseModel):
    items: list[WorkflowGenerationForm]
    capability_source: Literal["live", "fallback"] = "fallback"


def _values(workflow: dict[str, Any], class_types: set[str], key: str) -> list[Any]:
    values = []
    for node in workflow.values():
        if node.get("class_type") in class_types and key in node.get("inputs", {}):
            value = node["inputs"][key]
            if value not in values:
                values.append(value)
    return values


def _recipe_form(
    manifest: WorkflowManifest,
    workflow: dict[str, Any],
    legacy_fields: list[WorkflowParameterDescriptor],
) -> WorkflowRecipeForm | None:
    declared = manifest.recipe_fields
    if not declared or not set(declared) <= RECIPE_FIELDS:
        return None
    nodes = recipe_graph_nodes(manifest, workflow)
    if nodes is None:
        return None

    by_name = {field.name: field for field in legacy_fields}
    fields = []
    for name in declared:
        field = by_name.get(name)
        if field is None:
            return None
        default = field.default
        if name == "seed":
            if type(default) is not int or not 0 <= default < 2**63:
                return None
            field = field.model_copy(update={
                "default": str(default), "defaults": [str(default)], "options": ["fixed", "random"],
            })
        elif field.kind == "select":
            if not isinstance(default, str) or not default:
                return None
            if not field.options:
                field = field.model_copy(update={"options": [default]})
        elif type(default) not in (int, float):
            return None
        fields.append(field)

    fixed_components = {}
    if "UNETLoader" in nodes:
        for name, node_type, input_name in (
            ("text_encoder", "CLIPLoader", "clip_name"),
            ("vae", "VAELoader", "vae_name"),
        ):
            value = workflow[nodes[node_type][0]]["inputs"].get(input_name)
            if not isinstance(value, str) or not value:
                return None
            fixed_components[name] = value
        min_loras = len(nodes.get("LoraLoaderModelOnly", []))
        strength_fields = ["strength_model"] if min_loras else []
    else:
        min_loras = len(nodes.get("LoraLoader", []))
        strength_fields = ["strength_model", "strength_clip"] if min_loras else []

    return WorkflowRecipeForm(
        fields=fields,
        min_loras=min_loras,
        max_loras=None if min_loras else 0,
        lora_strength_fields=strength_fields,
        fixed_components=fixed_components,
    )


def build_generation_forms(
    workflows_dir: Path, *, resources: dict[str, list[str]], object_info: dict[str, Any],
    template_id: str | None = None,
) -> GenerationFormsResponse:
    items = []
    sampler_schema = object_info.get("KSampler", {}).get("input", {}).get("required", {})
    for loaded in load_manifests(workflows_dir, template_id=template_id):
        manifest = loaded.manifest
        if not (loaded.valid and not manifest.deprecated and manifest.modality == "txt2img" and "text" in manifest.io and not set(manifest.io) & EXTERNAL_IO and not set(manifest.conditioning) & EXTERNAL_CONDITIONING):
            continue
        try:
            workflow = json.loads((workflows_dir / f"{manifest.id}.json").read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if not isinstance(workflow, dict) or not all(
            isinstance(node, dict) and isinstance(node.get("inputs", {}), dict)
            for node in workflow.values()
        ):
            continue
        specs = [
            ("checkpoint", "select", {"CheckpointLoaderSimple"}, "ckpt_name", "checkpoints"),
            ("diffusion_model", "select", {"UNETLoader"}, "unet_name", "diffusion_models"),
            ("text_encoder", "select", {"CLIPLoader"}, "clip_name", "text_encoders"),
            ("vae", "select", {"VAELoader"}, "vae_name", "vaes"),
            ("seed", "seed", {"KSampler"}, "seed", None),
            ("steps", "number", {"KSampler"}, "steps", None),
            ("cfg", "number", {"KSampler"}, "cfg", None),
            ("sampler_name", "select", {"KSampler"}, "sampler_name", None),
            ("scheduler", "select", {"KSampler"}, "scheduler", None),
            ("denoise", "number", {"KSampler"}, "denoise", None),
            ("width", "number", {"EmptyLatentImage", "EmptySD3LatentImage"}, "width", None),
            ("height", "number", {"EmptyLatentImage", "EmptySD3LatentImage"}, "height", None),
            ("batch_size", "number", {"EmptyLatentImage", "EmptySD3LatentImage"}, "batch_size", None),
        ]
        fields = []
        for name, kind, classes, key, resource_key in specs:
            values = _values(workflow, classes, key)
            if not values:
                continue
            options = list(resources.get(resource_key, [])) if resource_key else []
            schema = sampler_schema.get(name)
            if isinstance(schema, (list, tuple)) and schema and isinstance(schema[0], list):
                options = list(schema[0])
            fields.append(WorkflowParameterDescriptor(name=name, kind=kind, default=values[0] if len(values) == 1 else None, defaults=values, options=options))
        items.append(WorkflowGenerationForm(
            id=manifest.id,
            display_name=manifest.id.replace("_", " "),
            description=manifest.description,
            model_family=manifest.model_family,
            io=list(manifest.io),
            fields=fields,
            recipe=_recipe_form(manifest, workflow, fields),
        ))
    return GenerationFormsResponse(items=items, capability_source="live" if object_info else "fallback")
