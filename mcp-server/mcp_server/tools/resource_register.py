"""Explicit selected-file registration and its closed safe job snapshot."""
import os
from typing import Annotated, Literal

import httpx
from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, StrictBool, StrictStr

from mcp_server.client import get_backend_client


def absolute(value):
    if not isinstance(value,str) or not os.path.isabs(value) or any(ord(c)<32 or ord(c)==127 for c in value):
        raise ValueError('absolute local path required')
    return value


LocalPath = Annotated[StrictStr, Field(min_length=1,max_length=1024), BeforeValidator(absolute)]
IdempotencyKey = Annotated[StrictStr, Field(min_length=1,max_length=128,pattern=r'^[A-Za-z0-9._:-]+$')]
Code = Literal['invalid_resource_registration', 'resource_registration_unavailable',
    'resource_registration_changed', 'resource_registration_size_limit', 'resource_registration_timeout',
    'resource_registration_not_found', 'resource_registration_provider_failed', 'resource_registration_metadata_invalid',
    'resource_registration_restricted', 'resource_registration_identity_conflict', 'resource_registration_idempotency_conflict',
    'resource_registration_active', 'resource_registration_busy', 'resource_registration_owner_unavailable',
    'resource_registration_interrupted', 'resource_registration_failed', 'resource_registration_job_not_found']


class SafeError(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    code: Code
    message: str
    hint: str
    job_id: Annotated[str,Field(pattern=r'^(?:reg|dl)_[0-9a-f]{32}$')] | None


class Snapshot(BaseModel):
    model_config=ConfigDict(extra='forbid',strict=True)
    job_id: Annotated[str,Field(pattern=r'^reg_[0-9a-f]{32}$')]
    job_domain: Literal['resource_registration']
    status: Literal['queued','running','completed','failed','interrupted']
    resource_id: Annotated[int,Field(gt=0)] | None
    stage: Literal['queued','hashing','lookup','publication','completed','failed','interrupted']
    hashed_bytes: Annotated[int,Field(ge=0)]
    total_bytes: Annotated[int,Field(ge=0)]
    created_at: str
    started_at: str | None
    updated_at: str
    finished_at: str | None
    error: SafeError | None


def failure(code='resource_registration_failed', job_id=None):
    return {'ok':False,'error':{'code':code,'message':'Resource registration could not finish safely.',
        'hint':f'Read the same job {job_id} before choosing a fresh idempotency key for an explicit new attempt.' if job_id else
               'Inspect the selected file and registration job before choosing an explicit new attempt.',
        'details':{'job_id':job_id} if job_id else {}}}


def snapshot(payload,job_id=None):
    value=Snapshot.model_validate(payload).model_dump()
    if ((job_id is not None and value['job_id'] != job_id)
        or value['hashed_bytes']>value['total_bytes']
        or (value['status']=='completed' and (value['resource_id'] is None or value['error'] is not None))):
        raise ValueError('invalid registration status')
    if value['error']:
        fixed=failure(value['error']['code'],value['job_id'])['error']
        value['error']={k:fixed[k] for k in ('code','message','hint')}
        value['error']['job_id']=value['job_id']
    return value


def resource_register(resource_type: Literal['checkpoint','lora'],local_path: LocalPath,
                      idempotency_key: IdempotencyKey,include_nsfw: StrictBool=False) -> dict:
    """Register one already-present safetensors file by background full SHA-256.

    Required key binds this selection/file identity; preserve reg_ job_id and use
    wait_for_job. A timeout never starts a retry. Reads do not register models.
    No model is downloaded, moved or rewritten; one worker per Backend.
    """
    try:
        value=get_backend_client().post('resources/register',json={'resource_type':resource_type,
            'local_path':local_path,'idempotency_key':idempotency_key,'include_nsfw':include_nsfw})
        return {'ok':True,'data':snapshot(value)}
    except httpx.HTTPStatusError as exc:
        try:
            detail=SafeError.model_validate(exc.response.json()['detail'])
            return failure(detail.code,detail.job_id)
        except (ValueError,KeyError,TypeError): return failure()
    except Exception: return failure()
