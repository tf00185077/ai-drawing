import asyncio
import json
import threading
import time
from datetime import datetime, timedelta
from types import SimpleNamespace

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
    status = tmp_path / "status"
    status.mkdir()
    return ReleasePolicy(status / "unified.json", COMMIT, EPOCH)


def web(gate):
    app = FastAPI(dependencies=[Depends(gate.recheck)])
    app.add_middleware(maintenance.ReleaseAdmissionMiddleware, gate=gate)
    app.include_router(publishing.router)
    app.get("/api/system/release")(gate.status)
    return app


def test_tagged_generation_requires_matching_client_and_open_operation(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)
    admitted = []

    @app.post("/api/recipes/generate")
    @app.post("/api/generate/")
    def generate():
        admitted.append("queued")
        return {}

    client = TestClient(app)
    path = "/api/recipes/generate"
    state = publish(policy, "mcp", "generation", "comfy")
    gate.ready = frozenset(state["opened"])
    for tags in ({"X-AI-Drawing-Client": "mcp"}, {"X-AI-Drawing-Epoch": EPOCH},
                 headers(epoch="prior"), headers(commit="a" * 40)):
        assert client.post(path, headers=tags).json()["detail"]["code"] == "release_stale"
    assert client.post(path, headers=headers("discord")).status_code == 503
    assert client.post(path, headers=headers()).is_success
    assert client.post("/api/generate/", headers=headers()).is_success
    assert client.post("/api/recipes", headers=headers()).status_code == 503
    state["checks"][0]["status"] = "failed"
    policy.path.write_text(json.dumps(state))
    assert client.post(path, headers=headers()).status_code == 503
    publish(policy, "mcp", "generation", "comfy", epoch="new-activation")
    assert client.post(path, headers=headers()).status_code == 503
    policy.path.write_text("{")
    assert client.post(path, headers=headers()).status_code == 503
    assert admitted == ["queued", "queued"]


def test_untagged_writes_need_only_the_open_operation_and_still_obey_maintenance(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)

    @app.post("/api/recipes")
    def save():
        return {"saved": True}

    client = TestClient(app)
    gate.ready = frozenset(publish(policy, "library")["opened"])
    assert client.post("/api/recipes").json() == {"saved": True}
    assert client.post("/api/recipes", headers=headers()).status_code == 503
    assert client.post("/api/generate").status_code == 503
    gate.close()
    assert client.post("/api/recipes").status_code == 503


def test_passed_checks_last_until_replaced_or_withdrawn(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    client = TestClient(web(gate))
    state = publish(policy, "workbench", "publishing")
    gate.ready = frozenset(state["opened"])
    for row in state["checks"]:
        row["checked_at"] -= 86400
    policy.path.write_text(json.dumps(state))
    path = "/api/publishing/state"
    assert client.get(path, headers=headers("workbench")).is_success
    check = next(row for row in state["checks"] if row["id"] == "publishing")
    check.update(status="failed", reason="offline")
    policy.path.write_text(json.dumps(state))
    assert client.get(path).status_code == 503


def test_opening_prepares_selected_workers_without_starting_them_or_admitting_any_writes(policy, monkeypatch):
    from app import main

    monkeypatch.setattr(main, "start_queue_worker", lambda: pytest.fail("started before opening"))
    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(watch_dirs="", comfyui_record_external=False))
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, True, policy=policy),
        main._release_workers(policy),
    )
    client = TestClient(web(control.gate))
    state = publish(policy, "mcp", "comfy", "generation", "series", "caption", "history")
    state.update(stage="opening", opened=[])
    policy.path.write_text(json.dumps(state))
    asyncio.run(control._open())
    result = client.get("/api/system/release").json()
    assert set(result["prepared"]) == {"backend", "data", "mcp", "comfy", "generation", "series"}
    assert set(result["worker_failures"]) == {"history", "caption"}
    assert not result["admitted"]
    assert client.post("/api/generate/", headers=headers()).status_code == 503


def test_inconsistent_or_misattributed_authorization_never_enables_an_operation(policy):
    state = publish(policy, "mcp", "library")
    state["selected"] = COMMON + ["mcp"]
    policy.path.write_text(json.dumps(state))
    assert not policy.permits(policy.snapshot())
    state = publish(policy, "mcp", "library")
    state["checks"][-2]["observed"] = "c" * 40
    policy.path.write_text(json.dumps(state))
    assert "library" not in policy.permits(policy.snapshot())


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


def test_series_can_count_catalog_pairs_without_catalog_edit_permission(policy):
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)

    @app.post("/api/series/catalog/pairs")
    def count():
        return {"matching": 3}

    client = TestClient(app)
    gate.ready = frozenset(publish(policy, "workbench", "comfy", "generation", "series")["opened"])
    assert client.post("/api/series/catalog/pairs", headers=headers("workbench")).json() == {"matching": 3}
    assert client.post("/api/series/catalog/entries", headers=headers("workbench")).status_code == 503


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
    state = publish(policy, "mcp")
    gate.ready = frozenset(state["opened"])
    assert client.get("/api/publishing/state").status_code == 503
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id == 42


def test_open_automation_preserves_legacy_local_claims_and_optional_queue_head(policy, monkeypatch):
    monkeypatch.setattr(pub, "_clock", lambda: datetime(2026, 12, 17, 21))
    with database.SessionLocal() as db:
        pub.update_settings(db, publish_time="20:00")
    gate = maintenance.ReleaseAdmission(policy=policy)
    app = web(gate)
    client = TestClient(app, base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    path = "/api/publishing/claims"
    gate.ready = frozenset(publish(policy, "publishing")["opened"])
    assert client.post(path).status_code == 503
    gate.ready = frozenset(publish(policy, "mcp", "automation")["opened"])
    assert "automation" in client.get("/api/system/release").json()["admitted"]
    assert client.get("/api/publishing/state").is_success
    assert client.patch("/api/publishing/settings", json={"paused": True}).status_code == 503
    assert TestClient(app).post(path).status_code == 403
    assert client.post(path, headers={"Origin": "https://example.com"}).status_code == 403
    assert client.post(path).json()["error"]["code"] == "nothing_ready"
    assert client.post(path + "?codex_head=1").json()["error"]["code"] == "nothing_ready"
    assert client.post(path, headers=headers()).json()["error"]["code"] == "nothing_ready"


def test_unified_drain_is_limited_to_existing_authorized_attempt_and_expires_to_needs_check(policy, monkeypatch):
    started = datetime(2026, 12, 17, 9)
    monkeypatch.setattr(pub, "_clock", lambda: started)
    _attempt(started)
    gate = maintenance.ReleaseAdmission(policy=policy)
    client = TestClient(web(gate), base_url="http://127.0.0.1", client=("127.0.0.1", 50000))
    publish(policy, stage="draining")
    gate.close(settle_existing=True)
    path = "/api/publishing/attempts/42"
    assert client.post("/api/publishing/claims").status_code == 503
    assert client.post(path + "/archive").status_code == 503
    assert client.get("/api/publishing/state").json()["batches"][0]["status"] == pub.PUBLISHING
    assert client.get("/api/publishing/attempts?limit=100").json()[0]["attempt_id"] == 42
    assert client.get(path + "/capture", headers=headers(epoch="old")).status_code == 409
    assert client.get("/api/publishing/attempts/41/capture").status_code == 409
    assert client.get(path + "/capture").json()["error"]["code"] == "attempt_not_open"
    gate.settle_expired()
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id == 42
    monkeypatch.setattr(pub, "_clock", lambda: started + timedelta(minutes=31))
    gate.settle_expired()
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id is None
        assert db.get(PublishAttempt, 42).outcome == pub.OUTCOME_UNKNOWN
        assert db.query(PublishBatch).one().status == pub.NEEDS_CHECK
    gate.close()
    assert client.get("/api/publishing/state").status_code == 503
    assert client.get("/api/publishing/attempts?limit=100").status_code == 503


def test_live_selection_isolates_producers_and_rechecks_before_the_next_series_admission(policy, monkeypatch):
    from app import main

    events = []
    live = SimpleNamespace(is_alive=lambda: True)
    monkeypatch.setattr(main, "get_settings", lambda: SimpleNamespace(
        watch_dirs=str(policy.path.parent), comfyui_record_external=False,
    ))
    monkeypatch.setattr(main._queue, "_worker_thread", live)
    monkeypatch.setattr(main._caption, "_observer", live)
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


def test_lost_queue_worker_suspends_series_without_disabling_edits_and_can_recover(policy, monkeypatch):
    from app import main

    live = threading.Event()
    monkeypatch.setattr(main._queue, "_worker_thread", SimpleNamespace(is_alive=live.is_set))
    monkeypatch.setattr(main, "start_queue_worker", live.set)
    monkeypatch.setattr(main, "stop_queue_worker", lambda **kw: True)
    monkeypatch.setattr(main.series_worker, "_permit", None)
    monkeypatch.setattr(main.series_worker, "_enabled", threading.Event())
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, True, policy=policy),
        main._release_workers(policy),
    )
    client = TestClient(web(control.gate))
    publish(policy, "generation", "comfy", "series", "mcp", "library")
    asyncio.run(control._open())
    assert "series" in client.get("/api/system/release").json()["admitted"]
    live.clear()
    status = client.get("/api/system/release").json()
    assert "generation" in status["worker_failures"]
    assert not {"generation", "series"}.intersection(status["admitted"])
    assert "library" in status["admitted"]
    assert client.post("/api/generate/", headers=headers()).status_code == 503
    asyncio.run(control._open())
    assert "series" in client.get("/api/system/release").json()["admitted"]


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


def test_temporary_drain_failure_keeps_settlement_until_sealed(policy, monkeypatch):
    from app import main

    started = datetime(2026, 12, 17, 9)
    monkeypatch.setattr(pub, "_clock", lambda: started)
    monkeypatch.setattr(maintenance, "_POLL_SECONDS", 0.01)
    _attempt(started)
    publish(policy, stage="draining")
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, True, policy=policy),
        main._release_workers(policy),
    )
    attempts = 0

    def settle():
        nonlocal attempts
        attempts += 1
        if attempts == 1:
            raise OSError("temporary SQLite lock")

    monkeypatch.setattr(control.gate, "settle_expired", settle)
    (policy.path.parent / "control.json").write_text(json.dumps(
        dict(schema_version=1, command_id="same-drain", action="close")))

    async def exercise():
        task = await control.start()
        try:
            for _ in range(100):
                if attempts >= 2 or (attempts and not control.gate.settling):
                    break
                await asyncio.sleep(.01)
            assert attempts >= 2 and control.gate.closed and control.gate.settling
            async with httpx.AsyncClient(
                transport=httpx.ASGITransport(app=web(control.gate)), base_url="http://127.0.0.1",
            ) as client:
                path = "/api/publishing/attempts/42/report"
                assert (await client.post(path, json={"outcome": pub.OUTCOME_FAILED})).status_code == 200
                for _ in range(100):
                    if control._last_status["drained"]:
                        break
                    await asyncio.sleep(.01)
                assert control._last_status["drained"] and not control.gate.settling
                assert (await client.post(path, json={"outcome": pub.OUTCOME_FAILED})).status_code == 503
        finally:
            control.stop()
            await task

    asyncio.run(exercise())


@pytest.mark.parametrize("scenario", [
    "recheck", "normal", "no_command", "previous_timeout", "different_request", "trial", "busy", "lock_busy",
])
def test_only_fresh_incumbent_recheck_reconciles_interrupted_work(policy, monkeypatch, scenario):
    from app import main
    from app.core import generation_batches as batches
    from app.db.models import DownloadJob, GenerationBatchMember, ResourceRegistrationJob
    from app.services import download_jobs

    with database.SessionLocal() as db:
        batches.create_batch(db, public_job_id="batch", execution_ids=("done", "lost"),
                             seeds=(1, 2), submitted_at=datetime(2026, 12, 17))
        batches.mark_member_terminal(db, public_job_id="batch", batch_index=0, succeeded=True)
        batches.mark_member_running(db, public_job_id="batch", batch_index=1)
        old = dict(selection_digest="a" * 64, owner_token="old", status="running")
        db.add(DownloadJob(id="download", policy_json="{}", **old))
        db.add(ResourceRegistrationJob(id="registration", stage="hashing", total_bytes=100, **old))
        db.commit()
    monkeypatch.setattr(maintenance, "_POLL_SECONDS", .01)
    local = {"queue_running": [], "queue_pending": []}
    monkeypatch.setattr(main._queue, "get_status", lambda: local)
    if scenario == "busy":
        local["queue_running"].append({"job_id": "batch"})
    ownership_attempts = []
    if scenario == "lock_busy":
        def refuse_lock(engine):
            ownership_attempts.append(engine)
            raise OSError("ownership uncertain")

        monkeypatch.setattr(download_jobs, "owner_for", refuse_lock)
    started = []
    monkeypatch.setattr(main, "start_queue_worker", lambda: started.append("worker"))
    monkeypatch.setattr(main._queue, "submit", lambda *a, **kw: started.append("submission"))
    publish(policy, stage="partial" if scenario == "normal" else "draining")
    control = maintenance.ReleaseControl(
        maintenance.ReleaseConfiguration(policy.path.parent, COMMIT, scenario != "normal",
                                         trial_database=scenario == "trial", policy=policy),
        main._release_workers(policy),
    )
    command = policy.path.parent / "control.json"
    close = json.dumps(dict(schema_version=1, command_id="owner-check", action="close"))

    async def exercise():
        if scenario in {"previous_timeout", "recheck"}:
            command.write_text(close if scenario == "previous_timeout" else close.replace("owner-check", "old"))
        task = await control.start()
        try:
            if scenario in {"normal", "different_request"}:
                publish(policy, stage="draining",
                        request_id="another" if scenario == "different_request" else "request-3")
            if scenario not in {"no_command", "previous_timeout"}:
                command.write_text(close)
            if scenario != "no_command":
                for _ in range(200):
                    if control._last_status["command_id"] == "owner-check":
                        break
                    await asyncio.sleep(.01)
                assert control._last_status["command_id"] == "owner-check"
            if scenario == "recheck":
                for _ in range(200):
                    if control._last_status["drained"]:
                        break
                    await asyncio.sleep(.01)
            else:
                await asyncio.sleep(.05)
                # Becoming idle after a refused command is not a new owner decision.
                local["queue_running"].clear()
                await asyncio.sleep(.05)
            assert control.gate.closed and not control.gate.ready
            assert control._last_status["drained"] is (scenario == "recheck")
        finally:
            control.stop()
            await task

    asyncio.run(exercise())
    assert not started
    if scenario == "lock_busy":
        assert ownership_attempts == [database.engine]
    with database.SessionLocal() as db:
        done, lost = db.query(GenerationBatchMember).order_by(GenerationBatchMember.batch_index).all()
        assert done.status == "completed"
        download = db.get(DownloadJob, "download")
        registration = db.get(ResourceRegistrationJob, "registration")
        if scenario == "recheck":
            assert (lost.status, lost.failure_code) == ("failed", "backend_restarted")
            assert download.status == "failed" and json.loads(download.error_json)["code"] == "download_interrupted"
            assert registration.status == "interrupted"
        else:
            assert lost.status == download.status == registration.status == "running"


def test_managed_retouch_needs_a_second_capability_to_change_delivery(policy, monkeypatch):
    from app import main
    from app.api import retouch

    gate = maintenance.ReleaseAdmission(policy=policy)
    monkeypatch.setattr(main, "release_control", SimpleNamespace(gate=gate))
    app = web(gate)
    app.include_router(retouch.router)
    client = TestClient(app, base_url="http://localhost", client=("127.0.0.1", 1001))
    state = publish(policy, "workbench", "generation", "comfy")
    gate.ready = frozenset(state["opened"])
    response = client.post("/api/retouch/runs", json={
        "request_id": "held-pin", "image_ids": [1], "settings": {}, "pin": True,
    })
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "release_closed"
    assert client.post("/api/retouch/images/1/pin", json={"job_id": None}).status_code == 503
    state = publish(policy, "workbench", "publishing")
    gate.ready = frozenset(state["opened"])
    assert client.post("/api/retouch/runs", json={}).status_code == 503
    assert client.post("/api/retouch/images/1/pin", json={"job_id": None}).is_success


def test_interrupted_drain_keeps_submitted_retouch_ids_for_later_recovery():
    from app.db.retouch import RetouchJob
    from app.services import retouch_worker

    with database.SessionLocal() as db:
        for status in ("running", "sending", "submitted", "recording"):
            db.add(RetouchJob(id=status, run_id="batch", source="original", status=status,
                              source_hash="a" * 64, root_hash="a" * 64, render_key="b" * 64,
                              settings={}, attempt=None if status == "running" else "accepted-" + status,
                              prompt_id="prompt" if status in ("submitted", "recording") else None))
        db.commit()
        assert not retouch_worker.idle()
        retouch_worker.settle_interrupted()
        assert retouch_worker.idle()
        assert db.get(RetouchJob, "running").status == "queued"
        for status in ("sending", "submitted", "recording"):
            job = db.get(RetouchJob, status)
            assert job.status == "uncertain" and job.attempt == "accepted-" + status
            assert job.prompt_id == (None if status == "sending" else "prompt")


def test_trial_blocks_incompatible_workflow_or_unsettled_queue_without_repairing_them(policy, monkeypatch, tmp_path):
    from app import main
    from app.core import workflow

    monkeypatch.setattr(workflow, "WORKFLOWS_DIR", tmp_path)
    graph = tmp_path / "example.json"
    graph.write_text(json.dumps({"1": {"class_type": "SaveImage", "inputs": {}}}))

    async def trial():
        control = maintenance.ReleaseControl(
            maintenance.ReleaseConfiguration(tmp_path, COMMIT, True, trial_database=True, policy=policy),
            main._release_workers(policy),
        )
        task = await control.start()
        try:
            return json.loads(control.gate.status().body)["trial_compatible"]
        finally:
            control.stop()
            await task

    assert asyncio.run(trial()) is True
    original = graph.read_bytes()
    graph.write_text('{"unexpected":{}}')
    assert asyncio.run(trial()) is False
    graph.write_bytes(original)
    _attempt(datetime(2026, 12, 17))
    assert asyncio.run(trial()) is False
    with database.SessionLocal() as db:
        assert db.get(PublishSettings, 1).active_attempt_id == 42
