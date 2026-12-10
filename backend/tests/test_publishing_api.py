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

def test_discord_approval_places_images_without_detaching_or_leaking_approvals(client):
    with database.SessionLocal() as db:
        ids = [save(image_path=f"discord-{i}.png", db=db).id for i in range(3)]
    route = "/api/publishing/approvals"
    first = client.post(route, json={"via": "discord", "image_ids": ids[:1], "new_batch_name": "Draft"})
    batch = first.json()["batch"]
    same = client.post(route, json={"via": "discord", "image_ids": ids[:2], "batch_id": batch["id"]})
    assert same.json()["batch"]["image_ids"] == ids[:2]
    conflict = client.post(route, json={"via": "discord", "image_ids": ids[1:], "new_batch_name": "Other"})
    assert conflict.status_code == 409
    state = client.get("/api/publishing/state").json()
    assert state["pool"] == []
    assert [b["id"] for b in state["batches"]] == [batch["id"]]


def test_bulk_withdraw_rolls_back_when_one_image_is_locked(client):
    with database.SessionLocal() as db:
        ids = [save(image_path=f"locked-{i}.png", db=db).id for i in range(2)]
        pub = publishing_api.pub
        pub.approve_images(db, ids, via="test")
        batch = pub.create_batch(db, image_ids=ids[1:])
        batch.status = pub.PUBLISHING
        db.commit()
    result = client.post("/api/publishing/approvals/withdraw", json={"image_ids": ids})
    assert result.status_code == 409
    assert client.get("/api/publishing/state").json()["pool"] == ids[:1]


def test_recent_attempt_history_survives_notification_ack(client):
    with database.SessionLocal() as db:
        pub = publishing_api.pub
        pub.update_settings(db, paused=True, publish_time="00:00")
        with pytest.raises(pub.PublishingError):
            pub.claim_next(db, publishing_api.datetime(2026, 12, 10, 20, 0))
        [attempt] = pub.pending_notifications(db)
        pub.ack_notification(db, attempt.id)
        attempt_id = attempt.id
    assert client.get("/api/publishing/notifications").json() == []
    [attempt] = client.get("/api/publishing/attempts?limit=1").json()
    assert (attempt["attempt_id"], attempt["outcome"]) == (attempt_id, "skipped_paused")

def test_batch_tier_reflects_actual_claim_after_default_changes(client):
    with database.SessionLocal() as db:
        pub = publishing_api.pub
        from app.db.models import PublishAttempt, PublishBatch
        batch = PublishBatch(status=pub.FAILED)
        db.add(batch)
        db.flush()
        attempt = PublishAttempt(batch_id=batch.id, started_at=publishing_api.datetime(2026, 12, 10, 20),
                                 outcome=pub.OUTCOME_FAILED, claimed_tier="Original tier")
        db.add(attempt)
        db.commit()
        pub.update_settings(db, default_tier="Replacement tier")
        attempt_id = attempt.id
    [row] = client.get("/api/publishing/state").json()["batches"]
    assert (row["tier"], row["tier_override"], row["recovery_attempt_id"]) == ("Original tier", None, attempt_id)
