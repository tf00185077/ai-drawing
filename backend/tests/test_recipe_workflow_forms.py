import json
from pathlib import Path
from shutil import copyfile

from app.core.workflow_form import build_generation_forms


def test_recipe_forms_only_offer_controls_supported_by_exact_id_generation(tmp_path):
    source = Path(__file__).resolve().parents[1] / "workflows"
    anima = "gen_txt2img_anima_lora_model_only"
    for template_id in ("default", "default_lora", anima):
        for extension in (".json", ".meta.json"):
            filename = f"{template_id}{extension}"
            copyfile(source / filename, tmp_path / filename)

    invalid_sidecar = tmp_path / "default_lora.meta.json"
    invalid_manifest = json.loads(invalid_sidecar.read_text(encoding="utf-8"))
    invalid_manifest["recipe_fields"] = ["batch_size"]
    invalid_sidecar.write_text(json.dumps(invalid_manifest), encoding="utf-8")

    anima_graph_path = tmp_path / f"{anima}.json"
    anima_graph = json.loads(anima_graph_path.read_text(encoding="utf-8"))
    sampler = next(node for node in anima_graph.values() if node["class_type"] == "KSampler")
    sampler["inputs"]["seed"] = 2**63 - 1
    anima_graph_path.write_text(json.dumps(anima_graph), encoding="utf-8")

    forms = build_generation_forms(
        tmp_path,
        resources={"checkpoints": ["installed.safetensors"]},
        object_info={
            "KSampler": {"input": {"required": {"sampler_name": [["sa_solver_pece", "dpmpp_2m"]]}}}
        },
    )
    by_id = {form.id: form for form in forms.items}

    sdxl_recipe = by_id["default"].recipe
    assert sdxl_recipe is not None
    assert (sdxl_recipe.min_loras, sdxl_recipe.max_loras) == (0, 0)
    assert sdxl_recipe.lora_strength_fields == []
    assert sdxl_recipe.fixed_components == {}
    assert by_id["default_lora"].recipe is None
    legacy_checkpoint = next(field for field in by_id["default_lora"].fields if field.name == "checkpoint")
    assert legacy_checkpoint.options == ["installed.safetensors"]

    anima_recipe = by_id[anima].recipe
    assert anima_recipe is not None
    assert (anima_recipe.min_loras, anima_recipe.max_loras) == (1, None)
    assert anima_recipe.lora_strength_fields == ["strength_model"]
    assert anima_recipe.fixed_components == {
        "text_encoder": "qwen_3_06b_base.safetensors",
        "vae": "qwen_image_vae.safetensors",
    }
    fields = {field.name: field for field in anima_recipe.fields}
    assert fields.keys() == {"seed", "steps", "cfg", "sampler_name", "scheduler", "denoise", "width", "height"}
    assert fields["seed"].default == "9223372036854775807"
    assert fields["seed"].defaults == ["9223372036854775807"]
    assert fields["seed"].options == ["fixed", "random"]
    assert fields["sampler_name"].options == ["sa_solver_pece", "dpmpp_2m"]
    assert fields["scheduler"].options == ["simple"]
