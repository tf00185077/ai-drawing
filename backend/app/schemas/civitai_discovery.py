"""Finite public discovery contracts; no provider payload dictionaries."""
import re
from typing import Annotated, Literal

from pydantic import Field, field_validator

from app.schemas.resources import (TypedMetadata, PublicName, PublicDiagnostic,
    PublicLicenseSnapshot, ParameterKey, PublicRecommendation)

PositiveID = Annotated[int, Field(gt=0, strict=True)]


class SearchQuery(TypedMetadata):
    query: str | None = Field(default=None, min_length=1, max_length=200)
    resource_type: Literal['checkpoint', 'lora'] | None = None
    base_model: str | None = Field(default=None, min_length=1, max_length=200)
    limit: int = Field(default=10, ge=1, le=100)
    cursor: str | None = Field(default=None, max_length=512)
    include_nsfw: bool = False

    @field_validator('query', 'base_model', mode='before')
    @classmethod
    def trim_selector(cls, value):
        return value.strip() if isinstance(value, str) else value

    @field_validator('limit', mode='before')
    @classmethod
    def integer_query(cls, value):
        if type(value) is int: return value
        if isinstance(value, str) and re.fullmatch(r'[0-9]+', value): return int(value)
        raise ValueError('Expected an integer')

    @field_validator('include_nsfw', mode='before')
    @classmethod
    def boolean_query(cls, value):
        if type(value) is bool: return value
        if value in ('true', 'false'): return value == 'true'
        raise ValueError('Expected a boolean')


class InspectQuery(TypedMetadata):
    version_id: int = Field(gt=0)
    include_nsfw: bool = False

    _integer = field_validator('version_id', mode='before')(SearchQuery.integer_query.__func__)
    _boolean = field_validator('include_nsfw', mode='before')(SearchQuery.boolean_query.__func__)


class DiscoveryMetrics(TypedMetadata):
    scope: Literal['model', 'version']
    download_count: int | None = Field(default=None, ge=0, strict=True)
    rating: float | None = Field(default=None, ge=0, le=5)
    rating_count: int | None = Field(default=None, ge=0, strict=True)


class VersionSafety(TypedMetadata):
    state: Literal['safe', 'mature', 'unknown', 'restricted']
    nsfw_level: int | None = Field(ge=0)
    inspect_required: bool


class VersionSummary(TypedMetadata):
    version_id: PositiveID
    name: PublicName | None
    base_model: PublicName | None
    model_family: Literal['sdxl'] | None
    workflow_support: Literal['supported', 'unsupported']
    metrics: DiscoveryMetrics
    file_size_bytes: int | None = Field(ge=1)
    safety: VersionSafety


class SearchItem(TypedMetadata):
    model_id: PositiveID
    name: PublicName | None
    resource_type: PublicName | None
    nsfw: bool | None
    nsfw_level: int | None = Field(ge=0)
    metrics: DiscoveryMetrics
    license: PublicLicenseSnapshot
    versions: list[VersionSummary] = Field(max_length=10)
    versions_truncated: bool


class SearchResult(TypedMetadata):
    items: list[SearchItem] = Field(max_length=100)
    next_cursor: str | None = Field(max_length=512)
    items_truncated: bool


class DiscoveryFile(TypedMetadata):
    file_id: PositiveID | None
    name: PublicName | None
    format: PublicName | None
    size_bytes: int | None = Field(ge=1)
    sha256: str | None = Field(pattern=r'^[0-9a-f]{64}$')
    primary: bool | None
    recommended_parameters: dict[ParameterKey, PublicRecommendation]


class InspectResult(TypedMetadata):
    model_id: PositiveID
    version_id: PositiveID
    model_name: PublicName | None
    name: PublicName | None
    resource_type: PublicName | None
    source_url: str = Field(pattern=r'^https://civitai\.com/models/[1-9][0-9]*\?modelVersionId=[1-9][0-9]*$')
    base_model: PublicName | None
    model_family: Literal['sdxl'] | None
    workflow_support: Literal['supported', 'unsupported']
    availability: Literal['Public', 'EarlyAccess', 'Private', 'Archived', 'Unavailable', 'unknown']
    nsfw: bool | None
    nsfw_level: int | None = Field(ge=0)
    safety: VersionSafety
    metrics: DiscoveryMetrics
    files: list[DiscoveryFile] = Field(max_length=20)
    files_truncated: bool
    trigger_words: list[PublicName] = Field(max_length=32)
    recommended_parameters: dict[ParameterKey, PublicRecommendation]
    license: PublicLicenseSnapshot
    diagnostics: list[PublicDiagnostic] = Field(max_length=64)
