"""Public intent dispatchers over existing Backend adapters.

Mode-specific inputs are checked before dispatch; no automatic retry, fallback,
workflow rewriting or cross-call transaction is introduced here.
"""
from __future__ import annotations

import inspect
from typing import Any, Literal
from pydantic import StrictBool, StrictInt

from mcp_server.tools import generate as generation, gallery, prompt_library, comfyui, comfyui_nodes
from mcp_server.tools.responses import error_payload
from mcp_server.resource_selection import ResourceSelection
from mcp_server.release import direct_effect


def _invalid(message: str) -> dict[str, Any]:
    result = error_payload("intent", "request_validation_failed", message)
    result["error"]["hint"] = "Use the advertised mode/action and provide only its supported fields."
    return result


def generate(
    mode: Literal["template", "custom_workflow"] = "template",
    prompt: str = '1girl, solo',
    character: str | None = None,
    style: str | None = None,
    checkpoint: str | None = None,
    lora: str | None = None,
    template: str | None = None,
    negative_prompt: str | None = None,
    seed: int | None = None,
    steps: int | None = None,
    cfg: float | None = None,
    width: int | None = None,
    height: int | None = None,
    batch_size: int | None = None,
    sampler_name: str | None = None,
    scheduler: str | None = None,
    lora_strength: float | None = None,
    loras: list[dict] | None = None,
    denoise: float | None = None,
    diffusion_model: str | None = None,
    text_encoder: str | None = None,
    vae: str | None = None,
    use_workflow_defaults: bool | None = None,
    seed_mode: Literal['workflow_default', 'random', 'fixed'] | None = None,
    execution_target: Literal['local', 'worker'] = 'local',
    revision_context: dict | None = None,
    resource_selection: ResourceSelection | None = None,
    batch_seed_mode: Literal["shared", "independent"] | None = None,
    workflow: str = "",
    image: str | None = None,
    image_pose: str | None = None,
    mask: str | None = None,
) -> Any:
    """Submit an image once using a template or custom_workflow JSON string.

    Template mode supports revision_context and workflow-default/seed controls.
    resource_selection binds existing Backend checkpoint_id and ordered lists of
    loras resource_id entries to local single-image default/default_lora. Raw
    model selectors and character/style aliases cannot be mixed with it. Binding
    and application are Backend-owned. Public triggers and compatible supported
    recommendations apply by default; strict apply_trigger_words and
    apply_recommended_parameters controls accept false to disable each kind.
    Explicit non-null sampling overrides win; use_workflow_defaults suppresses
    resource parameter defaults independently of trigger control.
    Custom mode requires workflow; image/image_pose/mask are Gallery-relative
    inputs. Omitted overrides preserve graph defaults. Omitted loras preserves
    loaders; [] disables them. Poll job_status with the returned job_id before
    considering resubmission after a timeout. Worker failure never falls back
    to local automatically. Character/style resolution is preserved.
    """
    values = locals().copy()
    if resource_selection is not None:
        conflicts = (checkpoint, lora, loras, lora_strength, diffusion_model, text_encoder, vae, character, style, image, image_pose, mask)
        if (mode != "template" or execution_target != "local" or any(value is not None for value in conflicts)
                or workflow != "" or batch_seed_mode not in (None, "shared")
                or (batch_size is not None and batch_size != 1)):
            return generation.invalid_resource_selection()
    if resource_selection is not None:
        values['resource_selection'] = ResourceSelection.model_validate(resource_selection).model_dump(exclude_unset=True)
    if batch_seed_mode is None:
        values.pop("batch_seed_mode")
    fn = generation.generate_image if mode == "template" else generation.generate_image_custom_workflow
    allowed = set(inspect.signature(fn).parameters)
    unsupported = [key for key, value in values.items() if key not in allowed and key != "mode" and value is not None and not (key == "workflow" and value == "")]
    if unsupported:
        return _invalid(f"Fields unsupported in {mode} mode: {', '.join(sorted(unsupported))}")
    if mode == "custom_workflow" and not workflow:
        return _invalid("custom_workflow mode requires workflow")
    return fn(**{key: value for key, value in values.items() if key in allowed})


def gallery_get(image_id: StrictInt | None = None, artifact_id: StrictInt | None = None,
                include_content: StrictBool = False) -> Any:
    """Read image metadata/locators or a canonical artifact (including existing videos).

    include_content=true requires a positive canonical artifact_id and reads a
    bounded static PNG from configured host Gallery (2 MiB, 2048 per dimension).
    Supply exactly one selector. Image IDs and artifact IDs are different
    namespaces. Returned paths and URLs are preserved; host paths require
    access to the Backend filesystem. Use a canonical artifact ID for revision.
    """
    if (image_id is None) == (artifact_id is None):
        return _invalid("Provide exactly one of image_id or artifact_id")
    if include_content and (image_id is not None or type(artifact_id) is not int or artifact_id <= 0):
        return _invalid("Content requires one positive canonical artifact_id")
    if image_id is not None:
        return gallery.get_gallery_image(image_id)
    return gallery.get_gallery_artifact(artifact_id, include_content=include_content)


def prompt_write(
    action: Literal["save", "archive", "restore"],
    resource_type: Literal["category", "entry"],
    resource_id: str,
    payload: dict | None = None,
    expected_revision: int | None = None,
    expected_etag: str | None = None,
    polarity: str | None = None,
    category_id: str | None = None,
) -> Any:
    """Save, archive or restore a Prompt Library category or entry.

    Create uses revision 0. Update, archive and restore use the current
    revision and ETag. Conflicts are returned for the caller to resolve.
    """
    if action == "save":
        if payload is None:
            return _invalid("save requires payload")
        return prompt_library.prompt_library_save(resource_type, resource_id, payload, 0 if expected_revision is None else expected_revision, expected_etag, polarity, category_id)
    if payload is not None:
        return _invalid(f"{action} does not accept payload")
    if expected_revision is None or expected_etag is None:
        return _invalid(f"{action} requires current expected_revision and expected_etag")
    fn = prompt_library.prompt_library_archive if action == "archive" else prompt_library.prompt_library_restore
    return fn(resource_type, resource_id, expected_revision, expected_etag, polarity, category_id)


@direct_effect("comfy_admin", "comfy")
def comfyui_admin(
    action: Literal["restart", "free_memory", "install_node"],
    unload_models: bool = True,
    free_memory: bool = True,
    node_class_names: list[str] | None = None,
) -> Any:
    """Operate the configured local ComfyUI directly: restart, free VRAM or install
    a curated Manager node package. Install never restarts automatically.
    This does not target a worker; consult docs/OPERATING-POLICY.md for authority.
    """
    if action == "install_node":
        if not node_class_names:
            return _invalid("install_node requires node_class_names")
        return comfyui_nodes.comfyui_node_provision(node_class_names)
    if node_class_names is not None:
        return _invalid("node_class_names is supported only for install_node")
    if action == "restart":
        return comfyui_nodes.comfyui_restart()
    return comfyui.free_comfyui_memory(unload_models, free_memory)


def prompt_compose(
    positive: list[dict] | None = None,
    negative: list[dict] | None = None,
) -> Any:
    """Resolve and compose supplied positive and negative Prompt Library fragments."""
    return prompt_library.prompt_library_compose(positive, negative)
