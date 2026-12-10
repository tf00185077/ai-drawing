"""Civitai discovery and resource acquisition adapters."""
from __future__ import annotations

from typing import Annotated, Any, Literal
from pydantic import Field, StringConstraints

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


def civitai_resource_acquire(source: str, idempotency_key: Annotated[str | None, Field(strict=True, min_length=1, max_length=128, pattern=r'^[A-Za-z0-9._:-]+$')] = None, allow_unsupported_family: Annotated[bool, Field(strict=True)] = False) -> dict[str, Any]:
    """Download a Civitai model/LoRA to the local model library (external disk).

    source: a civitai.com/models/<id> URL (optionally with modelVersionId), a
    bare model ID, or a model-version ID. civitai.red links are accepted too.
    A civitai.com/images/<id> page acquires every resource that image lists and
    returns source_kind="image" with one item per model version (its own job_id,
    status already_installed/downloading/installed, or an error), so only
    missing resources download. The download runs in the background
    and is verified against the published SHA-256; virus-scan failures are
    refused. Incomplete license metadata is recorded as a warning, not a
    blocker. Files are routed to the right ComfyUI directory automatically;
    Anima split packages (diffusion / _txt text encoder / VAE published as one
    "checkpoint") are downloaded as a whole set in one call, each file to its
    own directory. Returns a durable dl_ job_id for wait_for_job plus unchanged
    integer acquisition/resource IDs. An optional key binds one operation;
    replaying that key never starts another body, including after completion.
    A resource whose base family has no workflow is refused with
    civitai_family_unsupported (details.resources) before anything downloads;
    set allow_unsupported_family=true only after the owner consented. An image
    page returns generation_data (prompt, negative_prompt, positive_atoms,
    negative_atoms, seed, sampler_name, scheduler, steps, cfg, width, height,
    unapplied) and generation_data_status (published or not_published).
    """
    tool = "civitai_resource_acquire"
    try:
        body = {"locator": source}
        if idempotency_key is not None:
            body['idempotency_key'] = idempotency_key
        if allow_unsupported_family:
            body['allow_unsupported_family'] = True
        return _result(tool, _get_client().post("civitai/resources/acquire", json=body))
    except Exception as exc:
        return _error(tool, exc)
