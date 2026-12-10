"""Export prepared image recipe graphs as editable ComfyUI workflow JSON."""

from __future__ import annotations

import random
from collections import defaultdict
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from math import isfinite
from typing import TYPE_CHECKING, Any
from uuid import uuid4

from app.core.workflow import apply_params
from app.services.prompt_recipes import RecipeError

if TYPE_CHECKING:
    from app.core.queue import GenerateParams


@dataclass(frozen=True)
class NodeShape:
    inputs: tuple[tuple[str, str], ...] = ()
    outputs: tuple[str, ...] = ()
    widgets: tuple[str, ...] = ()


# Node sockets and widgets use ComfyUI's separate, ordered UI representations.
# SaveImage and PreviewImage expose an image output named 'images'.
_SAMPLER_INPUTS = (
    ("model", "MODEL"), ("positive", "CONDITIONING"), ("negative", "CONDITIONING"), ("latent_image", "LATENT"),
)
_LATENT_SHAPE = NodeShape(outputs=("LATENT",), widgets=("width", "height", "batch_size"))
_NODE_SHAPES = {
    "CheckpointLoaderSimple": NodeShape(outputs=("MODEL", "CLIP", "VAE"), widgets=("ckpt_name",)),
    "CLIPLoader": NodeShape(outputs=("CLIP",), widgets=("clip_name", "type", "device")),
    "CLIPTextEncode": NodeShape((("clip", "CLIP"),), ("CONDITIONING",), ("text",)),
    "EmptyLatentImage": _LATENT_SHAPE,
    "EmptySD3LatentImage": _LATENT_SHAPE,
    "KSampler": NodeShape(
        _SAMPLER_INPUTS, ("LATENT",), ("seed", "steps", "cfg", "sampler_name", "scheduler", "denoise"),
    ),
    "LoraLoader": NodeShape(
        (("model", "MODEL"), ("clip", "CLIP")), ("MODEL", "CLIP"), ("lora_name", "strength_model", "strength_clip"),
    ),
    "LoraLoaderModelOnly": NodeShape((("model", "MODEL"),), ("MODEL",), ("lora_name", "strength_model")),
    "PreviewImage": NodeShape((("images", "IMAGE"),), ("IMAGE",)),
    "SaveImage": NodeShape((("images", "IMAGE"),), ("IMAGE",), ("filename_prefix",)),
    "UNETLoader": NodeShape(outputs=("MODEL",), widgets=("unet_name", "weight_dtype")),
    "VAEDecode": NodeShape((("samples", "LATENT"), ("vae", "VAE")), ("IMAGE",)),
    "VAELoader": NodeShape(outputs=("VAE",), widgets=("vae_name",)),
}
_MAX_BROWSER_INTEGER = 2**53 - 1


def export_recipe_workflow(params: GenerateParams) -> dict[str, Any]:
    seed = params.get("seed")
    if seed is not None and seed > _MAX_BROWSER_INTEGER:
        raise RecipeError("recipe_clipboard_seed_out_of_range")
    graph = apply_params(
        params["resolved_resource_workflow"],
        checkpoint=params.get("checkpoint"),
        loras=params.get("loras"),
        prompt=params["prompt"],
        negative_prompt=params.get("negative_prompt"),
        seed=seed if seed is not None else random.randrange(2**32),
        steps=params.get("steps", 20),
        cfg=params.get("cfg", 7.0),
        width=params.get("width"),
        height=params.get("height"),
        batch_size=params.get("batch_size"),
        sampler_name=params.get("sampler_name"),
        scheduler=params.get("scheduler"),
        denoise=params.get("denoise"),
    )
    return _editable_workflow(graph, seed_control="fixed" if seed is not None else "randomize")


def _editable_workflow(graph: dict[str, Any], *, seed_control: str) -> dict[str, Any]:
    unsupported = "recipe_clipboard_workflow_unsupported"
    nodes: dict[str, dict[str, Any]] = {}
    for new_id, (node_id, item) in enumerate(graph.items(), start=1):
        node_type = item["class_type"]
        shape = _NODE_SHAPES.get(node_type)
        inputs = item["inputs"]
        if shape is None or inputs.keys() != {name for name, _ in shape.inputs} | set(shape.widgets):
            raise RecipeError(unsupported)
        widgets = [inputs[name] for name in shape.widgets]
        if any(type(value) not in (str, int, float, bool) or isinstance(value, float) and not isfinite(value)
               for value in widgets):
            raise RecipeError(unsupported)
        if node_type == "KSampler":
            widgets.insert(1, seed_control)

        nodes[node_id] = {
            "id": new_id,
            "type": node_type,
            "size": [320, max(120, 48 + 28 * (len(shape.inputs) + len(widgets) + len(shape.outputs)))],
            "flags": {},
            "mode": 0,
            "inputs": [{"name": name, "type": kind, "link": None} for name, kind in shape.inputs],
            "outputs": [
                {"name": "images" if node_type in {"PreviewImage", "SaveImage"} else kind,
                 "type": kind, "links": []}
                for kind in shape.outputs
            ],
            "properties": {"Node name for S&R": node_type},
            "widgets_values": widgets,
        }
        metadata = item.get("_meta")
        title = metadata.get("title") if isinstance(metadata, dict) else None
        if node_type in {"LoraLoader", "LoraLoaderModelOnly"}:
            nodes[node_id]["title"] = "Load LoRA"
        elif isinstance(title, str) and title:
            nodes[node_id]["title"] = title

    dependencies: dict[str, set[str]] = {node_id: set() for node_id in nodes}
    links = []
    for node_id, node in nodes.items():
        for target_slot, port in enumerate(node["inputs"]):
            connection = graph[node_id]["inputs"][port["name"]]
            if not isinstance(connection, list) or len(connection) != 2:
                raise RecipeError(unsupported)
            source_id, source_slot = connection
            if not isinstance(source_id, str) or source_id not in nodes or type(source_slot) is not int:
                raise RecipeError(unsupported)
            source = nodes[source_id]
            if not 0 <= source_slot < len(source["outputs"]):
                raise RecipeError(unsupported)
            output = source["outputs"][source_slot]
            if output["type"] != port["type"]:
                raise RecipeError(unsupported)
            link_id = len(links) + 1
            links.append([link_id, source["id"], source_slot, node["id"], target_slot, port["type"]])
            output["links"].append(link_id)
            port["link"] = link_id
            dependencies[node_id].add(source_id)

    columns: dict[str, int] = {}
    offsets: dict[int, int] = defaultdict(int)
    try:
        for order, node_id in enumerate(TopologicalSorter(dependencies).static_order()):
            column = max((columns[parent] + 1 for parent in dependencies[node_id]), default=0)
            columns[node_id] = column
            node = nodes[node_id]
            node["pos"] = [column * 380, offsets[column]]
            node["order"] = order
            offsets[column] += node["size"][1] + 48
    except CycleError:
        raise RecipeError(unsupported) from None

    return {
        "id": str(uuid4()),
        "revision": 0,
        "last_node_id": len(nodes),
        "last_link_id": len(links),
        "nodes": list(nodes.values()),
        "links": links,
        "groups": [],
        "config": {},
        "extra": {},
        "version": 0.4,
    }
