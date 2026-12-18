"""One bounded retouch step on the existing generation consumer.

The input, attempt marker and prompt ID survive a worker restart. Never infer
that a timed-out POST was rejected from an empty queue or evicted history.
"""
import io
import logging
import math
import os
import threading
import time
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import uuid4

import httpx
from PIL import Image
from sqlalchemy import select

from app.core.comfyui import get_comfy_client
from app.db import database
from app.db.retouch import RetouchJob as Job, RetouchState as State
from app.services import publishing_inventory as fs
from app.services import retouch, retouch_geometry as geometry, retouch_render as renderer

MARKER = "ai_drawing_retouch_attempt"
ACTIVE = ("running", "sending", "submitted", "recording")
_lock = threading.Lock()
_next_lookup = 0
_last_lookup = ""
_burst = 0
_logger = logging.getLogger(__name__)
_permit = None


def configure(permit):
    global _permit
    _permit = permit


def permit(operation):
    return _permit is None or _permit(operation)


def history_marker(entry):
    prompt = entry.get("prompt") if isinstance(entry, dict) else entry
    if not isinstance(prompt, (tuple, list)) or len(prompt) < 3:
        return None
    if len(prompt) > 3 and isinstance(prompt[3], dict) and isinstance(prompt[3].get(MARKER), str):
        return prompt[3][MARKER]
    if isinstance(prompt[2], dict):
        node = prompt[2].get("1")
        if isinstance(node, dict) and node.get("class_type") == "LoadImage":
            inputs = node.get("inputs")
            name = inputs.get("image") if isinstance(inputs, dict) else None
            if isinstance(name, str) and name.startswith("retouch/") and name.endswith("/input.png"):
                return name.split("/")[1]
    return None


def _graph(attempt):
    return {
        "1": {"class_type": "LoadImage", "inputs": {"image": f"retouch/{attempt}/input.png"}},
        "2": {"class_type": "UpscaleModelLoader", "inputs": {"model_name": renderer.MODEL_NAME}},
        "3": {"class_type": "ImageUpscaleWithModel", "inputs": {"upscale_model": ["2", 0], "image": ["1", 0]}},
        "4": {"class_type": "PreviewImage", "inputs": {"images": ["3", 0]}},
    }


def _mark(db, job, status, error=None):
    job.status, job.error = status, error
    db.commit()


def _submit(db, job, client, source, area, size, scratch):
    dest = scratch / "input.png"
    geometry.upload_input(source, area, size, dest)
    attempt = str(uuid4())
    folder = "retouch/" + attempt
    result = client.upload_image(dest, overwrite=False, subfolder=folder)
    if (result["name"] != dest.name or result["subfolder"].replace("\\", "/") != folder
            or result["type"] != "input"):
        raise ValueError("Unexpected ComfyUI input location.")
    job.attempt = attempt
    _mark(db, job, "sending")
    try:
        job.prompt_id = client.submit_prompt(_graph(attempt), extra_data={MARKER: attempt})
    except Exception as exc:
        if getattr(exc, "rejected", False):
            _mark(db, job, "failed", "ComfyUI rejected the graph. Check the local upscale model.")
        # A lost acknowledgement must go through marker recovery first.
        return
    _mark(db, job, "submitted")


def _history(db, job, client):
    try:
        # Check the queue first. A job can finish between these reads and
        # move to history, but cannot move from history into this queue.
        queue = client.get_queue()
        for items in ("queue_running", "queue_pending"):
            for item in queue[items]:
                if history_marker(item) == job.attempt or (job.prompt_id and item[1] == job.prompt_id):
                    job.prompt_id = item[1]
                    _mark(db, job, "submitted")
                    return None
        if job.prompt_id:
            records = client.get_history(job.prompt_id)
        else:
            records = client.get_full_history()
        for pid, entry in records.items():
            if history_marker(entry) == job.attempt:
                job.prompt_id = pid
                status = entry.get("status", {}).get("status_str")
                if status == "error":
                    _mark(db, job, "failed", "ComfyUI failed. Check available GPU memory and retry.")
                elif status == "success":
                    _mark(db, job, "recording")
                    return entry
                else:
                    _mark(db, job, "submitted")
                return None
    except Exception:
        # Loss of connectivity is not evidence that remote work has stopped.
        return None
    _mark(db, job, "uncertain", "No confirmed ComfyUI result. Checking the existing attempt without resubmission.")
    return None


def _fetch(entry, client, area, scratch):
    item, = entry["outputs"]["4"]["images"]
    if item["type"] != "temp" or item.get("subfolder") or not fs.safe_component(item["filename"]):
        raise ValueError("Unexpected ComfyUI output.")
    raw = client.fetch_image(item["filename"], ftype="temp")
    with Image.open(io.BytesIO(raw), formats=("PNG",)) as im:
        if im.size != ((area[2] - area[0]) * 4, (area[3] - area[1]) * 4):
            raise ValueError("Unexpected ComfyUI dimensions.")
        im.load()
        im.info.clear()
        path = scratch / "verified.png"
        im.save(path, compress_level=1)
    return path


def _base(db, job, source, size, scratch, client, entry):
    """Persist a complete tile before advancing. A color edit reuses all verified tiles."""
    blocks = list(geometry.tiles(size))
    identity = [job.source_hash, job.provenance.get("crop"), fs.digest(renderer.model_path()), size]
    paths = []
    for index, (_, area) in enumerate(blocks):
        key = "base:" + retouch.fingerprint([identity, area])
        record = db.get(State, key)
        cache = retouch.storage("bases", key[5:] + ".png")
        if entry and index == job.tile_index:
            tmp = _fetch(entry, client, area, scratch)
            cache.parent.mkdir(parents=True, exist_ok=True)
            os.replace(tmp, cache)
            data = dict(sha=fs.digest(cache), prompt_id=job.prompt_id, attempt=job.attempt)
            retouch.put_state(db, key, data)
            job.tile_results = [*job.tile_results[:index], data]
            job.tile_index = index + 1
            job.attempt = job.prompt_id = None
            _mark(db, job, "running")
            entry = None
        elif not record or not cache.is_file() or record.value["sha"] != fs.digest(cache):
            if entry or index < job.tile_index:
                raise ValueError("A verified tile changed during rendering.")
            job.tile_index = index
            _submit(db, job, client, source, area, size, scratch)
            return None
        elif index >= len(job.tile_results):
            job.tile_results = [*job.tile_results, record.value]
        paths.append(cache)
    return geometry.assemble(paths, blocks, size, scratch)


def _process(db, job, comfy):
    entry = None
    if job.status in ("sending", "submitted", "recording", "uncertain"):
        comfy = comfy or get_comfy_client()
        entry = _history(db, job, comfy)
        if not entry:
            return
    source = retouch.storage("sources", job.source_hash)
    expected = retouch.render_key(job.source_hash, job.settings)
    if job.provenance.get("crop"):
        expected = retouch.fingerprint([expected, job.provenance["crop"]])
    if expected != job.render_key or fs.digest(source) != job.source_hash:
        raise ValueError("The input or required model has changed. Create a new version.")
    assets = retouch.assets_for(job.settings)
    with TemporaryDirectory(dir=retouch.storage()) as folder:
        scratch = Path(folder)
        source, settings, trim, size = geometry.prepare(job, source, assets, scratch)
        output = renderer.output_size(size, settings)
        retouch.space_for(math.prod(output) * 6 + (math.prod(size) * 64 if settings["ai"] else 0))
        base = None
        if settings["ai"]:
            base = _base(db, job, source, size, scratch, comfy or get_comfy_client(), entry)
            if base is None:
                return
        dest = scratch / ("result." + settings["format"])
        job.width, job.height = renderer.render(source, base, settings, dest, assets)
        if trim:
            with Image.open(dest) as im:
                trimmed = im.crop(trim)
            trimmed.save(dest)
            job.width, job.height = trimmed.size
        job.output_hash = fs.digest(dest)
        target = retouch.output_path(job)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or fs.digest(target) != job.output_hash:
            os.replace(dest, target)
        if job.tile_results:
            job.prompt_id = job.tile_results[-1]["prompt_id"]
            job.attempt = job.tile_results[-1]["attempt"]
        late = job.preview and db.scalar(select(Job.id).filter(
            Job.image_id == job.image_id, Job.preview.is_(True), Job.created_at > job.created_at))
        _mark(db, job, "superseded" if late else "completed")


def settle_interrupted():
    """The managed drain has verified ComfyUI idle and no consumer is running.

    Release the slot without submitting or retrieving media. A future open
    generation worker reconciles accepted prompts by their original IDs.
    """
    with _lock, database.SessionLocal() as db:
        for job in db.scalars(select(Job).where(Job.status.in_(ACTIVE))):
            if job.status == "running" and not job.attempt:
                job.status = "queued"
            else:
                job.status = "uncertain"
                job.error = "Waiting for recovery of the accepted prompt after maintenance."
        db.commit()


def idle():
    if _lock.locked():
        return False
    with database.SessionLocal() as db:
        return db.scalar(select(Job.id).where(Job.status.in_(ACTIVE))) is None


def _take(db, admit, automatic):
    global _burst, _next_lookup, _last_lookup
    active = db.scalar(select(Job).where(Job.status.in_(ACTIVE)).order_by(Job.created_at))
    if active or not admit:
        return active
    waiting = select(Job).filter_by(status="queued")
    if not automatic:
        waiting = waiting.where(~Job.run_id.startswith("auto-"))
    if _burst < 5:
        waiting = waiting.order_by(Job.priority)
    if time.monotonic() >= _next_lookup:
        _next_lookup = time.monotonic() + 10
        lost = db.scalar(select(Job).filter_by(status="uncertain")
                         .order_by(Job.id <= _last_lookup, Job.id).limit(1))
        if lost:
            _last_lookup = lost.id
            return lost
    if not db.scalar(waiting.limit(1)):
        return None
    fs.reserve(db)
    job = db.scalar(waiting.order_by(Job.created_at).execution_options(populate_existing=True).limit(1))
    if job:
        if job.run_id.startswith("auto-"):
            from app.services import retouch_folders
            if not retouch_folders.required(db, job):
                _mark(db, job, "superseded")
                return None
        _burst = _burst + 1 if job.priority <= 10 and _burst < 5 else 0
        _mark(db, job, "running")
    return job


def tick(comfy=None, *, admit=True, automatic=True):
    with _lock, database.SessionLocal() as db:
        db.expire_on_commit = False
        job = _take(db, admit, automatic)
        if not job:
            return False
        try:
            _process(db, job, comfy)
        except Exception as exc:
            _logger.warning("Retouch job %s deferred or failed (%s)", job.id, type(exc).__name__)
            db.rollback()
            if job.status == "recording" and isinstance(exc, (httpx.HTTPError, TimeoutError, ConnectionError)):
                _mark(db, job, "uncertain", "Retrying retrieval of the existing ComfyUI output.")
            elif job.status not in ("sending", "submitted", "uncertain"):
                message = str(exc) if isinstance(exc, ValueError) else "Check the source, models and free disk space."
                _mark(db, job, "failed", message)
        return True
