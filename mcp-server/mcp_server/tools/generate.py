"""
Image Generation MCP Tools

Corresponds to: POST /api/generate/, GET /api/generate/job/{job_id}
Supports character and style semantic mapping (character_style).
"""
import json
import re
from typing import Annotated, Literal
from urllib.parse import quote

import httpx
from pydantic import Field, StringConstraints

from mcp_server.character_style import resolve_to_prompt
from mcp_server.config import get_mcp_settings
from mcp_server.client import get_backend_client as _get_client
from mcp_server.tools.responses import error_json, exception_error_json


_REVISION_PARENT_HINTS = {
    (404, "revision_parent_not_found"): "Choose an existing canonical artifact ID.",
    (409, "revision_parent_not_image"): "Choose an image artifact as the revision parent.",
    (409, "revision_request_conflict"): "Use the parent's request_ref or choose a parent from this request.",
    (409, "revision_parent_context_invalid"): "Recover the parent's stored context before using this anchor.",
}


_RESOURCE_ERRORS = {
    "invalid_resource_selection": (422, "Resource selection requires closed selectors and local single-image template mode.", "Use checkpoint_id and an explicit ordered loras list; remove raw selectors and aliases."),
    "resource_not_found": (404, "A selected resource record does not exist.", "Choose an existing ID from resource_records."),
    "resource_unavailable": (409, "A selected resource is unavailable for its required local loader role.", "Choose an installed resource with one unambiguous regular file under the configured role roots."),
    "no_matching_workflow": (409, "No supported workflow matches the selected resources.", "Choose resources from a supported family with a matching txt2img template and LoRA capacity."),
}


def invalid_resource_selection():
    _, message, hint = _RESOURCE_ERRORS["invalid_resource_selection"]
    return error_json("generate_image", "invalid_resource_selection", message, details={"hint":hint})


def _generate_image_error_json(exc: Exception) -> str:
    """Project known failures using fixed recovery text."""
    if isinstance(exc, httpx.HTTPStatusError):
        try:
            body = exc.response.json()
        except (ValueError, RecursionError):
            # Undecodable recovery metadata must preserve the original HTTP error.
            body = None
        detail = body.get("detail") if isinstance(body, dict) else None
        resource_code = detail.get("code") if isinstance(detail, dict) else None
        if isinstance(resource_code, str) and resource_code in _RESOURCE_ERRORS:
            status, message, hint = _RESOURCE_ERRORS[resource_code]
            if exc.response.status_code == status:
                metadata = detail.get("details")
                metadata = metadata if isinstance(metadata, dict) else {}
                if (resource_code == "resource_unavailable"
                        and metadata.get("reason") == "training_publication_unverified"):
                    hint = ("Check the training job and restore the exact verified publication "
                            "before selecting this resource again.")
                details = {"where":"backend", "hint":hint}
                if resource_code == "no_matching_workflow":
                    families = metadata.get("supported_families")
                    if isinstance(families, list) and all(isinstance(f, str) and re.fullmatch(r"[a-z0-9_]{1,64}", f) for f in families):
                        details["supported_families"] = sorted(set(families))
                return error_json("generate_image", resource_code, message, details=details)
        code = detail.get("error") if isinstance(detail, dict) else None
        if isinstance(code, str):
            hint = _REVISION_PARENT_HINTS.get((exc.response.status_code, code))
            if hint is not None:
                return error_json(
                    "generate_image", code, "Revision parent validation failed.",
                    details={"where": "backend", "hint": hint},
                )
    return exception_error_json("generate_image", exc, where="backend")


def _resource_list(resp: dict, key: str) -> list:
    value = resp.get(key)
    return value if isinstance(value, list) else []


def generate_image(
    prompt: str = "1girl, solo",
    character: str | None = None,
    style: str | None = None,
    checkpoint: str | None = None,
    lora: str | None = None,
    template: str | None = None,
    negative_prompt: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    width: int | None = None,
    height: int | None = None,
    batch_size: int | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    lora_strength: float | None = None,
    loras: list[dict] | None = None,
    denoise: float | None = None,
    diffusion_model: str | None = None,
    text_encoder: str | None = None,
    vae: str | None = None,
    use_workflow_defaults: bool | None = None,
    seed_mode: Literal["workflow_default", "random", "fixed"] | None = None,
    execution_target: Literal["local", "worker"] = "local",
    revision_context: dict | None = None,
    resource_selection: dict | None = None,
    batch_seed_mode: Literal["shared", "independent"] | None = None,
) -> str:
    """Trigger image generation. Accepts character and style in natural language or a direct prompt. Supports full parameter control: sampler_name, scheduler, lora_strength, denoise, width/height, etc. batch_size allows generating multiple images at once (1-8). template selects the workflow template (e.g. "anima" for the Anima diffusion-model family); omit it to auto-pick default / default_lora based on lora. diffusion_model / text_encoder / vae are components for diffusion-model families (e.g. Anima). loras is an ordered list of {name, strength_model, strength_clip?} for multi-LoRA workflows, taking precedence over the single lora. revision_context optionally annotates ordinary images with request_ref, brief_revision, parent_artifact_id, feedback_ref and feedback_summary (schema_version defaults to string 1.0). Feedback never changes prompt or authorizes execution; parent identity is resolved by Backend. Returns job_id and canonical revision_context or an error message. To generate based on a Civitai image, use Backend Civitai generate-like endpoint (MCP submission removed) instead."""
    # Optional ordinary-image annotation: Backend validates closed request shape
    # and resolves canonical parent identity before enqueue. Feedback stays data.
    if resource_selection is not None and (
        execution_target != "local" or any(value is not None for value in (character, style, checkpoint, lora, loras, lora_strength, diffusion_model, text_encoder, vae))
        or batch_seed_mode not in (None, "shared") or (batch_size is not None and batch_size != 1)
    ):
        return invalid_resource_selection()
    try:
        client = _get_client()
        final_prompt = prompt
        resolved_lora = lora

        if character or style:
            base = prompt if prompt else "1girl, solo"
            final_prompt, style_lora = resolve_to_prompt(
                character=character, style=style, base_prompt=base
            )
            if style_lora and not resolved_lora:
                resolved_lora = style_lora

        body: dict[str, object] = {
            "prompt": final_prompt,
            "execution_target": execution_target,
        }
        if resource_selection is not None:
            body["resource_selection"] = resource_selection
            # Preserve explicit empty template so Backend can reject mismatch.
            if template is not None:
                body["template"] = template
        if batch_seed_mode is not None:
            body["batch_seed_mode"] = batch_seed_mode
        if checkpoint:
            body["checkpoint"] = checkpoint
        if template:
            body["template"] = template
        if resolved_lora:
            body["lora"] = resolved_lora
        if negative_prompt is not None:
            body["negative_prompt"] = negative_prompt
        if seed is not None:
            body["seed"] = seed
        if steps is not None:
            body["steps"] = steps
        if cfg is not None:
            body["cfg"] = cfg
        if batch_size is not None:
            if 1 <= batch_size <= 8:
                body["batch_size"] = batch_size
        elif use_workflow_defaults is not True:
            body["batch_size"] = 1
        if use_workflow_defaults is not None:
            body["use_workflow_defaults"] = use_workflow_defaults
        if seed_mode is not None:
            body["seed_mode"] = seed_mode
        if width is not None:
            body["width"] = width
        if height is not None:
            body["height"] = height
        if sampler_name is not None:
            body["sampler_name"] = sampler_name
        if scheduler is not None:
            body["scheduler"] = scheduler
        if lora_strength is not None:
            body["lora_strength"] = lora_strength
        if loras is not None:
            body["loras"] = loras
        if denoise is not None:
            body["denoise"] = denoise
        if diffusion_model is not None:
            body["diffusion_model"] = diffusion_model
        if text_encoder is not None:
            body["text_encoder"] = text_encoder
        if vae is not None:
            body["vae"] = vae
        if revision_context is not None:
            body["revision_context"] = revision_context
        resp = client.post("generate/", json=body)
        job_id = resp.get("job_id", "unknown")
        status = resp.get("status", "queued")
        return json.dumps(
            {
                "ok": True,
                "tool": "generate_image",
                "job_id": job_id,
                "status": status,
                "submitted": body,
                "revision_context": resp.get("revision_context"),
                "resource_binding": resp.get("resource_binding"),
                "revision_context_error": resp.get("revision_context_error"),
                "next": "call job_status with this job_id",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return _generate_image_error_json(e)


def image_to_video(
    source_image_artifact_id: Annotated[int, Field(strict=True, gt=0, le=2**63 - 1)],
    motion_prompt: Annotated[str, StringConstraints(strict=True, strip_whitespace=True, min_length=1)],
) -> dict:
    """Animate a canonical Gallery still using the Backend's fixed local video profile.

    Wait with wait_for_job(job_id) and read the final MP4 locator from
    gallery_get(artifact_id=...) using the completed video's artifact ID.
    """
    accepted = _get_client().post("generate/video/from-image", json={
        "source_image_artifact_id": source_image_artifact_id,
        "motion_prompt": motion_prompt,
    })
    return {
        "job_id": accepted["job_id"],
        "status": accepted["status"],
        "next": "Call wait_for_job with this job_id, then gallery_get with the final video artifact_id.",
    }


def generate_video_wan_keyframes(
    images: list[str],
    prompt: str,
    negative_prompt: str | None = None,
    width: int = 320,
    height: int = 480,
    length: int = 161,
    fps: float = 16.1,
    steps: int = 4,
    cfg: float = 1.0,
    seed: int | None = None,
    filename_prefix: str = "video/wan_keyframes",
    execution_target: Literal["local", "worker"] = "local",
) -> str:
    """Generate one Wan video from multiple gallery-relative keyframe images using a single WanDancer workflow. This is not pairwise segment concatenation: the backend batches all keyframes into WanDancerPadKeyframes and submits one workflow. Poll job_status(job_id), then fetch completed video artifacts via gallery_get(artifact_id=...)."""
    try:
        client = _get_client()
        body: dict[str, object] = {
            "images": images,
            "prompt": prompt,
            "width": width,
            "height": height,
            "length": length,
            "fps": fps,
            "steps": steps,
            "cfg": cfg,
            "filename_prefix": filename_prefix,
            "execution_target": execution_target,
        }
        optional_values = {
            "negative_prompt": negative_prompt,
            "seed": seed,
        }
        for key, value in optional_values.items():
            if value is not None:
                body[key] = value
        resp = client.post("generate/video/wan-keyframes", json=body)
        job_id = resp.get("job_id", "unknown")
        status = resp.get("status", "queued")
        return json.dumps(
            {
                "ok": True,
                "tool": "generate_video_wan_keyframes",
                "job_id": job_id,
                "status": status,
                "keyframe_count": len(images),
                "workflow_family": "wan_dancer_multi_keyframe",
                "next": "poll job_status(job_id); on completion use artifacts[] with gallery_get(artifact_id=...)",
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return exception_error_json("generate_video_wan_keyframes", e, where="backend")


def generate_image_custom_workflow(
    workflow: str,
    prompt: str = "1girl, solo",
    character: str | None = None,
    style: str | None = None,
    checkpoint: str | None = None,
    lora: str | None = None,
    negative_prompt: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    width: int | None = None,
    height: int | None = None,
    image: str | None = None,
    image_pose: str | None = None,
    mask: str | None = None,
    batch_size: int | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    lora_strength: float | None = None,
    loras: list[dict] | None = None,
    denoise: float | None = None,
    diffusion_model: str | None = None,
    text_encoder: str | None = None,
    vae: str | None = None,
    execution_target: Literal["local", "worker"] = "local",
) -> str:
    """
    Trigger image generation using a custom ComfyUI workflow JSON string.
    Start from a known-good workflow: the repo templates under
    backend/workflows/*.json (e.g. default, default_lora, inpaint, anima) or a
    previously successful job's recorded workflow. prompt/character/style and
    the optional parameters below are applied onto the submitted graph.

    This is the most flexible generation tool: since the workflow JSON is a full computation
    graph, it can in principle cover any scenario — txt2img, img2img, ControlNet, inpaint,
    diffusion-model families like Anima.

    image: subject reference image for img2img, relative to gallery_dir (e.g. 2026-03-08/subject.png).
    The backend uploads it to ComfyUI and replaces the first LoadImage node's image input.

    mask: inpaint mask image, relative to gallery_dir. Use together with the "inpaint" workflow
    template (LoadImage subject + LoadImageMask + VAEEncodeForInpaint). The backend uploads it
    and replaces the LoadImageMask node's image input; it never collides with the subject image
    since they are distinct node types.

    image_pose: pose reference image, relative to gallery_dir (e.g. 2026-03-08/ComfyUI_xxx.png).
    The backend reads it from the gallery, uploads it to ComfyUI, and replaces the LoadImage node. Used for ControlNet pose, etc.

    diffusion_model / text_encoder / vae: components for diffusion-model families (e.g. Anima),
    injected into UNETLoader.unet_name / CLIPLoader.clip_name / VAELoader.vae_name respectively.

    Important: every parameter here is only applied when explicitly provided. Any value already
    present in the submitted workflow JSON (steps, cfg, seed, model filenames, etc.) is left as-is
    when the corresponding parameter is omitted — the workflow JSON is the source of truth. This
    means a workflow with a fixed/non-zero seed will reproduce deterministically unless you pass
    seed explicitly for variation, and hires-fix / multi-KSampler graphs keep each sampler's own
    steps/cfg.
    """
    try:
        client = _get_client()
        wf_obj = json.loads(workflow)
        final_prompt = prompt
        resolved_lora = lora
        if character or style:
            base = prompt if prompt else "1girl, solo"
            final_prompt, style_lora = resolve_to_prompt(
                character=character, style=style, base_prompt=base
            )
            if style_lora and not resolved_lora:
                resolved_lora = style_lora
        body = {
            "workflow": wf_obj,
            "prompt": final_prompt,
            "execution_target": execution_target,
        }
        if checkpoint:
            body["checkpoint"] = checkpoint
        if resolved_lora:
            body["lora"] = resolved_lora
        if negative_prompt is not None:
            body["negative_prompt"] = negative_prompt
        if seed is not None:
            body["seed"] = seed
        if steps is not None:
            body["steps"] = steps
        if cfg is not None:
            body["cfg"] = cfg
        if width is not None:
            body["width"] = width
        if height is not None:
            body["height"] = height
        if image is not None:
            body["image"] = image
        if image_pose is not None:
            body["image_pose"] = image_pose
        if mask is not None:
            body["mask"] = mask
        if batch_size is not None:
            body["batch_size"] = batch_size
        if sampler_name is not None:
            body["sampler_name"] = sampler_name
        if scheduler is not None:
            body["scheduler"] = scheduler
        if lora_strength is not None:
            body["lora_strength"] = lora_strength
        if loras is not None:
            body["loras"] = loras
        if denoise is not None:
            body["denoise"] = denoise
        if diffusion_model is not None:
            body["diffusion_model"] = diffusion_model
        if text_encoder is not None:
            body["text_encoder"] = text_encoder
        if vae is not None:
            body["vae"] = vae
        resp = client.post("generate/custom", json=body)
        job_id = resp.get("job_id", "unknown")
        status = resp.get("status", "queued")
        return json.dumps(
            {
                "ok": True,
                "tool": "generate_image_custom_workflow",
                "job_id": job_id,
                "status": status,
                "next": "poll job_status(job_id); if status=failed with node_errors, fix those nodes and resubmit",
            },
            ensure_ascii=False,
        )
    except json.JSONDecodeError as e:
        return error_json(
            "generate_image_custom_workflow",
            "invalid_json",
            f"workflow 必須為合法 JSON: {e}",
            details={"where": "validation"},
        )
    except Exception as e:
        return exception_error_json("generate_image_custom_workflow", e, where="backend")

def generate_video_custom_workflow(
    workflow: str,
    prompt: str = "1girl, solo",
    checkpoint: str | None = None,
    lora: str | None = None,
    image: str | None = None,
    first_frame: str | None = None,
    last_frame: str | None = None,
    video_ref: str | None = None,
    negative_prompt: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    width: int | None = None,
    height: int | None = None,
    batch_size: int | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    lora_strength: float | None = None,
    loras: list[dict] | None = None,
    denoise: float | None = None,
    diffusion_model: str | None = None,
    text_encoder: str | None = None,
    vae: str | None = None,
    execution_target: Literal["local", "worker"] = "local",
) -> str:
    """Submit a supplied ComfyUI video workflow JSON through the normal generation queue. This MVP does not synthesize a video graph from prose; start from a known-good local workflow, optionally inject gallery-relative image/first_frame/last_frame/video_ref inputs, then poll job_status."""
    try:
        client = _get_client()
        wf_obj = json.loads(workflow)
        body: dict[str, object] = {
            "workflow": wf_obj,
            "prompt": prompt,
            "execution_target": execution_target,
        }
        optional_values = {
            "checkpoint": checkpoint,
            "lora": lora,
            "image": image,
            "first_frame": first_frame,
            "last_frame": last_frame,
            "video_ref": video_ref,
            "negative_prompt": negative_prompt,
            "seed": seed,
            "steps": steps,
            "cfg": cfg,
            "width": width,
            "height": height,
            "batch_size": batch_size,
            "sampler_name": sampler_name,
            "scheduler": scheduler,
            "lora_strength": lora_strength,
            "loras": loras,
            "denoise": denoise,
            "diffusion_model": diffusion_model,
            "text_encoder": text_encoder,
            "vae": vae,
        }
        for key, value in optional_values.items():
            if value is not None:
                body[key] = value
        resp = client.post("generate/video/custom", json=body)
        job_id = resp.get("job_id", "unknown")
        status = resp.get("status", "queued")
        return json.dumps(
            {
                "ok": True,
                "tool": "generate_video_custom_workflow",
                "job_id": job_id,
                "status": status,
                "submitted": body,
                "next": "poll job_status(job_id); on completion use artifacts[] with gallery_get(artifact_id=...); call comfyui_admin(action=free_memory) after heavy video jobs",
            },
            ensure_ascii=False,
        )
    except json.JSONDecodeError as e:
        return error_json(
            "generate_video_custom_workflow",
            "invalid_json",
            f"workflow 必須為合法 JSON: {e}",
            details={"where": "validation"},
        )
    except Exception as e:
        return exception_error_json("generate_video_custom_workflow", e, where="backend")


def get_generation_status(job_id: str) -> str:
    """Query generation job status, returns agent-friendly JSON. Completed jobs include artifacts[]; image jobs keep image_id/image_path. Failed jobs return a structured error."""
    try:
        client = _get_client()
        resp = client.get(f"generate/job/{job_id}")
        status = resp.get("status", "unknown")
        if status == "completed":
            artifacts = resp.get("artifacts", [])
            has_non_image_artifact = any(
                artifact.get("artifact_type") != "image"
                for artifact in artifacts
                if isinstance(artifact, dict)
            )
            next_step = (
                "call gallery_get(artifact_id=...) with an artifact id from artifacts[]"
                if has_non_image_artifact
                else "call gallery_get(image_id=...) with image_id to deliver the result"
            )
            return json.dumps(
                {
                    "ok": True,
                    "tool": "get_generation_status",
                    "job_id": job_id,
                    "status": "completed",
                    "image_id": resp.get("image_id"),
                    "image_path": resp.get("image_path", ""),
                    "artifacts": artifacts,
                    "revision_context": resp.get("revision_context"),
                    "resource_binding": resp.get("resource_binding"),
                    "revision_context_error": resp.get("revision_context_error"),
                    "next": next_step,
                },
                ensure_ascii=False,
            )
        elif status == "failed":
            node_errors = resp.get("node_errors", [])
            failure_hint = resp.get("failure_hint")
            error = {
                "code": "generation_failed",
                "message": str(resp.get("error") or "generation failed"),
                "details": {"where": "comfyui"},
            }
            if failure_hint:
                error.update(code=resp.get("failure_code") or "generation_failed", hint=failure_hint)
            return json.dumps(
                {
                    "ok": False,
                    "tool": "get_generation_status",
                    "job_id": job_id,
                    "status": "failed",
                    "error": error,
                    "node_errors": node_errors,
                    "recording_error": resp.get("recording_error"),
                    "revision_context": resp.get("revision_context"),
                    "resource_binding": resp.get("resource_binding"),
                    "revision_context_error": resp.get("revision_context_error"),
                    "next": failure_hint or "generation failed; inspect the error, adjust parameters, and resubmit",
                },
                ensure_ascii=False,
            )
        elif status in ("queued", "running"):
            return json.dumps(
                {
                    "ok": True,
                    "tool": "get_generation_status",
                    "job_id": job_id,
                    "status": status,
                    "prompt_id": resp.get("prompt_id"),
                    "revision_context": resp.get("revision_context"),
                    "resource_binding": resp.get("resource_binding"),
                    "revision_context_error": resp.get("revision_context_error"),
                    "next": "wait, then call job_status again",
                },
                ensure_ascii=False,
            )
        else:
            return error_json(
                "get_generation_status",
                "job_not_found",
                f"Job not found or unexpected status: {status}",
                details={"where": "backend"},
                job_id=job_id,
            )
    except Exception as e:
        return exception_error_json("get_generation_status", e, where="backend", job_id=job_id)


def cancel_job(job_id: str) -> str:
    """Cancel an image generation job that has not yet started (pending status). Running jobs cannot be cancelled."""
    try:
        client = _get_client()
        resp = client.delete(f"generate/queue/{quote(job_id, safe='')}")
        return json.dumps(
            {
                "ok": True,
                "tool": "cancel_job",
                "job_id": resp.get("job_id", job_id),
                "status": "cancelled",
                "message": resp.get("message", "已取消"),
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return exception_error_json("cancel_job", e, where="backend", job_id=job_id)


def list_available_resources() -> str:
    """List available checkpoints, LoRAs, diffusion models, text encoders, VAEs, and workflow templates, returns agent-friendly JSON. To add a new model from Civitai, use civitai_resource_acquire."""
    try:
        client = _get_client()
        resp = client.get("generate/available-resources")
        forms = client.get("workflow-catalog/generation-forms")
        checkpoints = _resource_list(resp, "checkpoints")
        loras = _resource_list(resp, "loras")
        diffusion_models = _resource_list(resp, "diffusion_models")
        text_encoders = _resource_list(resp, "text_encoders")
        vaes = _resource_list(resp, "vaes")
        video_models = _resource_list(resp, "video_models")
        video_loras = _resource_list(resp, "video_loras")
        video_inputs = _resource_list(resp, "video_inputs")
        workflows = _resource_list(resp, "workflows")
        default_checkpoint = resp.get("default_checkpoint")
        next_step = (
            "choose a checkpoint, then call generate"
            if checkpoints
            else "no checkpoints available; download one with civitai_resource_acquire or check that the model disk is mounted"
        )
        return json.dumps(
            {
                "ok": True,
                "tool": "list_available_resources",
                "backend_base_url": get_mcp_settings().backend_api_url,
                "checkpoints": checkpoints,
                "loras": loras,
                "lora_conflicts": resp.get("lora_conflicts", []),
                "diffusion_models": diffusion_models,
                "text_encoders": text_encoders,
                "vaes": vaes,
                "video_models": video_models,
                "video_loras": video_loras,
                "video_inputs": video_inputs,
                "workflows": workflows,
                "default_checkpoint": default_checkpoint,
                "generation_forms": forms.get("items", []),
                "workflow_capability_source": forms.get("capability_source", "fallback"),
                "next": next_step,
            },
            ensure_ascii=False,
        )
    except Exception as e:
        return exception_error_json("list_available_resources", e, where="backend")
