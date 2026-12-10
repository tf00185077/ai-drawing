from __future__ import annotations

import hashlib
import json

import pytest
from sqlalchemy import select

from app.api import generate, prompt_recipes
from app.config import get_settings
from app.core import queue, workflow
from app.db import database
from app.db.models import DownloadedResource, GeneratedArtifact
from app.main import app
from app.schemas.resources import ResourceMetadata
from app.services.prompt_recipes import RecipeStore

from .test_recipe_capture import RecipeExecution


@pytest.fixture
def recipe_generation(client, tmp_path, monkeypatch):
    model = tmp_path / "checkpoint.safetensors"
    model.write_bytes(b"checkpoint example")
    recorded_sha = hashlib.sha256(model.read_bytes()).hexdigest()
    with database.SessionLocal() as session:
        row = DownloadedResource(
            resource_name="checkpoint",
            resource_type="checkpoint",
            source_url="https://example.invalid/resource",
            status="installed",
            local_path=str(model),
            sha256=recorded_sha,
            metadata_json=ResourceMetadata(origin="legacy_notes", base_model="SDXL 1.0").model_dump_json(),
        )
        session.add(row)
        session.commit()
        resource_id = row.id
    settings = get_settings()
    monkeypatch.setattr(settings, "comfyui_checkpoints_dir", str(tmp_path))
    monkeypatch.setattr(settings, "file_digest_cache_path", str(tmp_path / "recipe-digests.json"))
    monkeypatch.setitem(app.dependency_overrides, prompt_recipes.get_recipe_store, lambda: RecipeStore(tmp_path / "recipes"))
    submitted = []

    def submit(params):
        submitted.append(params)
        return "recipe-job"

    monkeypatch.setattr(generate, "submit", submit)
    document = {
        "id": "cup",
        "kind": "image",
        "title": "Cup",
        "positive": [{"kind": "literal", "snapshot": "a cup"}],
        "negative": [],
        "template": "default",
        "resource_selection": {"checkpoint_id": resource_id, "loras": []},
        "sampling": {
            "seed_policy": "fixed", "seed": "9223372036854775807", "width": 512, "height": 512,
            "steps": 20, "cfg": 7, "denoise": 1, "sampler_name": "dpmpp_2m", "scheduler": "normal",
        },
    }
    return document, resource_id, submitted


def test_recipe_admission_pins_then_preserves_a_lossless_seed(client, recipe_generation):
    document, resource_id, submitted = recipe_generation
    saved = client.post("/api/recipes", json=document)
    assert saved.status_code == 201, saved.text
    assert saved.json()["resource_hashes"][0]["resource_id"] == resource_id

    response = client.post("/api/recipes/generate", json={"recipe_id": "cup"})
    assert response.status_code == 201, response.text
    assert response.json()["job_id"] == "recipe-job"
    assert submitted[0]["seed"] == 2**63 - 1
    assert submitted[0]["negative_prompt"] == ""
    assert submitted[0]["resource_binding"]["application"]["apply_trigger_words"] is False


def test_krea_turbo_recipe_binds_split_model_and_model_only_lora(
    client, recipe_generation, tmp_path, monkeypatch,
):
    document, _, submitted = recipe_generation
    settings = get_settings()
    for role in ("diffusion_models", "loras", "text_encoders", "vae"):
        root = tmp_path / role
        root.mkdir()
        monkeypatch.setattr(settings, f"comfyui_{role}_dir", str(root))
    (tmp_path / "text_encoders" / "qwen3vl_4b_fp8_scaled.safetensors").write_bytes(b"encoder")
    (tmp_path / "vae" / "qwen_image_vae.safetensors").write_bytes(b"vae")

    pins = []
    with database.SessionLocal() as session:
        for directory, role, name, base_model in (
            ("diffusion_models", "diffusion_model", "selected-turbo.safetensors", "Krea 2 Turbo"),
            ("loras", "lora", "cinevivid.safetensors", "Krea 2"),
        ):
            model = tmp_path / directory / name
            model.write_bytes(name.encode())
            digest = hashlib.sha256(name.encode()).hexdigest()
            row = DownloadedResource(
                resource_name=name, resource_type=role, status="installed", local_path=str(model),
                source_url=f"https://example.invalid/{name}", sha256=digest,
                metadata_json=ResourceMetadata(origin="civitai_provider", base_model=base_model).model_dump_json(),
            )
            session.add(row)
            session.flush()
            pins.append({"resource_id": row.id, "sha256": digest})
        session.commit()

    draft = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    draft.update(
        template="gen_txt2img_krea2_turbo_lora_model_only",
        resource_selection={
            "checkpoint_id": pins[0]["resource_id"],
            "loras": [{"resource_id": pins[1]["resource_id"], "strength_model": 0.75}],
        },
    )
    draft["sampling"].update(
        width=1024, height=1536, steps=8, cfg=1.0, sampler_name="euler", scheduler="simple",
    )
    measured = client.post("/api/recipes", json={**document, **draft})
    assert measured.status_code == 201, measured.text
    draft["resource_hashes"] = measured.json()["resource_hashes"]

    response = client.post("/api/recipes/generate", json={"draft": draft})

    assert response.status_code == 201, response.text
    params, = submitted
    compiled = workflow.apply_params(
        params["resolved_resource_workflow"], checkpoint=params["checkpoint"], loras=params["loras"],
        width=params["width"], height=params["height"],
    )
    nodes = {node["class_type"]: node["inputs"] for node in compiled.values()}
    assert nodes["UNETLoader"]["unet_name"] == "selected-turbo.safetensors"
    assert nodes["LoraLoaderModelOnly"]["lora_name"] == "cinevivid.safetensors"
    assert nodes["LoraLoaderModelOnly"]["strength_model"] == 0.75
    assert "strength_clip" not in nodes["LoraLoaderModelOnly"]
    assert nodes["EmptyLatentImage"] == {"width": 1024, "height": 1536, "batch_size": 1}
    assert params["prompt_recipe_source"]["resource_hashes"] == pins


def test_recipe_rejects_invalid_seed_before_admission(client, recipe_generation):
    document, _, submitted = recipe_generation
    document = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    document["sampling"]["seed"] = "9223372036854775808"
    response = client.post("/api/recipes/generate", json={"draft": document})
    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "recipe_invalid_seed"

    assert submitted == []


def test_recipe_rejects_missing_resource_before_admission(client, recipe_generation):
    document, _, submitted = recipe_generation
    document = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    document["resource_selection"]["checkpoint_id"] = 2**63 - 1
    response = client.post("/api/recipes/generate", json={"draft": document})
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "recipe_resource_mismatch"
    assert submitted == []


def test_ready_image_update_writes_the_backend_render(client, recipe_generation):
    document, _, _ = recipe_generation
    created = client.post("/api/recipes", json=document)
    assert created.status_code == 201, created.text
    edited = created.json()
    edited["positive"][0]["snapshot"] = "an updated cup"
    edited["positive_prompt"] = "stale editor rendering"
    saved = client.put("/api/recipes/cup", headers={"If-Match": created.headers["ETag"]}, json={
        "document": edited, "expected_revision": edited["revision"],
    })
    assert saved.status_code == 200, saved.text
    assert saved.json()["positive_prompt"] == "an updated cup"
    assert client.get("/api/recipes/cup").json()["positive_prompt"] == "an updated cup"


def test_recipe_rejects_a_sampler_outside_the_template_choices(client, recipe_generation):
    document, _, submitted = recipe_generation
    draft = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    draft["sampling"]["sampler_name"] = "not_a_sampler"
    response = client.post("/api/recipes/generate", json={"draft": draft})
    assert response.status_code == 409, response.text
    assert response.json()["detail"]["code"] == "recipe_incompatible_template"
    assert submitted == []


def test_ready_recipe_ignores_an_unrelated_invalid_template(client, recipe_generation, tmp_path, monkeypatch):
    document, _, _ = recipe_generation
    adjacent = tmp_path / "workflows"
    adjacent.mkdir()
    original = workflow.WORKFLOWS_DIR
    for name in ("default.json", "default.meta.json", "anima.meta.json"):
        (adjacent / name).write_bytes((original / name).read_bytes())
    (adjacent / "anima.json").write_text("{ incomplete", encoding="utf-8")
    monkeypatch.setattr(workflow, "WORKFLOWS_DIR", adjacent)

    saved = client.post("/api/recipes", json=document)
    assert saved.status_code == 201, saved.text


@pytest.mark.parametrize("bad_document", ["graph", "manifest"])
def test_recipe_refuses_a_malformed_selected_workflow(client, recipe_generation, tmp_path, monkeypatch, bad_document):
    document, _, submitted = recipe_generation
    adjacent = tmp_path / "workflows"
    adjacent.mkdir()
    original = workflow.WORKFLOWS_DIR
    graph = json.loads((original / "default.json").read_bytes())
    manifest = json.loads((original / "default.meta.json").read_bytes())
    if bad_document == "graph":
        next(iter(graph.values()))["inputs"] = None
    else:
        manifest["conditioning"] = 5
    (adjacent / "default.json").write_text(json.dumps(graph), encoding="utf-8")
    (adjacent / "default.meta.json").write_text(json.dumps(manifest), encoding="utf-8")
    monkeypatch.setattr(workflow, "WORKFLOWS_DIR", adjacent)

    rejected = client.post("/api/recipes", json=document)
    assert rejected.status_code == 409, rejected.text
    assert rejected.json()["detail"]["code"] == "recipe_incompatible_template"
    assert submitted == []


@pytest.fixture
def shared_style(client, recipe_generation, monkeypatch):
    document, resource_id, submitted = recipe_generation
    inventory = {
        **dict.fromkeys(("KSampler", "CLIPTextEncode", "VAEDecode", "SaveImage"), {}),
        "CheckpointLoaderSimple": {"input": {"required": {"ckpt_name": [["checkpoint.safetensors"]]}}},
        "EmptyLatentImage": {"input": {"required": {
            name: ["INT", {"min": 16, "max": 4096, "step": 8}] for name in ("width", "height")
        }}},
    }
    monkeypatch.setattr(prompt_recipes, "_shared_style_inventory", lambda: inventory, raising=False)
    saved = client.post("/api/recipes", json={
        **document, "shared_style": True, "replaceable_snapshots": ["a cup"],
        "positive": [{"kind": "literal", "snapshot": "a cup", "weight": 1.25}],
        "negative": [{"kind": "literal", "snapshot": "blurry", "weight": 1.25}],
    })
    assert saved.status_code == 201, saved.text
    return saved, resource_id, submitted, inventory


def _draw(revision=1, **overrides):
    return {"recipe_id": "cup", "draw_overrides": {
        "expected_revision": revision, "positive_prompt": "glazed, (a cup:1.25)", "negative_prompt": "",
        "width": 768, "height": 640, "count": 1, **overrides,
    }}


def test_shared_draw_applies_only_temporary_overrides(client, shared_style):
    saved, _, submitted, _ = shared_style
    response = client.post("/api/recipes/generate", json=_draw())
    assert response.status_code == 201, response.text
    params, = submitted
    assert (params["prompt"], params["negative_prompt"], params["width"], params["height"]) == (
        "glazed,(a cup:1.25)", "", 768, 640,
    )
    assert params["seed_mode"] == "random" and "seed" not in params
    assert params["steps"] == saved.json()["sampling"]["steps"]
    source = params["prompt_recipe_source"]
    assert (source["recipe_id"], source["recipe_revision"]) == ("cup", 1)
    assert source["replaceable_snapshots"] == ["a cup"]
    assert source["positive"][1]["weight"] == 1.25
    assert source["resource_hashes"] == saved.json()["resource_hashes"]
    after = client.get("/api/recipes/cup")
    assert after.headers["etag"] == saved.headers["etag"]
    assert after.json() == saved.json()


def test_shared_draw_refuses_stale_inactive_or_unavailable_choices(client, shared_style):
    saved, _, submitted, inventory = shared_style
    stale = client.post("/api/recipes/generate", json=_draw(revision=2))
    assert stale.status_code == 409
    assert stale.json()["detail"]["code"] == "recipe_revision_conflict"

    size = client.post("/api/recipes/generate", json=_draw(width=767))
    assert size.json()["detail"]["code"] == "recipe_incompatible_template"

    latent = inventory.pop("EmptyLatentImage")
    incompatible = client.post("/api/recipes/generate", json=_draw())
    assert incompatible.json()["detail"]["code"] == "recipe_incompatible_template"
    inventory["EmptyLatentImage"] = latent

    loader = inventory.pop("CheckpointLoaderSimple")
    unavailable = client.post("/api/recipes/generate", json=_draw())
    assert unavailable.json()["detail"]["code"] == "recipe_resource_mismatch"
    assert client.get("/api/recipes?shared_styles=true").json()["items"] == []
    readiness = client.get("/api/recipes?include_style_readiness=true").json()["items"][0]["style_readiness"]
    assert readiness["code"] == "recipe_resource_mismatch"
    inventory["CheckpointLoaderSimple"] = loader
    assert [row["id"] for row in client.get("/api/recipes?shared_styles=true").json()["items"]] == ["cup"]

    archived = client.put("/api/recipes/cup", headers={"If-Match": saved.headers["etag"]}, json={
        "document": {**saved.json(), "archived": True}, "expected_revision": 1,
    })
    assert archived.status_code == 200, archived.text
    assert client.get("/api/recipes?shared_styles=true").json()["items"] == []
    rejected = client.post("/api/recipes/generate", json=_draw(revision=2))
    assert rejected.json()["detail"]["code"] == "recipe_archived"
    assert submitted == []


def test_missing_model_does_not_block_unsharing(client, shared_style):
    saved, resource_id, submitted, _ = shared_style
    with database.SessionLocal() as session:
        session.get(DownloadedResource, resource_id).status = "missing"
        session.commit()
    updated = client.put("/api/recipes/cup", headers={"If-Match": saved.headers["etag"]}, json={
        "document": {**saved.json(), "shared_style": False}, "expected_revision": 1,
    })
    assert updated.status_code == 200, updated.text
    assert updated.json()["revision"] == 2
    assert updated.json()["resource_hashes"] == saved.json()["resource_hashes"]
    assert client.get("/api/recipes?shared_styles=true").json()["items"] == []
    rejected = client.post("/api/recipes/generate", json=_draw(revision=2))
    assert rejected.json()["detail"]["code"] == "recipe_unshared"
    assert submitted == []


def test_shared_draw_batch_records_an_original_and_effective_seed_per_child(client, shared_style, monkeypatch):
    saved, _, _, _ = shared_style
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    queue._reset_for_test()
    try:
        response = client.post("/api/recipes/generate", json=_draw(count=2))
        assert response.status_code == 201, response.text
        job_id = response.json()["job_id"]
        children = list(queue._pending)
        assert len(children) == 2 and {child.public_job_id for child in children} == {job_id}
        one, two = (child.params for child in children)
        assert one["resource_binding"] is not two["resource_binding"]
        assert one["prompt_recipe_source"] is not two["prompt_recipe_source"]
        assert all(params["batch_size"] == 1 for params in (one, two))
        seeds = {str(one["seed"]), str(two["seed"])}
        assert len(seeds) == 2

        comfy = RecipeExecution()
        for index in range(2):
            comfy.outputs["9"]["images"][0]["filename"] = f"child-{index}.png"
            queue._process_pending(comfy)
            queue._check_running_complete(comfy)

        status = client.get(f"/api/generate/job/{job_id}").json()
        assert status["status"] == "completed", status
        with database.SessionLocal() as db:
            originals = db.scalars(select(GeneratedArtifact).where(GeneratedArtifact.job_id == job_id)).all()
            assert len(originals) == 2
            sources = [json.loads(row.metadata_json)["prompt_recipe_source"] for row in originals]
        assert {source["sampling"]["seed"] for source in sources} == seeds
        assert all(source["sampling"]["width"] == 768 for source in sources)
        assert all(source["recipe_revision"] == 1 for source in sources)
        assert all(source["resource_hashes"] == saved.json()["resource_hashes"] for source in sources)
    finally:
        queue._reset_for_test()

def test_workbench_draft_count_admits_independent_random_children(client, recipe_generation, monkeypatch):
    document, _, submitted = recipe_generation
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    draft = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    draft["resource_hashes"] = client.post("/api/recipes", json=document).json()["resource_hashes"]
    rejected = client.post("/api/recipes/generate", json={"draft": draft, "count": 2})
    assert rejected.json()["detail"]["code"] == "recipe_invalid"

    draft["sampling"] = {**draft["sampling"], "seed_policy": "random", "seed": None}
    queue._reset_for_test()
    try:
        response = client.post("/api/recipes/generate", json={"draft": draft, "count": 3})
        assert response.status_code == 201, response.text
        children = list(queue._pending)
        assert len(children) == 3 and {child.public_job_id for child in children} == {response.json()["job_id"]}
        assert len({child.params["seed"] for child in children}) == 3
        assert all(child.params["prompt_recipe_source"].recipe_id is None for child in children)
        assert submitted == []
    finally:
        queue._reset_for_test()


@pytest.fixture
def clipboard_krea_draft(client, recipe_generation, tmp_path, monkeypatch):
    document, _, submitted = recipe_generation
    settings = get_settings()
    for role in ("diffusion_models", "loras", "text_encoders", "vae"):
        root = tmp_path / role
        root.mkdir()
        monkeypatch.setattr(settings, f"comfyui_{role}_dir", str(root))
    checkpoint_name = "selected-turbo.safetensors"
    lora_name = "cinevivid.safetensors"
    encoder_name = "qwen3vl_4b_fp8_scaled.safetensors"
    vae_name = "qwen_image_vae.safetensors"
    (tmp_path / "text_encoders" / encoder_name).write_bytes(b"encoder")
    (tmp_path / "vae" / vae_name).write_bytes(b"vae")

    with database.SessionLocal() as session:
        ids = []
        for directory, role, name, family in (
            ("diffusion_models", "diffusion_model", checkpoint_name, "Krea 2 Turbo"),
            ("loras", "lora", lora_name, "Krea 2"),
        ):
            path = tmp_path / directory / name
            path.write_bytes(name.encode())
            resource = DownloadedResource(
                resource_name=name, resource_type=role, status="installed", local_path=str(path),
                source_url=f"https://example.invalid/{name}", sha256=hashlib.sha256(name.encode()).hexdigest(),
                metadata_json=ResourceMetadata(origin="civitai_provider", base_model=family).model_dump_json(),
            )
            session.add(resource)
            session.flush()
            ids.append(resource.id)
        session.commit()

    choices = {
        "UNETLoader": {"unet_name": [[checkpoint_name]]},
        "LoraLoaderModelOnly": {"lora_name": [[lora_name]]},
        "CLIPLoader": {"clip_name": [[encoder_name]]},
        "VAELoader": {"vae_name": [[vae_name]]},
        "KSampler": {"sampler_name": [["euler"]], "scheduler": [["simple"]]},
        "EmptyLatentImage": {
            axis: ["INT", {"min": 16, "max": 4096, "step": 8}] for axis in ("width", "height")
        },
    }
    inventory = {
        **dict.fromkeys(("CLIPTextEncode", "VAEDecode", "SaveImage", "PreviewImage"), {}),
        **{node: {"input": {"required": fields}} for node, fields in choices.items()},
    }
    monkeypatch.setattr(prompt_recipes, "generation_object_info", lambda **_: inventory)
    draft = {
        key: value for key, value in document.items() if key not in {"id", "kind", "title"}
    }
    draft.update(
        template="gen_txt2img_krea2_turbo_lora_model_only",
        resource_selection={
            "checkpoint_id": ids[0],
            "loras": [{"resource_id": ids[1], "strength_model": 0.75}],
        },
        sampling={
            **draft["sampling"], "width": 1024, "height": 1536, "steps": 8, "cfg": 1.0,
            "sampler_name": "euler", "scheduler": "simple", "denoise": 0.9,
        },
    )
    saved = client.post("/api/recipes", json={**document, **draft})
    assert saved.status_code == 201, saved.text
    draft["resource_hashes"] = saved.json()["resource_hashes"]
    return draft, submitted


def test_clipboard_exports_current_editable_resize_and_resource_graph(client, clipboard_krea_draft):
    draft, submitted = clipboard_krea_draft
    draft["positive"] = [{"kind": "literal", "snapshot": "fresh cup on a windowsill"}]
    draft["negative"] = [{"kind": "literal", "snapshot": "blurry"}]
    draft["sampling"]["seed"] = "12345"

    response = client.post("/api/recipes/workflow-clipboard", json=draft)

    assert response.status_code == 200, response.text
    graph = response.json()
    nodes = {node["id"]: node for node in graph["nodes"]}
    sampler = next(node for node in nodes.values() if node["type"] == "KSampler")
    links = {link[0]: link for link in graph["links"]}

    def source(node, name):
        target = next(index for index, port in enumerate(node["inputs"]) if port["name"] == name)
        link = links[node["inputs"][target]["link"]]
        _, parent_id, origin, target_id, target_slot, _ = link
        assert (target_id, target_slot) == (node["id"], target)
        assert link[0] in nodes[parent_id]["outputs"][origin]["links"]
        return nodes[parent_id]

    assert graph["version"] == 0.4
    assert sampler["widgets_values"] == [12345, "fixed", 8, 1.0, "euler", "simple", 0.9]
    assert source(sampler, "positive")["widgets_values"] == ["fresh cup on a windowsill"]
    assert source(sampler, "negative")["widgets_values"] == ["blurry"]
    assert source(sampler, "latent_image")["widgets_values"] == [1024, 1536, 1]
    lora = source(sampler, "model")
    assert lora["type"] == "LoraLoaderModelOnly"
    assert lora.get("title") == "Load LoRA"
    assert lora["widgets_values"] == ["cinevivid.safetensors", 0.75]
    assert source(lora, "model")["widgets_values"][0] == "selected-turbo.safetensors"
    assert submitted == []


def test_clipboard_rejects_fixed_seed_that_browser_cannot_represent(client, clipboard_krea_draft):
    draft, submitted = clipboard_krea_draft

    response = client.post("/api/recipes/workflow-clipboard", json=draft)

    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "recipe_clipboard_seed_out_of_range"
    assert response.json()["detail"]["hint"]
    assert submitted == []
