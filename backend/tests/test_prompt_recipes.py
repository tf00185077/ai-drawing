import json
from pathlib import Path

import pytest

from app.api.prompt_recipes import get_recipe_store
from app.config import get_settings
from app.core.prompt_library_models import PromptCategory, PromptEntry
from app.core.prompt_library_store import PromptLibraryStore
from app.main import app
from app.services.prompt_recipes import RecipeStore


@pytest.fixture
def recipe_root(tmp_path, monkeypatch):
    root = tmp_path / "recipes"
    monkeypatch.setitem(
        app.dependency_overrides, get_recipe_store, lambda: RecipeStore(root)
    )
    return root


def draft(recipe_id, **fields):
    return {"id": recipe_id, "kind": "draft", "title": "Portrait", **fields}


def test_recipe_keeps_frozen_weighted_fragments_after_entry_edit(
    client, recipe_root, tmp_path, monkeypatch
):
    source = tmp_path / "library"
    monkeypatch.setattr(get_settings(), "prompt_library_dir", str(source))
    store = PromptLibraryStore(source)
    entry = PromptEntry(
        id="light", name_zh="Light", description_zh="Light", prompt="warm light"
    )
    category = PromptCategory(
        id="lighting", polarity="positive", name_zh="Lighting",
        description_zh="Lighting", entries=[entry],
    )
    category_path = store.category_path("positive", "lighting")
    store.replace_json(category_path, category)
    response = client.post("/api/recipes", json=draft(
        "lighting",
        positive=[
            {"kind": "literal", "snapshot": " soft shadows", "order": 20},
            {
                "kind": "entry",
                "ref": {"polarity": "positive", "category_id": "lighting", "entry_id": "light"},
                "snapshot": "warm light", "source_revision": 1, "order": 10, "weight": 1.25,
            },
            {"kind": "literal", "snapshot": " clear sky", "order": 20},
        ],
        negative=[{"kind": "literal", "snapshot": "noise", "order": 10}],
    ))
    assert response.status_code == 201
    assert response.json()["positive_prompt"] == "(warm light:1.25), soft shadows, clear sky"
    edited_entry = entry.model_copy(update={"prompt": "cold light", "revision": 2})
    store.replace_json(category_path, category.model_copy(update={"entries": [edited_entry]}))

    composed = client.post("/api/recipes/lighting/compose")
    assert composed.status_code == 200
    assert composed.json() == {
        "positive_prompt": "(warm light:1.25), soft shadows, clear sky",
        "negative_prompt": "noise",
        "variables": [],
    }


def test_update_rejects_unchanged_revision_with_new_file_bytes(client, recipe_root):
    saved = client.post("/api/recipes", json=draft("portrait"))
    assert saved.status_code == 201
    current = client.get("/api/recipes/portrait")
    assert current.status_code == 200
    assert current.headers["etag"] == saved.headers["etag"]
    data = current.json()
    changed = {**data, "title": "Edited outside the API"}
    path = recipe_root / "portrait.json"
    path.write_text(json.dumps(changed), encoding="utf-8")

    response = client.put(
        "/api/recipes/portrait",
        headers={"If-Match": current.headers["etag"]},
        json={"document": {**data, "title": "Stale edit"}, "expected_revision": data["revision"]},
    )
    assert response.status_code == 409
    assert response.json()["detail"]["code"] == "recipe_revision_conflict"
    assert json.loads(path.read_bytes())["title"] == "Edited outside the API"


def test_create_rejects_case_folded_duplicate_id(client, recipe_root):
    first = client.post("/api/recipes", json=draft("Portrait"))
    assert first.status_code == 201

    duplicate = client.post("/api/recipes", json=draft("portrait"))
    assert duplicate.status_code == 409
    assert duplicate.json()["detail"]["code"] == "recipe_id_conflict"
    assert [path.name for path in recipe_root.glob("*.json")] == ["Portrait.json"]


def test_migrated_portrait_detail_uses_saved_template_substitution(client, recipe_root):
    source = Path(__file__).resolve().parents[2] / "prompt_library" / "combinations" / "portrait-detail.json"
    legacy = json.loads(source.read_bytes())
    recipe_id = "combination-portrait-detail"
    document = draft(
        recipe_id, revision=legacy["revision"], positive=legacy["positive"],
        negative=legacy["negative"], positive_prompt=legacy["positive_prompt_snapshot"],
        negative_prompt=legacy["negative_prompt_snapshot"],
        legacy_source={
            "kind": "combination", "id": legacy["id"], "legacy_template": True,
            "positive_prompt_snapshot": legacy["positive_prompt_snapshot"],
            "negative_prompt_snapshot": legacy["negative_prompt_snapshot"],
        },
    )
    recipe_root.mkdir()
    (recipe_root / f"{recipe_id}.json").write_text(json.dumps(document), encoding="utf-8")

    response = client.post(
        f"/api/recipes/{recipe_id}/compose",
        json={"variables": {"人物": "hnkblue", "風格": "watercolor illustration"}},
    )
    assert response.status_code == 200
    assert response.json() == {
        "positive_prompt": "1girl, hnkblue, watercolor illustration, solo, ",
        "negative_prompt": "",
        "variables": ["人物", "風格", "細節"],
    }


def test_migrated_preset_can_archive_but_cannot_edit_saved_payload(client, recipe_root):
    recipe_root.mkdir()
    source = {
        "id": "preset-study", "kind": "preset", "title": "Study", "revision": 1,
        "legacy_source": {"kind": "preset", "id": "study"},
        "preset": {"id": "study", "name": "Study", "base_prompt": "original"},
    }
    (recipe_root / "preset-study.json").write_text(json.dumps(source), encoding="utf-8")
    current = client.get("/api/recipes/preset-study")
    assert current.status_code == 200
    archived = {**current.json(), "archived": True}
    update = {
        "document": {**archived, "preset": {**archived["preset"], "base_prompt": "edited"}},
        "expected_revision": current.json()["revision"],
    }
    headers = {"If-Match": current.headers["etag"]}
    rejected = client.put("/api/recipes/preset-study", headers=headers, json=update)
    assert rejected.status_code == 409
    assert rejected.json()["detail"]["code"] == "recipe_kind_unsupported"

    accepted = client.put(
        "/api/recipes/preset-study", headers=headers,
        json={"document": archived, "expected_revision": current.json()["revision"]},
    )
    assert accepted.status_code == 200
    assert accepted.json()["archived"] is True
    assert accepted.json()["revision"] == current.json()["revision"] + 1
    assert accepted.json()["preset"]["base_prompt"] == "original"
