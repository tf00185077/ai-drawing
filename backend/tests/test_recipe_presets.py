from __future__ import annotations

import json
from pathlib import Path

from app.api import prompt_recipes
from app.main import app
from app.schemas.prompt_recipes import LegacyPresetSource, MigratedPreset
from app.services.prompt_recipes import RecipeStore


def _migrated(tmp_path, monkeypatch, preset):
    store = RecipeStore(tmp_path / "recipes")
    document = MigratedPreset(
        id="preset-" + preset["id"],
        kind="preset",
        title=preset["name"],
        legacy_source=LegacyPresetSource(kind="preset", id=preset["id"]),
        preset=preset,
    )
    store.create(document, preserve_revision=True)
    monkeypatch.setitem(app.dependency_overrides, prompt_recipes.get_recipe_store, lambda: store)
    return document.id


def test_migrated_preset_compose_preserves_profile_and_explicit_override_order(client, tmp_path, monkeypatch):
    recipe_id = _migrated(tmp_path, monkeypatch, {
        "id": "palette", "name": "Palette",
        "base_prompt": "illustration", "negative_prompt": "blurry",
        "default_params": {"steps": 20, "cfg": 6, "scheduler": "normal"},
        "profiles": {"warm": {
            "prompt_prefix": "warm light", "prompt_suffix": "soft shadows",
            "negative_prompt": "cool colors", "params": {"steps": 22, "cfg": 5},
        }},
    })
    response = client.post(f"/api/recipes/{recipe_id}/compose", json={
        "content_prompt": "a cup", "profile": "warm",
        "overrides": {"steps": 24, "scheduler": None},
    })
    assert response.status_code == 200, response.text
    assert response.json()["generation"] == {
        "prompt": "illustration, warm light, a cup, soft shadows",
        "negative_prompt": "blurry, cool colors",
        "steps": 24, "cfg": 5, "scheduler": "normal",
    }


def test_migrated_preset_replay_loads_original_base_graph_unchanged(client, tmp_path, monkeypatch):
    source_root = Path(__file__).resolve().parents[2] / "style_presets" / "agent"
    preset_id = "anima-shattered-dreams-detailer-candidate"
    recipe_id = _migrated(
        tmp_path, monkeypatch,
        json.loads((source_root / "presets" / f"{preset_id}.json").read_bytes()),
    )
    saved = source_root / "workflows" / preset_id / "__base__.api.json"
    original_bytes = saved.read_bytes()
    submitted = []

    def submit(graph, *, execution_target):
        submitted.append((graph, execution_target))
        return "replayed-job"

    monkeypatch.setattr(prompt_recipes, "submit_saved_workflow", submit, raising=False)
    response = client.post(f"/api/recipes/{recipe_id}/replay", json={})
    assert response.status_code == 202, response.text
    assert response.json()["job_id"] == "replayed-job"
    assert submitted == [(json.loads(original_bytes), "local")]
    assert saved.read_bytes() == original_bytes


def test_discord_preset_routes_use_the_migrated_record(client, tmp_path, monkeypatch):
    _migrated(tmp_path, monkeypatch, {
        "id": "palette", "name": "Palette", "base_prompt": "illustration",
        "default_params": {"steps": 20, "cfg": 6},
        "profiles": {"warm": {"prompt_prefix": "warm light", "params": {"cfg": 5}}},
    })
    summaries = client.get("/api/style-presets/").json()["items"]
    assert [(item["id"], item["name"], item["profiles"]) for item in summaries] == [
        ("palette", "Palette", ["warm"]),
    ]
    plain = client.post("/api/style-presets/palette/compose", json={"content_prompt": " "})
    assert plain.status_code == 200
    assert plain.json()["generation"] == {"prompt": "illustration", "steps": 20, "cfg": 6}

    named = client.post("/api/style-presets/palette/compose", json={
        "content_prompt": "a cup", "profile": "warm", "overrides": {"steps": 24},
    })
    assert named.status_code == 200
    assert named.json()["generation"] == {"prompt": "illustration, warm light, a cup", "steps": 24, "cfg": 5}
