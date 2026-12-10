"""Publishing API error contract."""
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api import publishing as publishing_api
from app.core.recording import save
from app.db import database


@pytest.fixture
def client():
    app = FastAPI()
    app.include_router(publishing_api.router)
    return TestClient(app)


def test_conflicts_return_stable_code_and_hint(client):
    session = database.SessionLocal()
    try:
        ids = [save(image_path=f"2026-12/api{i}.png", db=session).id for i in range(3)]
    finally:
        session.close()
    assert client.post("/api/publishing/approvals", json={"image_ids": ids, "via": "test"}).status_code == 200
    batch = client.post("/api/publishing/batches", json={"image_ids": ids}).json()

    response = client.post(f"/api/publishing/batches/{batch['id']}/ready")
    assert response.status_code == 409
    error = response.json()["error"]
    assert error["code"] == "batch_too_small"
    assert error["hint"]

    missing = client.post("/api/publishing/batches/99999/ready")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "batch_not_found"
