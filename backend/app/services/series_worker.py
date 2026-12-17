"""One durable series slot, consumed by the existing single local queue worker.

A reservation can safely be re-admitted only until before_send commits. From
then on, only exact output evidence or a proven failure resolves the attempt.
"""

from __future__ import annotations

import hashlib
import logging
import os
from pathlib import Path
import tempfile
import threading
import time
from uuid import uuid4

from sqlalchemy import select, text

from app.config import get_settings
from app.core import queue, recording
from app.core.artifacts import get_output_artifacts
from app.core.workflow import extract_model_files_from_workflow
from app.db import database
from app.db.models import GeneratedArtifact
from app.db.series import DiscordSeries, SeriesAttempt, SeriesItem, SeriesRun
from app.schemas.prompt_recipes import RecipeJobSource
from app.services.recipe_capture import (
    canonical_recipe_output, capture_effective_recipe_source, validate_recipe_png,
)
from app.services.series_binding import frozen_params

logger = logging.getLogger(__name__)
MARKER = "ai_drawing_series_attempt"
_enabled = threading.Event()
_permit = None
_dispatch = threading.Lock()
_last_history_check = 0.0
_SLOT = select(SeriesAttempt).where(SeriesAttempt.slot == 1)
_NEXT = (
    select(SeriesItem).join(SeriesRun)
    .where(SeriesItem.status == "pending", SeriesRun.paused.is_(False))
    .order_by(SeriesItem.run_id, SeriesItem.position).limit(1)
)


def enable(*, permit=None):
    global _permit
    _permit = permit
    _enabled.set()


def can_dispatch():
    return _enabled.is_set() and (_permit is None or _permit())


def disable():
    _enabled.clear()


def idle() -> bool:
    if _dispatch.locked():
        return False
    with database.SessionLocal() as db:
        return db.scalar(_SLOT) is None


def _active(db, job_id):
    db.execute(text("BEGIN IMMEDIATE"))
    attempt = db.get(SeriesAttempt, job_id)
    if not attempt or attempt.slot != 1:
        raise RuntimeError("Series attempt is no longer active")
    return attempt, db.get(SeriesItem, attempt.item_id)


def _reserve(db):
    db.rollback()
    db.execute(text("BEGIN IMMEDIATE"))
    if db.scalar(_SLOT) or not can_dispatch():
        return None
    item = db.scalar(_NEXT)
    if item is None:
        return None
    item.job_id, item.status = str(uuid4()), "queued"
    attempt = SeriesAttempt(job_id=item.job_id, item_id=item.id, state="reserved", slot=1)
    db.add(attempt)
    db.commit()
    return attempt


def _return_unsent(job_id, *, pause=False):
    with database.SessionLocal() as db:
        attempt, item = _active(db, job_id)
        if attempt.state != "reserved":
            raise RuntimeError("Cannot return a potentially sent job")
        attempt.state, attempt.slot = "unsent", None
        item.status, item.job_id = "pending", None
        if pause:
            run = db.get(SeriesRun, item.run_id)
            run.paused = True
            run.error = "請檢查原工作流、模型檔案及 ComfyUI 連線，還原後按繼續。"
            attempt.error = run.error
        db.commit()


def before_send(job_id: str, workflow: dict, source: RecipeJobSource) -> dict:
    effective = capture_effective_recipe_source(source, workflow)
    with database.SessionLocal() as db:
        attempt, item = _active(db, job_id)
        if attempt.state != "reserved" or int(item.seed) != int(effective.sampling.seed):
            raise RuntimeError("Stale series reservation or seed")
        attempt.source = effective.model_dump(mode="json")
        attempt.workflow, attempt.state, item.status = workflow, "sending", "running"
        db.commit()
    return {MARKER: job_id}


def accepted(job_id: str, prompt_id: str):
    with database.SessionLocal() as db:
        attempt, _ = _active(db, job_id)
        if attempt.state != "sending":
            raise RuntimeError("Unexpected series acknowledgement")
        attempt.prompt_id, attempt.state = prompt_id, "accepted"
        db.commit()


def _finish(job_id, state, message):
    with database.SessionLocal() as db:
        attempt, item = _active(db, job_id)
        attempt.slot = None
        attempt.state = item.status = state
        attempt.error = item.error = message
        # Late evidence can settle an already acknowledged review. A second
        # inconclusive history check must not open another notification.
        if state == "failed":
            DiscordSeries.changed(db, item.run_id)
        db.commit()


def confirmed_failure(job_id):
    _finish(job_id, "failed", "ComfyUI 已確認失敗，可使用相同設定重試此張。")


def _destination(job_id):
    root = Path(get_settings().gallery_dir).resolve()
    folder = root / "series"
    if folder.resolve() != folder or Path(job_id).name != job_id:
        raise ValueError("Unsafe Gallery destination")
    folder.mkdir(exist_ok=True, parents=True)
    dest = folder / f"{job_id}.png"
    if dest.is_symlink():
        raise ValueError("Unexpected Gallery link")
    return dest


def _publish(dest: Path, data: bytes):
    # Publish atomically without replacing any earlier original.
    with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".part") as staged:
        try:
            staged.write(data)
            staged.flush()
            os.fsync(staged.fileno())
            staged.close()
            validate_recipe_png(Path(staged.name).read_bytes())
            if os.name == "nt":
                os.rename(staged.name, dest)  # Windows fails if the target exists.
            else:
                os.link(staged.name, dest)
        finally:
            staged.close()
            Path(staged.name).unlink(missing_ok=True)


def _link(job_id, path: Path):
    data = path.read_bytes()
    validate_recipe_png(data)
    digest = hashlib.sha256(data).hexdigest()
    with database.SessionLocal() as db:
        attempt, item = _active(db, job_id)
        if attempt.png_sha256 != digest or attempt.state != "recording":
            raise ValueError("Gallery file differs from series receipt")
        run = db.get(SeriesRun, item.run_id)
        source = RecipeJobSource.model_validate(attempt.source)
        image = recording.save(
            f"series/{path.name}", job_id=job_id, template=source.template,
            **extract_model_files_from_workflow(attempt.workflow),
            seed=int(item.seed), steps=source.sampling.steps, cfg=source.sampling.cfg,
            prompt=source.positive_prompt, negative_prompt=source.negative_prompt,
            workflow_json=attempt.workflow, resource_binding=run.binding["resources"],
            artifact_source_node_id=attempt.source_node, artifact_source_node_type="SaveImage",
            artifact_file_size=len(data), prompt_recipe_source=source,
            artifact_metadata={"series_id": item.run_id, "series_position": item.position},
            commit=False, db=db,
        )
        attempt.artifact_id = db.scalars(
            select(GeneratedArtifact.id).where(GeneratedArtifact.job_id == job_id)
        ).one()
        attempt.image_id, attempt.slot = image.id, None
        attempt.state = item.status = "completed"
        DiscordSeries.changed(db, item.run_id)
        db.commit()
    queue.acknowledge_recorded_job(job_id)


def capture(job_id: str, comfy, outputs: list[dict]):
    with database.SessionLocal() as db:
        artifact = canonical_recipe_output(db.get(SeriesAttempt, job_id).workflow, outputs)
    data = comfy.fetch_image(artifact["filename"], subfolder=artifact.get("subfolder", ""),
                             ftype=artifact["type"])
    validate_recipe_png(data)
    digest = hashlib.sha256(data).hexdigest()
    path = _destination(job_id)
    with database.SessionLocal() as db:
        attempt, _ = _active(db, job_id)
        if attempt.png_sha256 and attempt.png_sha256 != digest:
            raise ValueError("Series receipt mismatch")
        attempt.state, attempt.png_sha256 = "recording", digest
        attempt.source_node = artifact["source_node_id"]
        db.commit()
    if not path.exists():
        _publish(path, data)
    _link(job_id, path)


def history_marker(entry) -> str | None:
    prompt = entry.get("prompt") if isinstance(entry, dict) else None
    if not isinstance(prompt, (list, tuple)) or len(prompt) < 3:
        return None
    if len(prompt) > 3 and isinstance(prompt[3], dict) and isinstance(prompt[3].get(MARKER), str):
        return prompt[3][MARKER]
    # Some servers strip extra_data. The reserved prefix remains in the graph.
    if isinstance(prompt[2], dict):
        for node in prompt[2].values():
            if isinstance(node, dict) and node.get("class_type") == "SaveImage":
                inputs = node.get("inputs")
                prefix = inputs.get("filename_prefix") if isinstance(inputs, dict) else None
                if isinstance(prefix, str) and prefix.startswith("series/") and len(prefix) == 43:
                    return prefix[7:]
    return None


def _queued(comfy):
    data = comfy.get_queue()
    active = set()
    for field in ("queue_running", "queue_pending"):
        group = data[field]
        if not isinstance(group, list):
            raise ValueError("Malformed ComfyUI queue")
        for row in group:
            if (not isinstance(row, (list, tuple)) or len(row) < 2
                    or not isinstance(row[1], str) or not row[1]):
                raise ValueError("Missing prompt ID")
            active.add(row[1])
            active.add(history_marker({"prompt": row}))
    active.discard(None)
    return active


def _late_result(db, comfy, pending):
    """Reconcile delayed history even after other rows have continued."""
    global _last_history_check
    due = time.monotonic() - _last_history_check >= 30
    if not due and not pending:
        return False
    missing = dict(db.execute(
        select(SeriesAttempt.job_id, SeriesAttempt.prompt_id)
        .join(SeriesItem, SeriesItem.job_id == SeriesAttempt.job_id)
        .where(SeriesItem.status == "needs_review", SeriesAttempt.slot.is_(None))
    ).all())
    if not missing:
        _last_history_check = time.monotonic()
        return False
    client = comfy or queue.get_generation_client("local")
    if pending:
        # An acknowledged-late job must finish before the next row can start.
        if _queued(client).intersection(set(missing) | set(missing.values())):
            return True
    if not due:
        return False
    _last_history_check = time.monotonic()
    try:
        history = client.get_full_history()
    except Exception:
        # The queue was idle. Missing history alone must not stall later rows.
        return False
    for pid, entry in history.items():
        marker = history_marker(entry)
        if marker not in missing or missing[marker] not in (None, pid):
            continue
        status = entry.get("status", {}).get("status_str")
        if status not in ("success", "error"):
            continue
        attempt = db.get(SeriesAttempt, marker)
        if attempt.png_sha256 or sum(history_marker(e) == marker for e in history.values()) != 1:
            continue
        if status != "error" or entry.get("outputs") != {}:
            try:
                canonical_recipe_output(attempt.workflow, get_output_artifacts(history, pid, workflow=attempt.workflow))
            except ValueError:
                continue
        # Reacquire the slot for recording only. Never submit a reviewed row.
        db.rollback()
        db.execute(text("BEGIN IMMEDIATE"))
        attempt = db.get(SeriesAttempt, marker)
        if attempt.state == "needs_review" and db.scalar(_SLOT) is None:
            item = db.get(SeriesItem, attempt.item_id)
            attempt.slot, attempt.prompt_id = 1, pid
            attempt.state = "accepted"
            item.status, item.error, attempt.error = "running", None, None
            db.commit()
            return True
    return False


def _recover(attempt, comfy):
    job_id, prompt_id = attempt.job_id, attempt.prompt_id
    if attempt.png_sha256:
        try:
            path = _destination(job_id)
            if path.is_file():
                _link(job_id, path)
                return
        except (OSError, ValueError):
            _finish(job_id, "needs_review", "原圖無法讀取或與檔案紀錄不符，請核對 Gallery。")
            return
    # Missing or malformed queue data cannot prove the earlier job is idle.
    try:
        active = _queued(comfy)
        if job_id in active or prompt_id in active or (not prompt_id and active):
            return
    except Exception:
        return
    try:
        if prompt_id:
            history = comfy.get_history(prompt_id)
        else:
            history = comfy.get_full_history()
            matches = [pid for pid, entry in history.items() if history_marker(entry) == job_id]
            if len(matches) == 1:
                prompt_id = matches[0]
                accepted(job_id, prompt_id)
        entry = history.get(prompt_id, {})
        status = entry.get("status", {}).get("status_str")
        if prompt_id and status in ("success", "error"):
            outputs = get_output_artifacts(history, prompt_id, workflow=attempt.workflow)
            if status == "error" and entry.get("outputs") == {} and not attempt.png_sha256:
                confirmed_failure(job_id)
            else:
                capture(job_id, comfy, outputs)
            return
    except Exception as exc:
        logger.warning("Series recovery for %s (%s)", job_id, type(exc).__name__)
    _finish(job_id, "needs_review", "無法確認是否已產圖，請核對 ComfyUI 與 Gallery。未自動重送。")


def tick(comfy=None):
    """At most one admission per tick, including across all runnable runs."""
    with _dispatch, database.SessionLocal() as db:
        attempt = db.scalar(_SLOT)
        if not attempt:
            if not can_dispatch() or any(queue.get_status().values()):
                return
            pending = db.scalar(_NEXT) is not None
            if _late_result(db, comfy, pending) or not pending:
                return
            attempt = _reserve(db)
            if not attempt:
                return
        job_id = attempt.job_id
        local = queue.get_job_status(job_id)
        if local and local["status"] in {"queued", "running"}:
            return
        if attempt.state != "reserved":
            db.expunge(attempt)
            db.rollback()
            _recover(attempt, comfy or queue.get_generation_client("local"))
            return
        item = db.get(SeriesItem, attempt.item_id)
        run = db.get(SeriesRun, item.run_id)
        if local or run.paused or not can_dispatch():
            db.rollback()
            _return_unsent(job_id, pause=bool(local))
            return
        if any(queue.get_status().values()):
            return
        try:
            params = frozen_params(run, item, db)
        except Exception as exc:
            logger.warning("Series binding unavailable for %s (%s)", job_id, type(exc).__name__)
            db.rollback()
            _return_unsent(job_id, pause=True)
            return
        db.rollback()
        if not can_dispatch() or db.get(SeriesRun, run.id).paused:
            db.rollback()
            _return_unsent(job_id)
            return
        try:
            queue._submit(params, series_job_id=job_id)
        except queue.QueueFullError:
            _return_unsent(job_id)
