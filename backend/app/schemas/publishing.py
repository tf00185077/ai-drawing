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
    min_images: int | None = Field(default=None, ge=1)
    max_images: int | None = Field(default=None, ge=1)
    paused: bool | None = None


class BatchOut(BaseModel):
    id: int
    name: str | None = None
    status: str
    queue_position: int | None = None
    tier: str | None = None
    image_ids: list[int]
    post_url: str | None = None
    last_error_code: str | None = None


class NextRun(BaseModel):
    time: str
    batch_id: int | None = None


class StateOut(BaseModel):
    settings: SettingsOut
    pool: list[int]
    batches: list[BatchOut]
    next_run: NextRun


class ApprovalsIn(BaseModel):
    image_ids: list[int]
    via: str = Field(min_length=1, max_length=32)


class ApprovalsOut(BaseModel):
    image_ids: list[int]


class BatchCreate(BaseModel):
    name: str | None = None
    image_ids: list[int] = Field(default_factory=list)


class BatchPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    tier_override: str | None = None


class ImageIdsIn(BaseModel):
    image_ids: list[int]


class ResolveIn(BaseModel):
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


class ReportIn(BaseModel):
    outcome: str
    post_url: str | None = None
    error_code: str | None = None
    draft_url: str | None = None


class JobImageOut(BaseModel):
    image_id: int
    gallery_path: str
    publish_state: dict


class NotificationOut(BaseModel):
    attempt_id: int
    batch_id: int | None = None
    outcome: str | None = None
    error_code: str | None = None
    post_url: str | None = None
    draft_url: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
