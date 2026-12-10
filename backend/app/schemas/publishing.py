"""Request/response contracts for /api/publishing."""
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class PublishError(BaseModel):
    code: str
    message: str
    hint: str


class PublishErrorBody(BaseModel):
    error: PublishError


class SettingsOut(BaseModel):
    publish_time: str
    default_tier: str | None = None
    min_images: int
    max_images: int
    paused: bool


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    publish_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    default_tier: str | None = None
    min_images: int | None = None
    max_images: int | None = None
    paused: bool | None = None


class BatchOut(BaseModel):
    id: int
    name: str | None = None
    status: str
    queue_position: int | None = None
    tier: str | None = None
    tier_override: str | None = None
    recovery_attempt_id: int | None = None
    image_ids: list[int]
    post_url: str | None = None
    last_error_code: str | None = None
    last_error_hint: str | None = None


class NextRun(BaseModel):
    time: str
    batch_id: int | None = None


class StateOut(BaseModel):
    settings: SettingsOut
    pool: list[int]
    batches: list[BatchOut]
    next_run: NextRun


class ApprovalsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    batch_id: int | None = None
    new_batch_name: str | None = Field(default=None, min_length=1, max_length=256)
    image_ids: list[int]
    via: str = Field(min_length=1, max_length=32)


class ApprovalsOut(BaseModel):
    image_ids: list[int]
    batch: BatchOut | None = None


class BatchCreate(BaseModel):
    name: str | None = None
    image_ids: list[int] = Field(default_factory=list)


class BatchPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    tier_override: str | None = None


class ImageIdsIn(BaseModel):
    image_ids: list[int]


class BatchImagesIn(ImageIdsIn):
    expected_image_ids: list[int] | None = None
    expected_sources: dict[int, int | None] | None = None


class RetryIn(BaseModel):
    expected_attempt_id: int | None = Field(default=None, strict=True)


class ResolveIn(RetryIn):
    published_at: datetime | None = None
    published: bool
    post_url: str | None = None


class QueueIn(BaseModel):
    batch_ids: list[int]


class ClaimOut(BaseModel):
    attempt_id: int
    batch_id: int
    title: str
    tier: str
    files: list[str]
    publish_before: datetime


class ReportIn(BaseModel):
    published_at: datetime | None = None
    outcome: str
    post_url: str | None = None
    error_code: str | None = None
    draft_url: str | None = None


class JobImageOut(BaseModel):
    image_id: int
    gallery_path: str
    publish_state: dict


class NotificationOut(BaseModel):
    claimed_tier: str | None = None
    published_at: datetime | None = None
    resolved_published: bool | None = None
    error_hint: str | None = None
    attempt_id: int
    batch_id: int | None = None
    outcome: str | None = None
    error_code: str | None = None
    post_url: str | None = None
    draft_url: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
