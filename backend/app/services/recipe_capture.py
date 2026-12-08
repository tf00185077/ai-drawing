"""Capture a recipe's effective settings and read its private Gallery source."""

from __future__ import annotations

import json
from collections.abc import Mapping
from copy import deepcopy
from io import BytesIO
from typing import Any

from PIL import Image

from app.core.workflow import get_sampling_params_from_workflow
from app.db.models import GeneratedArtifact
from app.schemas.prompt_recipes import RecipeJobSource


RECIPE_SOURCE_KEY = "prompt_recipe_source"


def snapshot_recipe_source(source: RecipeJobSource | dict[str, Any]) -> RecipeJobSource:
    """Revalidate and detach data before handing it to the queue."""
    data = source.model_dump() if isinstance(source, RecipeJobSource) else deepcopy(source)
    return RecipeJobSource.model_validate(data)


def canonical_recipe_output(
    workflow: Mapping[str, Any],
    artifacts: list[dict[str, Any]],
) -> dict[str, Any]:
    save_nodes = [key for key, node in workflow.items() if node.get("class_type") == "SaveImage"]
    if len(save_nodes) != 1:
        raise ValueError("A recipe workflow must contain one SaveImage node.")
    outputs = [artifact for artifact in artifacts if artifact.get("source_node_id") == save_nodes[0]]
    if len(outputs) != 1:
        raise ValueError("Recipe generation must return exactly one SaveImage output.")
    artifact = outputs[0]
    if (
        artifact.get("type") != "output"
        or artifact.get("source_node_type") != "SaveImage"
        or artifact.get("artifact_type") != "image"
        or artifact.get("mime_type") != "image/png"
    ):
        raise ValueError("The recipe output must be a PNG saved by the workflow.")
    return artifact


def validate_recipe_png(data: bytes) -> None:
    """Check PNG structure and decode the pixels before recording it."""
    try:
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            image.verify()
        with Image.open(BytesIO(data), formats=("PNG",)) as image:
            image.load()
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("The recipe output is not a decodable PNG.") from None


def capture_effective_recipe_source(
    source: RecipeJobSource,
    workflow: Mapping[str, Any],
) -> RecipeJobSource:
    sampling = get_sampling_params_from_workflow(workflow)
    seed = sampling.get("seed")
    latents = [
        node["inputs"] for node in workflow.values()
        if node.get("class_type") in {"EmptyLatentImage", "EmptySD3LatentImage"}
    ]
    if type(seed) is not int or len(latents) != 1 or latents[0].get("batch_size") != 1:
        raise ValueError("The compiled recipe has no supported seed or single-image latent.")
    data = source.model_dump()
    data["sampling"] = {
        **sampling,
        "seed_policy": "fixed",
        "seed": str(seed),
        "width": latents[0].get("width"),
        "height": latents[0].get("height"),
    }
    return RecipeJobSource.model_validate(data)


def _artifact_metadata(value: str | None) -> dict[str, Any] | None:
    if value is None:
        return None
    try:
        data = json.loads(value)
    except (TypeError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def eligible_recipe_source(row: GeneratedArtifact) -> RecipeJobSource | None:
    """Read a validated source only from a canonical saved image."""
    if (row.artifact_type, row.mime_type, row.source_node_type) != ("image", "image/png", "SaveImage"):
        return None
    metadata = _artifact_metadata(row.metadata_json)
    if metadata is None or RECIPE_SOURCE_KEY not in metadata:
        return None
    try:
        source = RecipeJobSource.model_validate(metadata[RECIPE_SOURCE_KEY])
    except ValueError:
        return None
    return source if source.sampling.seed_policy == "fixed" else None


def public_artifact_metadata(value: str | None) -> str | None:
    metadata = _artifact_metadata(value)
    if metadata is None or RECIPE_SOURCE_KEY not in metadata:
        return value
    del metadata[RECIPE_SOURCE_KEY]
    return json.dumps(metadata, ensure_ascii=False)
