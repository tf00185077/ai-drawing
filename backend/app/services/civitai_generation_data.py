"""Normalize the generation data a Civitai image page publishes.

Civitai ``meta`` uses A1111-style keys with varying spellings. This module maps
what a recipe can carry onto recipe field names and reports everything else
under ``unapplied`` so nothing out of recipe limits is ever sent silently.
"""
from __future__ import annotations

import json
import math
import re
from typing import Any

from app.services.civitai_sampling import scheduler_name, split_sampler_scheduler

_LIMITS = {"width": (256, 2048), "height": (256, 2048), "steps": (1, 150), "cfg": (1.0, 30.0)}
_TRAILING_WEIGHT = re.compile(r"^(.*):\s*(-?\d+(?:\.\d+)?)\s*$", re.DOTALL)
_SIZE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$")
# Spellings per field, first match wins: Civitai JSON keys, then A1111/Forge labels.
_KEYS = {
    "seed": ("seed", "Seed"),
    "sampler": ("sampler", "Sampler"),
    "scheduler": ("Schedule type", "scheduler", "Scheduler"),
    "steps": ("steps", "Steps"),
    "cfg": ("cfgScale", "CFG scale", "cfg_scale"),
    "size": ("Size", "size"),
    # Civitai's own generator writes the size as separate numbers.
    "width": ("width",),
    "height": ("height",),
}
_CONSUMED = {"prompt", "negativePrompt", "negative_prompt", *(key for keys in _KEYS.values() for key in keys)}
# Identity and provenance, not settings: resource lists, hashes, model names and
# embedded workflow blobs. The resources are acquired separately, so these are
# never reported as unapplied settings.
_PROVENANCE = frozenset(key.casefold() for key in (
    "hashes", "resources", "civitaiResources", "additionalResources", "Model", "Model hash",
    "VAE hash", "Lora hashes", "TI hashes", "Version", "comfy", "workflow"))
_UNAPPLIED_TEXT_LIMIT = 200


def _first(meta: dict, field: str) -> tuple[str | None, Any]:
    for key in _KEYS[field]:
        if key in meta:
            return key, meta[key]
    return None, None


def _bounded(value: Any) -> Any:
    """Keep a reported value short: long text is cut with an ellipsis marker."""
    if isinstance(value, (dict, list)):
        text = json.dumps(value, ensure_ascii=False, default=str)
        return _bounded(text) if len(text) > _UNAPPLIED_TEXT_LIMIT else value
    if isinstance(value, str) and len(value) > _UNAPPLIED_TEXT_LIMIT:
        return value[:_UNAPPLIED_TEXT_LIMIT] + "\u2026"
    return value


def _parse_parts(text: str):
    """Split on top-level commas into parts of ("t", text) / ("g", open_char, inner) pieces.

    Backslash escapes are literal; returns None when brackets are unbalanced.
    """
    parts: list[list[tuple]] = [[]]
    stack: list[tuple[int, str]] = []
    run_start = 0
    i = 0

    def flush(end: int) -> None:
        if end > run_start:
            parts[-1].append(("t", text[run_start:end]))

    while i < len(text):
        char = text[i]
        if char == "\\" and text[i + 1:i + 2] in ("(", ")", "[", "]"):
            i += 2
            continue
        if char in "([":
            if not stack:
                flush(i)
            stack.append((i, char))
        elif char in ")]":
            if not stack or ("([".index(stack[-1][1]) != ")]".index(char)):
                return None
            start, opener = stack.pop()
            if not stack:
                parts[-1].append(("g", opener, text[start + 1:i]))
                run_start = i + 1
        elif char == "," and not stack:
            flush(i)
            parts.append([])
            run_start = i + 1
        i += 1
    if stack:
        return None
    flush(len(text))
    return parts


def _clean(text: str) -> str:
    """Strip whitespace and the stray backslash an escaped comma leaves behind."""
    text = text.strip()
    return text[:-1].rstrip() if text.endswith("\\") and not text.endswith("\\\\") else text


def _flatten(text: str, kind: str | None, weight: str | None) -> list[str]:
    parts = _parse_parts(text)
    if parts is None:
        return [leaf for leaf in map(_clean, text.split(",")) if leaf and leaf != "BREAK"]
    atoms: list[str] = []
    for part in parts:
        for piece in part:
            if piece[0] == "t":
                leaf = _clean(piece[1])
                if not leaf or leaf == "BREAK":
                    continue
                if kind == "(":
                    atoms.append(f"({leaf}:{weight})" if weight else f"({leaf})")
                elif kind == "[":
                    atoms.append(f"[{leaf}]")
                else:
                    atoms.append(leaf)
                continue
            _, opener, inner = piece
            inner_weight = weight
            explicit = _TRAILING_WEIGHT.match(inner) if opener == "(" else None
            if explicit is not None:
                inner, inner_weight = explicit.group(1), explicit.group(2)
            atoms.extend(_flatten(inner, opener, inner_weight))
    return atoms


def split_prompt_atoms(prompt: str) -> list[str]:
    """Split a prompt into comma-free atoms; group brackets and weights distribute to each inner atom."""
    return _flatten(prompt or "", None, None)


def _number(value: Any) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, str):
        try:
            value = float(value.strip())
        except ValueError:
            return None
    if isinstance(value, (int, float)) and math.isfinite(value):
        return float(value)
    return None


def normalize_generation_data(meta: dict | None) -> dict | None:
    """Map Civitai ``meta`` to recipe fields; out-of-range or unknown values go to ``unapplied``."""
    if not isinstance(meta, dict) or not meta:
        return None
    unapplied: dict[str, Any] = {key: value for key, value in meta.items()
                                 if key not in _CONSUMED and str(key).casefold() not in _PROVENANCE}
    prompt = meta.get("prompt")
    negative = meta.get("negativePrompt", meta.get("negative_prompt"))
    prompt = prompt if isinstance(prompt, str) else ""
    negative = negative if isinstance(negative, str) else ""

    seed: str | None = None
    seed_key, raw_seed = _first(meta, "seed")
    if isinstance(raw_seed, int) and not isinstance(raw_seed, bool) and raw_seed >= 0:
        seed = str(raw_seed)
    elif isinstance(raw_seed, str) and raw_seed.strip().isdecimal():
        seed = str(int(raw_seed.strip()))
    elif raw_seed is not None:
        unapplied[seed_key] = raw_seed

    sampler_name = scheduler = None
    sampler_key, raw_sampler = _first(meta, "sampler")
    if isinstance(raw_sampler, str) and raw_sampler.strip():
        sampler_name, scheduler = split_sampler_scheduler(raw_sampler)
    elif raw_sampler is not None:
        unapplied[sampler_key] = raw_sampler
    # Newer A1111/Forge write the scheduler separately ("Schedule type": "Karras").
    schedule_key, raw_schedule = _first(meta, "scheduler")
    mapped = scheduler_name(raw_schedule) if isinstance(raw_schedule, str) else None
    if mapped is not None:
        scheduler = mapped
    elif raw_schedule is not None:
        unapplied[schedule_key] = raw_schedule

    values: dict[str, Any] = {"steps": None, "cfg": None, "width": None, "height": None}
    candidates: dict[str, tuple[Any, Any]] = {}
    steps_key, raw_steps = _first(meta, "steps")
    if steps_key is not None:
        number = _number(raw_steps)
        candidates["steps"] = (raw_steps, int(number) if number is not None and number == int(number) else None)
    cfg_key, raw_cfg = _first(meta, "cfg")
    if cfg_key is not None:
        candidates["cfg"] = (raw_cfg, _number(raw_cfg))
    size_key, raw_size = _first(meta, "size")
    if size_key is not None:
        size = _SIZE.match(raw_size) if isinstance(raw_size, str) else None
        if size is None:
            unapplied[size_key] = raw_size
        else:
            candidates["width"] = (raw_size, int(size.group(1)))
            candidates["height"] = (raw_size, int(size.group(2)))
    for name in ("width", "height"):
        key, raw = _first(meta, name)
        if key is None or name in candidates:  # "Size" wins when both are present
            continue
        number = _number(raw)
        candidates[name] = (raw, int(number) if number is not None and number == int(number) else None)
    for name, (original, value) in candidates.items():
        low, high = _LIMITS[name]
        if value is None or not low <= value <= high:
            unapplied[name] = original
        else:
            values[name] = float(value) if name == "cfg" else int(value)

    return {
        "prompt": prompt, "negative_prompt": negative,
        "positive_atoms": split_prompt_atoms(prompt), "negative_atoms": split_prompt_atoms(negative),
        "seed": seed, "sampler_name": sampler_name, "scheduler": scheduler,
        "steps": values["steps"], "cfg": values["cfg"], "width": values["width"], "height": values["height"],
        "unapplied": {key: _bounded(value) for key, value in unapplied.items()},
    }
