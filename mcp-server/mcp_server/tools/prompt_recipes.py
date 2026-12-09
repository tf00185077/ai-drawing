"""MCP submission for a saved prompt recipe."""

from mcp_server.client import get_backend_client


def generate_from_recipe(recipe_id: str) -> dict[str, str]:
    """Submit one local image using the current revision of a saved image recipe.

    Follow the accepted job with wait_for_job, then call gallery_get with the
    canonical PNG artifact ID.
    """
    accepted = get_backend_client().post("recipes/generate", json={"recipe_id": recipe_id})
    return {
        "job_id": accepted["job_id"],
        "status": accepted["status"],
        "next": "Call wait_for_job with this job_id, then gallery_get with the canonical PNG artifact_id.",
    }
