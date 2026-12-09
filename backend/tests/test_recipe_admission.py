from __future__ import annotations

import hashlib
import json

import pytest

from app.api import generate, prompt_recipes
from app.config import get_settings
from app.core import workflow
from app.db import database
from app.db.models import DownloadedResource
from app.main import app
from app.schemas.resources import ResourceMetadata
from app.services.prompt_recipes import RecipeStore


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
