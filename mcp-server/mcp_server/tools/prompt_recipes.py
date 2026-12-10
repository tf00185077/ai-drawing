"""MCP submission and saving for prompt recipes."""
from __future__ import annotations

from typing import Annotated, Any

from pydantic import Field

from mcp_server.client import get_backend_client
from mcp_server.tools.responses import backend_error_payload, error_payload


def generate_from_recipe(
    recipe_id: str | None = None,
    draft: dict[str, Any] | None = None,
    character: Annotated[str | None, Field(min_length=1)] = None,
) -> dict[str, Any]:
    """Submit one local image from a saved recipe or from an unsaved draft.

    Give exactly one of recipe_id (the current saved revision) or draft (the
    recipe inputs: positive fragments, negative, template, resource_selection,
    sampling, optional replaceable_snapshots). character, only with recipe_id,
    replaces the recipe's replaceable fragments for this one image and never
    edits the saved recipe. Follow the accepted job with wait_for_job, then call
    gallery_get with the canonical PNG artifact ID. A draft generation with a
    fixed seed can be kept with recipe_save.

    draft keys: positive and negative (fragment lists), template,
    resource_selection, sampling, resource_hashes and replaceable_snapshots.
    sampling.seed_policy must be "fixed" with sampling.seed set, or the result
    cannot be saved. resource_hashes pins each selected resource in selection
    order ({resource_id, sha256}); take them from a saved recipe's
    resource_hashes or resource_records. replaceable_snapshots lists the exact
    positive fragment texts that form the character part, which a later
    character argument replaces.
    """
    tool = "generate_from_recipe"
    recipe_id = (recipe_id or "").strip() or None
    if (recipe_id is None) == (draft is None):
        return error_payload(tool, "request_validation_failed", "Give exactly one of recipe_id or draft.")
    if character is not None and recipe_id is None:
        return error_payload(tool, "request_validation_failed", "character is only valid with recipe_id.")
    body: dict[str, Any] = {"draft": draft} if draft is not None else {"recipe_id": recipe_id}
    if character is not None:
        body["character"] = character
    try:
        accepted = get_backend_client().post("recipes/generate", json=body)
    except Exception as exc:
        return backend_error_payload(tool, exc)
    return {
        "job_id": accepted["job_id"],
        "status": accepted["status"],
        "next": "Call wait_for_job with this job_id, then gallery_get with the canonical PNG artifact_id.",
    }


def recipe_save(
    source_artifact_id: Annotated[int, Field(strict=True, gt=0)],
    recipe_id: Annotated[str, Field(min_length=1, max_length=64)],
    title: Annotated[str, Field(min_length=1, max_length=200)],
    shared_style: bool = False,
) -> dict[str, Any]:
    """Save a finished recipe image as a reusable recipe.

    source_artifact_id is the canonical PNG artifact of a job generated through
    generate_from_recipe with a fixed seed. The recipe keeps that image's prompt,
    resources, sampling and replaceable part. Set shared_style=true when asked
    to share the style with Discord /draw and Prompt Workbench. Returns the
    recipe_id, revision and shared_style after saving.
    """
    tool = "recipe_save"
    try:
        saved = get_backend_client().post("recipes/from-artifact", json={
            "id": recipe_id, "title": title, "source_artifact_id": source_artifact_id,
            "shared_style": shared_style,
        })
    except Exception as exc:
        return backend_error_payload(tool, exc)
    return {
        "ok": True, "tool": tool, "recipe_id": saved["id"],
        "revision": saved["revision"], "shared_style": saved["shared_style"],
    }
