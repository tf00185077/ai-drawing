"""Status and guard markers for the comma-atomic Prompt Library."""

from __future__ import annotations

from typing import Literal

from app.core.prompt_library_models import StrictModel


MigrationState = Literal[
    "required",
    "applying",
    "incomplete",
    "validating",
    "rolled_back_required",
]


class CommaAtomicMigrationStatus(StrictModel):
    state: MigrationState | Literal["finalized"]
    marker_present: bool
    comma_atomic_ready: bool
    atomic_enforcement_active: bool
    run_id: str | None = None
    data_validated: bool = False


class CommaAtomicMarker(StrictModel):
    schema_version: Literal[1] = 1
    state: MigrationState
    run_id: str | None = None
    plan_hash: str | None = None
    data_validated: bool = False
    atomic_enforcement_active: bool = False
