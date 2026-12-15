"""Resolve a series with the same resource semantics as a single saved recipe."""

from pathlib import Path

from app.config import get_settings
from app.core.resources import _split_dirs
from app.schemas.prompt_recipes import ImageRecipe
from app.services.prompt_recipes import RecipeError
from app.services.recipe_generation import RecipeResourceError
from app.services.series_prompts import compose_series_image


def _fixed_files(graph: dict) -> dict:
    """Identify the exact split-model components used by the pinned template."""
    settings = get_settings()
    roles = {
        "CLIPLoader": ("clip_name", settings.comfyui_text_encoders_dir),
        "VAELoader": ("vae_name", settings.comfyui_vae_dir),
    }
    files = {}
    for key, node in graph.items():
        if node["class_type"] not in roles:
            continue
        field, roots = roles[node["class_type"]]
        try:
            name = node["inputs"][field]
            path = next(p for root in _split_dirs(roots) if (p := Path(root) / name).is_file())
            stat = path.stat()
        except (OSError, StopIteration, KeyError):
            raise RecipeResourceError("recipe_resource_mismatch") from None
        files[key] = [str(path.resolve()), stat.st_size, stat.st_mtime_ns, stat.st_ino]
    return files


def prepare(image: ImageRecipe, db, *, inventory=None):
    # Use ordinary recipe admission, including the existing ordered SHA-256 pins.
    from app.api.prompt_recipes import _prepare_image

    params, source = _prepare_image(image, db, measure=False, pins=image.resource_hashes, inventory=inventory)
    graph = params["resolved_resource_workflow"]
    params["prompt_recipe_source"] = source
    return params, {
        "resources": params["resource_binding"],
        "workflow": graph,
        "components": _fixed_files(graph),
    }


def frozen_params(run, item, db):
    style = ImageRecipe.model_validate(run.recipe)
    entry = item.entry["e"] if item.entry["id"] is not None else None
    image = compose_series_image(style, run.subject, entry)
    image = image.model_copy(update={"sampling": image.sampling.model_copy(
        update={"seed_policy": "fixed", "seed": item.seed}
    )})
    params, binding = prepare(image, db)
    if binding != run.binding or params["prompt"] != item.entry["positive_prompt"]:
        raise RecipeError("recipe_incompatible_template", hint="Restore the original workflow and pinned resources.")
    return params
