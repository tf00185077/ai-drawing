# Phase 6 foundation implementation tasks

> Use superpowers:subagent-driven-development. Read the
> [approved design](../../roadmap/PHASE-6.md) and the
> [Windows First check](../p6-00-windows-first-check/task.md).

**Goal.** Give the Workbench a durable editable draft and show which
generation controls the five compatible templates support.

**Architecture.** The Backend owns file identity, revision checks and
rendering. Recipe form data comes from explicit manifests read against the
same graphs the exact-ID resolver uses.

## Constraints

Keep the Windows RTX 4070 Ti stack, local generation and the external Prompt
Library for categories and entries. New recipes live in the checkout.
Phase 6's follow-on tasks add pinned image saves, admission and recording,
then the Workbench and MCP intent. Migration and retirement are applied together
after conversion and human review. These two foundation tasks can run in
parallel and keep the live legacy paths working.

The cutover runs the managed Windows Backend from an NTFS Git checkout
after the required human diff review. The canonical checkout on E: uses
exFAT, which cannot grant a service SID scoped write permissions.
`config._PROJECT_ROOT` is derived from the imported module. Changing only
cwd would leave recipes in Program Files. Preserve service identity, port,
external state, DB and digest-cache settings. Grant the Backend service SID
read/execute on the checkout source and write access scoped to
`prompt_library/recipes/`. The current service stays on its existing release
through these two tasks. If the checkout cannot fulfill service writes, fix
the deployment ACL/binding at cutover and confirm a real save in that checkout.
The approved design fixes recipe storage at the checkout and keeps the
external library root for entries and categories.

## p6-01 — Saved draft foundation

Files: `backend/app/{schemas,services,api}/prompt_recipes.py`, `app/main.py`,
`core/prompt_library_store.py`, `core/prompt_composer.py`, `.gitattributes`,
`.gitignore`, `docs/setup.md`, `docs/prompt-dashboard.md`.
Tests: `backend/tests/test_prompt_recipes.py`.

- [ ] Write business tests for ordered weighted frozen rendering where an
  original entry changes after save, and PUT conflict when a file edit keeps
  the same revision but changes bytes. Expect the API behavior to fail before
  implementation. Add one case for case-folded duplicate create and one
  legacy variable case comparing the old `portrait-detail` output with the
  new recipe compose. Override FastAPI `get_recipe_store` with a RecipeStore
  explicitly rooted in `tmp_path` under `TMPDIR` for every route test.
- [ ] Define closed `PromptDraft`, `ImageRecipe` and `MigratedPreset` using
  a `kind` discriminator (`draft`, `image`, `preset`). Common fields
  `schema_version=1`, `id`, `revision`, `title`, `archived`. Draft/image share
  ordered `positive`/`negative` and Backend-owned `positive_prompt`/
  `negative_prompt`. Draft preserves legacy source ID, stored renders and
  variable flag when present, plus a missing-settings action. Image contains
  `template`, `resource_selection`, ordered `resource_hashes`, `sampling`,
  optional `source_artifact_id`. Use strict decimal string for the fixed seed
  in `sampling`, with ASCII and range validation. Preset keeps legacy source
  ID and raw saved detail, plus the next action for editable generation.
- [ ] Implement `RecipeStore` with `list()`, `read(id)`,
  `create(document)`, `update(id,document,expected_revision,etag)`. Reuse
  `StoredDocument` and safe JSON store reads, confinement and atomic file
  replacement. Anchor the root at `config._PROJECT_ROOT / prompt_library /
  recipes` in production, independent of `PROMPT_LIBRARY_DIR`. Validate every
  path component and reject junctions/reparse points, including an existing
  recipe root. Run ID collision and freshness checks under a shared store
  lock reserved for this directory. Check NFC and case-folded names even on
  case-sensitive hosts. Wrap `validate_combination_id` with Windows reserved
  filename and portable filename-length checks (including `.json` as a
  complete filename). Validate the entire prefixed migrated ID before writing,
  refusing a source which cannot be represented. The 18 inventoried IDs fit.
  Use the current bytes for the ETag and write UTF-8 LF. Scope attributes to
  recipe JSON and ignore only the recipe lock and same-directory temp files.
  Preserve any migrated revision at converter writes. API creates start at
  revision 1.
- [ ] Register `GET /api/recipes` summaries, `GET /api/recipes/{id}` document
  with ETag, `POST /api/recipes` document for draft create, and
  `PUT /api/recipes/{id}` body `{document, expected_revision}` and `If-Match`.
  Return the saved document and new quoted strong ETag. Require exactly one
  quoted strong digest in `If-Match`; missing or malformed headers, wildcard,
  and weak tags return `recipe_revision_conflict` and a reload hint. POST takes
  drafts only. PUT allows draft editing only within the same kind. An image or
  preset may toggle `archived` through the same PUT when other content matches
  the current validated document. Reject kind changes or other unsupported
  edits with `recipe_kind_unsupported` (409). Expose `recipe_id_conflict` (409), `recipe_revision_conflict` (409 with
  reload hint) and `recipe_not_found` (404). Use `recipe_invalid` (422)
  for unsafe/invalid documents and `recipe_store_unavailable` (503) with a
  checkout permission/retry hint for I/O, unstable reads or lock errors.
  Format errors without document contents or private filesystem paths.
- [ ] Add `POST /api/recipes/{id}/compose` for drafts with optional body
  `{variables: {name: string}}`. Extract the pure lane renderer from
  `prompt_composer.py` while preserving the old calling behavior. Sort recipes
  by `(fragment.order, original index)` and read their frozen text without
  resolving entries. For a flagged migrated template, `extract_variables`
  and `apply_variables` use the original stored positive render as the old
  endpoint does, including its spaces, replacement order and missing variable
  behavior. Keep the normal frozen negative render. Reject nonempty variables
  on other drafts with `recipe_invalid`. Return both effective prompt strings
  and the extracted variable names. Preset compose/replay follows in migration.
- [ ] Document the draft contract in `docs/prompt-dashboard.md`. Document
  checkout write access, the DB and files retained together, and stopping
  Backend writers before Git changes in `docs/setup.md`.
- [ ] Run the new business tests and the Windows Backend suite, compare with
  unchanged `main`, and run `git diff --check`. Exercise retained combination
  scan/compose on a copy of the external library using the two sample IDs
  `portrait-detail` and `niji基礎瑟瑟`. Commit this slice.

## p6-02 — Recipe template controls

Files: `backend/app/core/workflow_form.py`, `workflow_manifest.py`,
`backend/app/services/resource_generation.py`, the five admitted `.meta.json`
files, and `backend/workflows/README.md` or `docs/ARCHITECTURE.md`. Keep
existing `generation-forms` fields for current consumers.

- [ ] Add a focused business test on projecting the controls the exact
  resolver can apply, using Anima one-loader and SDXL zero-loader graphs.
  Assert the unsupported CLIP strength is absent for Anima, zero-loaders
  require an empty selection, and invalid field declarations are unavailable
  for recipe authoring.
- [ ] Add explicit `recipe_fields` manifest declarations for seed policy,
  sampler/scheduler, steps, CFG, denoise, width and height to `default`,
  `default_lora`, `anima`, `gen_txt2img_anima_lora_model_only` and
  `gen_txt2img_anima_lora_model_only_multi_lora`. Project nullable
  `recipe` on each existing form with `fields`, `min_loras`, `max_loras`,
  `lora_strength_fields` and `fixed_components`. Render fixed text encoder
  and VAE separately from editable resource choices. Serialize graph seed
  defaults in this projection as decimal strings. Batch is always one.
- [ ] Use a shared graph compatibility check with `_selected_graph` for
  loader capacity and applicable strengths. Validate each declared control
  against the corresponding sampler or latent input which binding can apply.
  Reuse graph defaults and live options, falling back to graph choices
  when live metadata is unavailable. A recipe projection requires an explicit
  manifest declaration and an admitted graph. Describe the declaration and
  controls in the matching workflow documentation.
- [ ] Run the focused test and the Windows Backend and MCP suites against
  the same unchanged-main baselines. Verify the legacy generation form fields
  and `list_resources` behavior. Run `git diff --check` and commit this slice.
