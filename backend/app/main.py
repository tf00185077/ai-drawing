"""Maintenance selection precedes Settings, DB, routers and all writers."""
import os as _os
_mode = _os.environ.get("AI_DRAWING_MAINTENANCE", "normal")
if _mode not in {"normal", "closed"}:
    raise RuntimeError("AI_DRAWING_MAINTENANCE must be normal or closed")
if _mode == "closed":
    from app.maintenance import closed_app
    app = closed_app()
else:
    """
    AI 自動化出圖系統 - FastAPI 入口
    """
    import asyncio
    import logging
    import threading
    from pathlib import Path

    from contextlib import asynccontextmanager
    from fastapi import Depends, FastAPI
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.staticfiles import StaticFiles

    from app.maintenance import (
        ReleaseAdmissionMiddleware,
        ReleaseConfiguration,
        ReleaseControl,
        ReleaseWorkers,
        Worker,
        WorkerSelection,
    )

    release_configuration = ReleaseConfiguration.from_environment()

    from app.config import get_settings
    from app.core import queue as _queue
    from app.core.queue import (
        QueueFullError,
        start_worker as start_queue_worker,
        stop_worker as stop_queue_worker,
        submit as queue_submit,
    )
    from app.services import comfyui_history_watcher as _history, lora_trainer, watcher as _caption
    from app.services import retouch_worker, series_worker
    from app.services.comfyui_history_watcher import start_watcher as start_comfyui_watcher
    from app.services.comfyui_history_watcher import stop_watcher as stop_comfyui_watcher
    from app.services.watcher import start_watching, stop_watching

    logger = logging.getLogger(__name__)


    def _on_lora_complete(output_lora_path: str, folder: str) -> None:
        """LoRA 訓練完成回呼。訓練與生圖已解耦，此處不再自動生圖。"""
        logger.info("LoRA 訓練完成：folder=%s, path=%s", folder, output_lora_path)


    def _start_managed_consumers() -> None:
        from app.db import database
        from app.services.download_jobs import owner_for

        owner_for(database.engine)
        lora_trainer.register_on_complete(_on_lora_complete)
        lora_trainer.ensure_worker()
        start_queue_worker()


    def _start_managed_autonomous() -> None:
        _caption.resume_watching()
        start_comfyui_watcher(preserve_baseline=True)
        series_worker.enable()


    def _stop_managed_consumers() -> bool:
        _queue.request_stop()
        lora_trainer.request_stop()
        queue_stopped = stop_queue_worker(timeout=0)
        trainer_stopped = lora_trainer.stop_worker(timeout=0)
        return queue_stopped and trainer_stopped


    def _stop_managed_autonomous() -> bool:
        series_worker.disable()
        _history.request_stop()
        history_stopped = stop_comfyui_watcher(timeout=0)
        captions_drained = _caption.pause_watching()
        return history_stopped and captions_drained


    def _local_writers_idle() -> bool:
        if not retouch_worker.idle() or not series_worker.idle() or any(_queue.get_status().values()):
            return False
        training = lora_trainer.get_status()
        durable_training = training["durable"]
        if (
            training["status"] != "idle" or durable_training.get("availability") != "available"
            or durable_training.get("nonterminal_total") != 0
        ):
            return False
        return not any(
            thread.name.startswith(("civitai-acquire-", "resource-registration-"))
            for thread in threading.enumerate()
        )


    def _managed_writers_idle() -> bool:
        from sqlalchemy import select

        from app.db.database import SessionLocal
        from app.db.models import (
            DownloadJob, GenerationBatch, GenerationBatchMember, PublishSettings, ResourceRegistrationJob,
        )

        if not _local_writers_idle():
            return False
        tracked_jobs = (
            (DownloadJob, ("completed", "failed")),
            (ResourceRegistrationJob, ("completed", "failed", "interrupted")),
            (GenerationBatch, ("completed", "failed")),
            (GenerationBatchMember, ("completed", "failed")),
        )
        with SessionLocal() as session:
            for model, terminal in tracked_jobs:
                status = model.status
                active = select(status).where(status.is_(None) | status.not_in(terminal)).limit(1)
                if session.execute(active).first() is not None:
                    return False
            return session.scalar(
                select(PublishSettings.active_attempt_id).where(PublishSettings.id == 1)
            ) is None


    def _release_workers(policy):
        from app.db import database
        from app.services.download_jobs import owner_for

        def permit(operation):
            return operation in policy.permits(policy.snapshot())

        callback_attached = False

        def start_training():
            nonlocal callback_attached
            if not callback_attached:
                lora_trainer.register_on_complete(_on_lora_complete)
                callback_attached = True
            lora_trainer.ensure_worker(permit=lambda: permit("training"))

        def stop_training():
            return lora_trainer.get_status()["status"] == "idle" and lora_trainer.stop_worker(timeout=0)

        def stop_generation():
            # The queue consumes accepted requests and recovers existing
            # series attempts even after new series reservations are fenced.
            if any(_queue.get_status().values()) or not series_worker.idle() or not retouch_worker.idle():
                return False
            return stop_queue_worker(timeout=0)

        def stop_series():
            series_worker.disable()
            return True

        def start_history():
            start_comfyui_watcher(preserve_baseline=True, permit=lambda: permit("history"))

        def start_captions():
            _caption.resume_watching(permit=lambda: permit("caption"))

        def watchable():
            dirs = [Path(p.strip()) for p in get_settings().watch_dirs.split(",") if p.strip()]
            return bool(dirs) and all(path.is_dir() for path in dirs)

        def alive(thread):
            return thread is not None and thread.is_alive()

        def settle_interrupted():
            from app.core.generation_batches import reconcile_interrupted_batches

            if alive(_queue._worker_thread):
                return
            retouch_worker.settle_interrupted()
            if not _local_writers_idle():
                return
            # The monitor verifies ComfyUI is idle before a resumed close.
            # Acquire the exclusive owner lock before declaring any work lost.
            # Neither domain recovery path starts consumers or retries a job.
            owner_for(database.engine)
            reconcile_interrupted_batches(database.SessionLocal)

        selection = None
        if policy:
            selection = WorkerSelection(policy, {
                "resources": Worker(lambda: owner_for(database.engine), lambda: True),
                "generation": Worker(start_queue_worker, stop_generation, consumer=True,
                                     alive=lambda: alive(_queue._worker_thread)),
                "training": Worker(start_training, stop_training, consumer=True,
                                   alive=lambda: alive(lora_trainer._worker_thread)),
                "series": Worker(lambda: series_worker.enable(permit=lambda: permit("series")), stop_series,
                                 alive=series_worker.can_dispatch),
                "caption": Worker(start_captions, _caption.pause_watching, configured=watchable,
                                  alive=lambda: alive(_caption._observer)),
                "history": Worker(start_history, lambda: stop_comfyui_watcher(timeout=0),
                                  configured=lambda: get_settings().comfyui_record_external,
                                  alive=lambda: alive(_history._worker_thread)),
            })
        return ReleaseWorkers(
            start_consumers=_start_managed_consumers,
            start_autonomous=_start_managed_autonomous,
            stop_consumers=_stop_managed_consumers,
            stop_autonomous=_stop_managed_autonomous,
            idle=_managed_writers_idle,
            select=selection,
            settle_interrupted=settle_interrupted if policy else None,
        )


    release_control = None
    if release_configuration is not None:
        if release_configuration.policy:
            managed_policy = release_configuration.policy
            retouch_worker.configure(lambda op: op in managed_policy.permits(managed_policy.snapshot()))
        release_control = ReleaseControl(release_configuration, _release_workers(release_configuration.policy))


    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """應用生命週期：啟動時建表/補欄、開始監聽與佇列 worker，關閉時停止"""
        release_task = None
        try:
            # Managed releases prove unchanged DDL on a private copy before
            # they see the live database. Live startup can use that schema as-is.
            if release_configuration is None or release_configuration.trial_database:
                from app.db.database import init_db
                init_db()
            if release_control is not None:
                release_task = await release_control.start()
            else:
                from app.db import database as _database
                from app.services.download_jobs import owner_for
                owner_for(_database.engine)
                lora_trainer.register_on_complete(_on_lora_complete)
                lora_trainer.ensure_worker()
                start_watching()
                series_worker.enable()
                start_queue_worker()
                start_comfyui_watcher()

            yield
        finally:
            series_worker.disable()
            if release_task is not None:
                release_control.stop()
                try:
                    await release_task
                except Exception:
                    logger.exception("Managed release control stopped unexpectedly")
            # Fence every producer before waiting on any one worker.
            for producer in (_queue, _caption, _history, lora_trainer):
                producer.request_stop()
            results = {}
            for name, stop in (("history", stop_comfyui_watcher),
                               ("queue", stop_queue_worker),
                               ("caption", stop_watching),
                               ("trainer", lora_trainer.stop_worker)):
                try:
                    results[name] = await asyncio.to_thread(stop, timeout=5.0)
                except Exception:
                    results[name] = False
                    logger.exception("Maintenance drain incomplete: %s", name)
            app.state.maintenance_drain = {"complete": all(v is True for v in results.values()),
                                           "workers": results}
            if not app.state.maintenance_drain["complete"]:
                logger.error("Maintenance drain incomplete; preserve isolation and live handles")


    unified = release_control is not None and release_configuration.policy is not None
    app = FastAPI(
        dependencies=[Depends(release_control.gate.recheck)] if unified else [],
        lifespan=lifespan,
        title="AI 自動化出圖系統",
        description="ComfyUI 產圖 · LoRA 訓練 · 參數記錄",
        version="0.1.0",
    )

    if release_control is not None:
        app.add_middleware(ReleaseAdmissionMiddleware, gate=release_control.gate)
        if unified:
            app.get("/api/system/release")(release_control.gate.status)

    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # 四大模組 API
    from app.api import (
        analytics,
        civitai_discovery,
        civitai_easy,
        comfyui,
        generate,
        gallery,
        lora_docs,
        lora_train,
        prompt_library,
        prompt_recipes,
        publishing,
        publishing_folders,
        retouch,
        retouch_folders,
        series,
        series_catalog,
        series_discord,
        series_picker,
        series_presets,
        system,
        workflow_catalog,
        workers,
    )

    from app.api import resources
    app.include_router(resources.router)
    app.include_router(generate.router)
    app.include_router(civitai_easy.router)
    app.include_router(civitai_discovery.router)
    app.include_router(gallery.router)
    app.include_router(lora_docs.router)
    app.include_router(lora_train.router)
    app.include_router(prompt_library.router)
    app.include_router(prompt_recipes.router)
    app.include_router(series_catalog.router)
    app.include_router(series.router)
    app.include_router(series_presets.router)
    app.include_router(series_discord.router)
    app.include_router(series_picker.router)
    app.include_router(publishing.router)
    app.include_router(publishing_folders.router)
    app.include_router(retouch.router)
    app.include_router(retouch_folders.router)
    app.include_router(analytics.router)
    app.include_router(comfyui.router)
    app.include_router(workflow_catalog.router)
    app.include_router(system.router)
    app.include_router(workers.router)

    # 圖庫靜態檔案
    _gallery_path = Path(get_settings().gallery_dir)
    if not unified:
        _gallery_path.mkdir(parents=True, exist_ok=True)
    app.mount("/gallery", StaticFiles(directory=str(_gallery_path)), name="gallery")


    @app.get("/")
    async def root():
        return {"status": "ok", "app": "AI 自動化出圖系統"}


    @app.get("/health")
    async def health():
        return {"status": "healthy"}
