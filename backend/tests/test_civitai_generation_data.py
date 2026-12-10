"""Civitai image generation data becomes recipe-safe fields."""
from app.services.civitai_generation_data import normalize_generation_data, split_prompt_atoms


def test_prompt_atoms_split_weighted_groups():
    assert split_prompt_atoms("masterpiece, (red hair, twintails:1.2), BREAK, smile") == [
        "masterpiece", "(red hair:1.2)", "(twintails:1.2)", "smile"]


def test_prompt_atoms_are_always_comma_free():
    cases = {
        "(a, b), c": ["(a)", "(b)", "c"],
        "[a, b]": ["[a]", "[b]"],
        "(a, (b, c):1.1)": ["(a:1.1)", "(b:1.1)", "(c:1.1)"],
        "(a, (b, c)), d": ["(a)", "(b)", "(c)", "d"],
        "(a, (b, c:1.3):1.1)": ["(a:1.1)", "(b:1.3)", "(c:1.3)"],
        ":(, a, b": [":(", "a", "b"],
        "(a:1.2)(b, c:1.1)": ["(a:1.2)", "(b:1.1)", "(c:1.1)"],
        "\\(a, b\\), c": ["\\(a", "b\\)", "c"],
        "a\\, b": ["a", "b"],
        "x\\,y, z": ["x", "y", "z"],
        "(a\\, b)": ["(a)", "(b)"],
    }
    for prompt, expected in cases.items():
        atoms = split_prompt_atoms(prompt)
        assert atoms == expected, prompt
        assert not any("," in atom for atom in atoms)


def test_non_finite_numbers_are_unapplied_not_crashes():
    data = normalize_generation_data({"prompt": "a", "steps": "inf", "cfgScale": float("nan")})
    assert data["steps"] is None and data["cfg"] is None
    assert set(data["unapplied"]) == {"steps", "cfg"} and data["unapplied"]["steps"] == "inf"


def test_generation_data_normalizes_and_reports_unapplied():
    data = normalize_generation_data({"prompt": "a, b", "negativePrompt": "c", "seed": 12, "sampler": "DPM++ 2M Karras",
        "steps": 200, "CFG scale": 6, "Size": "832x1216", "Clip skip": 2, "Hires upscale": 1.5,
        "hashes": {"model": "abc"}, "resources": [{"name": "x"}], "civitaiResources": [], "Model": "m", "Model hash": "abc",
        "comfy": "{...}", "workflow": {"nodes": []}})
    assert data["seed"] == "12" and data["sampler_name"] == "dpmpp_2m" and data["scheduler"] == "karras"
    assert (data["width"], data["height"], data["cfg"]) == (832, 1216, 6.0)
    assert data["steps"] is None and data["unapplied"] == {"steps": 200, "Clip skip": 2, "Hires upscale": 1.5}
    assert normalize_generation_data(None) is None
    long = normalize_generation_data({"prompt": "a", "Hires prompt": "x" * 500})["unapplied"]["Hires prompt"]
    assert len(long) <= 201 and long.startswith("x" * 200) and long.endswith("\u2026")


def test_newer_a1111_keys_and_schedule_type_are_applied():
    data = normalize_generation_data({"prompt": "a", "Seed": "7", "Sampler": "DPM++ 2M", "Schedule type": "Karras",
        "Steps": 28, "CFG scale": 5, "Size": "1024x1024"})
    assert (data["seed"], data["sampler_name"], data["scheduler"]) == ("7", "dpmpp_2m", "karras")
    assert (data["steps"], data["cfg"], data["width"]) == (28, 5.0, 1024) and data["unapplied"] == {}
    unknown = normalize_generation_data({"prompt": "a", "sampler": "Euler a", "Schedule type": "Align Your Steps"})
    assert unknown["scheduler"] is None and unknown["unapplied"] == {"Schedule type": "Align Your Steps"}


def test_separate_width_and_height_keys_are_applied():
    data = normalize_generation_data({"prompt": "a", "width": 832, "height": 1024})
    assert (data["width"], data["height"]) == (832, 1024) and data["unapplied"] == {}
