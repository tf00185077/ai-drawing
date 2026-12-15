from __future__ import annotations

from app.core import queue
from app.db import database
from app.db.models import GeneratedArtifact
from app.schemas.prompt_recipes import ImageRecipe, ImageRecipeInputs
from app.services.series_prompts import compose_series_image

from .test_recipe_admission import recipe_generation  # noqa: F401  (shared fixture)
from .test_recipe_capture import RecipeExecution


def _literals(*snapshots: str) -> list[dict]:
    return [{"kind": "literal", "snapshot": text, "order": index} for index, text in enumerate(snapshots)]


def _create(client, document, positive, replaceable):
    document = {**document, "positive": _literals(*positive), "replaceable_snapshots": replaceable}
    created = client.post("/api/recipes", json=document)
    assert created.status_code == 201, created.text
    return created


def _workbench_put(client, created, positive):
    edited = {key: value for key, value in created.json().items() if key != "replaceable_snapshots"}
    edited["positive"] = _literals(*positive)
    saved = client.put("/api/recipes/cup", headers={"If-Match": created.headers["ETag"]}, json={
        "document": edited, "expected_revision": edited["revision"],
    })
    assert saved.status_code == 200, saved.text


def test_character_replaces_only_the_replaceable_fragments(client, recipe_generation):
    document, _, submitted = recipe_generation
    _create(client, document, ["masterpiece", "amionstyle", "1girl", "red hair"], ["1girl", "red hair"])

    response = client.post("/api/recipes/generate", json={
        "recipe_id": "cup", "character": "1boy, (silver hair:1.1)",
    })

    assert response.status_code == 201, response.text
    source = submitted[0]["prompt_recipe_source"]
    assert [item["snapshot"] for item in source["positive"]] == [
        "masterpiece", "amionstyle", "1boy", "(silver hair:1.1)",
    ]
    assert submitted[0]["seed"] == 2**63 - 1
    stored = client.get("/api/recipes/cup").json()
    assert stored["revision"] == 1
    assert [item["snapshot"] for item in stored["positive"]][2:] == ["1girl", "red hair"]


def test_workbench_put_keeps_the_split(client, recipe_generation):
    document, _, _ = recipe_generation
    created = _create(client, document, ["masterpiece", "amionstyle", "1girl", "red hair"], ["1girl", "red hair"])

    _workbench_put(client, created, ["masterpiece", "amionstyle", "1girl"])

    assert client.get("/api/recipes/cup").json()["replaceable_snapshots"] == ["1girl"]


def test_character_without_remaining_replaceable_part_is_refused(client, recipe_generation):
    document, _, submitted = recipe_generation
    created = _create(client, document, ["masterpiece", "amionstyle", "1girl"], ["1girl"])
    _workbench_put(client, created, ["masterpiece", "amionstyle"])

    response = client.post("/api/recipes/generate", json={"recipe_id": "cup", "character": "1boy"})

    assert response.status_code == 422, response.text
    assert response.json()["detail"]["code"] == "recipe_has_no_replaceable_part"
    assert submitted == []


def test_series_inserts_literal_blocks_at_the_first_rendered_character_occurrence(recipe_generation):
    document, _, _ = recipe_generation
    image = ImageRecipe.model_validate({
        **document,
        "positive": [
            {"kind": "literal", "order": 20, "snapshot": "old"},
            {"kind": "literal", "order": 10, "snapshot": "style", "weight": 1.2},
            {"kind": "literal", "order": 20, "snapshot": "kept"},
            {"kind": "literal", "order": 20, "snapshot": "old"},
            {"kind": "literal", "order": 20, "snapshot": "tail"},
        ],
        "replaceable_snapshots": ["old"],
    })
    before = image.model_dump()
    series = compose_series_image(image, "(red, blue:1.2), BREAK,red, ", "red,  seated,red")
    assert series.positive_prompt == "(style:1.2),(red, blue:1.2), BREAK,red,red,  seated,red,kept,tail"
    assert series.replaceable_positions == [1, 2, 3, 4]
    assert series.replaceable_snapshots is None
    assert series.sampling == image.sampling
    assert image.model_dump() == before
    assert "replaceable_positions" not in before


def test_saved_appended_series_replaces_only_subject_and_keeps_old_entry(client, recipe_generation, monkeypatch):
    document, _, submitted = recipe_generation
    saved = client.post("/api/recipes", json=document)
    image = compose_series_image(ImageRecipe.model_validate(saved.json()), "Alex,blue", "seated,blue")
    assert image.positive_prompt == "a cup,Alex,blue,seated,blue"
    draft = image.model_dump(include=set(ImageRecipeInputs.model_fields))
    response = client.post("/api/recipes/generate", json={"draft": draft})
    assert response.status_code == 201, response.text
    monkeypatch.setattr(queue, "SessionLocal", database.SessionLocal)
    queue._reset_for_test()
    try:
        job_id = queue.submit(submitted[0])
        comfy = RecipeExecution()
        queue._process_pending(comfy)
        queue._check_running_complete(comfy)
        with database.SessionLocal() as db:
            artifact = db.query(GeneratedArtifact).filter_by(job_id=job_id).one()
            artifact_id = artifact.id
    finally:
        queue._reset_for_test()

    result = client.post("/api/recipes/from-artifact", json={
        "id": "result", "title": "Result", "source_artifact_id": artifact_id,
    })
    assert result.status_code == 201, result.text
    derived = ImageRecipe.model_validate(client.get("/api/recipes/result").json())
    assert derived.replaceable_positions == [1, 2]
    response = client.post("/api/recipes/generate", json={"recipe_id": "result", "character": "Sam"})
    assert response.status_code == 201, response.text
    source = submitted[-1]["prompt_recipe_source"]
    assert source["positive_prompt"] == "a cup,Sam,seated,blue"
    assert source["replaceable_positions"] == [1]
    another = compose_series_image(derived, "Sam", "standing,white")
    assert another.positive_prompt == "a cup,Sam,standing,white,seated,blue"
    assert another.replaceable_positions == [1]
