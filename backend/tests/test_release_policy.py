import asyncio
import json
import threading
import time
from datetime import datetime, timedelta

import httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient

from app import maintenance
from app.api import publishing
from app.db import database
from app.db.models import PublishAttempt, PublishBatch, PublishSettings
from app.release_policy import ReleasePolicy
from app.services import publishing as pub


COMMIT = "1" * 40
EPOCH = "activation-3"
COMMON = ["backend", "data"]


def headers(entry="mcp", *, epoch=EPOCH, commit=COMMIT):
    return {"X-AI-Drawing-Client": entry, "X-AI-Drawing-Commit": commit, "X-AI-Drawing-Epoch": epoch}


def publish(policy, *capabilities, stage="partial", **extra):
    opened = COMMON + list(capabilities) if stage in {"open", "partial"} else []
    state = {
        "request_id": "request-3", "commit": COMMIT, "tree": "2" * 40, "epoch": EPOCH,
        "stage": stage, "challenge": "choose", "previous": "3" * 40,
        "enabled": opened + ["discord"], "selected": opened, "opened": opened,
        "checks": [
            dict(id=key, status="passed", observed=COMMIT, checked_at=time.time()) for key in opened
        ] + [dict(id="discord", status="failed", observed=None, reason="offline", checked_at=time.time())],
        **extra,
    }
    policy.path.write_text(json.dumps(state))
    return state


@pytest.fixture
def policy(tmp_path):
    return ReleasePolicy(tmp_path / "unified.json", COMMIT, EPOCH)


def web(gate):
    app = FastAPI(dependencies=[Depends(gate.recheck)])
    app.add_middleware(maintenance.ReleaseAdmissionMiddleware, gate=gate)
    app.include_router(publishing.router)
    app.get("/api/system/release")(gate.status)
    return app


def test_selected_generation_ignores_bot_failure_but_needs_matching_tags_and_fresh_permission(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)
    admitted = []

    @app.post("/api/recipes/generate")
    def generate():
        admitted.append("queued")
        return {}

    client = TestClient(app)
    path = "/api/recipes/generate"
    state = publish(policy, "mcp", "generation", "comfy")
    gate.ready = frozenset(state["opened"])
    for tags in ({}, headers(epoch="prior"), headers(commit="a" * 40)):
        assert client.post(path, headers=tags).json()["detail"]["code"] == "release_stale"
    assert client.post(path, headers=headers("discord")).status_code == 503
    assert client.post(path, headers=headers()).is_success
    assert client.post("/api/recipes", headers=headers()).status_code == 503
    state["checks"][0]["checked_at"] -= 301
    policy.path.write_text(json.dumps(state))
    assert client.post(path, headers=headers()).status_code == 503
    publish(policy, "mcp", "generation", "comfy", epoch="new-activation")
    assert client.post(path, headers=headers()).status_code == 503
    policy.path.write_text("{")
    assert client.post(path, headers=headers()).status_code == 503
    assert admitted == ["queued"]


def test_permission_is_rechecked_after_receiving_a_slow_upload(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)
    writes = []

    @app.post("/api/lora-docs/upload")
    def upload(body: dict):
        writes.append(body)
        return {}

    state = publish(policy, "workbench", "caption")
    gate.ready = frozenset(state["opened"])

    async def body():
        yield b"{"
        publish(policy, "workbench")
        yield b"}"

    async def exercise():
        async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test") as client:
            result = await client.post("/api/lora-docs/upload", content=body(),
                                       headers={**headers("workbench"), "Content-Type": "application/json"})
            assert result.status_code == 503 and not writes

    asyncio.run(exercise())


def _attempt(start):
    with database.SessionLocal() as db:
        batch = PublishBatch(status=pub.PUBLISHING)
        db.add(batch)
        db.flush()
        db.add(PublishAttempt(id=42, batch_id=batch.id, started_at=start))
        db.add(PublishSettings(id=1, active_attempt_id=42))
        db.commit()


def test_held_probe_exposes_only_public_evidence_and_cannot_expire_a_claim(policy):
    _attempt(datetime.now() - timedelta(days=1))
    gate = maintenance.ReleaseAdmission(initially_closed=True, policy=policy)
    client = TestClient(web(gate))
    state = publish(policy, stage="loaded", private="hidden")
    state["checks"][0]["token"] = "hidden"
    policy.path.write_text(json.dumps(state))
    response = client.get("/api/system/release")
    assert response.status_code == 200 and "hidden" not in response.text
    assert response.json()["loaded_epoch"] == EPOCH
    assert "data" in response.json()["available"]
    assert client.get("/api/publishing/state", headers=headers()).status_code == 503
    gate.open()
    state = publish(policy, "mcp", "publishing")
    gate.ready = frozenset(state["opened"])
    assert client.get("/api/publishing/state").status_code == 409
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id == 42


def test_claim_requires_verified_patreon_and_observed_head_and_preserves_local_check(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)
    client = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    path = "/api/publishing/claims"
    state = publish(policy, "mcp", "publishing", "patreon", "automation")
    gate.ready = frozenset(state["opened"])
    assert client.post(path + "?codex_head=1", headers=headers()).status_code == 503
    assert client.post(path, headers=headers("patreon")).status_code == 503
    tags = headers("patreon")
    assert TestClient(app).post(path + "?codex_head=1", headers=tags).status_code == 403
    assert client.post(path + "?codex_head=1", headers=tags).json()["error"]["code"] == "nothing_ready"


def test_unified_drain_is_limited_to_existing_authorized_attempt_and_expires_to_needs_check(policy, monkeypatch):
    started = datetime(2026, 12, 17, 9)
    monkeypatch.setattr(pub, "_clock", lambda: started)
    _attempt(started)
    gate = maintenance.ReleaseAdmission(policy=policy)
    client = TestClient(web(gate), base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    publish(policy, stage="draining")
    gate.close(settle_existing=True)
    tags = headers("patreon")
    path = "/api/publishing/attempts/42"
    assert client.post("/api/publishing/claims?codex_head=1", headers=tags).status_code == 503
    assert client.post(path + "/archive", headers=tags).status_code == 503
    assert client.post(path + "/report", headers=headers()).status_code == 503
    assert client.get(path + "/capture", headers=headers(epoch="old")).status_code == 409
    assert client.get("/api/publishing/attempts/41/capture", headers=tags).status_code == 409
    assert client.get(path + "/capture", headers=tags).json()["error"]["code"] == "attempt_not_open"
    gate.settle_expired()
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id == 42
    monkeypatch.setattr(pub, "_clock", lambda: started + timedelta(minutes=31))
    gate.settle_expired()
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id is None
        assert db.get(PublishAttempt, 42).outcome == pub.OUTCOME_UNKNOWN
        assert db.query(PublishBatch).one().status == pub.NEEDS_CHECK


def test_live_selection_isolates_producers_and_rechecks_before_the_next_series_admission(policy, monkeypatch):
    from app import main

    events = []
    monkeypatch.setattr(main, "start_queue_worker", lambda: events.append("queue"))
    monkeypatch.setattr(main, "stop_queue_worker", lambda **kw: events.append("stop queue") or True)
    monkeypatch.setattr(main._caption, "resume_watching", lambda **kw: events.append("caption"))
    monkeypatch.setattr(main._caption, "pause_watching", lambda: events.append("stop caption") or True)
    monkeypatch.setattr(main.series_worker, "_permit", None)
    monkeypatch.setattr(main.series_worker, "_enabled", threading.Event())
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, True, policy=policy),
        main._release_workers(policy),
    )

    async def exercise():
        publish(policy, stage="opening")
        await control._open()
        assert events == []
        publish(policy, "mcp", "generation", "comfy", "series")
        await control._open()
        assert events == ["queue"] and main.series_worker.can_dispatch()
        publish(policy, "mcp", "generation", "comfy", "caption")
        assert not main.series_worker.can_dispatch()
        await control._open()
        assert events == ["queue", "caption"]
        policy.path.unlink()
        await control._open()
        assert control.gate.closed
        assert sorted(events[2:]) == ["stop caption", "stop queue"]

    asyncio.run(exercise())


def test_restarted_draining_incumbent_can_finish_its_existing_report_without_opening(policy, monkeypatch):
    from app import main

    started = datetime(2026, 12, 17, 9)
    monkeypatch.setattr(pub, "_clock", lambda: started)
    _attempt(started)
    publish(policy, stage="draining")
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, True, policy=policy),
        main._release_workers(policy),
    )

    async def exercise():
        task = await control.start()
        try:
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=web(control.gate)), base_url="http://127.0.0.1",
                headers=headers("patreon"),
            ) as client:
                assert (await client.post("/api/publishing/claims?codex_head=1")).status_code == 503
                response = await client.post(
                    "/api/publishing/attempts/42/report", json={"outcome": pub.OUTCOME_FAILED},
                )
                assert response.status_code == 200 and response.json()["status"] == pub.FAILED
                assert control.gate.closed and await control._drain()
                assert not control.gate.settling
        finally:
            control.stop()
            await task

    asyncio.run(exercise())
