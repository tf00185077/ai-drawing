from app.api import prompt_recipes
from app.db import database
from app.db.models import GeneratedArtifact
from app.main import app
from app.schemas.prompt_recipes import RecipeJobSource
from app.services.prompt_recipes import RecipeStore


def test_save_result_uses_only_the_persisted_original_source(client, tmp_path, monkeypatch):
    monkeypatch.setitem(
        app.dependency_overrides, prompt_recipes.get_recipe_store, lambda: RecipeStore(tmp_path / "recipes")
    )
    source = RecipeJobSource(
        positive=[{"kind": "literal", "snapshot": "recorded cup"}],
        positive_prompt="recorded cup",
        template="default",
        resource_selection={"checkpoint_id": 86, "loras": []},
        resource_hashes=[{"resource_id": 86, "sha256": "a" * 64}],
        sampling=dict(
            seed_policy="fixed", seed="9223372036854775807", steps=24, cfg=4.5,
            sampler_name="euler", scheduler="normal", denoise=1, width=512, height=512,
        ),
    )
    with database.SessionLocal() as db:
        original = GeneratedArtifact(
            artifact_type="image", mime_type="image/png", source_node_type="SaveImage",
            gallery_path="2026-12-09/original.png",
            metadata_json='{"prompt_recipe_source":' + source.model_dump_json() + '}',
        )
        preview = GeneratedArtifact(
            artifact_type="image", mime_type="image/png", source_node_type="PreviewImage",
            gallery_path="2026-12-09/preview.png", metadata_json=original.metadata_json,
        )
        db.add_all([original, preview])
        db.commit()
        original_id, preview_id = original.id, preview.id

    response = client.post("/api/recipes/from-artifact", json={
        "id": "result", "title": "Result", "source_artifact_id": original_id,
    })
    assert response.status_code == 201, response.text
    assert response.json()["source_artifact_id"] == original_id
    saved = client.get("/api/recipes/result").json()
    assert saved["sampling"] == source.sampling.model_dump()
    assert saved["positive_prompt"] == "recorded cup"

    refused = client.post("/api/recipes/from-artifact", json={
        "id": "preview", "title": "Preview", "source_artifact_id": preview_id,
    })
    assert refused.status_code == 409, refused.text
    assert refused.json()["detail"]["code"] == "recipe_source_unavailable"
    assert client.get("/api/recipes/preview").status_code == 404
