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

## Saved recipe drafts

Recipe documents are UTF-8 JSON with LF endings under the Backend checkout's
`prompt_library/recipes/`. The [Windows setup](setup.md#windows-local-deployment)
describes checkout permissions and the deployment data to retain.

| Operation | API |
| --- | --- |
| List recipe summaries | `GET /api/recipes` |
| Read a document and its ETag | `GET /api/recipes/{id}` |
| Save a draft document | `POST /api/recipes` |
| Update a draft or change archive state | `PUT /api/recipes/{id}` |
| Render a frozen draft | `POST /api/recipes/{id}/compose` |

A draft includes `kind: "draft"`, its ID and title, and positive and negative
fragment snapshots. The Backend stores the rendered prompts in fragment order,
breaking ties by array position. Library edits leave previously saved text and
weights intact. A flagged migrated variable template accepts an optional
`variables` map on compose. Substitution uses the original positive template and
returns both effective prompts and the available variable names.

Send the saved `ETag` exactly as returned in `If-Match` and include both
`document` and `expected_revision` in the PUT body. A conflict
(`recipe_revision_conflict`) means reload the current document before applying
the edit. A duplicate create returns `recipe_id_conflict`. To archive or restore,
set `archived` on the document and use the same update. Archived documents remain
readable. This foundation exposes draft editing through the API. Image and preset
documents support archive updates.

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
  [style presets](../style_presets/README.md).

### Image recipe saves and submission

A ready image recipe uses a text-to-image template declared in generation
forms, ordered prompt snapshots, explicit sampler and latent settings, and exact
registered resource IDs. Image create and update verify the selected files
against their registered SHA-256 and persist ordered pins. To change the
bound IDs or accept a replacement digest, send the complete image with
the current revision and ETag and set the PUT body's rebind_resources field
to true. Fixed seeds are ASCII decimal strings up to 9223372036854775807.

POST /api/recipes/generate accepts either a saved recipe_id or the draft image
fields. It returns a job ID for the usual status route. Submission uses current
verification or cached digest evidence and does not read model bytes. If a
file is unmeasured, open and save the recipe in the Workbench. If a pinned file
is missing or changed, restore the exact file or explicitly rebind it.
