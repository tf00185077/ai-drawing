"""
批次生圖排程器
佇列式批次生成，串接 workflow、comfyui、recording

對應 docs/internal-interfaces.md queue 介面
"""
from __future__ import annotations

import copy
import json
import logging
import random
import secrets
import shutil
import tempfile
import threading
import time
import uuid
from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, TypedDict

import httpx

from app.config import get_settings
from app.core.artifacts import gallery_output_filename, get_output_artifacts
from app.core.comfyui import (
    ComfyUIClient,
    ComfyUIError,
    get_comfy_client,
    structure_execution_error,
    structure_node_errors,
)
from app.core.fixed_video_workflows import phase4_staging_root
from app.services import phase4_video_resources
from app.services.film_postprocess import FilmWorkDirectoryError
from app.services.nvidia_worker import get_generation_client
from app.services.phase4_video_output import Phase4VideoOutputError, probe_phase4_video
from app.services.argus_mlx_i2v import (
    ArgusMlxI2VError,
    ArgusMlxI2VRequest,
    ArgusMlxI2VResult,
    ArgusMlxI2VRunner,
)
from app.core.generation_batches import (
    cancel_queued_batch,
    create_batch,
    mark_member_running,
    mark_member_terminal,
    reconcile_interrupted_batches,
    sanitize_failure_message,
)
from app.core.recording import save as recording_save, save_artifact as recording_save_artifact
from app.core.revision_context import canonical_snapshot
from app.schemas.prompt_recipes import RecipeJobSource
from app.services.recipe_capture import (
    RECIPE_SOURCE_KEY,
    canonical_recipe_output,
    capture_effective_recipe_source,
    snapshot_recipe_source,
    validate_recipe_png,
)
from app.services.resource_generation import binding_snapshot
from app.core.resources import default_checkpoint
from app.core.workflow import (
    apply_params,
    extract_model_files_from_workflow,
    get_seed_from_workflow,
    get_sampling_params_from_workflow,
    load_template,
)
from app.db.database import SessionLocal

logger = logging.getLogger(__name__)

MAX_PENDING = 50
WORKFLOW_TEMPLATE = "default"
WORKFLOW_TEMPLATE_LORA = "default_lora"


def _upload_workflow_local_inputs(
    workflow: dict[str, Any], comfy: ComfyUIClient, input_root: Path
) -> None:
    """Upload builder-staged workflow files to the selected ComfyUI client."""
    root = input_root.resolve()
    fields = {
        "LoadImage": "image", "LoadImageMask": "image",
        "LoadAudio": "audio", "LoadVideo": "file",
    }
    for node in workflow.values():
        if not isinstance(node, dict):
            continue
        field = fields.get(str(node.get("class_type", "")))
        if field is None:
            continue
        value = node.get("inputs", {}).get(field)
        if not isinstance(value, str) or not value:
            continue
        source = (root / value).resolve()
        try:
            source.relative_to(root)
        except ValueError:
            continue
        if not source.is_file():
            continue
        uploaded = comfy.upload_image(source, subfolder="ai-drawing-inputs")
        server_name = uploaded["name"]
        if uploaded.get("subfolder"):
            server_name = f"{uploaded['subfolder']}/{server_name}"
        node["inputs"][field] = server_name


class QueueFullError(Exception):
    """佇列已滿"""


class GenerateParams(TypedDict, total=False):
    series_job_id: str
    revision_context: dict[str, Any] | None
    resource_selection: dict[str, Any]
    resource_binding: dict[str, Any]
    resolved_resource_workflow: dict[str, Any]
    prompt_recipe_source: RecipeJobSource | dict[str, Any]
    execution_engine: str  # comfyui (default) | argus_mlx_i2v
    argus_mlx_i2v: dict[str, Any]
    workflow: dict[str, Any]  # 自訂 workflow，若有則跳過 template 載入
    template: str  # 指定 workflow 模板名稱（如 "anima"），優先於依 lora 推斷的預設
    checkpoint: str
    diffusion_model: str  # UNETLoader.unet_name（diffusion-model 家族，如 Anima）
    text_encoder: str  # CLIPLoader.clip_name
    vae: str  # VAELoader.vae_name
    lora: str
    loras: list[dict]  # 多 lora：[{name, strength_model, strength_clip?}]，有則優先於單一 lora
    prompt: str
    image: str  # 主體圖路徑（img2img），相對於 gallery_dir
    first_frame: str  # 影片 workflow 第一幀參考圖，gallery 相對路徑
    last_frame: str  # 影片 workflow 最後一幀參考圖，gallery 相對路徑
    video_ref: str  # 影片參考檔，gallery 相對路徑
    image_pose: str  # 姿態圖路徑，相對於 gallery_dir，會上傳至 ComfyUI
    mask: str  # 遮罩圖路徑（inpaint），相對於 gallery_dir，會上傳至 ComfyUI
    negative_prompt: str
    seed: int
    steps: int
    cfg: float
    width: int
    height: int
    batch_size: int
    batch_seed_mode: str
    sampler_name: str
    scheduler: str
    lora_strength: float
    denoise: float
    server_owned_verbatim: bool  # internal fixed-video workflow submission marker
    fixed_video_template: str  # backend-owned Discord fixed graph marker
    staged_input_paths: list[str]  # opaque backend staging files; never caller paths
    fixed_video_input_bindings: list[dict[str, Any]]  # staged index -> node/input upload binding
    phase4_profile: str
    phase4_source_artifact_id: int
    phase4_resource_bindings: dict[str, dict]
    workflow_input_files: list[dict[str, str]]  # selected-client node/input/path uploads
    film_postprocess: dict[str, Any]  # exact target_frames + first-to-last total_seconds
    execution_target: str  # local | worker; worker failures never fall back


class _RecordingStageError(RuntimeError):
    def __init__(self, stage: str, cause: Exception):
        self.stage = stage
        self.exception_type = type(cause).__name__
        detail = str(cause).strip()
        message = f"{stage} failed ({self.exception_type})"
        if detail:
            message = f"{message}: {detail}"
        super().__init__(message)


def _run_recording_stage(stage: str, operation):
    try:
        return operation()
    except _RecordingStageError:
        raise
    except Exception as exc:
        raise _RecordingStageError(stage, exc) from exc


class _Job:
    __slots__ = (
        "execution_id",
        "public_job_id",
        "batch_index",
        "params",
        "submitted_at",
        "prompt_id",
        "completion_polls",
    )

    def __init__(
        self,
        job_id: str | None = None,
        params: dict[str, Any] | None = None,
        submitted_at: str = "",
        *,
        execution_id: str | None = None,
        public_job_id: str | None = None,
        batch_index: int | None = None,
    ):
        legacy_id = job_id or execution_id or public_job_id
        if legacy_id is None:
            raise ValueError("job identity is required")
        self.execution_id = execution_id or legacy_id
        self.public_job_id = public_job_id or legacy_id
        self.batch_index = batch_index
        self.params = params or {}
        self.submitted_at = submitted_at
        self.prompt_id: str | None = None
        self.completion_polls = 0  # ComfyUI 狀態不確定時的等待計數

    @property
    def job_id(self) -> str:
        """Backward-compatible public identity used by existing callers/tests."""
        return self.public_job_id


@dataclass
class _BatchProgress:
    public_job_id: str
    total: int
    completed: int
    failed: int
    started: bool
    seeds: tuple[int, ...]
    submitted_at: str
    current_batch_index: int | None = None
    failed_members: list[dict[str, Any]] = field(default_factory=list)
    revision_context: dict[str, Any] | None = None


MAX_FAILED = 100  # 失敗任務保留上限（含結構化錯誤，供 agent 查詢後自我修正）
# ComfyUI queue/history 暫時無法判定狀態時的最大重試 tick 數（每 tick ~2s）；
# 超過才標 failed，避免瞬時 malformed response 提早放行 sibling，也避免永久卡槽。
MAX_COMPLETION_POLLS = 15

_lock = threading.Lock()
_pending: list[_Job] = []
_running: _Job | None = None
_batches: dict[str, _BatchProgress] = {}
_failed: "OrderedDict[str, dict[str, Any]]" = OrderedDict()
_worker_thread: threading.Thread | None = None
_stop_event = threading.Event()
_our_prompt_ids: set[str] = set()  # 本系統提交的 prompt_id，history watcher 略過
_argus_runner: ArgusMlxI2VRunner | None = None


def get_argus_mlx_i2v_runner() -> ArgusMlxI2VRunner:
    global _argus_runner
    if _argus_runner is None:
        _argus_runner = ArgusMlxI2VRunner(get_settings())
    return _argus_runner


def _record_argus_mlx_artifact(job: "_Job", result: ArgusMlxI2VResult) -> None:
    settings = get_settings()
    gallery_root = Path(settings.gallery_dir).resolve()
    directory = gallery_root / datetime.now(timezone.utc).strftime("%Y-%m-%d")
    directory.mkdir(parents=True, exist_ok=True)
    destination = directory / f"{job.job_id}_argus_mlx_i2v.mp4"
    temporary = directory / f".{job.job_id}.tmp"
    payload = job.params["argus_mlx_i2v"]
    try:
        shutil.copyfile(result.output_path, temporary)
        temporary.replace(destination)
        db = SessionLocal()
        try:
            recording_save_artifact(
                gallery_path=destination.relative_to(gallery_root).as_posix(),
                artifact_type="video", mime_type="video/mp4", job_id=job.job_id,
                source_node_id="argus_mlx_i2v", source_node_type="SaveVideo",
                file_size=destination.stat().st_size, workflow_json=None,
                prompt=job.params.get("prompt"), negative_prompt=None,
                metadata={
                    "execution_engine": "argus_mlx_i2v", "seed": job.params["seed"],
                    "requested_seconds": payload["total_seconds"],
                    "native_frames": payload["native_frames"],
                    "timeline_span_seconds": (payload["native_frames"] - 1) / 24,
                    "container_duration_seconds": payload["native_frames"] / 24,
                    "steps": 9, "nfe": 8, "profile": "quality", "low_memory": True,
                    "stream_blocks": True, "no_block_cache": True,
                    "memory_pressure_guard": True,
                    "runtime": Path(settings.argus_mlx_runtime_root).name,
                    "checkpoint": Path(settings.argus_mlx_checkpoint).name,
                    "transformer": Path(settings.argus_mlx_transformer).name,
                    "turbo_lora": Path(settings.argus_mlx_turbo_lora).name,
                }, fps=result.fps, frame_count=result.frame_count,
                duration=result.duration, width=result.width, height=result.height, db=db,
            )
        finally:
            db.close()
    except Exception:
        temporary.unlink(missing_ok=True)
        destination.unlink(missing_ok=True)
        raise


def _process_argus_mlx_job(job: "_Job") -> None:
    payload = job.params.get("argus_mlx_i2v")
    if not isinstance(payload, dict):
        raise ValueError("argus_mlx_i2v payload is missing")
    seed = job.params.get("seed")
    if seed is None:
        seed = secrets.randbelow(2**63)
        job.params["seed"] = seed
    settings = get_settings()
    staged_image = Path(payload["staged_image"]).resolve()
    staging_root = Path(settings.video_staging_dir).resolve()
    if not staged_image.is_relative_to(staging_root) or not staged_image.is_file():
        raise ArgusMlxI2VError(
            "staged_input_invalid",
            "Argus staged image is outside the backend staging root",
        )
    request = ArgusMlxI2VRequest(
        job_id=job.job_id, staged_image=staged_image,
        prompt=str(job.params.get("prompt") or ""), width=int(payload["width"]),
        height=int(payload["height"]), total_seconds=int(payload["total_seconds"]),
        native_frames=int(payload["native_frames"]), seed=int(seed),
    )
    expected = Path(settings.argus_mlx_work_root).resolve() / job.job_id
    try:
        result = get_argus_mlx_i2v_runner().run(request)
        if not result.output_path.resolve().is_relative_to(expected):
            raise ArgusMlxI2VError("output_path_invalid", "Argus output escaped its job directory")
        _record_argus_mlx_artifact(job, result)
    finally:
        shutil.rmtree(expected, ignore_errors=True)


def _batch_status_item(
    progress: _BatchProgress,
    *,
    status: str,
    prompt_id: str | None = None,
) -> dict[str, Any]:
    return {
        "job_id": progress.public_job_id,
        "status": status,
        "submitted_at": progress.submitted_at,
        "prompt_id": prompt_id,
        "batch_total": progress.total,
        "batch_completed": progress.completed,
        "batch_failed": progress.failed,
        "current_batch_index": progress.current_batch_index,
        "failed_members": [dict(item) for item in progress.failed_members],
        "revision_context": canonical_snapshot(progress.revision_context),
    }


def _reset_for_test() -> None:
    """僅供測試使用：清空佇列狀態"""
    global _pending, _running
    with _lock:
        _pending.clear()
        _running = None
        _batches.clear()
        _failed.clear()


def _cleanup_staged_inputs(job: "_Job") -> None:
    """Best-effort deletion limited to configured external staging/Comfy input roots."""
    staged_inputs = job.params.get("staged_input_paths", [])
    if not staged_inputs:
        return
    settings = get_settings()
    if job.params.get("phase4_resource_bindings") is not None:
        try:
            roots = (phase4_staging_root(settings.output_dir, settings.gallery_dir),)
        except (OSError, RuntimeError, ValueError):
            logger.warning("Could not resolve Phase 4 staging directory for cleanup")
            return
    else:
        roots = (Path(settings.video_staging_dir).resolve(), Path(settings.comfyui_input_dir).resolve())
    for raw in staged_inputs:
        try:
            path = Path(raw).resolve()
            if any(path.is_relative_to(root) for root in roots):
                path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Could not remove fixed-video staged input")


def _record_failure(
    job: "_Job",
    error: Exception,
    node_errors: list[dict[str, str]] | None = None,
    recording_error: dict[str, Any] | None = None,
    failure_code: str | None = None,
    failure_hint: str | None = None,
) -> None:
    """記錄失敗任務（不重試）。validation 類錯誤帶 node_errors 供 agent 修正。"""
    _cleanup_staged_inputs(job)
    safe_error = sanitize_failure_message(error)
    if recording_error is not None:
        recording_error = {
            **recording_error,
            "message": sanitize_failure_message(recording_error.get("message")),
        }
    if failure_hint is None and job.params.get("phase4_resource_bindings") is not None:
        failure_hint = "Inspect the job diagnostics and local video setup before submitting a new video job."
    if job.batch_index is not None:
        db = SessionLocal()
        try:
            batch_status = mark_member_terminal(
                db,
                public_job_id=job.public_job_id,
                batch_index=job.batch_index,
                succeeded=False,
                failure_code=(
                    failure_code
                    or (
                        str(recording_error.get("code"))
                        if recording_error
                        else None
                    )
                    or ("comfyui_error" if node_errors else "submission_failed")
                ),
                failure_message=safe_error,
            )
        finally:
            db.close()
        with _lock:
            progress = _batches.get(job.public_job_id)
            if progress is not None:
                progress.completed = batch_status["batch_completed"]
                progress.failed = batch_status["batch_failed"]
                progress.current_batch_index = batch_status.get(
                    "current_batch_index"
                )
                progress.failed_members = list(
                    batch_status.get("failed_members") or []
                )
                if (
                    progress.completed + progress.failed
                    == progress.total
                ):
                    _batches.pop(job.public_job_id, None)
            if batch_status["status"] == "failed":
                _failed[job.public_job_id] = {
                    **batch_status,
                    "error": "all independent batch members failed",
                    "node_errors": [],
                    "recording_error": None,
                    "is_custom": False,
                    "revision_context": canonical_snapshot(job.params.get("revision_context")),
                    "resource_binding": binding_snapshot(job.params.get("resource_binding")),
                }
                while len(_failed) > MAX_FAILED:
                    _failed.popitem(last=False)
        return

    with _lock:
        _failed[job.job_id] = {
            "job_id": job.job_id,
            "status": "failed",
            "submitted_at": job.submitted_at,
            "error": safe_error,
            "node_errors": node_errors or [],
            "recording_error": recording_error,
            "failure_code": failure_code or (
                str(recording_error.get("code")) if recording_error else "submission_failed"
            ),
            **({"failure_hint": failure_hint} if failure_hint else {}),
            "diagnostic_tail": (
                error.log_tail if isinstance(error, ArgusMlxI2VError) else ""
            ),
            "is_custom": bool(job.params.get("workflow")),
            "revision_context": canonical_snapshot(job.params.get("revision_context")),
            "resource_binding": binding_snapshot(job.params.get("resource_binding")),
        }
        while len(_failed) > MAX_FAILED:
            _failed.popitem(last=False)


def _record_success(job: "_Job") -> None:
    if job.batch_index is None:
        return
    db = SessionLocal()
    try:
        batch_status = mark_member_terminal(
            db,
            public_job_id=job.public_job_id,
            batch_index=job.batch_index,
            succeeded=True,
        )
    finally:
        db.close()
    with _lock:
        progress = _batches.get(job.public_job_id)
        if progress is None:
            return
        progress.completed = batch_status["batch_completed"]
        progress.failed = batch_status["batch_failed"]
        progress.current_batch_index = batch_status.get("current_batch_index")
        progress.failed_members = list(batch_status.get("failed_members") or [])
        if progress.completed + progress.failed == progress.total:
            _batches.pop(job.public_job_id, None)


def _allocate_unique_seeds(count: int, *, max_attempts: int | None = None) -> tuple[int, ...]:
    """Allocate unique seeds from the template-generation range with a bounded retry."""
    if count < 1:
        raise ValueError("independent batch_size must be at least 1")
    attempt_limit = max_attempts or max(count * 10, count + 8)
    seeds: list[int] = []
    seen: set[int] = set()
    attempts = 0
    while len(seeds) < count and attempts < attempt_limit:
        attempts += 1
        seed = random.randint(0, 2**32 - 1)
        if seed in seen:
            continue
        seen.add(seed)
        seeds.append(seed)
    if len(seeds) != count:
        raise RuntimeError("unable to allocate unique independent batch seeds")
    return tuple(seeds)


def submit(params: GenerateParams) -> str:
    """
    提交生圖任務至佇列。

    Returns:
        job_id

    Raises:
        QueueFullError: 佇列已滿
    """
    return _submit(params)


def submit_shared_style_batch(params: GenerateParams, count: int) -> str:
    """Admit independent draws from one already-bound local image recipe or Workbench draft."""
    if type(count) is not int or not 2 <= count <= 8:
        raise ValueError("A shared style batch contains two to eight images.")
    return _submit(params, shared_style_count=count)


def _submit(params: GenerateParams, *, shared_style_count: int | None = None,
            series_job_id: str | None = None) -> str:
    # Snapshot before publishing any job/batch: callers and siblings own no
    # mutable references into the canonical annotation.
    params = dict(params)
    params.pop("series_job_id", None)  # Only the reservation owner can set this.
    recipe_source = params.get(RECIPE_SOURCE_KEY)
    if recipe_source is not None:
        if (
            params.get("execution_target", "local") != "local"
            or params.get("batch_seed_mode", "shared") != "shared"
            or params.get("batch_size", 1) != 1
        ):
            raise ValueError("Recipe capture requires a local single-image job.")
        params[RECIPE_SOURCE_KEY] = snapshot_recipe_source(recipe_source)
    if shared_style_count is not None:
        source = params.get(RECIPE_SOURCE_KEY)
        if (
            source is None or source.sampling.seed_policy != "random"
            or params.get("seed_mode") != "random" or params.get("seed") is not None
            or not params.get("resource_binding") or not params.get("resolved_resource_workflow")
        ):
            raise ValueError("A recipe batch requires verified local resources and random seeds.")
    if params.get("phase4_resource_bindings") is not None:
        for key in ("phase4_resource_bindings", "workflow", "staged_input_paths", "fixed_video_input_bindings"):
            params[key] = copy.deepcopy(params[key])
    if params.get("resource_binding") is not None:
        params["resource_binding"] = binding_snapshot(params["resource_binding"])
        for key in ("resource_selection", "loras", "resolved_resource_workflow"):
            if key in params:
                params[key] = copy.deepcopy(params[key])
    if params.get("revision_context") is not None:
        params["revision_context"] = canonical_snapshot(params["revision_context"])
    with _lock:
        batch_seed_mode = "independent" if shared_style_count is not None else str(params.get("batch_seed_mode") or "shared")
        batch_size = shared_style_count if shared_style_count is not None else int(params.get("batch_size") or 1)
        if batch_seed_mode not in {"shared", "independent"}:
            raise ValueError("batch_seed_mode must be shared or independent")
        if batch_seed_mode == "independent" and (
            params.get("seed") is not None
            or params.get("seed_mode") in {"fixed", "workflow_default"}
        ):
            raise ValueError(
                "independent batch seed mode requires server-allocated random seeds"
            )
        required_slots = batch_size if batch_seed_mode == "independent" else 1
        if len(_pending) + required_slots > MAX_PENDING:
            raise QueueFullError("生圖佇列已滿，請稍後再試")

        public_job_id = series_job_id or str(uuid.uuid4())
        if series_job_id is not None:
            params["series_job_id"] = series_job_id
        submitted_at = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        if batch_seed_mode == "independent":
            if params.get("workflow") or params.get("server_owned_verbatim"):
                raise ValueError("independent batch seed mode only supports template generation")
            seeds = _allocate_unique_seeds(batch_size)
            jobs: list[_Job] = []
            for batch_index, seed in enumerate(seeds):
                child_params = copy.deepcopy(params) if shared_style_count is not None else dict(params)
                if params.get("revision_context") is not None:
                    child_params["revision_context"] = canonical_snapshot(params["revision_context"])
                child_params["batch_size"] = 1
                child_params["batch_seed_mode"] = "independent"
                child_params["seed"] = seed
                jobs.append(
                    _Job(
                        execution_id=str(uuid.uuid4()),
                        public_job_id=public_job_id,
                        batch_index=batch_index,
                        params=child_params,
                        submitted_at=submitted_at,
                    )
                )
            db = SessionLocal()
            try:
                create_batch(
                    db,
                    public_job_id=public_job_id,
                    execution_ids=tuple(job.execution_id for job in jobs),
                    seeds=seeds,
                    submitted_at=submitted_at,
                )
            finally:
                db.close()
            _batches[public_job_id] = _BatchProgress(
                public_job_id=public_job_id,
                total=batch_size,
                completed=0,
                failed=0,
                started=False,
                seeds=seeds,
                submitted_at=submitted_at,
                revision_context=canonical_snapshot(params.get("revision_context")),
            )
            _pending.extend(jobs)
        else:
            _pending.append(
                _Job(
                    execution_id=public_job_id,
                    public_job_id=public_job_id,
                    params=dict(params),
                    submitted_at=submitted_at,
                )
            )
    logger.info("Job %s queued", public_job_id)
    return public_job_id


def submit_custom(params: GenerateParams) -> str:
    """
    提交自訂 workflow 生圖任務至佇列。
    params 必須包含 "workflow" key，為 ComfyUI API 格式的 workflow dict。
    """
    if "workflow" not in params:
        raise ValueError("submit_custom 需要 params.workflow")
    return submit(params)


def get_status() -> dict[str, Any]:
    """
    取得佇列狀態。

    Returns:
        {
            "queue_running": [{"job_id", "prompt_id", "status", "submitted_at"}],
            "queue_pending": [{"job_id", "status", "submitted_at"}]
        }
    """
    with _lock:
        running_list: list[dict[str, Any]] = []
        if _running and _running.batch_index is None:
            running_list.append({
                "job_id": _running.public_job_id,
                "prompt_id": _running.prompt_id,
                "status": "running",
                "submitted_at": _running.submitted_at,
            })
        for progress in _batches.values():
            if not progress.started:
                continue
            prompt_id = (
                _running.prompt_id
                if _running and _running.public_job_id == progress.public_job_id
                else None
            )
            running_list.append(
                _batch_status_item(progress, status="running", prompt_id=prompt_id)
            )

        pending_list: list[dict[str, Any]] = []
        seen_parents: set[str] = set()
        for job in _pending:
            if job.batch_index is None:
                pending_list.append(
                    {
                        "job_id": job.public_job_id,
                        "status": "queued",
                        "submitted_at": job.submitted_at,
                    }
                )
                continue
            progress = _batches.get(job.public_job_id)
            if (
                progress is None
                or progress.started
                or progress.public_job_id in seen_parents
            ):
                continue
            seen_parents.add(progress.public_job_id)
            pending_list.append(_batch_status_item(progress, status="queued"))
    return {
        "queue_running": running_list,
        "queue_pending": pending_list,
    }


def get_our_prompt_ids() -> set[str]:
    """取得本系統已提交的 prompt_id 集合，供 history watcher 略過用"""
    with _lock:
        return set(_our_prompt_ids)


def get_job_status(job_id: str) -> dict[str, Any] | None:
    """取得單一任務狀態，None 表示不存在"""
    with _lock:
        progress = _batches.get(job_id)
        if progress is not None:
            status = "running" if progress.started else "queued"
            prompt_id = (
                _running.prompt_id
                if _running and _running.public_job_id == job_id
                else None
            )
            return _batch_status_item(progress, status=status, prompt_id=prompt_id)
        if _running and _running.public_job_id == job_id:
            return {
                "job_id": _running.public_job_id,
                "prompt_id": _running.prompt_id,
                "status": "running",
                "submitted_at": _running.submitted_at,
                "revision_context": canonical_snapshot(_running.params.get("revision_context")),
                "resource_binding": binding_snapshot(_running.params.get("resource_binding")),
            }
        for j in _pending:
            if j.public_job_id == job_id:
                return {
                    "job_id": j.job_id,
                    "status": "queued",
                    "submitted_at": j.submitted_at,
                    "revision_context": canonical_snapshot(j.params.get("revision_context")),
                    "resource_binding": binding_snapshot(j.params.get("resource_binding")),
                }
        if job_id in _failed:
            status = {**_failed[job_id], "revision_context": canonical_snapshot(_failed[job_id].get("revision_context"))}
            if status.get("resource_binding") is not None:
                status["resource_binding"] = binding_snapshot(status["resource_binding"])
            return status
    return None


def acknowledge_recorded_job(job_id: str) -> None:
    """Allow the durable Gallery result to supersede a transport failure."""
    with _lock:
        _failed.pop(job_id, None)


def cancel(job_id: str) -> bool:
    """
    取消 pending 中的 job。
    
    Returns:
        True: 取消成功
        False: 找不到（不在 pending 中）
    
    Raises:
        ValueError: job 正在執行中（running），無法取消
    """
    with _lock:
        if _running and _running.public_job_id == job_id:
            raise ValueError(f"Job {job_id} 正在執行中，無法取消")
        progress = _batches.get(job_id)
        if progress is not None:
            if progress.started:
                raise ValueError(f"Job {job_id} 正在執行中，無法取消")
            db = SessionLocal()
            try:
                cancel_queued_batch(db, job_id)
            finally:
                db.close()
            _pending[:] = [
                job for job in _pending if job.public_job_id != job_id
            ]
            _batches.pop(job_id, None)
            return True
        for i, j in enumerate(_pending):
            if j.public_job_id == job_id:
                cancelled = _pending.pop(i)
                _cleanup_staged_inputs(cancelled)
                # Retain cancellation long enough for job consumers to reconcile;
                # absence from the queue alone must never imply completion.
                _failed[job_id] = {'job_id':job_id, 'status':'cancelled', 'submitted_at':cancelled.submitted_at}
                while len(_failed) > MAX_FAILED:
                    _failed.popitem(last=False)
                return True
    return False


def _fail_verbatim_workflow_submit(job: "_Job", error: Exception) -> None:
    """Make every server-owned graph submission exception terminal."""
    _release_running(job)
    structured: list[dict[str, str]] = []
    if isinstance(error, ComfyUIError):
        try:
            structured = structure_node_errors(
                error.node_errors, job.params.get("workflow")
            )
        except Exception as structure_error:
            logger.warning(
                "Ignored malformed ComfyUI node_errors for saved workflow job %s: %s",
                job.job_id,
                structure_error,
            )
    _record_failure(job, error, structured)
    logger.error(
        "Server-owned workflow job %s submit failed: %s (node_errors=%s)",
        job.job_id,
        error,
        structured,
    )


_MODEL_CHOICE_INPUTS = {
    "CheckpointLoaderSimple": ("ckpt_name",),
    "CLIPLoader": ("clip_name",),
    "DualCLIPLoader": ("clip_name1", "clip_name2"),
    "LoraLoader": ("lora_name",),
    "LoraLoaderModelOnly": ("lora_name",),
    "UNETLoader": ("unet_name",),
    "VAELoader": ("vae_name",),
}


def _model_choice_failure_hint(
    node_errors: object, structured: list[dict[str, str]],
) -> str | None:
    if not isinstance(node_errors, Mapping):
        return None
    for node in structured:
        model_inputs = _MODEL_CHOICE_INPUTS.get(node["class_type"])
        if not model_inputs:
            continue
        info = node_errors.get(node["node_id"])
        errors = info.get("errors") if isinstance(info, Mapping) else None
        if not isinstance(errors, (list, tuple)):
            continue
        for error in errors:
            if not isinstance(error, Mapping) or error.get("type") != "value_not_in_list":
                continue
            extra = error.get("extra_info")
            input_name = extra.get("input_name") if isinstance(extra, Mapping) else None
            if isinstance(input_name, str) and input_name in model_inputs:
                return (
                    "Install the selected model in its configured ComfyUI model directory "
                    "or use list_resources to select an available model before submitting a new job."
                )
    return None


def _process_pending(comfy: ComfyUIClient | None = None) -> None:
    """從 pending 取一筆提交至 ComfyUI，移入 running"""
    global _running
    from app.services import series_worker
    with _lock:
        if _running or not _pending or _stop_event.is_set():
            return
        job = _pending.pop(0)
        _running = job
        if job.batch_index is not None:
            progress = _batches.get(job.public_job_id)
            if progress is not None:
                progress.started = True
                progress.current_batch_index = job.batch_index

    try:
        execution_engine = job.params.get("execution_engine", "comfyui")
        if execution_engine == "argus_mlx_i2v":
            try:
                _process_argus_mlx_job(job)
                _cleanup_staged_inputs(job)
            except Exception as error:
                _record_failure(
                    job, error,
                    failure_code=getattr(error, "code", "argus_mlx_i2v_failed"),
                    recording_error=(
                        {"code": "recording_failed", "message": str(error)}
                        if not isinstance(error, ArgusMlxI2VError) else None
                    ),
                )
            finally:
                _release_running(job)
            return
        if execution_engine != "comfyui":
            _record_failure(
                job,
                ValueError(f"unknown execution engine: {execution_engine}"),
                failure_code="unknown_execution_engine",
            )
            _release_running(job)
            return
        phase4_bindings = job.params.get("phase4_resource_bindings")
        if phase4_bindings is not None and job.params.get("execution_target") != "local":
            raise phase4_video_resources.Phase4ProfileError(
                "Phase 4 requires local execution.", "Use the Backend-owned local video workflow."
            )
        if comfy is None:
            comfy = get_generation_client(
                job.params.get("execution_target", "local")
            )
        if phase4_bindings is not None:
            settings = get_settings()
            inventory = phase4_video_resources.read_phase4_inventory(comfy, settings)
            with SessionLocal() as db:
                phase4_video_resources.verify_phase4_bindings(db, settings, phase4_bindings, object_info=inventory)
        if job.batch_index is not None:
            db = SessionLocal()
            try:
                mark_member_running(
                    db,
                    public_job_id=job.public_job_id,
                    batch_index=job.batch_index,
                )
            finally:
                db.close()
        if job.params.get("server_owned_verbatim"):
            saved_workflow = job.params.get("workflow")
            if not isinstance(saved_workflow, dict) or not saved_workflow:
                raise ValueError(
                    "server-owned saved workflow is missing its graph"
                )
            prompt = copy.deepcopy(saved_workflow)
            fixed_template = job.params.get("fixed_video_template")
            if fixed_template or phase4_bindings is not None:
                staged = [Path(value).resolve() for value in job.params.get("staged_input_paths", [])]
                if not staged:
                    raise FileNotFoundError("fixed video staged inputs are missing")
                settings = get_settings()
                if phase4_bindings is not None:
                    staging_root = phase4_staging_root(settings.output_dir, settings.gallery_dir)
                    upload_subfolder = "phase4-video"
                else:
                    staging_root = Path(settings.video_staging_dir).resolve()
                    upload_subfolder = "discord-video"
                for path in staged:
                    try:
                        path.relative_to(staging_root)
                    except ValueError as exc:
                        raise FileNotFoundError("fixed video input escaped staging root") from exc
                    if not path.is_file():
                        raise FileNotFoundError(f"fixed video staged input missing: {path.name}")
                bindings = job.params.get("fixed_video_input_bindings")
                if not isinstance(bindings, list) or not bindings:
                    raise ValueError("fixed video input bindings are missing")
                for binding in bindings:
                    if not isinstance(binding, dict):
                        raise ValueError("fixed video input binding must be an object")
                    staged_index = binding.get("staged_index")
                    node_id = str(binding.get("node_id", ""))
                    input_name = str(binding.get("input_name", ""))
                    if type(staged_index) is not int or not 0 <= staged_index < len(staged):
                        raise ValueError("fixed video staged input index is invalid")
                    node = prompt.get(node_id)
                    if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
                        raise ValueError("fixed video input binding references a missing node")
                    if input_name not in {"image", "file"}:
                        raise ValueError("fixed video input binding name is invalid")
                    uploaded = comfy.upload_image(
                        staged[staged_index], subfolder=upload_subfolder
                    )
                    uploaded_name = uploaded["name"]
                    if uploaded.get("subfolder"):
                        uploaded_name = f"{uploaded['subfolder']}/{uploaded_name}"
                    node["inputs"][input_name] = uploaded_name
            job.params["workflow_json"] = copy.deepcopy(prompt)
            try:
                prompt_id = comfy.submit_prompt(prompt)
            except Exception as error:
                _fail_verbatim_workflow_submit(job, error)
                return
            if not isinstance(prompt_id, str) or not prompt_id.strip():
                _fail_verbatim_workflow_submit(
                    job,
                    ValueError(
                        "ComfyUI response is missing a non-empty string prompt_id"
                    ),
                )
                return
            with _lock:
                if _running and _running.execution_id == job.execution_id:
                    _running.prompt_id = prompt_id
                _our_prompt_ids.add(prompt_id)
            logger.info(
                "Saved style workflow job %s submitted verbatim to ComfyUI, prompt_id=%s",
                job.job_id,
                prompt_id,
            )
            return

        settings = get_settings()
        # 先決定並載入 workflow；checkpoint 預設邏輯需依其節點型別判斷。
        # template 優先序：自訂 workflow > 明確指定的 template > 依 lora 推斷的預設模板。
        custom_wf = job.params.get("workflow")
        if job.params.get("resolved_resource_workflow") is not None:
            wf = copy.deepcopy(job.params["resolved_resource_workflow"])
        elif custom_wf:
            wf = copy.deepcopy(custom_wf)
        else:
            template = (
                job.params.get("template")
                or (WORKFLOW_TEMPLATE_LORA if job.params.get("lora") else WORKFLOW_TEMPLATE)
            )
            wf = load_template(template)

        # Backend-owned workflows may stage arbitrary ComfyUI input files (for
        # example Wan keyframes and silent audio). Upload them through the same
        # selected client used for prompt submission so local and Worker paths
        # have identical semantics and no Mac absolute path reaches Windows.
        for binding in job.params.get("workflow_input_files", []):
            if not isinstance(binding, dict):
                raise ValueError("workflow input binding must be an object")
            node_id = binding.get("node_id")
            input_name = binding.get("input_name")
            raw_path = binding.get("path")
            if not all(isinstance(value, str) and value for value in (node_id, input_name, raw_path)):
                raise ValueError("workflow input binding requires node_id, input_name, and path")
            source = Path(raw_path).resolve()
            allowed_roots = tuple(
                Path(value).resolve()
                for value in (
                    getattr(settings, "comfyui_input_dir", ""),
                    getattr(settings, "video_staging_dir", ""),
                )
                if value
            )
            if not allowed_roots or not any(source.is_relative_to(root) for root in allowed_roots):
                raise FileNotFoundError("workflow input escaped backend-owned staging roots")
            if not source.is_file():
                raise FileNotFoundError(f"workflow input missing: {source.name}")
            node = wf.get(node_id)
            if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
                raise ValueError(f"workflow input node is missing: {node_id}")
            if input_name not in node["inputs"]:
                raise ValueError(f"workflow input field is missing: {node_id}.{input_name}")
            uploaded = comfy.upload_image(source, subfolder="ai-drawing-inputs")
            uploaded_name = uploaded["name"]
            if uploaded.get("subfolder"):
                uploaded_name = f"{uploaded['subfolder']}/{uploaded_name}"
            node["inputs"][input_name] = uploaded_name

        # 僅傳統 checkpoint workflow（含 CheckpointLoaderSimple）才套用預設 checkpoint；
        # diffusion-model workflow（如 Anima 的 UNETLoader）模板已內嵌模型檔名，
        # 不應把傳統 checkpoint 名稱注入進去。
        has_checkpoint_loader = any(
            isinstance(n, dict) and n.get("class_type") == "CheckpointLoaderSimple"
            for n in wf.values()
        )
        use_workflow_defaults = bool(job.params.get("use_workflow_defaults"))
        if has_checkpoint_loader and not custom_wf and not use_workflow_defaults:
            effective_checkpoint = (
                job.params.get("checkpoint")
                or default_checkpoint(settings)
            )
            if effective_checkpoint is None:
                raise FileNotFoundError(
                    "No checkpoint available from /api/generate/available-resources"
                )
            if not job.params.get("checkpoint"):
                job.params["checkpoint"] = effective_checkpoint
        else:
            # Custom workflows and diffusion-model templates already bind their model files.
            # Only an explicit caller override may replace those audited bindings.
            effective_checkpoint = job.params.get("checkpoint")

        width = job.params.get("width")
        height = job.params.get("height")
        if not use_workflow_defaults and width is None and height is None and effective_checkpoint and settings.lora_sdxl:
            width, height = 1024, 1024
        # 若提供 image / image_pose，從 gallery 讀取並上傳至 ComfyUI，取得檔名後替換
        image_for_wf: str | None = None
        image_pose_for_wf: str | None = None
        gallery_path = Path(settings.gallery_dir).resolve()

        def _resolve_gallery_file(rel_path: str, *, strict: bool = False) -> Path | None:
            path = (gallery_path / rel_path).resolve()
            try:
                path.relative_to(gallery_path)
            except ValueError:
                logger.warning("Path traversal blocked: %s", rel_path)
                if strict:
                    raise FileNotFoundError(f"Unsafe gallery path: {rel_path}")
                return None
            if not path.exists() or not path.is_file():
                logger.warning("Gallery file not found: %s", path)
                if strict:
                    raise FileNotFoundError(f"Gallery file not found: {rel_path}")
                return None
            return path

        def _upload_gallery_image(rel_path: str) -> str | None:
            path = _resolve_gallery_file(rel_path)
            if path is None:
                return None
            if path.exists():
                uploaded = comfy.upload_image(path)
                result = uploaded["name"]
                if uploaded.get("subfolder"):
                    result = f"{uploaded['subfolder']}/{uploaded['name']}"
                return result

        mask_for_wf: str | None = None
        first_frame_for_wf: str | None = None
        last_frame_for_wf: str | None = None
        video_ref_for_wf: str | None = None
        if job.params.get("image"):
            image_for_wf = _upload_gallery_image(job.params["image"])
        if job.params.get("first_frame"):
            first_frame_for_wf = _upload_gallery_image(job.params["first_frame"])
        if job.params.get("last_frame"):
            last_frame_for_wf = _upload_gallery_image(job.params["last_frame"])
        if job.params.get("video_ref"):
            video_path = _resolve_gallery_file(job.params["video_ref"], strict=True)
            assert video_path is not None
            uploaded = comfy.upload_image(video_path, subfolder="ai-drawing-inputs")
            video_ref_for_wf = uploaded["name"]
            if uploaded.get("subfolder"):
                video_ref_for_wf = f"{uploaded['subfolder']}/{uploaded['name']}"
        if job.params.get("mask"):
            mask_for_wf = _upload_gallery_image(job.params["mask"])
        if job.params.get("image_pose"):
            image_pose_for_wf = _upload_gallery_image(job.params["image_pose"])
        elif settings.controlnet_default_pose_image:
            # 未指定 image_pose 時，若 workflow 有 ControlNet (DWPreprocessor) 則使用預設姿態圖
            pose_has_dw = any(
                n.get("class_type") == "DWPreprocessor"
                for n in wf.values()
                if isinstance(n, dict)
            )
            if pose_has_dw:
                proj_root = Path(__file__).resolve().parent.parent.parent
                default_pose_path = (proj_root / settings.controlnet_default_pose_image).resolve()
                if default_pose_path.exists():
                    uploaded = comfy.upload_image(default_pose_path)
                    image_pose_for_wf = uploaded["name"]
                    if uploaded.get("subfolder"):
                        image_pose_for_wf = f"{uploaded['subfolder']}/{uploaded['name']}"
                else:
                    logger.warning("ControlNet default pose image not found: %s", default_pose_path)

        # template 路徑維持既有行為：省略 steps/cfg 補上預設值，省略 seed 則產生隨機值並記錄；
        # custom 路徑尊重提交的 workflow JSON，省略時原樣傳遞 None（不覆寫）。
        if custom_wf or use_workflow_defaults:
            effective_steps = job.params.get("steps")
            effective_cfg = job.params.get("cfg")
            effective_seed = job.params.get("seed")
            if (
                job.params.get("seed_mode") == "random"
                and job.params.get("batch_seed_mode") != "independent"
            ):
                effective_seed = random.randint(0, 2**32 - 1)
        else:
            effective_steps = job.params.get("steps", 20)
            effective_cfg = job.params.get("cfg", 7.0)
            effective_seed = job.params.get("seed")
            if effective_seed is None:
                effective_seed = random.randint(0, 2**32 - 1)

        prompt = apply_params(
            wf,
            checkpoint=effective_checkpoint,
            image=image_for_wf,
            first_frame=first_frame_for_wf,
            last_frame=last_frame_for_wf,
            video_ref=video_ref_for_wf,
            image_pose=image_pose_for_wf,
            mask=mask_for_wf,
            lora=job.params.get("lora"),
            loras=job.params.get("loras"),
            prompt=job.params.get("prompt", ""),
            negative_prompt=job.params.get("negative_prompt"),
            seed=effective_seed,
            steps=effective_steps,
            cfg=effective_cfg,
            width=width,
            height=height,
            batch_size=job.params.get("batch_size"),
            sampler_name=job.params.get("sampler_name"),
            scheduler=job.params.get("scheduler"),
            lora_strength=job.params.get("lora_strength"),
            denoise=job.params.get("denoise"),
            diffusion_model=job.params.get("diffusion_model"),
            text_encoder=job.params.get("text_encoder"),
            vae=job.params.get("vae"),
        )
        # 使用者未提供 seed 時，apply_params 會產生隨機值；擷取實際使用的 seed 供 recording
        if job.params.get("seed") is None:
            effective_seed = get_seed_from_workflow(prompt)
            if effective_seed is not None:
                job.params["seed"] = effective_seed
        for key, value in get_sampling_params_from_workflow(prompt).items():
            if job.params.get(key) is None:
                job.params[key] = value
        # 反解實際送出 workflow 的模型檔名（含 anima.json 內嵌值），供 recording 記錄、之後重生
        for key, value in extract_model_files_from_workflow(prompt).items():
            if value is not None and not job.params.get(key):
                job.params[key] = value
        # 擷取「實際送出的完整 workflow」與來源圖/遮罩（gallery 相對路徑，非 ComfyUI 暫存檔名），
        # 供 gallery_rerun 忠實重生（見 persist-full-workflow-for-rerun）。
        input_root = getattr(settings, "comfyui_input_dir", None)
        if input_root:
            _upload_workflow_local_inputs(prompt, comfy, Path(input_root))
        if job.params.get("series_job_id"):
            for node in prompt.values():
                if node["class_type"] == "SaveImage":
                    node["inputs"]["filename_prefix"] = f"series/{job.job_id}"
        job.params["workflow_json"] = copy.deepcopy(prompt)
        if job.params.get("image"):
            job.params["source_image"] = job.params["image"]
        if job.params.get("mask"):
            job.params["source_mask"] = job.params["mask"]
        if job.params.get("series_job_id"):
            extra = series_worker.before_send(job.job_id, prompt, job.params[RECIPE_SOURCE_KEY])
            prompt_id = comfy.submit_prompt(prompt, extra_data=extra)
        else:
            prompt_id = comfy.submit_prompt(prompt)
        if not isinstance(prompt_id, str) or not prompt_id.strip():
            raise ValueError(
                "ComfyUI response is missing a non-empty string prompt_id"
            )
        if job.params.get("series_job_id"):
            series_worker.accepted(job.job_id, prompt_id)
        with _lock:
            if _running and _running.execution_id == job.execution_id:
                _running.prompt_id = prompt_id
            _our_prompt_ids.add(prompt_id)
        logger.info("Job %s submitted to ComfyUI, prompt_id=%s", job.job_id, prompt_id)
    except ComfyUIError as e:
        if job.params.get("series_job_id"):
            _release_running(job)
            _record_failure(job, RuntimeError("Check series progress for the verified outcome."))
            if getattr(e, "rejected", False):
                series_worker.confirmed_failure(job.job_id)
            return
        # ComfyUI /prompt 驗證/執行被拒：永久性失敗，不重試（過去插回隊首會無限重試而堵塞隊列）。
        # 把 node_errors 結構化記錄，供 agent 查 job 狀態後自我修正並重送。
        try:
            structured = structure_node_errors(
                e.node_errors, job.params.get("workflow_json") or job.params.get("workflow")
            )
        except Exception:
            structured = []
            logger.warning(
                "Could not structure ComfyUI node errors for job %s",
                job.job_id,
            )
        logger.error(
            "ComfyUI rejected job %s: %s (node_errors=%s)",
            job.job_id, e, structured,
        )
        with _lock:
            if _running and _running.execution_id == job.execution_id:
                _running = None
        _record_failure(
            job, e, structured, failure_hint=_model_choice_failure_hint(e.node_errors, structured)
        )
    except FileNotFoundError as e:
        # 參考圖/遮罩等輸入檔不存在：永久性失敗，不重試。
        logger.error("Job %s input file missing: %s", job.job_id, e)
        with _lock:
            if _running and _running.execution_id == job.execution_id:
                _running = None
        _record_failure(job, e)
    except (httpx.ConnectError, httpx.RequestError) as e:
        # ComfyUI 連線失敗：任務失敗，不重試（記錄以利 agent 查詢，而非靜默消失）。
        logger.exception("ComfyUI connection failed for job %s: %s", job.job_id, e)
        with _lock:
            if _running and _running.execution_id == job.execution_id:
                _running = None
        _record_failure(job, e)
    except phase4_video_resources.Phase4ProfileError as e:
        _release_running(job)
        _record_failure(job, RuntimeError(f"{e} {e.hint}"), failure_code=e.code, failure_hint=e.hint)
    except Exception as e:
        if job.params.get("series_job_id"):
            logger.warning("Series submission interrupted for %s (%s)", job.job_id, type(e).__name__)
            e = RuntimeError("Check series progress for the verified outcome.")
        else:
            logger.exception("Job %s submission failed: %s", job.job_id, e)
        _release_running(job)
        _record_failure(job, e, failure_code="submission_failed")


def _release_running(job: "_Job") -> None:
    """釋放 running 槽（限本 job），讓後續任務可被處理。"""
    global _running
    with _lock:
        if _running and _running.execution_id == job.execution_id:
            _running = None


def _prompt_in_comfy_queue(queue_data: object, prompt_id: str) -> bool:
    """prompt 是否仍在 ComfyUI 佇列（running 或 pending）。
    ComfyUI item 格式：[job_number, prompt_id, workflow, output_node_ids, metadata]。"""
    if not isinstance(queue_data, Mapping):
        raise ValueError("ComfyUI queue response must be a mapping")
    for key in ("queue_running", "queue_pending"):
        entries = queue_data.get(key, [])
        if entries is None:
            entries = []
        if not isinstance(entries, (list, tuple)):
            raise ValueError(f"ComfyUI queue field {key} must be a sequence")
        for item in entries:
            pid = item[1] if isinstance(item, (list, tuple)) and len(item) > 1 else None
            if pid == prompt_id:
                return True
    return False


def _save_job_outputs(
    comfy: ComfyUIClient, job: "_Job", artifacts_info: list[dict[str, Any]]
) -> int:
    """Fetch outputs, copy to gallery, and persist image/artifact records."""
    settings = get_settings()
    gallery_path = Path(settings.gallery_dir).resolve()
    date_str = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    out_dir = gallery_path / date_str
    out_dir.mkdir(parents=True, exist_ok=True)

    recipe_source = job.params.get(RECIPE_SOURCE_KEY)
    saved_infos: list[tuple[str, dict[str, Any], int]] = []
    created_paths: list[Path] = []
    try:
        for i, artifact in enumerate(artifacts_info):
            data = _run_recording_stage(
                "artifact_fetch",
                lambda: comfy.fetch_image(
                    artifact["filename"],
                    subfolder=artifact.get("subfolder", ""),
                    ftype=artifact.get("type", "output"),
                ),
            )
            if recipe_source is not None:
                _run_recording_stage("recipe_png_validation", lambda: validate_recipe_png(data))
            out_name = gallery_output_filename(
                artifact["filename"],
                job.public_job_id,
                i,
                batch_index=job.batch_index,
            )
            destination = out_dir / out_name
            _run_recording_stage(
                "gallery_write", lambda: destination.write_bytes(data)
            )
            created_paths.append(destination)
            artifact_to_save = dict(artifact)
            film = job.params.get("film_postprocess")
            if artifact.get("artifact_type") == "video" and isinstance(film, dict):
                from app.services.film_postprocess import interpolate_video_exact

                final_path = destination.with_name(f"{destination.stem}_film{destination.suffix}")
                target_frames = int(film["target_frames"])
                total_seconds = float(film["total_seconds"])
                preserve_audio = bool(film.get("preserve_audio", False))
                try:
                    film_info = _run_recording_stage(
                        "film_interpolation",
                        lambda: interpolate_video_exact(
                            input_path=destination,
                            output_path=final_path,
                            target_frames=target_frames,
                            total_seconds=total_seconds,
                            preserve_audio=preserve_audio,
                            model_path=Path(settings.film_model_path),
                            work_root=Path(settings.film_work_dir),
                        ),
                    )
                except _RecordingStageError as exc:
                    # Work-directory failures occur before FILM touches the final path.
                    if not isinstance(exc.__cause__, FilmWorkDirectoryError):
                        created_paths.append(final_path)
                    raise
                created_paths.append(final_path)
                destination.unlink(missing_ok=True)
                destination = final_path
                artifact_to_save["film_info"] = film_info
                artifact_to_save["output_key"] = "film_postprocessed"
            saved_infos.append(
                (
                    destination.relative_to(gallery_path).as_posix(),
                    artifact_to_save,
                    _run_recording_stage(
                        "artifact_stat", lambda: destination.stat().st_size
                    ),
                )
            )
    except Exception:
        # Fixed-video completion is all-or-nothing: a raw pre-FILM video or
        # partial interpolation must never look like a successful result.
        for path in created_paths:
            path.unlink(missing_ok=True)
        raise

    count = 0
    for rel_path, artifact, file_size in saved_infos:
        db = SessionLocal()
        try:
            artifact_type = artifact.get("artifact_type")
            if artifact_type == "image":
                recording_save(
                    rel_path,
                    job_id=job.job_id,
                    checkpoint=job.params.get("checkpoint"),
                    lora=job.params.get("lora"),
                    template=job.params.get("template"),
                    diffusion_model=job.params.get("diffusion_model"),
                    text_encoder=job.params.get("text_encoder"),
                    vae=job.params.get("vae"),
                    seed=job.params.get("seed"),
                    steps=job.params.get("steps"),
                    cfg=job.params.get("cfg"),
                    prompt=job.params.get("prompt"),
                    negative_prompt=job.params.get("negative_prompt"),
                    workflow_json=job.params.get("workflow_json"),
                    source_image=job.params.get("source_image"),
                    source_mask=job.params.get("source_mask"),
                    artifact_mime_type=artifact.get("mime_type"),
                    artifact_source_node_id=artifact.get("source_node_id"),
                    artifact_source_node_type=artifact.get("source_node_type"),
                    artifact_file_size=file_size,
                    artifact_metadata=(
                        {
                            "batch_index": job.batch_index,
                            "seed": job.params.get("seed"),
                        }
                        if job.batch_index is not None
                        else None
                    ),
                    revision_context=job.params.get("revision_context"),
                    resource_binding=job.params.get("resource_binding"),
                    prompt_recipe_source=recipe_source,
                    db=db,
                )
            else:
                recording_save_artifact(
                    gallery_path=rel_path,
                    artifact_type=str(artifact_type or "file"),
                    mime_type=artifact.get("mime_type"),
                    job_id=job.job_id,
                    source_node_id=artifact.get("source_node_id"),
                    source_node_type=artifact.get("source_node_type"),
                    file_size=file_size,
                    workflow_json=job.params.get("workflow_json"),
                    prompt=job.params.get("prompt"),
                    negative_prompt=job.params.get("negative_prompt"),
                    metadata={
                        "output_key": artifact.get("output_key"),
                        **(artifact.get("film_info") or {}),
                        **(
                            {
                                "batch_index": job.batch_index,
                                "seed": job.params.get("seed"),
                            }
                            if job.batch_index is not None
                            else {}
                        ),
                    },
                    fps=(artifact.get("film_info") or {}).get("fps"),
                    frame_count=(artifact.get("film_info") or {}).get("frame_count"),
                    duration=(artifact.get("film_info") or {}).get("container_duration_seconds"),
                    width=(artifact.get("film_info") or {}).get("width"),
                    height=(artifact.get("film_info") or {}).get("height"),
                    db=db,
                )
            count += 1
        finally:
            db.close()
        if artifact.get("artifact_type") == "image":
            _remove_comfy_output_copy(artifact)
    return count


def _remove_comfy_output_copy(artifact: dict[str, Any]) -> None:
    """Drop ComfyUI's own copy of a recorded image so the Gallery keeps the only PNG."""
    # Optional setting: stubbed or older settings objects keep both copies.
    root = getattr(get_settings(), "comfyui_output_dir", "")
    if not root or artifact.get("type", "output") != "output":
        return
    output_root = Path(root).resolve()
    source = (output_root / str(artifact.get("subfolder") or "") / str(artifact["filename"])).resolve()
    if source == output_root or not source.is_relative_to(output_root):
        logger.warning("Kept ComfyUI output outside its directory: %s", source)
        return
    try:
        source.unlink(missing_ok=True)
    except OSError as exc:
        logger.warning("Could not remove ComfyUI output copy %s: %s", source, exc)


def _save_phase4_output(
    comfy: ComfyUIClient, job: "_Job", artifacts_info: list[dict[str, Any]],
) -> None:
    from app.services.phase4_video import OUTPUT_NODE, PROFILE_ID

    if job.params.get("phase4_profile") != PROFILE_ID or job.params.get("execution_target") != "local":
        raise Phase4VideoOutputError("The job is missing the fixed local video profile.")
    candidates = [artifact for artifact in artifacts_info if artifact["source_node_id"] == OUTPUT_NODE]
    if len(candidates) != 1:
        raise Phase4VideoOutputError("The fixed SaveVideo node must return one final output.")
    artifact = candidates[0]
    if (
        artifact["source_node_type"] != "SaveVideo"
        or artifact["mime_type"] != "video/mp4"
        or artifact["type"] != "output"
    ):
        raise Phase4VideoOutputError("The final output must be a saved MP4 from the fixed SaveVideo node.")

    data = _run_recording_stage(
        "artifact_fetch",
        lambda: comfy.fetch_image(artifact["filename"], subfolder=artifact["subfolder"], ftype=artifact["type"]),
    )
    settings = get_settings()
    try:
        root = phase4_staging_root(settings.output_dir, settings.gallery_dir)
        root.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=root, prefix="phase4-output-") as temporary:
            staged = Path(temporary) / "final.mp4"
            staged.write_bytes(data)
            media = probe_phase4_video(staged)
    except Phase4VideoOutputError:
        raise
    except (OSError, RuntimeError, ValueError) as exc:
        raise _RecordingStageError("artifact_staging", exc) from exc

    gallery = Path(settings.gallery_dir).resolve()
    date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    date_directory = (gallery / date).resolve()
    if not date_directory.is_relative_to(gallery):
        raise _RecordingStageError("gallery_write", ValueError("Gallery output directory is outside Gallery"))
    job_directory = date_directory / f"{job.job_id}-{secrets.token_hex(12)}"
    destination = job_directory / "clip.mp4"
    temporary = job_directory / ".clip.part"
    owned_directory = False

    def publish() -> None:
        nonlocal owned_directory
        date_directory.mkdir(parents=True, exist_ok=True)
        # Reserve an unadvertised directory and rename on the Gallery volume so
        # the final URL can only serve the complete file.
        job_directory.mkdir()
        owned_directory = True
        temporary.write_bytes(data)
        temporary.replace(destination)

    try:
        with SessionLocal() as db:
            recording_save_artifact(
                gallery_path=destination.relative_to(gallery).as_posix(),
                artifact_type="video",
                mime_type="video/mp4",
                job_id=job.job_id,
                source_node_id=OUTPUT_NODE,
                source_node_type="SaveVideo",
                file_size=len(data),
                workflow_json=job.params["workflow_json"],
                prompt=job.params["prompt"],
                negative_prompt=job.params.get("negative_prompt"),
                metadata={
                    **media,
                    "output_key": artifact["output_key"],
                    "phase4_profile": PROFILE_ID,
                    "source_image_artifact_id": job.params["phase4_source_artifact_id"],
                    "seed": job.params["seed"],
                    "execution_target": "local",
                    "resource_bindings": {
                        role: {"resource_id": binding["resource_id"], "sha256": binding["sha256"]}
                        for role, binding in job.params["phase4_resource_bindings"].items()
                    },
                },
                fps=media["fps"],
                frame_count=media["frame_count"],
                duration=media["container_duration_seconds"],
                width=media["width"],
                height=media["height"],
                db=db,
                commit=False,
            )
            _run_recording_stage("artifact_recording", db.flush)
            _run_recording_stage("gallery_write", publish)
            _run_recording_stage("artifact_recording", db.commit)
    except Exception:
        if owned_directory:
            temporary.unlink(missing_ok=True)
            destination.unlink(missing_ok=True)
            job_directory.rmdir()
        raise


def _complete_phase4_video(
    comfy: ComfyUIClient, job: "_Job", artifacts_info: list[dict[str, Any]],
) -> None:
    try:
        _save_phase4_output(comfy, job, artifacts_info)
        _cleanup_staged_inputs(job)
        logger.info("Job %s completed, saved final Phase 4 MP4", job.job_id)
    except Phase4VideoOutputError as error:
        _record_failure(job, error, failure_code=error.code, failure_hint=error.hint)
        logger.warning("Job %s returned an invalid final video: %s", job.job_id, error)
    except Exception as error:
        logger.exception("Failed to record job %s final MP4", job.job_id)
        _record_failure(
            job,
            error,
            recording_error={
                "code": "recording_failed",
                "message": str(error),
                "stage": getattr(error, "stage", "artifact_recording"),
                "exception_type": getattr(error, "exception_type", type(error).__name__),
            },
        )


def _defer_uncertain_completion(
    job: "_Job",
    *,
    failure_code: str,
    message: str,
) -> None:
    """Retain the running slot until repeated queue/history uncertainty is bounded."""
    job.completion_polls += 1
    if job.completion_polls < MAX_COMPLETION_POLLS:
        logger.warning(
            "Job %s status remains uncertain (%d/%d)",
            job.job_id,
            job.completion_polls,
            MAX_COMPLETION_POLLS,
        )
        return
    try:
        _record_failure(job, RuntimeError(message), failure_code=failure_code)
    finally:
        _release_running(job)
    logger.error(
        "Job %s status remained uncertain for %d polls",
        job.job_id,
        MAX_COMPLETION_POLLS,
    )


def _check_running_complete(comfy: ComfyUIClient | None = None) -> None:
    """檢查 running job 的終局狀態。

    保證每個終局 job 都落在 completed（DB）或 failed（_failed，帶原因）其一，不再靜默消失：
    - 仍在 ComfyUI queue_running/queue_pending → 還在處理。
    - 離開佇列但 history 未出現 → 有上限地等待（history 延遲競態）。
    - history status_str == "error" → failed（結構化 execution_error）。
    - success 有圖 → 存檔記錄 completed；save 失敗 → failed（不靜默丟）。
    - success 無圖 → failed。
    """
    with _lock:
        job = _running
        if not job or not job.prompt_id:
            return
    if comfy is None:
        comfy = get_generation_client(job.params.get("execution_target", "local"))

    queue_failure_code = "comfyui_status_unknown"
    queue_failure_message = (
        "ComfyUI returned no result (history missing after completion)"
    )
    try:
        queue_data = comfy.get_queue()
        try:
            if _prompt_in_comfy_queue(queue_data, job.prompt_id):
                job.completion_polls = 0
                return  # 仍在 ComfyUI 佇列（執行中或排隊中）
        except Exception:
            queue_failure_code = "malformed_queue_response"
            queue_failure_message = (
                "ComfyUI queue response remained malformed and history "
                "did not provide a terminal result"
            )
    except Exception as e:
        logger.warning(
            "Failed to get ComfyUI queue: %s",
            e,
        )

    try:
        history = comfy.get_history(job.prompt_id)
    except Exception as e:
        logger.warning(
            "Failed to get ComfyUI history for job %s: %s",
            job.job_id,
            e,
        )
        _defer_uncertain_completion(
            job,
            failure_code=queue_failure_code,
            message=queue_failure_message,
        )
        return

    if not isinstance(history, Mapping):
        _defer_uncertain_completion(
            job,
            failure_code=queue_failure_code,
            message=queue_failure_message,
        )
        return
    entry = history.get(job.prompt_id)
    if entry is None:
        _defer_uncertain_completion(
            job,
            failure_code=queue_failure_code,
            message=queue_failure_message,
        )
        return
    if not isinstance(entry, Mapping):
        _defer_uncertain_completion(
            job,
            failure_code=queue_failure_code,
            message=queue_failure_message,
        )
        return

    try:
        status = entry.get("status")
        if not isinstance(status, Mapping):
            raise ValueError("history status must be a mapping")
        status_str = status.get("status_str")
        if status_str not in {"success", "error"}:
            raise ValueError("history status is not terminal")
        artifacts_info = get_output_artifacts(
            history,
            job.prompt_id,
            workflow=job.params.get("workflow_json"),
        )
    except Exception:
        _defer_uncertain_completion(
            job,
            failure_code=queue_failure_code,
            message=queue_failure_message,
        )
        return

    job.completion_polls = 0
    try:
        _record_terminal_result(comfy, job, status, status_str, artifacts_info, entry.get("outputs"))
    finally:
        # Until recording publishes the outcome, status readers need the running job.
        _release_running(job)


def _record_terminal_result(
    comfy: ComfyUIClient,
    job: "_Job",
    status: Mapping,
    status_str: str,
    artifacts_info: list[dict[str, Any]],
    raw_outputs=None,
) -> None:
    phase4 = job.params.get("phase4_resource_bindings") is not None
    if job.params.get("series_job_id"):
        from app.services import series_worker
        try:
            if status_str == "error" and raw_outputs == {}:
                series_worker.confirmed_failure(job.job_id)
                _record_failure(job, RuntimeError("ComfyUI execution failed."))
            else:
                series_worker.capture(job.job_id, comfy, artifacts_info)
                _record_success(job)
        except Exception as exc:
            logger.warning("Series capture interrupted for %s (%s)", job.job_id, type(exc).__name__)
            _record_failure(job, RuntimeError("Check series progress for the verified outcome."))
        return
    if status_str == "error":
        try:
            node_errors = structure_execution_error(status)
        except Exception:
            node_errors = []
            logger.warning(
                "Could not structure ComfyUI execution error for job %s",
                job.job_id,
            )
        reason = node_errors[0]["reason"] if node_errors else "ComfyUI execution error"
        _record_failure(job, RuntimeError(reason), node_errors, failure_code="comfyui_error" if phase4 else None)
        logger.error("Job %s failed during ComfyUI execution: %s", job.job_id, reason)
        return

    if phase4:
        _complete_phase4_video(comfy, job, artifacts_info)
        return

    if job.batch_index is not None:
        artifacts_info = [
            artifact
            for artifact in artifacts_info
            if artifact.get("artifact_type") == "image"
            and artifact.get("source_node_type") == "SaveImage"
        ]
        if not artifacts_info:
            message = "generation finished without a SaveImage artifact"
            _record_failure(
                job,
                RuntimeError(message),
                recording_error={
                    "code": "no_saveimage_artifact",
                    "message": message,
                },
            )
            logger.warning(
                "Independent member %s finished without SaveImage output",
                job.job_id,
            )
            return

    recipe_source = job.params.get(RECIPE_SOURCE_KEY)
    if not artifacts_info and recipe_source is None:
        message = "generation finished with no supported output artifact"
        _record_failure(
            job,
            RuntimeError(message),
            recording_error={
                "code": "no_supported_output_artifact",
                "message": message,
            },
        )
        logger.warning("Job %s finished with no supported output artifact", job.job_id)
        return

    try:
        if recipe_source is not None:
            workflow = job.params["workflow_json"]
            artifacts_info = [canonical_recipe_output(workflow, artifacts_info)]
            job.params[RECIPE_SOURCE_KEY] = capture_effective_recipe_source(recipe_source, workflow)
        n = _save_job_outputs(comfy, job, artifacts_info)
        _cleanup_staged_inputs(job)
        _record_success(job)
        logger.info("Job %s completed, saved %d artifact(s)", job.job_id, n)
    except Exception as e:
        logger.exception("Failed to save job %s output: %s", job.job_id, e)
        stage = getattr(e, "stage", "artifact_recording")
        exception_type = getattr(e, "exception_type", type(e).__name__)
        failure_hint = (
            e.__cause__.hint
            if isinstance(e, _RecordingStageError) and isinstance(e.__cause__, FilmWorkDirectoryError)
            else None
        )
        _record_failure(
            job,
            e,
            failure_hint=failure_hint,
            recording_error={
                "code": "recording_failed",
                "message": str(e),
                "stage": stage,
                "exception_type": exception_type,
            },
        )


def _worker_loop() -> None:
    """背景 worker 迴圈"""
    from app.services import retouch_folders, retouch_worker, series_worker
    next_scan = 0
    retouch_turn = True
    active = False
    while not _stop_event.is_set() or _running is not None or active:
        took_slot = False
        try:
            admit = not _stop_event.is_set() and retouch_worker.permit("generation")
            automatic = admit and retouch_worker.permit("publishing")
            if automatic and time.monotonic() >= next_scan:
                next_scan = time.monotonic() + 10
                try:
                    retouch_folders.tick()
                except Exception as exc:
                    logger.warning("Folder scan deferred (%s)", type(exc).__name__)
            # Alternate at item boundaries. A durable in-flight prompt wins
            # over new reservations, including after a process restart.
            if _running is None and (active or not retouch_worker.idle()
                                     or (admit and retouch_turn and series_worker.idle())):
                took_slot = retouch_worker.tick(admit=admit, automatic=automatic)
                active = not retouch_worker.idle()
                if took_slot:
                    retouch_turn = False
        except Exception as exc:
            logger.warning("Retouch dispatch deferred (%s)", type(exc).__name__)
        if not took_slot and not active and not _stop_event.is_set():
            try:
                series_worker.tick()
            except Exception as exc:
                logger.warning("Series dispatch deferred (%s)", type(exc).__name__)
            retouch_turn = True
        try:
            if not took_slot and not active:
                _process_pending()
            _check_running_complete()
        except Exception as e:
            logger.exception("Queue worker error: %s", e)
        if _stop_event.is_set():
            time.sleep(0.05)
        else:
            _stop_event.wait(0.35 if took_slot or active or not _running else 2.0)


def start_worker() -> None:
    """啟動佇列背景 worker（應用啟動時呼叫）"""
    global _worker_thread
    if _worker_thread and _worker_thread.is_alive():
        return
    reconcile_interrupted_batches(SessionLocal)
    _stop_event.clear()
    _worker_thread = threading.Thread(target=_worker_loop, daemon=True)
    _worker_thread.start()
    logger.info("Queue worker started")


def request_stop() -> None:
    """Fence new background work before any worker joins."""
    _stop_event.set()


def stop_worker(timeout: float = 5.0) -> bool:
    """Stop intake of pending work; finish accepted work without cancelling it.

    Caller must keep the external listener fence on partial return. This checks
    local exit only, never remote ComfyUI outcome certainty.
    """
    global _worker_thread
    _stop_event.set()
    # A drain fences new queue work; the accepted Argus child finishes under its
    # existing owner. Terminating its process group here would be cancellation.
    if _worker_thread:
        _worker_thread.join(timeout=max(0, timeout))
        if _worker_thread.is_alive():
            logger.warning("Queue drain incomplete; worker handle retained")
            return False
        _worker_thread = None
    if _running is not None:
        return False
    return True
