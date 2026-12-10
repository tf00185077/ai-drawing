# Phase 6 — Prompt Recipe Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or
> superpowers:executing-plans when the implementation task specs are ready.

**Role and goal.** Add-on. Let CTY build, test and save an image recipe in
the Prompt Workbench and let an agent generate from the same recipe ID.

**Architecture.** The Backend owns recipes and uses its existing resource
resolver, generation queue and Gallery. The Workbench edits the same recipe
that MCP submits. Legacy combinations and presets migrate to one Git-tracked
JSON collection. A saved graph remains the source for verbatim replay.

**Stack.** Python 3.11, FastAPI, Pydantic, SQLAlchemy/SQLite, React/Vite and
the registered Python MCP server on Windows-local ComfyUI.

**Spec.** [Roadmap scope and exit](ROADMAP.md#phase-6--prompt-combination-dashboard)
and [owner-approved direction](../../plans/PHASE-6.req.md).

**Depends on.** Phase 2 resource records and workflow selection, the
[Phase 5 exit](PHASE-5.md#exit-and-demo) and its installed trained LoRA.

**Status.** The [Windows First check](../tasks/p6-00-windows-first-check/task.md)
verified legacy compose and replay and retrieved a real candidate PNG.
The [Windows candidate](../tasks/p6-08-windows-candidate/task.md) verified
recipe generation through Workbench and MCP, original retrieval, replay and
conversion on copied sources. Prepare and review the retirement diff before
production cutover. The formal exit series follows cutover.

## Constraints and unknowns

- Run acceptance on the Windows RTX 4070 Ti with `NVIDIA_WORKER_URL` empty.
  Phase 3 and 3.5 stay paused. Keep the existing stack and use Gallery for
  canonical results. Focus on text-to-image Workbench recipes and leave
  unrelated UI, arbitrary graphs, training and video outside this work.
- Preserve comma-atomic positive and negative fragments, their order, weights,
  revisions and archive information, and the rendered prompts. Preserve
  preset profiles, content composition, human notes, and byte-identical saved
  workflows for replay. Template description coverage and legacy conversion
  fidelity are the two open questions. [Current dashboard](../prompt-dashboard.md)
  and [historical preset operations](../tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration).
- Treat the recipe settings and the final image as separate records. Verify
  the actual applied settings and artifact retrieval. CTY assesses imagery.

## 1. First check on the accepted Windows deployment

- [x] Record the deployed revision, the accepted Phase 5 LoRA and its base
  resource IDs, and the effective DB, `PROMPT_LIBRARY_DIR`, preset and workflow
  locations. If the library uses the checkout default, task specs use that
  path without an external-root branch. If it is external, read its inventoried
  sources for conversion and keep that root for entries and categories.
  Recipes always live in the checkout. Use `PromptLibraryStore.scan_combinations`
  on a copy of the configured library and inspect a copy of the preset detail
  files and graph sidecars. Detail GETs can repair combinations and preset
  listing can reindex. Inventory both source types, legacy variable templates,
  profile overrides, unpublished or archived items, and unresolved resources.
  Record whether the comma-atomic migration is finalized on that library.
- [x] Record the registered SHA-256 and projected `sha256_verified` for both
  the Phase 5 LoRA and its base. For an unknown verification state, measure
  the exact selected local file with `services/file_digest_cache.py::sha256_for`
  and compare it with the recorded SHA-256. Record the time of an uncached
  measurement of the base checkpoint. Record any missing digest, changed file
  or unresolved binding and the correction needed to make the accepted pair
  usable before task specs are written.
- [x] Choose a saved, runnable preset and an existing prompt combination with
  a compatible local generation target. Hand-convert the two inputs into one
  candidate recipe on a copy. Record the ordered prompts, selected profile,
  workflow, exact resource IDs and strengths, sampler/scheduler, steps, CFG,
  size and seed policy. Record which legacy fields cannot map directly, with
  particular attention to filename bindings and split-model components.
- [x] Run the existing preset compose and replay operations for the selected
  sample where it has saved graphs. Check the composed override order and
  the unchanged replay graph against the source. Submit the hand-built recipe
  with the current `POST /api/generate/` using resource IDs if its settings can
  bind exactly. If they cannot, record the blocker and use an equivalent
  supported pair for the candidate. Use the known job ID, follow it to a
  terminal state, retrieve the original PNG, and compare the saved workflow
  and resource binding against the recipe. Record the baseline manual-fix count.
- [x] Compare text-only `generation-forms` output, each eligible `.meta.json`,
  the actual graph and the Phase 2 exact-ID resolver. Record which templates
  and fields can round-trip, including SDXL and Anima where supported. Record
  gaps, conflicts, and the smallest corrections needed for the phase. Require
  a real candidate image and preserved legacy meaning before writing the
  task specs. Keep failed equivalents and historical inputs as evidence.

## 2. Define the recipe and migrate the legacy data

- [ ] Add `backend/app/schemas/prompt_recipes.py`,
  `backend/app/services/prompt_recipes.py`, and `backend/app/api/prompt_recipes.py`.
  Register the router in `backend/app/main.py`. Use one versioned UTF-8 JSON
  file per recipe in the checkout's `prompt_library/recipes/`. Reuse the
  project root in `backend/app/config.py` and the safe document and atomic
  replacement primitives in `core/prompt_library_store.py`. Confine recipe
  files to their checkout directory, including on Windows. Use LF for recipe
  JSON with a scoped `.gitattributes` rule. A Workbench save writes JSON for
  the normal Git diff and commit workflow. Keep the runtime DB for resource
  IDs, job state and Gallery provenance. Document checkout write access and
  the files and DB needed together in `docs/setup.md` and
  `docs/prompt-dashboard.md`. Stop Backend writers during Git operations
  that change the recipe directory.
- [ ] Use typed variants for an editable image recipe, a prompt-only draft and
  a migrated preset. An image recipe stores an ID, revision, title, ordered
  positive and negative `PromptFragment` snapshots, their Backend render,
  an exact workflow template ID, `ResourceSelection`, expected resource
  hashes, and explicit sampler and latent settings. Keep host paths, service
  credentials and raw job data out of new recipe documents. Validate fixed
  seeds as ASCII decimal strings in `0..9223372036854775807` before converting
  to a Backend integer. Return `recipe_invalid_seed` before queuing on
  invalid values. Keep archived recipes readable.
- [ ] Reuse the fragment types and rendering in `core/prompt_library_models.py`
  and `core/prompt_composer.py`. Resolve library references when the user
  adds or explicitly refreshes a fragment and save the displayed snapshot.
  Every saved recipe, including a migrated draft, uses its frozen text, order
  and weights. Entry edits, moves and archives leave saved snapshots intact.
  `GET /api/recipes` lists summaries and `GET /api/recipes/{recipe_id}` reads
  a document. `POST /api/recipes` creates one from its document. Reuse
  `validate_combination_id` for NFC and ID validation, including Windows
  case-insensitive, reserved-name and filename length checks. Use
  `combination-` and `preset-` prefixes with the normalized source IDs for
  migrated recipes and keep the original kind and ID in each document.
  Check for collisions. Derive the ETag from the current file bytes via
  `sha256_bytes`. `PUT /api/recipes/{recipe_id}` requires the current
  `expected_revision` and ETag and atomically replaces the file under the
  recipe store lock. Return `recipe_id_conflict` on a duplicate create and
  `recipe_revision_conflict` with a reload hint on stale updates, including
  a Git change that leaves the revision unchanged. Archive and restore set
  the document's `archived` field through the same `PUT`, under the same
  revision and ETag checks; there is no separate archive endpoint.
- [ ] Prepare a one-time converter in `backend/scripts/migrate_prompt_recipes.py`
  using the pre-cutover readers. It exists only in the last pre-cutover
  revision and runs there. Read contained regular inputs from the
  inventoried roots. Keep legacy combination snapshots, revision and archive
  state, and the preset composition data, including named profile overlays
  and resource locators. Keep incomplete items visible with their reason and
  next action. An operator can create a runnable image recipe from a preset
  by explicitly binding its inputs and settings. The migrated preset retains
  its compose and replay data. Keep the raw graph sidecars
  and `style_presets/human/` notes and update note `catalog_path` references
  to their canonical recipe.
- [ ] Cut over in this order. The comma-atomic migration must already be
  finalized on the library. First, drain the queue and stop the Backend and
  legacy writers. Second, check out the last pre-cutover revision and run the
  converter once to write directly into `prompt_library/recipes/`. Validate
  collisions and refuse existing destination documents before writing.
  Third, with the converted documents still uncommitted, apply the reviewed
  retirement changes from Remove, which delete the legacy readers and the
  converter. Fourth, stage everything for human review of the Git diff,
  including new files, source coverage, unresolved items and unchanged
  sidecars. Commit the conversion and retirement together before restarting. If rollback is
  needed, stop writers and use `git revert` on the cutover commit. Preserve
  any later recipe edits in Git before rollback. Keep the conversion results
  and checks in the cutover evidence.
- [ ] Offer composition from a saved snapshot in the Workbench and recipe API
  through `POST /api/recipes/{recipe_id}/compose`. Retain the `{name}`
  extraction and substitution rules from `core/prompt_templates.py` for
  flagged migrated drafts. Reuse the preset composition logic from
  `core/style_presets.py` over the migrated data, preserving the prompt
  assembly and defaults, selected profile and override precedence.
- [ ] Provide `POST /api/recipes/{recipe_id}/replay` for migrated presets.
  Adapt `services/style_preset_workflows.py::load_saved_workflow` to look up
  the recipe's original preset ID and selected profile under the same
  sidecar root, including the base graph when the profile is omitted. Use
  `core/queue.py::submit_saved_workflow` locally with the stored graph
  unchanged and no runtime overrides. Return its job ID for the existing
  status and retrieval flows.

## 3. Generate and save a successful result

- [ ] Implement `POST /api/recipes/generate` with a closed input union of
  `{recipe_id}` and `{draft}`. Saved IDs resolve the current eligible revision.
  An unsaved editor payload uses the same validated image recipe fields.
  Return a `GenerateResponse` with the current job ID. Extract the common
  template admission from `api/generate.py::trigger_generate` and reuse
  `GenerateRequest`, `services/resource_generation.py::resolve_selection` and
  `core/queue.py::submit`. Leave the ordinary template route's existing
  behavior in place. Restrict the recipe path to local, single-image resource-ID
  templates admitted by the resolver. Return actionable errors for missing or
  archived recipes, drafts with missing settings, and incompatible resources
  or templates, without submitting or silently substituting a resource.
- [ ] Pin the base resource and each ordered LoRA by exact ID and SHA-256 on
  ready save or explicit rebind. Measure the files at that save, not at
  submit. Ready save and rebind run through the Workbench or direct API,
  outside the 60-second MCP call limit. When current resource verification
  evidence is absent, run `services/file_digest_cache.py::sha256_for` on the
  resolver's exact selected local path off the event loop and outside DB
  write locks. Check file identity around the digest read. This leaves the
  persistent digest cache holding the file's current identity. Matching
  bytes and a valid recorded SHA-256 suffice when `sha256_verified` is
  unknown. Require the digest to match the registered hash.
- [ ] On submit compare the saved IDs and hashes against the resolver's
  binding, including after a Git restore. Use the current verification
  evidence or a digest-cache hit for the unchanged file identity, and keep
  that hash in the submitted binding. Never stream a full model file inside
  a submit request. On a cache miss without evidence, return
  `recipe_resource_unmeasured` before admission with a hint to reopen and
  save the recipe in the Workbench. On a missing, unreadable, changed or
  mismatched resource, return `recipe_resource_mismatch` before admission
  with a hint to restore the recorded file or explicitly rebind to a
  compatible registered resource. Keep these checks specific to recipes. Verify template-fixed components such
  as Anima's text encoder and VAE during the Windows First check.
- [ ] Make the Workbench render the same prompts generation submits. Add the
  trained LoRA's trigger to the visible composition, with the published
  trigger available to insert from the selected resource. Use that composition
  with `apply_trigger_words=false` and `apply_recommended_parameters=false`
  for new image recipes. Show and persist sampler values explicitly. Run with
  fixed or random seed policy. Use the existing exact-ID template and ordered
  LoRA binder; for Anima the template fixes the text encoder and VAE. Reject
  unsupported fields instead of accepting ineffective settings. Keep defaults
  on the existing `generate` route and retained preset compose path.
- [ ] Carry a detached Backend-owned recipe snapshot into the queued job. Keep
  the submitted fragment snapshots, actual resource IDs, hashes and strengths,
  template ID, and, for a saved submit, recipe ID and revision. In
  `core/queue.py::_record_terminal_result`, require exactly one canonical
  `SaveImage` PNG for a recipe job and skip previews. Use the compiled graph
  and `core/workflow.py::get_sampling_params_from_workflow` for effective
  sampler and seed values, and the supported latent node for size. In the
  same `core/recording.py::save` transaction that writes the image and
  artifact, store the validated snapshot under the reserved
  `prompt_recipe_source` key of `GeneratedArtifact.metadata_json`. Use a
  dedicated Backend-owned argument and reject attempts to supply the key via
  generic artifact metadata. A paired write failure is `recording_failed`.
  Historical `GeneratedImage.recipe_*` fields keep their existing purpose.
  In `api/gallery.py::_artifact_to_detail` and `schemas/gallery.py`, expose
  `can_save_as_recipe` based on supported source data on the canonical PNG.
  Strip the reserved private key from the public `metadata_json`, preserving
  its other values such as `resource_binding` and video provenance.
- [ ] Support `POST /api/recipes/from-artifact` with
  `{id, title, source_artifact_id}` to save a successful result as a new
  editable recipe. Use the same eligibility check as Gallery. Derive settings
  and fragments from the validated persisted source and retain its artifact ID.
  Use the actual seed as a fixed decimal value for this save. Validate the
  current bindings again on generation. Refuse an unsupported result with
  `recipe_source_unavailable`. A changed editor or recipe revision after submit
  cannot affect the saved result. Migrated preset sidecars remain available
  through the recipe replay action.

## 4. Complete the Workbench and the MCP intent

- [ ] In `backend/app/core/workflow_form.py` and `core/workflow_manifest.py`,
  read explicit recipe field declarations from `.meta.json` for the supported
  text-to-image templates found in the First check. Reuse
  `GET /api/workflow-catalog/generation-forms` in `api/workflow_catalog.py`.
  Project declared controls, graph defaults and supported choices, validating
  that the resolver can apply each field. Project each template's LoRA
  constraints from the same graph compatibility rules in
  `services/resource_generation.py::_selected_graph`. Zero loaders require
  zero LoRAs. Other templates expose their minimum and supported strengths.
  Allow graph expansion within the existing resolver rules. On selection
  changes, flag an incompatible workflow and require an explicit correction.
  Keep live ComfyUI options and fallback explicit. Leave frozen and
  external-input templates out of the recipe form.
- [ ] Update `frontend/src/components/prompt-library/PromptWorkbench.tsx`,
  `GenerationPanel.tsx`, `promptLibraryApi.ts` and
  `frontend/src/types/api.ts`. Reuse current fragment editing and conflict
  feedback. Load, update, archive and save as recipe, with missing inputs
  visible on migrated drafts. Allow the editor to append a saved recipe's
  snapshot using its existing order and duplicate handling. Render the full
  recipe form for the selected template.
  Use paginated installed and available `GET /api/resources` rows for IDs
  and model family compatibility. The current family filter only accepts
  `sdxl`; filter the returned families across all pages when needed. Render
  ordered LoRA strength inputs and preserve explicit empty selections. Keep
  fixed seeds lossless through the browser.
- [ ] Poll `GET /api/generate/job/{job_id}` for the active job. Show queued,
  running and terminal states, safe failure details and the recovery hint.
  On poll failure keep the ID and retry status only. Ignore superseded responses
  and stop polling on completion or teardown. Open the persisted `SaveImage`
  original and render its thumbnail from the canonical artifact detail at
  `GET /api/gallery/artifacts/{artifact_id}` using its `artifact_url`. Use that
  ID for “Save as recipe” when `can_save_as_recipe` is true. Explain a missing
  or ineligible artifact in the Workbench.
- [ ] Register `generate_from_recipe(recipe_id: str)` in the existing MCP
  catalog/server, using a wrapper in `mcp-server/mcp_server/tools/prompt_recipes.py`.
  Call the same Backend route with `{recipe_id}`, project safe errors through
  the standard envelope, and return the generation job ID with the existing
  `wait_for_job` and `gallery_get` follow-up. Update `docs/mcp.md`. Use the UI
  and direct API for editing, inventory and migration. Add MCP only for the
  named generation intent.

## Remove

- [ ] Retire `GET /api/prompt-library/combinations`, GET and PUT on
  `/api/prompt-library/combinations/{combination_id}`, and POST to that detail
  route's `/acknowledge-literal-conversion`. Drop combination archive from
  `POST /api/prompt-library/archive`, combination projections from catalog
  and search, and `combination_id` and `save_as` from
  `POST /api/prompt-library/compose`. Keep category and entry paths and
  composition from supplied fragments. Remove the live combination read,
  repair, write and entry-to-combination propagation paths in
  `core/prompt_library.py`, `core/prompt_library_writes.py` and
  `core/prompt_search.py`. The one-time converter uses the old readers
  before cutover. Keep the legacy combination files unchanged as historical
  inputs outside the live recipe path.
- [ ] Delete the converter, `core/comma_atomic_migration.py`,
  `backend/scripts/migrate_comma_atomic_prompts.py` and
  `backend/scripts/build_comma_atomic_curation.py` in the cutover change.
  Only those scripts import the comma-atomic engine, and Git history keeps
  all of them. Keep `core/prompt_library_migration_control.py`, its
  ordinary-operation guard and `GET /api/prompt-library/migration-status`.
  These still protect entry and category writes and expose the finalized
  state.
- [ ] Retire `GET /api/prompt-templates/` and
  `POST /api/prompt-templates/apply`, unregister
  `backend/app/api/prompt_templates.py` in `main.py` and remove
  `DefaultPromptTemplateProvider`. Use recipe composition for variable
  substitution. Keep the ComfyUI workflow catalog.
- [ ] In `backend/app/api/style_presets.py`, keep Discord's
  `GET /api/style-presets/` and `POST /api/style-presets/{preset_id}/compose`
  as thin recipe-backed handlers. Maintain original preset IDs, profile
  summaries, and the `generation` payload accepted by `POST /api/generate/`.
  Retire `POST /api/style-presets/`, `POST /api/style-presets/reindex`,
  `GET /api/style-presets/validate`, `GET /api/style-presets/{preset_id}`,
  and GET `/{preset_id}/workflow` and POST `/{preset_id}/workflow/save`
  and `/{preset_id}/workflow/test` under that prefix. Remove the independent
  `DirStylePresetProvider` and preset create, index and graph-save paths.
  Freeze `style_presets/agent/presets/` and its index as conversion sources.
  Preset lookup uses the recipe path. Retained graph sidecars drive replay.
- [ ] Remove `CombinationToolbar.tsx`, the legacy combination save, archive
  and repair calls from `PromptWorkbench.tsx` and `promptLibraryApi.ts`, and
  the propagation feedback in `PromptCategoryDetail.tsx`. Use the recipe
  editor for the old saved compositions.
- [ ] Remove `style_preset_save`, `style_preset_get`,
  `style_preset_compose` and `style_preset_test` from MCP. Keep
  `prompt_write` for categories and entries, `prompt_search` for their
  discovery, and `prompt_compose` for supplied fragments. Remove combination
  branches from `tools/intents.py` and `tools/prompt_library.py`, delete
  `tools/style_presets.py`, and remove the old
  composition-to-combination-save hint from `server.py`. Delete the tests of
  every retired tool, route and module with that code, including the
  matching cases in `mcp-server/tests/test_intent_boundary.py`. Keep catalog,
  registration and the `docs/mcp.md` catalog aligned. Update current usage
  in `docs/prompt-dashboard.md`, `docs/decisions/mcp.md` and
  `style_presets/README.md` at cutover.

## Verification

- [ ] When Phase 6 opens, update the test scope in
  [AGENTS](../../AGENTS.md#what-tests-to-keep), which keeps prompt dashboard
  tests outside the active scope, to admit the business tests below.
- [ ] Add one focused business test per changed rule. Exercise ordered and
  weighted fragment rendering, preset profile and explicit override
  precedence, frozen snapshots after an entry edit, and stale recipe writes
  including a matching revision with a stale file ETag after a Git edit.
  Cover missing resources, an unknown resource verification state with
  matching bytes, a submit refused on a digest-cache miss without hashing
  the file, and a reused ID with a different hash. Check lossless
  `2**63-1` and rejection of `2**63` before admission. Save a successful
  result from its recorded settings after the editor changes, and cover
  refusal of an ineligible artifact. MCP coverage exercises submission by
  ID and actionable failure. Workbench coverage exercises job status recovery
  by the same ID and saving from the canonical artifact. Follow
  [AGENTS](../../AGENTS.md#verification) for applicable Windows suite
  comparisons against unchanged `main`. If shared video recording or
  retrieval changes, rerun the affected fixed Phase 4 video and linked-still
  retrieval on Windows.
- [ ] Record data conversion in the cutover evidence. Compare the saved
  prompts, weights, order, archive state and variable substitutions against
  the inventory. Compare profile composition, settings and the graph bytes
  selected for replay against the legacy source. On the Windows Backend, call
  Discord's two retained endpoints directly using the shapes in
  `discord-bot/bot/api_client.py`. Check list IDs, names and available
  profiles, then compare compose output for omitted profile and whitespace
  content, and for a named profile with explicit overrides. Record the
  observed `generation` payloads in the cutover evidence.

## Exit and demo

- [ ] On Windows RTX 4070 Ti, complete three consecutive real runs. For each,
  create and save a recipe in the Workbench with an installed LoRA from
  Phase 5. Give its ID to an agent. Use `generate_from_recipe`, `wait_for_job`
  and `gallery_get(artifact_id=…, include_content=true)` to obtain the original
  PNG. Use no workarounds, resubmissions, or direct API calls in the agent leg.
  Planned UI authoring is part of the test. A manual fix resets the series.
- [ ] Match the actual template, ordered LoRA IDs and strengths, trigger text
  and effective settings in each Gallery record to the saved recipe. Show the
  Workbench state, canonical thumbnails and originals. Separately demonstrate
  a successful result saved and reloaded as a recipe, and a migrated preset's
  compose and verbatim replay. Record offline tests, service checks, generation
  and original retrieval independently. CTY judges the rendered image.
