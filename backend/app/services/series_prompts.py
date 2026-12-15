"""Compose literal series prompts and retain the subject's exact occurrences."""

from __future__ import annotations

from app.core.prompt_atomic import split_prompt_atoms
from app.core.prompt_library_models import PromptFragment
from app.schemas.prompt_recipes import ImageRecipe
from app.services.prompt_recipes import RecipeError, render_recipe_lane


def _literal_block(text: str) -> list[PromptFragment]:
    # Ignore separators at block boundaries only. Do not parse weights, trim
    # nonblank atoms or normalize internal punctuation and whitespace.
    atoms = split_prompt_atoms(text)
    start, end = 0, len(atoms)
    while start < end and not atoms[start].strip():
        start += 1
    while end > start and not atoms[end - 1].strip():
        end -= 1
    atoms = atoms[start:end]
    if not atoms or any(not atom.strip() for atom in atoms):
        raise RecipeError("recipe_invalid", hint="Provide nonblank comma-separated prompt fragments.")
    return [PromptFragment(kind="literal", snapshot=atom) for atom in atoms]


def _insert_subject(image: ImageRecipe, subject: str, e: str | None, *, require_slot: bool) -> ImageRecipe:
    ordered = sorted(image.positive, key=lambda fragment: fragment.order)
    if image.replaceable_positions is None:
        legacy = set(image.replaceable_snapshots or ())
        removed = {i for i, fragment in enumerate(ordered) if fragment.snapshot in legacy}
    else:
        removed = set(image.replaceable_positions)
    if not removed and require_slot:
        raise RecipeError("recipe_has_no_replaceable_part")

    first = min(removed, default=len(ordered))
    kept = [fragment for i, fragment in enumerate(ordered) if i not in removed]
    character = _literal_block(subject)
    entry = _literal_block(e) if e is not None else []
    combined = [*kept[:first], *character, *entry, *kept[first:]]
    positive = [fragment.model_copy(update={"order": i}) for i, fragment in enumerate(combined)]
    return image.model_copy(update={
        "positive": positive,
        "positive_prompt": render_recipe_lane(positive),
        "replaceable_positions": list(range(first, first + len(character))),
        "replaceable_snapshots": None,
    })


def compose_series_image(image: ImageRecipe, subject: str, e: str | None) -> ImageRecipe:
    """Insert the subject and optional new entry, retaining any earlier entries."""
    return _insert_subject(image, subject, e, require_slot=False)


def swap_series_subject(image: ImageRecipe, subject: str) -> ImageRecipe:
    """Ordinary single-image swap on a style derived from a series result."""
    return _insert_subject(image, subject, None, require_slot=True)
