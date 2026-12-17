import asyncio
from types import SimpleNamespace

from fastapi import FastAPI
import httpx

from app.maintenance import ReleaseAdmission, ReleaseAdmissionMiddleware


def test_close_refuses_new_enqueue_while_previously_admitted_work_can_finish():
    async def exercise():
        gate = ReleaseAdmission()
        app = FastAPI()
        app.add_middleware(ReleaseAdmissionMiddleware, gate=gate)
        admitted = asyncio.Event()
        continue_write = asyncio.Event()
        queued = []

        @app.post("/api/recipes/generate")
        async def generate():
            admitted.set()
            await continue_write.wait()
            queued.append("accepted")
            return {"status": "queued"}

        async with httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="http://test"
        ) as client:
            first = asyncio.create_task(client.post("/api/recipes/generate"))
            await asyncio.wait_for(admitted.wait(), timeout=5)
            gate.close()
            try:
                rejected = await asyncio.wait_for(client.post("/api/recipes/generate"), timeout=5)
                assert rejected.status_code == 503
                assert rejected.json()["detail"]["code"] == "maintenance_closed"
                assert gate.active == 1
                assert queued == []
            finally:
                continue_write.set()
                accepted = await asyncio.wait_for(first, timeout=5)
            assert accepted.json()["status"] == "queued"
            assert queued == ["accepted"]
            assert gate.active == 0

    asyncio.run(exercise())


def test_reopened_watcher_replays_images_seen_while_paused(tmp_path, monkeypatch):
    from app.services import watcher

    monkeypatch.setattr(watcher, "_observer", SimpleNamespace(is_alive=lambda: True))
    monkeypatch.setattr(watcher, "_observer_stop_worker", None)
    monkeypatch.setattr(watcher, "_caption_threads", set())
    monkeypatch.setattr(watcher, "_deferred_images", {})
    monkeypatch.setattr(watcher, "_closing", False)
    monkeypatch.setattr(watcher, "_finish_pending", False)
    path = tmp_path / "new-image.png"

    assert watcher.pause_watching()
    watcher.on_new_image(path)
    assert watcher._caption_threads == set()

    resumed = []
    monkeypatch.setattr(watcher, "on_new_image", resumed.append)
    watcher.resume_watching()

    assert resumed == [path]


def test_release_drain_waits_for_an_outstanding_publisher_claim(monkeypatch):
    from app import main
    from app.db.database import SessionLocal
    from app.db.models import PublishSettings

    monkeypatch.setattr(main._queue, 'get_status', lambda: {})
    monkeypatch.setattr(main.lora_trainer, 'get_status', lambda: {
        'status': 'idle', 'durable': {'availability': 'available', 'nonterminal_total': 0},
    })
    with SessionLocal() as db:
        settings = PublishSettings(id=1, active_attempt_id=42)
        db.add(settings)
        db.commit()
        assert not main._managed_writers_idle()

        settings.active_attempt_id = None
        db.commit()
        assert main._managed_writers_idle()


def test_managed_drain_allows_only_settlement_until_response_finishes(tmp_path, monkeypatch):
    import json
    from datetime import datetime
    from app import maintenance
    from app.api import publishing
    from app.db import database
    from app.db.models import PublishAttempt, PublishBatch, PublishSettings
    from app.services import publishing as pub

    def idle():
        with database.SessionLocal() as session:
            return session.get(PublishSettings, 1).active_attempt_id is None

    async def exercise():
        with database.SessionLocal() as db:
            batch = PublishBatch(status=pub.PUBLISHING)
            db.add(batch)
            db.flush()
            attempt = PublishAttempt(batch_id=batch.id, started_at=datetime.now(pub.TAIPEI).replace(tzinfo=None))
            db.add(attempt)
            db.flush()
            attempt_id = attempt.id
            db.add(PublishSettings(id=1, active_attempt_id=attempt_id))
            db.commit()
        control = maintenance.ReleaseControl(
            maintenance.ReleaseConfiguration(tmp_path, "a" * 40, True),
            maintenance.ReleaseWorkers(lambda: None, lambda: None, lambda: True, lambda: True, idle),
        )
        router_app = FastAPI()
        router_app.include_router(publishing.router)
        path = f"/api/publishing/attempts/{attempt_id}/report"
        body = {"outcome": "failed_before_publish"}
        sending = asyncio.Event()
        finish_send = asyncio.Event()

        async def hold_report_response(scope, receive, send):
            async def delayed_send(message):
                if scope["path"] == path and message["type"] == "http.response.start" and message["status"] == 200:
                    sending.set()
                    await finish_send.wait()
                await send(message)
            await router_app(scope, receive, delayed_send)

        app = ReleaseAdmissionMiddleware(hold_report_response, gate=control.gate)
        task = await control.start()
        async def command(action):
            (tmp_path / "control.json").write_text(json.dumps({"schema_version": 1, "command_id": action, "action": action}))
            for _ in range(500):
                if (control._last_status or {}).get("command_id") == action:
                    return
                await asyncio.sleep(.01)
            raise AssertionError("release command was not observed")

        try:
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://127.0.0.1") as client:
                assert (await client.post(path, json=body)).status_code == 503
                await command("open")
                await command("close")
                assert (await client.post("/api/publishing/claims")).status_code == 503
                assert (await client.post(f"/api/publishing/attempts/{attempt_id+1}/report", json=body)).status_code == 409
                assert not idle()
                response = asyncio.create_task(client.post(path, json=body))
                try:
                    await asyncio.wait_for(sending.wait(), timeout=3)
                    assert control.gate.active == 1 and idle()
                    assert not await control._drain()
                finally:
                    finish_send.set()
                assert (await response).status_code == 200
                for _ in range(500):
                    if control._last_status.get("drained"):
                        break
                    await asyncio.sleep(.01)
                assert control._last_status["drained"]
                assert (await client.post(path, json=body)).status_code == 503
        finally:
            finish_send.set()
            control.stop()
            await task

    monkeypatch.setattr(maintenance, "_POLL_SECONDS", .01)
    asyncio.run(exercise())
