"""
模組 1：生圖 API
ComfyUI API 串接、Workflow 模板、批次排程
契約：docs/api-contract.md
"""
import json
import logging
from pathlib import Path
from typing import cast

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.routing import APIRoute
from app.services.resource_generation import ResourceSelectionError, ResourceVerifier, resolve_selection, artifact_binding

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.gallery_paths import portable_gallery_relative_path
from app.core.resources import (
    default_checkpoint,
    list_checkpoints,
    list_diffusion_models,
    list_loras,
    list_text_encoders,
    list_vaes,
)
from app.core.revision_context import RevisionParentError, project_context, resolve_context
from app.core.generation_batches import (
    get_batch_status as get_persisted_batch_status,
)
from app.core.queue import QueueFullError, GenerateParams, cancel as queue_cancel, get_job_status as queue_get_job_status, get_status, submit, submit_custom, submit_shared_style_batch
from app.core.wan_keyframes import build_wan_keyframe_workflow
from app.core.fixed_video_workflows import (
    VideoStagingUnavailableError,
    VideoTiming,
    build_animegen_i2v_workflow,
    build_wan_animate_workflow,
    stage_upload,
    validate_minimax_h3_dimensions,
    validate_minimax_h3_timing,
    validate_video_timing,
)
from app.db.database import get_db
from app.db.models import (
    GeneratedArtifact,
    GeneratedImage,
    GenerationBatchMember,
)
from app.schemas.execution import ExecutionTarget
from app.schemas.generate import (
    FixedVideoContract,
    GenerateCustomRequest,
    GenerateRequest,
    GenerateResponse,
    GenerateVideoCustomRequest,
    GenerateWanKeyframesVideoRequest,
    ImageToVideoRequest,
    QueueStatusResponse,
)
from app.services.phase4_video import Phase4SourceError, submit_phase4_video
from app.services.phase4_video_output import ffprobe_path
from app.services.phase4_video_resources import Phase4ProfileError

logger = logging.getLogger(__name__)


class ResourceGenerationRoute(APIRoute):
    def get_route_handler(self):
        handler = super().get_route_handler()
        async def safe_validation(request: Request):
            try:
                return await handler(request)
            except RequestValidationError as exc:
                if self.path == "/api/generate/video/from-image":
                    return JSONResponse(status_code=422, content={"detail": {
                        "code": "invalid_video_request",
                        "message": "The image-to-video request is invalid.",
                        "hint": "Provide a canonical source_image_artifact_id and a nonempty motion_prompt.",
                    }})
                raw = exc.body
                if not isinstance(raw, dict) or raw.get('resource_selection') is None:
                    raise
                error = ResourceSelectionError('invalid_resource_selection')
                return JSONResponse(status_code=error.status, content={'detail':error.detail})
        return safe_validation


router = APIRouter(prefix="/api/generate", tags=["生圖"], route_class=ResourceGenerationRoute)


def _custom_request_params(body: GenerateCustomRequest) -> dict:
    params = {
        "workflow": body.workflow,
        "checkpoint": body.checkpoint,
        "lora": body.lora,
        "prompt": body.prompt,
        "negative_prompt": body.negative_prompt,
        "seed": body.seed,
        "execution_target": body.execution_target,
    }
    if body.steps is not None:
        params["steps"] = body.steps
    if body.cfg is not None:
        params["cfg"] = body.cfg
    if body.width is not None:
        params["width"] = body.width
    if body.height is not None:
        params["height"] = body.height
    if body.batch_size is not None:
        params["batch_size"] = body.batch_size
    if body.sampler_name is not None:
        params["sampler_name"] = body.sampler_name
    if body.scheduler is not None:
        params["scheduler"] = body.scheduler
    if body.image is not None:
        params["image"] = body.image
    if body.image_pose is not None:
        params["image_pose"] = body.image_pose
    if body.mask is not None:
        params["mask"] = body.mask
    if body.diffusion_model is not None:
        params["diffusion_model"] = body.diffusion_model
    if body.text_encoder is not None:
        params["text_encoder"] = body.text_encoder
    if body.vae is not None:
        params["vae"] = body.vae
    if body.lora_strength is not None:
        params["lora_strength"] = body.lora_strength
    if body.loras is not None:
        params["loras"] = [lo.model_dump(exclude_none=True) for lo in body.loras]
    if body.denoise is not None:
        params["denoise"] = body.denoise
    return params


def prepare_template_generation(
    body: GenerateRequest,
    db: Session,
    *,
    verify_resource: ResourceVerifier | None = None,
) -> GenerateParams:
    """Prepare the common template job using the existing admission rules."""
    context = resolve_context(body.revision_context, db)
    params = {"prompt": body.prompt, "negative_prompt": body.negative_prompt}
    if context is not None:
        params["revision_context"] = context
    params["execution_target"] = body.execution_target
    for key in ("checkpoint", "lora", "seed", "steps", "cfg"):
        value = getattr(body, key)
        if value is not None:
            params[key] = value
    if body.use_workflow_defaults:
        params["use_workflow_defaults"] = True
    if body.seed_mode is not None:
        params["seed_mode"] = body.seed_mode
    if "batch_seed_mode" in body.model_fields_set:
        params["batch_seed_mode"] = body.batch_seed_mode
    if body.template is not None:
        params["template"] = body.template
    if body.diffusion_model is not None:
        params["diffusion_model"] = body.diffusion_model
    if body.text_encoder is not None:
        params["text_encoder"] = body.text_encoder
    if body.vae is not None:
        params["vae"] = body.vae
    if body.width is not None:
        params["width"] = body.width
    if body.height is not None:
        params["height"] = body.height
    if body.batch_size is not None:
        params["batch_size"] = body.batch_size
    if body.sampler_name is not None:
        params["sampler_name"] = body.sampler_name
    if body.scheduler is not None:
        params["scheduler"] = body.scheduler
    if body.lora_strength is not None:
        params["lora_strength"] = body.lora_strength
    if body.denoise is not None:
        params["denoise"] = body.denoise
    if body.loras is not None:
        params["loras"] = [lo.model_dump(exclude_none=True) for lo in body.loras]
    if body.resource_selection is not None:
        params.update(resolve_selection(
            body.resource_selection, body.template, db, get_settings(),
            params=params, verify_resource=verify_resource,
        ))
    return cast(GenerateParams, params)


def submit_template_generation(params: GenerateParams, *, shared_style_count: int = 1) -> GenerateResponse:
    job_id = (
        submit_shared_style_batch(params, shared_style_count) if shared_style_count > 1 else submit(params)
    )
    return GenerateResponse(
        job_id=job_id,
        status="queued",
        message="已加入生圖佇列",
        revision_context=params.get("revision_context"),
        resource_binding=params.get("resource_binding"),
    )


@router.post("/", response_model=GenerateResponse, status_code=201)
async def trigger_generate(body: GenerateRequest, db: Session = Depends(get_db)):
    """觸發圖片生成"""
    try:
        return submit_template_generation(prepare_template_generation(body, db))
    except ResourceSelectionError as e:
        raise HTTPException(e.status, e.detail) from None
    except RevisionParentError as e:
        raise HTTPException(e.status, e.detail) from None
    except QueueFullError as e:
        raise HTTPException(503, str(e))


@router.post("/custom", response_model=GenerateResponse, status_code=201)
async def trigger_generate_custom(body: GenerateCustomRequest):
    """
    使用自訂 workflow 觸發圖片生成。
    workflow 為 ComfyUI API 格式，可由 AI 根據使用者描述動態產生。
    """
    try:
        params = _custom_request_params(body)
        job_id = submit_custom(params)
        return GenerateResponse(
            job_id=job_id,
            status="queued",
            message="已加入生圖佇列（自訂 workflow）",
        )
    except QueueFullError as e:
        raise HTTPException(503, str(e))


@router.post("/video/custom", response_model=GenerateResponse, status_code=201)
async def trigger_generate_video_custom(body: GenerateVideoCustomRequest):
    """
    使用自訂 workflow 觸發影片生成。
    MVP 不從自然語言合成影片 graph；呼叫端需提供完整 ComfyUI workflow JSON。
    """
    try:
        params = _custom_request_params(body)
        if body.first_frame is not None:
            params["first_frame"] = body.first_frame
        if body.last_frame is not None:
            params["last_frame"] = body.last_frame
        if body.video_ref is not None:
            params["video_ref"] = body.video_ref
        job_id = submit_custom(params)
        return GenerateResponse(
            job_id=job_id,
            status="queued",
            message="已加入影片生成佇列（自訂 workflow）",
        )
    except QueueFullError as e:
        raise HTTPException(503, str(e))


def _fixed_video_params(
    *, workflow: dict, contract: FixedVideoContract, staged_paths: list[Path],
    template: str, input_bindings: list[dict[str, object]],
) -> GenerateParams:
    return cast(GenerateParams, {
        "workflow": workflow,
        "server_owned_verbatim": True,
        "fixed_video_template": template,
        "staged_input_paths": [str(path) for path in staged_paths],
        "fixed_video_input_bindings": input_bindings,
        "prompt": contract.prompt,
        "negative_prompt": contract.negative_prompt,
        "template": template,
        "film_postprocess": {
            "target_frames": contract.film_target_frames,
            "total_seconds": contract.total_seconds,
        },
        "execution_target": contract.execution_target,
    })


def _video_staging_http_error(
    error: VideoStagingUnavailableError, staged: list[Path],
) -> HTTPException:
    for path in staged:
        try:
            path.unlink(missing_ok=True)
        except OSError:
            logger.warning("Video upload cleanup failed after a staging error", exc_info=True)
    return HTTPException(503, detail={
        "code": "video_staging_unavailable",
        "message": str(error),
        "hint": "Restore VIDEO_STAGING_DIR as a writable directory, then retry the upload.",
    })


def _contract(prompt: str, negative_prompt: str | None, total_seconds: float, source_frames: int, film_target_frames: int, execution_target: str = "local") -> tuple[FixedVideoContract, VideoTiming]:
    contract = FixedVideoContract.model_validate({
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "total_seconds": total_seconds,
        "source_frames": source_frames,
        "film_target_frames": film_target_frames,
        "execution_target": execution_target,
    })
    timing = validate_video_timing(total_seconds, source_frames, film_target_frames)
    return contract, timing


def _wan_workflow_input_files(workflow: dict, input_root: Path) -> list[dict[str, str]]:
    """Collect backend-staged Wan input bindings for selected-client upload."""
    bindings: list[dict[str, str]] = []
    root = input_root.expanduser().resolve()
    for node_id, node in workflow.items():
        if not isinstance(node, dict) or not isinstance(node.get("inputs"), dict):
            continue
        class_type = node.get("class_type")
        input_name = (
            "image" if class_type == "LoadImage"
            else "audio" if class_type == "LoadAudio"
            else None
        )
        if input_name is None:
            continue
        relative = node["inputs"].get(input_name)
        if not isinstance(relative, str) or not relative:
            continue
        source = (root / relative).resolve()
        try:
            source.relative_to(root)
        except ValueError as exc:
            raise ValueError("Wan workflow input escaped ComfyUI input root") from exc
        bindings.append({
            "node_id": str(node_id),
            "input_name": input_name,
            "path": str(source),
        })
    return bindings


@router.post("/video/from-image", response_model=GenerateResponse, response_model_exclude_none=True, status_code=202)
def trigger_image_to_video(body: ImageToVideoRequest, db: Session = Depends(get_db)):
    """Animate one canonical Gallery still using the fixed local workflow."""
    try:
        if ffprobe_path() is None:
            raise Phase4ProfileError(
                "The Backend needs ffprobe to validate the final MP4.",
                "Install FFmpeg and make ffprobe available on the Backend process PATH.",
            )
        job_id = submit_phase4_video(
            db, source_image_artifact_id=body.source_image_artifact_id, motion_prompt=body.motion_prompt,
        )
        return GenerateResponse(job_id=job_id)
    except Phase4SourceError as exc:
        raise HTTPException(422, {"code": exc.code, "message": str(exc), "hint": exc.hint}) from None
    except Phase4ProfileError as exc:
        raise HTTPException(503, {"code": exc.code, "message": str(exc), "hint": exc.hint}) from None
    except QueueFullError:
        raise HTTPException(503, {
            "code": "queue_full",
            "message": "The Backend generation queue is full.",
            "hint": "Wait for an existing job to finish before submitting a new video request.",
        }) from None


@router.post("/video/animegen-i2v", response_model=GenerateResponse, status_code=201)
async def trigger_animegen_i2v(
    image: UploadFile = File(...), prompt: str = Form(...), negative_prompt: str | None = Form(None),
    width: int = Form(...), height: int = Form(...), total_seconds: float = Form(...),
    source_frames: int = Form(...), film_target_frames: int = Form(...),
    execution_target: ExecutionTarget = Form("local"),
):
    """Submit the immutable AnimeGen high/low single-image I2V graph plus exact FILM."""
    staged: list[Path] = []
    try:
        settings = get_settings()
        contract, timing = _contract(prompt, negative_prompt, total_seconds, source_frames, film_target_frames, execution_target)
        image_path = stage_upload(image.file, filename=image.filename or "", content_type=image.content_type,
                                  size=image.size, kind="image", staging_dir=settings.video_staging_dir)
        staged.append(image_path)
        workflow = build_animegen_i2v_workflow(
            image_path=image_path, prompt=contract.prompt,
            negative_prompt=contract.negative_prompt, timing=timing,
            width=width, height=height,
        )
        job_id = submit(_fixed_video_params(
            workflow=workflow, contract=contract, staged_paths=staged,
            template="discord_animegen_i2v_fixed",
            input_bindings=[{"staged_index": 0, "node_id": "97", "input_name": "image"}],
        ))
        return GenerateResponse(job_id=job_id, status="queued", message="已加入 AnimeGen I2V + FILM 佇列")
    except (ValueError, ValidationError) as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(422, str(exc))
    except QueueFullError as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(503, str(exc))
    except VideoStagingUnavailableError as exc:
        raise _video_staging_http_error(exc, staged) from exc
    except Exception:
        for path in staged:
            path.unlink(missing_ok=True)
        raise


@router.post("/video/minimax-h3-i2v", response_model=GenerateResponse, status_code=201)
async def trigger_minimax_h3_i2v(
    request: Request,
    image: UploadFile = File(...),
    prompt: str = Form(...),
    width: str = Form(...),
    height: str = Form(...),
    total_seconds: str = Form(...),
):
    """Queue fixed-Mac Argus MLX MiniMax H3 I2V (no fallback or FILM)."""
    staged: list[Path] = []
    try:
        submitted_fields = set((await request.form()).keys())
        allowed_fields = {"image", "prompt", "width", "height", "total_seconds"}
        unexpected_fields = sorted(submitted_fields - allowed_fields)
        if unexpected_fields:
            raise ValueError(
                "unsupported MiniMax H3 fields: " + ", ".join(unexpected_fields)
            )
        prompt = prompt.strip()
        if not prompt:
            raise ValueError("prompt must not be blank")
        if len(prompt) > 4000:
            raise ValueError("prompt must not exceed 4000 characters")
        raw_numbers = {"width": width, "height": height, "total_seconds": total_seconds}
        if any(not value.isdecimal() for value in raw_numbers.values()):
            raise ValueError("width, height, and total_seconds must be decimal integers")
        width_value, height_value = validate_minimax_h3_dimensions(
            int(width), int(height)
        )
        seconds_value = int(total_seconds)
        timing = validate_minimax_h3_timing(seconds_value)
        settings = get_settings()
        image_path = stage_upload(
            image.file,
            filename=image.filename or "",
            content_type=image.content_type,
            size=image.size,
            kind="image",
            staging_dir=settings.video_staging_dir,
        )
        staged.append(image_path)
        params = cast(GenerateParams, {
            "execution_engine": "argus_mlx_i2v",
            "staged_input_paths": [str(image_path)],
            "prompt": prompt,
            "argus_mlx_i2v": {
                "staged_image": str(image_path), "width": width_value, "height": height_value,
                "total_seconds": seconds_value, "native_frames": timing.source_frames,
            },
        })
        job_id = submit(params)
        return GenerateResponse(
            job_id=job_id,
            status="queued",
            message=(
                "已加入 MiniMax H3 I2V 佇列（固定 Mac MLX）；"
                f"{timing.source_frames} frames @ 24 FPS，"
                f"首末幀跨度 {timing.timeline_span_seconds:.3f} 秒；"
                f"容器長度 {timing.container_duration_seconds:.3f} 秒"
            ),
        )
    except (ValueError, ValidationError) as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(422, str(exc))
    except QueueFullError as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(503, str(exc))
    except VideoStagingUnavailableError as exc:
        raise _video_staging_http_error(exc, staged) from exc
    except Exception:
        for path in staged:
            path.unlink(missing_ok=True)
        raise


@router.post("/video/wan22-animate", response_model=GenerateResponse, status_code=201)
async def trigger_wan22_animate(
    reference_image: UploadFile = File(...), driver_video: UploadFile = File(...),
    prompt: str = Form(...), negative_prompt: str | None = Form(None), total_seconds: float = Form(...),
    source_frames: int = Form(...), film_target_frames: int = Form(...),
    execution_target: ExecutionTarget = Form("local"),
):
    """Submit the immutable Wan2.2 reference+face/body-driver motion-transfer graph plus exact FILM."""
    staged: list[Path] = []
    try:
        settings = get_settings()
        contract, timing = _contract(prompt, negative_prompt, total_seconds, source_frames, film_target_frames, execution_target)
        reference_path = stage_upload(reference_image.file, filename=reference_image.filename or "",
                                      content_type=reference_image.content_type, size=reference_image.size,
                                      kind="image", staging_dir=settings.video_staging_dir)
        staged.append(reference_path)
        driver_path = stage_upload(driver_video.file, filename=driver_video.filename or "",
                                   content_type=driver_video.content_type, size=driver_video.size,
                                   kind="video", staging_dir=settings.video_staging_dir)
        staged.append(driver_path)
        workflow = build_wan_animate_workflow(reference_path=reference_path, driver_path=driver_path,
                                              prompt=contract.prompt, negative_prompt=contract.negative_prompt,
                                              timing=timing)
        job_id = submit(_fixed_video_params(
            workflow=workflow, contract=contract, staged_paths=staged,
            template="discord_wan22_animate_fixed",
            input_bindings=[
                {"staged_index": 0, "node_id": "5", "input_name": "image"},
                {"staged_index": 1, "node_id": "1", "input_name": "file"},
            ],
        ))
        return GenerateResponse(job_id=job_id, status="queued", message="已加入 Wan2.2 Animate 動作轉移 + FILM 佇列")
    except (ValueError, ValidationError) as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(422, str(exc))
    except QueueFullError as exc:
        for path in staged:
            path.unlink(missing_ok=True)
        raise HTTPException(503, str(exc))
    except VideoStagingUnavailableError as exc:
        raise _video_staging_http_error(exc, staged) from exc
    except Exception:
        for path in staged:
            path.unlink(missing_ok=True)
        raise


@router.post("/video/wan-keyframes", response_model=GenerateResponse, status_code=201)
async def trigger_generate_video_wan_keyframes(body: GenerateWanKeyframesVideoRequest):
    """用 WanDancer 單一 workflow 將多張 gallery keyframes 生成一支影片。"""
    try:
        settings = get_settings()
        workflow = build_wan_keyframe_workflow(
            settings=settings,
            image_paths=body.images,
            prompt=body.prompt,
            negative_prompt=body.negative_prompt,
            width=body.width,
            height=body.height,
            length=body.length,
            fps=body.fps,
            steps=body.steps,
            cfg=body.cfg,
            seed=body.seed,
            filename_prefix=body.filename_prefix,
        )
        workflow_input_files = _wan_workflow_input_files(
            workflow, Path(settings.comfyui_input_dir)
        )
        params = {
            "workflow": workflow,
            "prompt": body.prompt,
            "negative_prompt": body.negative_prompt,
            "width": body.width,
            "height": body.height,
            "steps": body.steps,
            "cfg": body.cfg,
            "seed": body.seed,
            "template": "gen_img2video_wan_5keyframe_single_workflow",
            "execution_target": body.execution_target,
            "workflow_input_files": workflow_input_files,
            "staged_input_paths": [item["path"] for item in workflow_input_files],
        }
        job_id = submit_custom(cast(GenerateParams, params))
        return GenerateResponse(
            job_id=job_id,
            status="queued",
            message="已加入影片生成佇列（Wan 多 keyframe 單 workflow）",
        )
    except QueueFullError as e:
        raise HTTPException(503, str(e))
    except (FileNotFoundError, ValueError) as e:
        raise HTTPException(400, {"error": "wan_keyframes_invalid_request", "detail": str(e)})


def _list_model_files(dir_path: Path, exts: tuple[str, ...] = (".safetensors", ".ckpt", ".pth")) -> list[str]:
    """列出目錄下模型檔名（純檔名）"""
    if not dir_path.exists() or not dir_path.is_dir():
        return []
    names = []
    for p in dir_path.iterdir():
        if p.is_file() and p.suffix.lower() in exts:
            names.append(p.name)
    return sorted(names)


@router.get("/available-resources")
async def get_available_resources():
    """列出可用的 checkpoint、lora、workflow 模板"""
    settings = get_settings()
    checkpoints = list_checkpoints(settings)
    from app.core.resources import lora_catalog
    lora_inventory = lora_catalog(settings)
    loras = lora_inventory["loras"]
    diffusion_models = list_diffusion_models(settings)
    text_encoders = list_text_encoders(settings)
    vaes = list_vaes(settings)

    workflows_dir = Path(__file__).resolve().parent.parent.parent / "workflows"
    templates = []
    if workflows_dir.exists():
        templates = sorted(p.stem for p in workflows_dir.glob("*.json"))

    return {
        "checkpoints": checkpoints,
        "loras": loras,
        "lora_conflicts": lora_inventory["lora_conflicts"],
        "diffusion_models": diffusion_models,
        "text_encoders": text_encoders,
        "vaes": vaes,
        "video_models": [],
        "video_loras": [],
        "video_inputs": [],
        "workflows": templates,
        "default_checkpoint": default_checkpoint(settings),
    }


@router.get("/workflow-templates")
async def list_workflow_templates():
    """列出可用的 workflow 模板名稱，供 AI 根據描述選擇或組合"""
    workflows_dir = Path(__file__).resolve().parent.parent.parent / "workflows"
    if not workflows_dir.exists():
        return {"templates": []}
    names = [
        p.stem for p in workflows_dir.glob("*.json")
    ]
    return {"templates": sorted(names)}


@router.get("/workflow-templates/{name}")
async def get_workflow_template(name: str):
    """取得指定模板的 workflow JSON，供 AI 修改或直接使用"""
    import json
    from pathlib import Path


    workflows_dir = Path(__file__).resolve().parent.parent.parent / "workflows"
    path = (workflows_dir / name).with_suffix(".json")
    if not path.exists():
        from fastapi import HTTPException
        raise HTTPException(404, f"Workflow template not found: {name}")
    with path.open(encoding="utf-8") as f:
        return json.load(f)


@router.get(
    "/queue",
    response_model=QueueStatusResponse,
    response_model_exclude_unset=True,
)
async def get_queue_status():
    """取得生圖佇列狀態"""
    status = get_status()
    for item in (*status["queue_running"], *status["queue_pending"]):
        item.setdefault("prompt_id", None)
    return QueueStatusResponse(
        queue_running=status["queue_running"],
        queue_pending=status["queue_pending"],
    )


@router.get("/job/{job_id}")
async def get_job_status(job_id: str, db: Session = Depends(get_db)):
    """查詢單一 job 狀態（queued / running / completed）"""
    # 1. 先查 in-memory queue（queued / running / failed）
    queue_status = queue_get_job_status(job_id)
    if queue_status:
        resp = {
            "status": queue_status["status"],
            "job_id": job_id,
            "prompt_id": queue_status.get("prompt_id"),
            "submitted_at": queue_status.get("submitted_at"),
            "revision_context": queue_status.get("revision_context"),
            "resource_binding": queue_status.get("resource_binding"),
            "revision_context_error": None,
        }
        for key in (
            "batch_total",
            "batch_completed",
            "batch_failed",
            "current_batch_index",
            "failed_members",
        ):
            if key in queue_status:
                resp[key] = queue_status.get(key)
        if queue_status["status"] == "failed":
            # 自訂 workflow 被 ComfyUI 拒絕時，回傳結構化 node_errors 供 agent 修正重送
            resp["error"] = queue_status.get("error")
            resp["node_errors"] = queue_status.get("node_errors", [])
            resp["recording_error"] = queue_status.get("recording_error")
            resp["failure_code"] = queue_status.get("failure_code")
            resp["diagnostic_tail"] = queue_status.get("diagnostic_tail", "")
            if queue_status.get("failure_hint"):
                resp["failure_hint"] = queue_status["failure_hint"]
        return resp

    # 2. Durable independent parent/member state wins over artifact inference.
    batch_status = get_persisted_batch_status(db, job_id)

    # 3. 查 DB artifacts/images.
    artifacts = (
        db.query(GeneratedArtifact)
        .filter(GeneratedArtifact.job_id == job_id)
        .order_by(GeneratedArtifact.id.asc())
        .all()
    )
    image_record = db.query(GeneratedImage).filter_by(job_id=job_id).first()

    def artifact_metadata(artifact: GeneratedArtifact) -> dict:
        if not artifact.metadata_json:
            return {}
        try:
            value = json.loads(artifact.metadata_json)
        except (TypeError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    if batch_status is not None:
        completed_indices = {
            batch_index
            for (batch_index,) in (
                db.query(GenerationBatchMember.batch_index)
                .filter(
                    GenerationBatchMember.public_job_id == job_id,
                    GenerationBatchMember.status == "completed",
                )
                .all()
            )
        }
        artifacts = [
            artifact
            for artifact in artifacts
            if artifact.source_node_type == "SaveImage"
            and artifact_metadata(artifact).get("batch_index")
            in completed_indices
        ]
        artifacts = sorted(
            artifacts,
            key=lambda artifact: (
                artifact_metadata(artifact).get("batch_index")
                if isinstance(
                    artifact_metadata(artifact).get("batch_index"), int
                )
                else 2**31,
                artifact.id,
            ),
        )

    if batch_status is not None or artifacts or image_record:
        artifact_items = [
            {
                "id": artifact.id,
                **project_context(artifact.metadata_json, artifact=True),
                **({"resource_binding": artifact_binding(artifact.metadata_json)} if artifact_binding(artifact.metadata_json) is not None else {}),
                "artifact_type": artifact.artifact_type,
                "mime_type": artifact.mime_type,
                "gallery_path": portable_gallery_relative_path(artifact.gallery_path) or artifact.gallery_path,
                "file_size": artifact.file_size,
                "job_id": artifact.job_id,
                "source_node_id": artifact.source_node_id,
                "source_node_type": artifact.source_node_type,
                **{
                    key: value
                    for key, value in (
                        ("fps", artifact.fps),
                        ("frame_count", artifact.frame_count),
                        ("duration", artifact.duration),
                        ("width", artifact.width),
                        ("height", artifact.height),
                    )
                    if value is not None
                },
                **(
                    {
                        "batch_index": artifact_metadata(artifact).get(
                            "batch_index"
                        ),
                        "seed": artifact_metadata(artifact).get("seed"),
                    }
                    if (
                        artifact_metadata(artifact).get("batch_index")
                        is not None
                        or artifact_metadata(artifact).get("seed") is not None
                    )
                    else {}
                ),
            }
            for artifact in artifacts
        ]
        resp = (
            {**batch_status, "artifacts": artifact_items}
            if batch_status is not None
            else {
                "status": "completed",
                "job_id": job_id,
                "artifacts": artifact_items,
            }
        )
        if image_record and batch_status is None:
            resp["image_id"] = image_record.id
            resp["image_path"] = portable_gallery_relative_path(image_record.image_path) or image_record.image_path
        resp.update(
            project_context(image_record.revision_context_json) if image_record
            else project_context(artifacts[0].metadata_json, artifact=True) if artifacts
            else {"revision_context": None, "revision_context_error": None}
        )
        binding = artifact_binding(artifacts[0].metadata_json) if artifacts else None
        if binding is not None:
            resp["resource_binding"] = binding
        return resp

    # 4. 找不到
    raise HTTPException(404, f"Job not found: {job_id}")


@router.delete("/queue/{job_id}", status_code=200)
async def cancel_job(job_id: str):
    """取消 pending 中的生圖 job"""
    try:
        found = queue_cancel(job_id)
    except ValueError:
        raise HTTPException(409, "job 正在執行中，無法取消")
    if not found:
        raise HTTPException(404, f"找不到該 job: {job_id}")
    return {"message": "已取消", "job_id": job_id}
