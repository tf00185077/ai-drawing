# Prompt Workbench

Open `/prompt-library/workbench` to edit ordered positive and negative
fragments, choose a supported image workflow, bind installed resources by
ID, and generate. The Workbench follows the job and links its canonical
Gallery PNG. A compatible original can be saved as another recipe using
the settings the Backend recorded at generation time.

In the recipe editor, choose 1 to 8 images per run with a random seed. Workbench sends the editor
draft with `count`, and each image gets its own seed and canonical Gallery PNG
under one job ID. Pick any result to save it as a recipe. A fixed seed always
generates one image in the editor. The Backend rejects `count` above 1 with `recipe_invalid` for a fixed-seed draft.

[Series generation](series-generator.md) accepts up to 100 images across one or
more prompts. It starts with random seeds even for a fixed-seed style.
Select a saved style and enter a subject to generate without a catalog entry.
Each series can override sampling settings and dimensions without saving the recipe.

## Prompt Library

The configured Prompt Library holds categories and entries in versioned
JSON. The ASCII comma is the fragment boundary. An entry holds one
nonblank atom. Recipes keep their own snapshots of text, weights and
order. Library edits leave saved snapshots intact. Refresh an entry
explicitly to replace its snapshot in the editor. The ordinary-write guard
and `GET /api/prompt-library/migration-status` retain finalized
comma-atomic enforcement. The legacy combination JSON remains historical
source material.

The same tag can appear in both libraries. For literal text, Workbench
uses the Chinese label from the matching prompt side. If that side has no
match, it uses a unique match from the other side. Archived entries are
ignored and ambiguous matches keep the custom text label.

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
| Permanently delete an archived recipe | `DELETE /api/recipes/{id}` |
| Compose a draft or image recipe | `POST /api/recipes/{id}/compose` |
| Generate a saved image recipe, editor draft or shared style draw | `POST /api/recipes/generate` |
| Build an editable ComfyUI workflow from the current editor draft | `POST /api/recipes/workflow-clipboard` |
| Save a successful result | `POST /api/recipes/from-artifact` |

Send the returned strong `ETag` in `If-Match` and include `document` and
`expected_revision` in the update. Reload the current document after
`recipe_revision_conflict`. Choose a different ID after `recipe_id_conflict`.
Archived documents remain readable. Delete removes the file of an archived
recipe only, with its current ETag in `If-Match`, and frees the ID; an active
recipe returns `recipe_not_archived`. The Workbench shows a permanent delete
button for a loaded archived recipe and asks for confirmation first. The next
recipe export carries the removal into Git. A flagged migrated variable
template accepts a `variables` map on compose and returns the available
variable names. Compose preserves the original template substitution behavior.

## Image generation

Templates declared in `backend/workflows/<name>.meta.json` expose their
supported recipe fields and ordered LoRA controls. A ready image recipe
stores the exact model IDs, their verified hashes, ordered prompt snapshots,
explicit sampler settings and dimensions. Fixed seeds are ASCII decimal
strings up to `9223372036854775807`. Insert a trigger into the visible
prompt when needed.

For Krea 2 Turbo, choose `krea2_turbo` for the base alone or
`gen_txt2img_krea2_turbo_lora_model_only` with one or more Krea 2 LoRAs.
The base selector uses diffusion-model records, and each LoRA uses model
strength. The local ComfyUI needs native Krea 2 support,
`qwen3vl_4b_fp8_scaled.safetensors` in text encoders, and
`qwen_image_vae.safetensors` in VAEs. The workflows default to eight Euler
steps, Simple scheduling, and CFG 1.

Image create and update verify the model files and pin their hashes.
Send `rebind_resources: true` with a complete image recipe and its current
revision and ETag to change an existing binding. Submission uses current
verification or cached digest evidence. For an unmeasured file, open and
save the recipe. For a mismatched file, restore the recorded file or
explicitly rebind the recipe.

### Copy to ComfyUI

In the Windows-local Workbench, complete the image generation settings and
click **Copy Workflow**. The clipboard receives editable nodes and connections
with the current prompts, local model names, ordered LoRAs and strengths, and
sampling settings. It includes unsaved editor changes. In ComfyUI, open a
blank workflow, focus the canvas, and press Ctrl+V. ComfyUI resolves the model
files from its local library. Copying leaves the recipe and generation queue
unchanged. Fixed seeds above `9007199254740991` need a smaller value for copying
so ComfyUI can represent them exactly.

### Shared image styles

In Workbench, opt in to sharing when creating or editing an image recipe,
including from a compatible result. Sharing makes the recipe available to
users permitted to run Discord `/draw` in the configured guild. Use the
shared-style filter and refresh the recipe list to see new saves. An agent can
save the same kind of recipe with `recipe_save(shared_style=true)` through MCP.

To derive a new style from an existing one, load it, edit the prompt or
settings, enter a new recipe ID and choose **另存為新風格預設**. The copy keeps
sharing on and carries forward the [character designation](#keep-and-replace-parts)
for the remaining positive fragments.

Discord reads ready shared styles from `GET /api/recipes?shared_styles=true`
on each invocation. A shared style must be unarchived and have compatible,
visible resources with verified pins. Workbench can request
`include_style_readiness=true` and show the reason and recovery hint for an
unavailable shared recipe. Unsharing or archiving a recipe remains possible
when a resource is missing, with the current revision and ETag.

Discord loads the saved prompt and size and applies edits to that draw. It
submits the chosen revision, prompt text, size and count as `draw_overrides`.
A revision conflict directs the user to reopen `/draw`. Each completed image
has its own random seed and canonical Gallery PNG under the same job ID. Use
`/result` with that ID to retrieve the job. Ordinary MCP generation from a
saved recipe still uses its saved seed policy and generates one image.

### Keep and replace parts

An image recipe can designate positive fragments for character replacement.
Every other fragment stays in place, including quality tags, style and
LoRA triggers. Generate a saved recipe
with `{"recipe_id": ..., "character": "1boy, (silver hair:1.1)"}` to reuse it
for another character. The Backend removes the replaceable fragments, splits
`character` into comma-free atoms and inserts them as literal fragments at
the first removed position. Seed, settings, resources and kept fragments
stay unchanged, and the stored recipe gets no new revision. The generated
artifact's source lists the inserted atoms as its replaceable part, so a
recipe saved from it keeps the split.

Older recipes use `replaceable_snapshots`. Every occurrence of each listed
snapshot is replaceable. An update omitting this field retains only the
snapshots still present in the edited positive fragments.

[Series results](series-generator.md) use `replaceable_positions`, a list of
zero-based indices in positive prompt render order, with ties kept in file
order. Only the subject occurrences are marked, including when the series
appended a subject to a style with no designation. The same words elsewhere
stay intact. An ordinary swap keeps the action and outfit. Starting another
series adds the new entry directly after the new subject and keeps the prior
entry too.

Workbench labels the occurrences that will be replaced. Edit or move their cards to
keep the designation, or remove a card to drop that occurrence. Copies and
draft generations carry the updated positions. API clients editing a
position-marked positive lane must send the new positions, including an
empty list to remove the last mark. Discord text overrides do not carry
occurrence information, so a changed positive prompt drops the designation
on that result. The saved style remains unchanged.

If no designated fragments remain, generation with `character` fails with
`recipe_has_no_replaceable_part`. A blank `character` is invalid.

See the [MCP contract](mcp.md) for generation by saved ID.
