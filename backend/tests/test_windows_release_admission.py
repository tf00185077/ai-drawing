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
