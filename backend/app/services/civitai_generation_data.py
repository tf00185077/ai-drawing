"""Normalize the generation data a Civitai image page publishes.

Civitai ``meta`` uses A1111-style keys with varying spellings. This module maps
what a recipe can carry onto recipe field names and reports everything else
under ``unapplied`` so nothing out of recipe limits is ever sent silently.
"""
from __future__ import annotations

import re
from typing import Any

from app.services.civitai_sampling import split_sampler_scheduler

_LIMITS = {"width": (256, 2048), "height": (256, 2048), "steps": (1, 150), "cfg": (1.0, 30.0)}
_WEIGHTED = re.compile(r"^\((.*):\s*(-?\d+(?:\.\d+)?)\)$", re.DOTALL)
_SIZE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$")
_CONSUMED = {"prompt", "negativePrompt", "negative_prompt", "seed", "sampler", "steps", "cfgScale", "CFG scale", "cfg_scale", "Size"}


def _top_level_split(text: str) -> list[str]:
    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for char in text:
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return [part.strip() for part in parts]


def split_prompt_atoms(prompt: str) -> list[str]:
    """Split a prompt into comma-free atoms; weighted groups spread their weight."""
    atoms: list[str] = []
    for part in _top_level_split(prompt or ""):
        if not part or part == "BREAK":
            continue
        weighted = _WEIGHTED.match(part)
        if weighted is None:
            atoms.append(part)
            continue
        inner = [item for item in _top_level_split(weighted.group(1)) if item and item != "BREAK"]
        atoms.extend(f"({item}:{weighted.group(2)})" for item in inner)
    return atoms


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.strip())
        except ValueError:
            return None
    return None


def normalize_generation_data(meta: dict | None) -> dict | None:
    """Map Civitai ``meta`` to recipe fields; out-of-range or unknown values go to ``unapplied``."""
    if not isinstance(meta, dict) or not meta:
        return None
    unapplied: dict[str, Any] = {key: value for key, value in meta.items() if key not in _CONSUMED}
    prompt = meta.get("prompt")
    negative = meta.get("negativePrompt", meta.get("negative_prompt"))
    prompt = prompt if isinstance(prompt, str) else ""
    negative = negative if isinstance(negative, str) else ""

    seed: str | None = None
    raw_seed = meta.get("seed")
    if isinstance(raw_seed, int) and not isinstance(raw_seed, bool) and raw_seed >= 0:
        seed = str(raw_seed)
    elif isinstance(raw_seed, str) and raw_seed.strip().isdecimal():
        seed = str(int(raw_seed.strip()))
    elif raw_seed is not None:
        unapplied["seed"] = raw_seed

    sampler_name = scheduler = None
    raw_sampler = meta.get("sampler")
    if isinstance(raw_sampler, str) and raw_sampler.strip():
        sampler_name, scheduler = split_sampler_scheduler(raw_sampler)
    elif raw_sampler is not None:
        unapplied["sampler"] = raw_sampler

    values: dict[str, Any] = {"steps": None, "cfg": None, "width": None, "height": None}
    candidates: dict[str, tuple[Any, Any]] = {}
    if "steps" in meta:
        number = _number(meta["steps"])
        candidates["steps"] = (meta["steps"], int(number) if number is not None and number == int(number) else None)
    for key in ("cfgScale", "CFG scale", "cfg_scale"):
        if key in meta:
            candidates["cfg"] = (meta[key], _number(meta[key]))
            break
    if "Size" in meta:
        size = _SIZE.match(meta["Size"]) if isinstance(meta["Size"], str) else None
        if size is None:
            unapplied["Size"] = meta["Size"]
        else:
            candidates["width"] = (meta["Size"], int(size.group(1)))
            candidates["height"] = (meta["Size"], int(size.group(2)))
    for name, (original, value) in candidates.items():
        low, high = _LIMITS[name]
        if value is None or not low <= value <= high:
            unapplied[name] = original if name in {"steps", "cfg"} else value if value is not None else original
        else:
            values[name] = float(value) if name == "cfg" else int(value)

    return {
        "prompt": prompt, "negative_prompt": negative,
        "positive_atoms": split_prompt_atoms(prompt), "negative_atoms": split_prompt_atoms(negative),
        "seed": seed, "sampler_name": sampler_name, "scheduler": scheduler,
        "steps": values["steps"], "cfg": values["cfg"], "width": values["width"], "height": values["height"],
        "unapplied": unapplied,
    }
