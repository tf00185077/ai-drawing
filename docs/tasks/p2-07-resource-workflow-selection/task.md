# Task specification

## Task

Let an agent submit one local SDXL image through existing `generate` using chosen
Backend resource IDs; select the matching checkpoint/LoRA workflow and retain the
binding that actually generated the image.

## Purpose

[Phase 2](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image)
now has accepted provider discovery, durable acquire/wait and registered catalog
reads/reuse. Agents still translate rows to filenames and choose a template by
hand. Bind those existing records to ordinary generation before applying resource
trigger/recommended defaults in the next increment. No second model authority.

## Outcome

After `resource_records`, an agent calls `generate(mode="template", prompt=...,
resource_selection={"checkpoint_id": 1, "loras": [{"resource_id": 2}]})`.
Backend resolves the installed local rows, selects `default_lora`, compiles the
real graph with those loaders and returns a normal job ID plus canonical binding.
A checkpoint with explicit `loras: []` uses `default`. Unsupported resources give
a clear error, never an unrelated fallback model or fabricated workflow match.

## Scope

Included:
- Extend existing template-mode MCP `generate` and Backend `POST /api/generate/`
  with optional `resource_selection`; no new tool/endpoint or changed risk/count.
  Closed shape: required strict positive integer `checkpoint_id`, required ordered
  `loras` list of 0 or 1 entries. Each closed entry requires strict positive
  integer `resource_id`; optional finite `strength_model` 0–2 defaults 1.0,
  `strength_clip` 0–2 defaults to model strength. Reject booleans/coercions, unknown
  fields, duplicate/wrong-role IDs and excess entries; never truncate. These bounds
  match existing `default_lora` capacity, not a promise of multi-LoRA graph creation.
- Resource selection supports one image (`batch_size` omitted/1, shared batch seed
  mode), `execution_target=local`, template mode and explicit prompt/negative/seed/
  sampling overrides. Reject it with worker/custom mode, independent batches or
  character/style alias resolution. Reject mixed raw `checkpoint`, `lora`,
  `loras` (including []), `lora_strength`, `diffusion_model`, `text_encoder`, `vae`
  selectors when non-null. An explicit template is allowed only if it equals the
  template selected below. Preserve legacy callers when resource_selection is absent.
- Backend reads only existing `downloaded_resources` rows and accepted typed
  metadata/family projection. Checkpoint must be canonical type `checkpoint` and
  each LoRA type `lora`, installed with an available regular local file. Use the
  sole mapping: SDXL 1.0/Illustrious/Pony/NoobAI -> sdxl, as already implemented;
  unknown/malformed/unsupported family cannot infer from names or default silently.
  Mapping is structural family support, not proof of image quality or universal
  compatibility between every member of that family. Preserve nullable verification
  evidence; this task adds no admission-time full model rehash or verification claim.
- Resolve the selected stored path to an exact ComfyUI loader locator under the
  configured local checkpoint/LoRA roots, including their existing supported locator
  forms. Refuse outside-root/escaping links, missing paths and ambiguous multi-root
  locators; do not bind another same-name file or scan/hash the entire model library.
  Reuse existing path helpers where correct; do not change unrelated inventories.
  Match existing valid, nondeprecated workflow manifests: no LoRA -> `default`, one
  LoRA -> `default_lora`, each with txt2img/sdxl/text capability and appropriate
  checkpoint/model+CLIP LoRA loaders. Missing/invalid/incompatible template or
  loader capacity is a pre-admission `no_matching_workflow`, not graph invention.
- Resolve once before queue admission and snapshot canonical `resource_binding`:
  schema version, selected template/family, checkpoint and ordered LoRA IDs, exact
  loader locators/strengths and each row's declared SHA/nullable retained verification.
  It is derived by Backend, never accepted as caller-supplied provenance. Echo it
  on submission and through normal queued/running/failed job reads; persist it with
  the successful canonical image artifact and expose it through existing Gallery
  artifact detail. Use existing params/recording/metadata paths, with only additive
  nullable storage if needed. A fresh DB session reads the same saved snapshot;
  legacy artifacts remain valid with null/absent binding. Later row edits cannot
  relabel an admitted/completed job or change its compiled loader selection.
- New resource-mode compilation must use the resolved checkpoint and explicit
  LoRA list (including empty) without hidden template/style/default resources.
  Existing queue, ComfyUI request, status/wait and artifact recording remain the
  execution path. Existing prompt, seed and numeric override rules remain; do not
  auto-append triggers or apply recommended parameters in this increment.
- Fixed useful Backend/MCP errors before queue/model/network effects:
  `invalid_resource_selection` 422 for shape/mixed/unsupported mode;
  `resource_not_found` 404 for absent IDs; `resource_unavailable` 409 for wrong role,
  noninstalled/missing/unusable/ambiguous path; `no_matching_workflow` 409 for
  unsupported family/template/capacity. Existing MCP schema rejection may retain
  `request_validation_failed`. Use common envelopes/fixed recovery hints, never raw
  notes/transport/exception bodies. Queue-full/revision-parent behavior stays intact.
  No acquisition, provider call, download, resource repair/backfill or generation
  resubmission inside resolution; no secret recognizer or unfiltered source evidence.
- Preserve all 34 MCP names/risks, no-argument availability and registered read/
  acquire/wait contracts. Update resource/MCP/API topic docs and schema examples.
  Independent runtime expectations stay 34; keep retained SDK/content/lineage/
  recovery/interruption checks and the independent 34-tool expectation.

Excluded: automatic triggers/recommended defaults (next increment), unknown-local
identification/registration, new metadata writer/registry, download budgets/cancel,
new graphs/general multi-LoRA, worker readiness, UI/video/training, tool/service
removals, deployment/live generation and Phase 2 real-flow qualification. All
remaining Phase 2 requirements stay open. No claim that a stored fingerprint is a
fresh byte check or that admitted work survives Backend restart in this task.

Open questions: none requiring an owner choice. Independent kickoff must confirm
these interfaces can provide exact binding and truthful provenance. Return
AMBIGUITY for a material mismatch; do not silently broaden into a new generation
engine, arbitrary paths or provider acquisition.

Read first: [verification scope](../../decisions/verification-scope.md),
[p2-06 acceptance](../p2-06-mcp-resource-records/acceptance.md),
[resource decision](../../decisions/civitai-resource-record.md),
[resource topic](../../resource-records.md), [MCP](../../mcp.md),
[loader compatibility](../../memory/model-family-loader-compatibility.md),
[explicit LoRA list](../../memory/explicit-lora-list-semantics.md),
[revision lineage](../../memory/ordinary-generation-revision-lineage.md),
[discovery consumers](../../memory/mcp-discovery-runtime-consumers.md),
[owner continuation](../../requests/2026-11-27-fresh-producer-continuation.md) and
[current source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Inputs: existing generate schema/router, queue/compiler/recording/artifact detail,
resource projection/settings/path helpers, workflow_manifest and actual
`default` / `default_lora` graph+meta files; registered generate/intents/catalog.

## Done when

- [ ] **D1 / P1:** Registered generate with valid installed IDs resolves the exact
  Backend rows and configured loader locators; checkpoint-only selects default,
  checkpoint+LoRA selects default_lora and preserves strengths. Real queued graph
  compilation reaches the intended checkpoint/LoRA loader inputs, no fallback or
  hidden LoRA. Check: test. Evidence: registered MCP -> real Backend/SQLite ->
  actual queue/compiler, isolated model fixtures and captured ComfyUI prompt.
- [ ] **D2 / P1:** Invalid/mixed selectors, absent IDs, wrong roles, unavailable/
  escaping/ambiguous paths, unsupported family and invalid manifest/capacity fail
  with the specified useful errors before admission; zero provider/download/
  resource writes, queue submissions or ComfyUI calls. Check: test. Evidence:
  real route/state/file/transport counters and caller-visible code/hint assertions.
- [ ] **D3 / P1:** Submission/status and recorded canonical artifact carry the same
  Backend-owned binding. Editing resource rows or response objects after admission
  cannot change graph selection or persisted provenance; legacy reads remain valid
  and held synthetic keys/locators/internal notes are absent. Check: test.
  Evidence: real queue/recording/SQLite/Gallery detail, fresh-session reads and
  isolated state/actual held-value fixtures; no invented generation or live provider.
- [ ] **D4 / P2:** All 34 names/risks and existing template/custom generation,
  explicit omitted/empty LoRA behavior, seed/revision/status/wait/catalog/read/reuse
  and SDK content/lineage/interruption guards continue. Prompt and caller parameters
  are unchanged by resource metadata; defaults remain explicitly pending. Check:
  test. Evidence: affected existing feature/registered-client regressions.

## Delivery

- Artifact: local immutable full candidate SHA, matching topic docs and lean
  `manifest.md` with D1–D4 matrix, commands/counts and real/mocked boundaries.
  Work on cleared canonical main after independent kickoff CLEAR; no product push
  before exact independent QA and Producer acceptance, linked worktree or library edit.
- Review: Coding focused checks; independent exact-candidate QA owns one final full
  Backend/MCP/frontend/build qualification and active REGISTRY invocation. Sensitivity
  follows the settled skill (one smallest violating change/item), no extra catalog.
  Corrections check findings/affected tests/guards, not repeated full qualification.
- Limits: <=2 MB/task, <=1 MB/file, lean reviews <=150 lines; no raw logs, bundles,
  inventories or fingerprint/restore audits. Report offline tests, running service,
  real generation and artifact retrieval separately. No phase exit/artistic judgment.
  Three rejected deliveries stop for CTY before another correction, without resetting
  counts across cards/runs; further same-class finding after rejection two is AMBIGUITY.
