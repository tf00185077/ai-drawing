"""Civitai discovery and retained source/acquire/status adapters.

Registered intents are catalog-owned and backed by /api/civitai/*. The Backend
owns state and provider metadata. The legacy generate-like adapter is unregistered.
"""
from __future__ import annotations

from typing import Annotated, Any, Literal
from pydantic import Field, StringConstraints

import httpx

from mcp_server.client import get_backend_client as _get_client
from mcp_server.tools.responses import backend_error_payload

DiscoveryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]


def _error(tool: str, exc: Exception) -> dict[str, Any]:
    return backend_error_payload(tool, exc)


def _result(tool: str, payload: dict[str, Any]) -> dict[str, Any]:
    return {"ok": True, "tool": tool, **payload}


def civitai_search(
    query: DiscoveryText | None = None,
    resource_type: Literal['checkpoint', 'lora'] | None = None,
    base_model: DiscoveryText | None = None,
    limit: Annotated[int, Field(strict=True, ge=1, le=100)] = 10,
    cursor: Annotated[str | None, Field(max_length=512)] = None,
    include_nsfw: Annotated[bool, Field(strict=True)] = False,
) -> dict[str, Any]:
    """Search one bounded Civitai metadata page, using opaque cursor pagination.

    Unknown version safety requires inspection. Ratings may be null. This read
    neither downloads nor certifies installation, downloadability or image quality.
    """
    tool = 'civitai_search'
    params = {'limit': limit, 'include_nsfw': str(include_nsfw).lower()}
    for key, value in {'query':query, 'resource_type':resource_type, 'base_model':base_model, 'cursor':cursor}.items():
        if value is not None: params[key] = value
    try:
        return _result(tool, _get_client().get('civitai/search', params=params))
    except Exception as exc:
        return _error(tool, exc)


def civitai_inspect(
    version_id: Annotated[int, Field(strict=True, gt=0)],
    include_nsfw: Annotated[bool, Field(strict=True)] = False,
) -> dict[str, Any]:
    """Inspect an exact Civitai version's public files and creator metadata.

    Returns a canonical source_url for civitai_resource_acquire, without starting
    acquisition. Unknown/mature safety requires explicit opt-in; provider blocks
    always apply. Unsupported base families have no matching workflow.
    """
    tool = 'civitai_inspect'
    try:
        return _result(tool, _get_client().get('civitai/inspect', params={
            'version_id': version_id, 'include_nsfw': str(include_nsfw).lower()}))
    except Exception as exc:
        return _error(tool, exc)


def civitai_source_info(source: str) -> dict[str, Any]:
    """Preview a Civitai image's generation parameters and local availability.

    source: a civitai.com/images/<id> URL or a bare image ID. Returns the
    original prompt/negative prompt/sampling settings, the resources it used,
    and a local plan (which checkpoint/LoRAs are available locally, what would
    be substituted, what could be downloaded). Read-only: inspect the parameters, acquire needed resources,
    then submit the selected image parameters through generate.
    """
    tool = "civitai_source_info"
    try:
        return _result(tool, _get_client().get("civitai/source-info", params={"locator": source}))
    except Exception as exc:
        return _error(tool, exc)


def civitai_generate_like(
    source: str,
    prompt: str | None = None,
    negative_prompt: str | None = None,
    batch_size: int | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    width: int | None = None,
    height: int | None = None,
    checkpoint: str | None = None,
    download_missing: bool = True,
    execution_target: Literal["local", "worker"] = "local",
) -> dict[str, Any]:
    """Generate images based on a Civitai image's recipe, with your own prompt.

    source: civitai.com/images/<id> URL or bare image ID. prompt replaces the
    original positive prompt (omit it to reuse the original); sampler, steps,
    cfg, size, and negative prompt follow the source unless overridden. Missing
    models are downloaded automatically by default (status="acquiring_resources"
    with next_step instructions); pass download_missing=false to substitute the
    closest local model immediately. Generates a batch (default 4) because the
    source image is usually one hand-picked result out of many seeds — expect
    to pick a favourite and iterate. Returns job_id; poll job_status.
    """
    tool = "civitai_generate_like"
    body: dict[str, Any] = {
        "locator": source,
        "download_missing": download_missing,
        "execution_target": execution_target,
    }
    optional = {
        "prompt": prompt,
        "negative_prompt": negative_prompt,
        "batch_size": batch_size,
        "seed": seed,
        "steps": steps,
        "cfg": cfg,
        "width": width,
        "height": height,
        "checkpoint": checkpoint,
    }
    body.update({key: value for key, value in optional.items() if value is not None})
    try:
        return _result(tool, _get_client().post("civitai/generate-like", json=body))
    except Exception as exc:
        return _error(tool, exc)


def civitai_resource_acquire(source: str, idempotency_key: Annotated[str | None, Field(strict=True, min_length=1, max_length=128, pattern=r'^[A-Za-z0-9._:-]+$')] = None) -> dict[str, Any]:
    """Download a Civitai model/LoRA to the local model library (external disk).

    source: a civitai.com/models/<id> URL (optionally with modelVersionId), a
    bare model ID, or a model-version ID. The download runs in the background
    and is verified against the published SHA-256; virus-scan failures are
    refused. Incomplete license metadata is recorded as a warning, not a
    blocker. Files are routed to the right ComfyUI directory automatically;
    Anima split packages (diffusion / _txt text encoder / VAE published as one
    "checkpoint") are downloaded as a whole set in one call, each file to its
    own directory. Returns a durable dl_ job_id for wait_for_job plus unchanged
    integer acquisition/resource IDs. An optional key binds one operation;
    replaying that key never starts another body, including after completion.
    """
    tool = "civitai_resource_acquire"
    try:
        body = {"locator": source}
        if idempotency_key is not None:
            body['idempotency_key'] = idempotency_key
        return _result(tool, _get_client().post("civitai/resources/acquire", json=body))
    except Exception as exc:
        return _error(tool, exc)


def civitai_resource_status(acquisition_id: int | None = None, limit: int = 10) -> dict[str, Any]:
    """Check Civitai download progress, or list recent local resources.

    With acquisition_id: that resource's status (downloading with percent /
    installed / failed). Without it: the most recent resources. A resource with
    status=installed is ready for generation.
    """
    tool = "civitai_resource_status"
    params: dict[str, Any] = {"limit": limit}
    if acquisition_id is not None:
        params["acquisition_id"] = acquisition_id
    try:
        return _result(tool, _get_client().get("civitai/resources/status", params=params))
    except Exception as exc:
        return _error(tool, exc)
