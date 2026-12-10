"""Normalize the generation data a Civitai image page publishes.

Civitai ``meta`` uses A1111-style keys with varying spellings. This module maps
what a recipe can carry onto recipe field names and reports everything else
under ``unapplied`` so nothing out of recipe limits is ever sent silently.
"""
from __future__ import annotations

import math
import re
from typing import Any

from app.services.civitai_sampling import split_sampler_scheduler

_LIMITS = {"width": (256, 2048), "height": (256, 2048), "steps": (1, 150), "cfg": (1.0, 30.0)}
_TRAILING_WEIGHT = re.compile(r"^(.*):\s*(-?\d+(?:\.\d+)?)\s*$", re.DOTALL)
_SIZE = re.compile(r"^\s*(\d+)\s*[xX×]\s*(\d+)\s*$")
_CONSUMED = {"prompt", "negativePrompt", "negative_prompt", "seed", "sampler", "steps", "cfgScale", "CFG scale", "cfg_scale", "Size"}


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
            unapplied[name] = original
        else:
            values[name] = float(value) if name == "cfg" else int(value)

    return {
        "prompt": prompt, "negative_prompt": negative,
        "positive_atoms": split_prompt_atoms(prompt), "negative_atoms": split_prompt_atoms(negative),
        "seed": seed, "sampler_name": sampler_name, "scheduler": scheduler,
        "steps": values["steps"], "cfg": values["cfg"], "width": values["width"], "height": values["height"],
        "unapplied": unapplied,
    }
