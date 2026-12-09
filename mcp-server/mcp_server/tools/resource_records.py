"""Thin reads of the Backend's authoritative registered resource catalog."""
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, StringConstraints

from mcp_server.client import get_backend_client
from mcp_server.tools.responses import backend_error_payload


TextFilter = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
HashFilter = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r'^[0-9a-fA-F]{64}$')]
FamilyFilter = Annotated[Literal['sdxl'], BeforeValidator(lambda value: value.strip() if isinstance(value, str) else value)]


def resource_records(
    resource_id: Annotated[int, Field(strict=True, gt=0)] | None = None,
    limit: Annotated[int, Field(strict=True, ge=1, le=100)] | None = None,
    offset: Annotated[int, Field(strict=True, ge=0)] | None = None,
    resource_type: TextFilter | None = None,
    provider: TextFilter | None = None,
    base_model: TextFilter | None = None,
    model_family: FamilyFilter | None = None,
    status: TextFilter | None = None,
    sha256: HashFilter | None = None,
    resource_name: TextFilter | None = None,
) -> dict[str, Any]:
    """List/filter registered Backend rows, or read one exact resource_id.

    List defaults: limit=25, offset=0, exact combined filters. To find a named
    trained LoRA, use resource_name with provider="local_training" and
    resource_type="lora". Match the training job's resource ID if several rows
    share the name. Detail forbids filters and paging. Results show stored
    metadata and verification evidence. For Civitai rows, pass the returned
    source_url to civitai_resource_acquire, then wait_for_job, to verify or reuse
    local bytes.
    """
    selectors = {key: value for key, value in {
        'limit': limit, 'offset': offset, 'resource_type': resource_type,
        'provider': provider, 'base_model': base_model, 'model_family': model_family,
        'status': status, 'sha256': sha256, 'resource_name': resource_name,
    }.items() if value is not None}
    if resource_id is not None and selectors:
        return {'ok': False, 'error': {
            'code': 'request_validation_failed',
            'message': 'Resource detail cannot be combined with list selectors.',
            'hint': 'Use resource_id alone, or omit it to list/filter registered resources.',
            'details': {'fields': sorted(selectors)},
        }}
    try:
        client = get_backend_client()
        if resource_id is not None:
            payload = client.get(f'resources/{resource_id}')
        else:
            payload = client.get('resources', params={'limit': 25, 'offset': 0, **selectors})
        return {'ok': True, 'data': payload}
    except Exception as exc:
        return backend_error_payload('resource_records', exc)
