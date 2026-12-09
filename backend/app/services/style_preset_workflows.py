"""Load the exact saved graph referenced by a migrated preset."""


from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.core.style_presets import StylePreset, is_valid_preset_id


class StylePresetWorkflowError(ValueError):
    """Repairable domain error returned by workflow save/read/test routes."""

    def __init__(
        self,
        code: str,
        message: str,
        hint: str,
        *,
        status_code: int = 422,
    ) -> None:
        self.code = code
        self.message = message
        self.hint = hint
        self.status_code = status_code
        super().__init__(message)

    def detail(self) -> dict[str, str]:
        return {"code": self.code, "message": self.message, "hint": self.hint}


def _validated_node_keys(workflow: dict[str, Any]) -> dict[str, str | int]:
    if not isinstance(workflow, dict) or not workflow:
        raise StylePresetWorkflowError(
            "invalid_workflow_graph",
            "The recorded workflow is not a nonempty ComfyUI API graph.",
            "Check the saved ComfyUI API workflow sidecar.",
        )
    keys: dict[str, str | int] = {}
    for node_id, node in workflow.items():
        if (
            not isinstance(node, dict)
            or not isinstance(node.get("class_type"), str)
            or not isinstance(node.get("inputs"), dict)
        ):
            raise StylePresetWorkflowError(
                "invalid_workflow_graph",
                f"Workflow node {node_id!s} is not a valid ComfyUI API node.",
                "Check that saved nodes contain class_type and inputs.",
            )
        keys[str(node_id)] = node_id
    return keys


def validate_workflow_graph(workflow: object) -> dict[str, Any]:
    """Require the strict node-object shape persisted by ComfyUI's API."""
    if not isinstance(workflow, dict):
        raise StylePresetWorkflowError(
            "invalid_workflow_graph",
            "The saved workflow is not a JSON object.",
            "Check the saved ComfyUI API workflow sidecar.",
        )
    _validated_node_keys(workflow)
    return workflow


def _validated_target(preset: StylePreset, profile: str | None) -> tuple[str, str | None]:
    preset_id = preset.id
    if not is_valid_preset_id(preset.id):
        raise StylePresetWorkflowError(
            "preset_not_found",
            f"Style preset {preset_id} does not have a safe canonical id.",
            "Check the original preset ID in the migrated recipe.",
            status_code=404,
        )
    if profile is not None:
        if profile not in preset.profiles:
            raise StylePresetWorkflowError(
                "profile_not_found",
                f"Style preset {preset_id} has no profile {profile}.",
                f"Use one of: {preset.profile_names}.",
                status_code=404,
            )
        if not is_valid_preset_id(profile):
            raise StylePresetWorkflowError(
                "profile_not_found",
                f"Style preset profile {profile} cannot be used as a workflow filename.",
                "Use a profile with a slug-safe name.",
                status_code=404,
            )
    return preset.id, profile


def _preset_workflow_path(agent_dir: Path, preset: StylePreset, profile: str | None) -> Path:
    canonical_preset, canonical_profile = _validated_target(preset, profile)
    filename = (
        f"{canonical_profile}.api.json"
        if canonical_profile is not None
        else "__base__.api.json"
    )
    target = (
        agent_dir
        / "workflows"
        / canonical_preset
        / filename
    )
    workflows_root = (agent_dir / "workflows").resolve()
    try:
        target.resolve().relative_to(workflows_root)
    except ValueError as exc:
        raise StylePresetWorkflowError(
            "invalid_workflow_graph",
            "The derived workflow path escaped the preset workflow root.",
            "Check the preset and profile IDs in the migrated recipe.",
        ) from exc
    return target


def load_recipe_preset_workflow(agent_dir: Path, preset: StylePreset, profile: str | None) -> dict[str, Any]:
    """Read the graph referenced by a migrated preset without legacy detail lookup."""
    return _read_workflow(_preset_workflow_path(agent_dir, preset, profile), preset.id, profile)


def _read_workflow(target: Path, preset_id: str, profile: str | None) -> dict[str, Any]:
    if not target.is_file():
        raise StylePresetWorkflowError(
            "saved_workflow_not_found",
            f"No saved workflow exists for preset {preset_id} profile {profile or '__base__'}.",
            "Choose a preset profile with a saved graph sidecar.",
            status_code=404,
        )
    try:
        with target.open(encoding="utf-8") as stream:
            graph = json.load(stream)
        return validate_workflow_graph(graph)
    except StylePresetWorkflowError:
        raise
    except (OSError, TypeError, ValueError) as exc:
        raise StylePresetWorkflowError(
            "invalid_workflow_graph",
            f"Saved workflow {target.name} is not valid JSON.",
            "Restore the saved graph sidecar from Git.",
        ) from exc
