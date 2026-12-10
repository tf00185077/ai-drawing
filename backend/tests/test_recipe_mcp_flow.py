"""Registered MCP -> HTTP client -> real Backend routes: draft generation, then save as a recipe."""
import asyncio
import json

import httpx
import pytest

from app.db import database
from app.db.models import GeneratedArtifact
from app.main import app
from mcp_server.config import get_mcp_settings
from mcp_server.server import mcp

from .test_recipe_admission import recipe_generation  # noqa: F401  (shared fixture)


@pytest.fixture
def bridge(client, monkeypatch):
    monkeypatch.setenv("MCP_BACKEND_API_URL", "http://backend.invalid")
    get_mcp_settings.cache_clear()
    sync = httpx.Client

    class BackendClient(sync):
        def __init__(self, **kw):
            super().__init__(transport=client._transport, **kw)

    monkeypatch.setattr(httpx, "Client", BackendClient)
    yield
    get_mcp_settings.cache_clear()


def call(name, **arguments):
    blocks, value = asyncio.run(mcp.call_tool(name, arguments))
    assert json.loads(blocks[0].text) == value
    return value


def _draft(document, hashes):
    draft = {key: value for key, value in document.items() if key not in {"id", "kind", "title"}}
    draft["resource_hashes"] = hashes
    draft["positive"] = [
        {"kind": "literal", "snapshot": "masterpiece", "order": 0},
        {"kind": "literal", "snapshot": "1girl", "order": 1},
    ]
    draft["replaceable_snapshots"] = ["1girl"]
    return draft


def test_draft_generation_then_save_returns_a_reusable_recipe(client, bridge, recipe_generation):
    document, resource_id, submitted = recipe_generation

    # Saving a probe recipe measures the checkpoint file's hash for the draft.
    probe = client.post("/api/recipes", json=document)
    assert probe.status_code == 201, probe.text
    hashes = probe.json()["resource_hashes"]

    accepted = call("generate_from_recipe", draft=_draft(document, hashes))

    assert accepted["ok"] is True, accepted
    assert accepted["data"]["job_id"] == "recipe-job"
    # The completed generation is recorded by the queue with this exact source.
    with database.SessionLocal() as db:
        original = GeneratedArtifact(
            artifact_type="image", mime_type="image/png", source_node_type="SaveImage",
            gallery_path="2026-12-10/original.png",
            metadata_json=json.dumps({"prompt_recipe_source": submitted[0]["prompt_recipe_source"]}),
        )
        db.add(original)
        db.commit()
        artifact_id = original.id

    saved = call("recipe_save", source_artifact_id=artifact_id, recipe_id="tpl-a", title="A")

    assert saved["ok"] is True, saved
    assert saved["data"]["recipe_id"] == "tpl-a" and saved["data"]["revision"] == 1
    stored = client.get("/api/recipes/tpl-a").json()
    assert [item["snapshot"] for item in stored["positive"]] == ["masterpiece", "1girl"]
    assert stored["resource_selection"]["checkpoint_id"] == resource_id
    assert stored["resource_selection"]["loras"] == []
    assert stored["replaceable_snapshots"] == ["1girl"]


def test_generate_from_recipe_needs_exactly_one_source_and_character_needs_a_recipe(bridge):
    for arguments in ({}, {"recipe_id": "cup", "draft": {}}, {"draft": {}, "character": "1boy"}):
        refused = call("generate_from_recipe", **arguments)
        assert refused["ok"] is False
        assert refused["error"]["code"] == "request_validation_failed"
