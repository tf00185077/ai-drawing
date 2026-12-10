# Prompt Workbench

Open `/prompt-library/workbench` to edit ordered positive and negative
fragments, choose a supported image workflow, bind installed resources by
ID, and generate. The Workbench follows the job and links its canonical
Gallery PNG. A compatible original can be saved as another recipe using
the settings the Backend recorded at generation time.

## Prompt Library

The configured Prompt Library holds categories and entries in versioned
JSON. The ASCII comma is the fragment boundary. An entry holds one
nonblank atom. Recipes keep their own snapshots of text, weights and
order. Library edits leave saved snapshots intact. Refresh an entry
explicitly to replace its snapshot in the editor. The ordinary-write guard
and `GET /api/prompt-library/migration-status` retain finalized
comma-atomic enforcement. The legacy combination JSON remains historical
source material.

## Recipe documents

The Backend stores each recipe as UTF-8 JSON with LF endings in its Git
checkout under `prompt_library/recipes/`. The [Windows setup](setup.md#windows-local-deployment)
describes checkout permissions and the data to retain.

| Operation | API |
| --- | --- |
| List recipes | `GET /api/recipes` |
| Read a recipe and its ETag | `GET /api/recipes/{id}` |
| Save a draft or image recipe | `POST /api/recipes` |
| Update, archive or restore | `PUT /api/recipes/{id}` |
| Compose a draft, image or migrated preset | `POST /api/recipes/{id}/compose` |
| Replay a migrated preset's saved graph | `POST /api/recipes/{id}/replay` |
| Generate a saved image recipe or editor draft | `POST /api/recipes/generate` |
| Save a successful result | `POST /api/recipes/from-artifact` |

Send the returned strong `ETag` in `If-Match` and include `document` and
`expected_revision` in the update. Reload the current document after
`recipe_revision_conflict`. Choose a different ID after `recipe_id_conflict`.
Archived documents remain readable. A flagged migrated variable template
accepts a `variables` map on compose and returns the available variable
names. Compose preserves the original template substitution behavior.

## Image generation

Templates declared in `backend/workflows/<name>.meta.json` expose their
supported recipe fields and ordered LoRA controls. A ready image recipe
stores the exact model IDs, their verified hashes, ordered prompt snapshots,
explicit sampler settings and dimensions. Fixed seeds are ASCII decimal
strings up to `9223372036854775807`. Insert a trigger into the visible
prompt when needed.

Image create and update verify the model files and pin their hashes.
Send `rebind_resources: true` with a complete image recipe and its current
revision and ETag to change an existing binding. Submission uses current
verification or cached digest evidence. For an unmeasured file, open and
save the recipe. For a mismatched file, restore the recorded file or
explicitly rebind the recipe.

### Keep and replace parts

An image recipe may list `replaceable_snapshots`: the exact positive
fragment snapshots that form its character part. Every other fragment is
the kept part (quality tags, style, LoRA triggers). Generate a saved recipe
with `{"recipe_id": ..., "character": "1boy, (silver hair:1.1)"}` to reuse it
for another character. The Backend removes the replaceable fragments, splits
`character` into comma-free atoms and inserts them as literal fragments at
the first removed position. Seed, settings, resources and kept fragments
stay unchanged, and the stored recipe gets no new revision. The generated
artifact's source lists the inserted atoms as its replaceable part, so a
recipe saved from it keeps the split.

An update whose document omits `replaceable_snapshots`, as Workbench saves
do, keeps the stored list, limited to snapshots still present in the new
positive fragments. When none remain, or the recipe never had a list,
generation with `character` fails with `recipe_has_no_replaceable_part`
instead of appending the character. A blank `character` is invalid.

See the [MCP contract](mcp.md) for generation by saved ID and the
[style preset notes](../style_presets/README.md) for compose and replay.
