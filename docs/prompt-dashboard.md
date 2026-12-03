# Prompt dashboard

Reusable building blocks for prompts: prompt library fragments and combinations,
workflow templates and style presets. Phase 6 unifies them into one recipe.

## Status

- **Built:** Prompt Workbench (`/prompt-library/workbench`): browse, order and weight
  fragments, save combinations, manage categories, submit to a generation form.
- **Verified for real:** used in the UI during development; no recorded end-to-end
  generation from the Workbench.
- **Gaps:** a combination stores prompt text only (no template, models, LoRAs or
  sampler settings); little progress/error feedback on the page.

## Prompt library rules

Stored as versioned JSON in `prompt_library/`; every file has a `revision` that
increments on write; archived items stay on disk and can be restored.

- The ASCII comma is the only fragment boundary; one entry or combination item holds
  exactly one fragment. Text with commas is split deterministically when saved.
- Blank fragments are rejected everywhere.
- Generation submits exactly the composition shown in the Workbench.

Code: `backend/app/core/prompt_atomic.py`, `backend/app/api/prompt_library.py`,
`frontend/src/components/prompt-library/`.

## Workflow templates

`backend/workflows/<name>.json` is a ComfyUI API graph; `<name>.meta.json` describes
its form fields, capabilities and `model_family`, and drives forms and template
matching. A template matches when its capabilities are a superset of the request.
Templates are versioned, never edited in place, and store a reusable shape, not
one-off prompts. Before matching resources to a graph, read its loaders
([memory](memory/model-family-loader-compatibility.md)).

## Style presets

A preset is a recipe (prompts, template, models/LoRAs, defaults), optionally with
saved graphs per profile, under `style_presets/agent/`; human notes are in
`style_presets/human/`.

- Creating an existing ID returns 409 unless `overwrite=true`; missing referenced
  resources are reported but do not block creation.
- Saving a successful result stores the raw graph unchanged; its prompt text holds
  only the keywords the caller supplied.
- Compose vs replay, profile naming and reindexing:
  [memory](memory/style-preset-saved-graph-replay.md).
