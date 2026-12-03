"""Closed public registration contracts; no provider or caller evidence input."""
import os
from typing import Annotated, Literal
from pydantic import BaseModel, ConfigDict, Field, StrictBool, StrictStr, field_validator


class RegistrationRequest(BaseModel):
    model_config = ConfigDict(extra='forbid')
    resource_type: Literal['checkpoint', 'lora']
    local_path: Annotated[StrictStr, Field(min_length=1, max_length=1024)]
    idempotency_key: Annotated[StrictStr, Field(min_length=1, max_length=128, pattern=r'^[A-Za-z0-9._:-]+$')]
    include_nsfw: StrictBool = False

    @field_validator('local_path')
    @classmethod
    def absolute_path(cls, value):
        if not os.path.isabs(value) or any(ord(c) < 32 or ord(c) == 127 for c in value):
            raise ValueError('absolute local path required')
        return value


RegistrationCode = Literal['invalid_resource_registration', 'resource_registration_unavailable',
    'resource_registration_changed', 'resource_registration_size_limit', 'resource_registration_timeout',
    'resource_registration_not_found', 'resource_registration_provider_failed', 'resource_registration_metadata_invalid',
    'resource_registration_restricted', 'resource_registration_identity_conflict', 'resource_registration_idempotency_conflict',
    'resource_registration_active', 'resource_registration_busy', 'resource_registration_owner_unavailable',
    'resource_registration_interrupted', 'resource_registration_failed', 'resource_registration_job_not_found']


class RegistrationError(BaseModel):
    model_config = ConfigDict(extra='forbid')
    code: RegistrationCode
    message: str
    hint: str
    job_id: Annotated[str, Field(pattern=r'^(?:reg|dl)_[0-9a-f]{32}$')] | None = None


class RegistrationSnapshot(BaseModel):
    model_config = ConfigDict(extra='forbid')
    job_id: Annotated[str, Field(pattern=r'^reg_[0-9a-f]{32}$')]
    job_domain: Literal['resource_registration'] = 'resource_registration'
    status: Literal['queued', 'running', 'completed', 'failed', 'interrupted']
    resource_id: Annotated[int, Field(strict=True, gt=0)] | None
    stage: Literal['queued', 'hashing', 'lookup', 'publication', 'completed', 'failed', 'interrupted']
    hashed_bytes: Annotated[int, Field(strict=True, ge=0)]
    total_bytes: Annotated[int, Field(strict=True, ge=0)]
    created_at: str
    started_at: str | None
    updated_at: str
    finished_at: str | None
    error: RegistrationError | None
