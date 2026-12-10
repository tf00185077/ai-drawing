from __future__ import annotations

from .test_recipe_admission import recipe_generation  # noqa: F401  (shared fixture)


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
