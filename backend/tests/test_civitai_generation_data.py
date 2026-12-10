"""Civitai image generation data becomes recipe-safe fields."""
from app.services.civitai_generation_data import normalize_generation_data, split_prompt_atoms


def test_prompt_atoms_split_weighted_groups():
    assert split_prompt_atoms("masterpiece, (red hair, twintails:1.2), BREAK, smile") == [
        "masterpiece", "(red hair:1.2)", "(twintails:1.2)", "smile"]


def test_generation_data_normalizes_and_reports_unapplied():
    data = normalize_generation_data({"prompt": "a, b", "negativePrompt": "c", "seed": 12, "sampler": "DPM++ 2M Karras",
        "steps": 200, "CFG scale": 6, "Size": "832x1216", "Clip skip": 2, "Hires upscale": 1.5})
    assert data["seed"] == "12" and data["sampler_name"] == "dpmpp_2m" and data["scheduler"] == "karras"
    assert (data["width"], data["height"], data["cfg"]) == (832, 1216, 6.0)
    assert data["steps"] is None and data["unapplied"] == {"steps": 200, "Clip skip": 2, "Hires upscale": 1.5}
    assert normalize_generation_data(None) is None
