# Task specification

## Task

Apply selected resources' trigger words and usable recommended sampling parameters
by default in existing resource-ID `generate`, preserving explicit caller choices
and recording exactly what the Backend applied.

## Purpose

[Phase 2](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image)
requires the returned image to use selected resources' triggers and recommended
sampler/steps/CFG/size without an agent copying metadata by hand. Accepted
[p2-07](../p2-07-resource-workflow-selection/acceptance.md) now binds those rows to
real workflow loaders. Complete this next part of the approved one-sentence flow
without a second metadata authority, prompt engine or new generation path.

## Outcome

After selecting checkpoint and zero/one LoRA IDs, ordinary registered `generate`
adds their public trigger words to the positive prompt and fills omitted supported
parameters from compatible recommendations. The agent can disable either kind of
default or supply explicit parameter overrides. Job/artifact/Gallery provenance
shows the actual applied defaults, including fixed reasons when a suggestion was
not applied. Absence of recommendations does not prevent generation.

## Scope

Included:
- Extend the existing closed `resource_selection` identically in Backend/MCP with
  optional strict boolean `apply_trigger_words` and `apply_recommended_parameters`,
  each default **true** when omitted. False survives serialization; null, strings,
  numeric coercions and unknown keys are rejected strictly in both schemas.
  Backend selection validation uses fixed `invalid_resource_selection`; registered
  MCP schema rejection may retain fixed `request_validation_failed`, its safe hint
  and zero HTTP/admission effects, as in the accepted p2-07 boundary. These are
  separate validation layers, not permission to accept malformed inputs or echo
  bad values. Preserve the existing registered schema-error guard unchanged.
  Keep required strict IDs,
  required explicit 0/1 LoRA list, existing strengths, supported local/single/shared
  template mode and raw-selector/alias conflicts. No extra tool or endpoint.
- Read metadata only through the same selected Backend rows' accepted public
  projection at admission, alongside exact-ID binding. No provider refresh,
  acquisition/download, row writes, scan/hash of the model library or new registry.
  Never parse internal source evidence, notes or sample-image settings for defaults.
  Missing/invalid/filtered metadata supplies no default, not an inferred value.
- Trigger composition is deterministic: checkpoint words first, then selected
  LoRA words; preserve projected spelling/order, drop exact duplicate metadata
  strings and join them before the original positive prompt with `", "`.
  Deduplicate metadata only; do not fuzzy-match, rewrite, split or interpret the
  caller's prompt. No negative-prompt insertion, inferred trigger or alias/preset
  expansion. `apply_trigger_words=false` leaves the supplied prompt byte-for-byte
  and records no applied words. Existing bounds are at most 32 words/resource,
  200 characters/word; selected resources remain bounded to two. Public creator
  text is prompt data, not an instruction to execute anything.
- Fill these six existing generation fields only: resource `sampler` ->
  `sampler_name`, `scheduler`, `steps`, `cfg`, `width`, `height`. Explicit non-null
  caller value always wins, including falsey values that legacy validation must
  accept/reject normally; never replace a supplied invalid value with a default.
  Null/omitted optional parameter means no override. Missing width/height resolve
  independently. When recommendations are disabled, preserve existing defaults.
  `use_workflow_defaults=true` explicitly suppresses all resource parameter defaults
  while retaining its existing seed/explicit-override rules; trigger control is
  independent. Seed, negative prompt, denoise and LoRA strengths are unchanged.
- Resolve eligible recommendations per output field across the selected resources.
  Only values accepted by the existing typed public bounds are candidates. A sole
  value or values that agree after canonical normalization apply; conflicting
  usable values supply no default for that field and record `conflict`, leaving
  the existing generation/workflow fallback. No first-resource priority, averaging
  or guessed replacement. An explicit caller override suppresses that field's
  recommendations, including conflicts, and records `caller_override`.
- Reuse the existing pure `civitai_sampling` normalization for known A1111 aliases
  and sampler/scheduler suffixes; do not pass unknown labels through as a guessed
  recommendation. Supported sampler identifiers are the existing alias table's
  native values; supported schedulers are `normal`, `karras`, `exponential`,
  `sgm_uniform`. A suffix contributes a scheduler candidate from the same resource;
  a conflicting explicit metadata scheduler participates in the same agreement
  rule. Native supported identifiers and their known aliases normalize to the same
  value. `DPM++ 2M Karras` therefore supplies `dpmpp_2m` and `karras` if unopposed.
  Unsupported recommendation labels are skipped with `unsupported_value` rather
  than changing the graph or querying live ComfyUI. Explicit caller strings retain
  existing handling; this is no runtime-node/model availability guarantee.
  Stored `clip_skip` remains metadata: the selected graphs have no corresponding
  control, so record `unsupported_parameter` and do not claim it was applied.
- Add one optional typed, closed `application` snapshot to the Backend-owned
  `resource_binding`, using its existing params/status/recording/metadata path.
  Record resolved control flags, ordered applied trigger words with source resource
  IDs, applied normalized recommendation fields/values with resource IDs and accepted
  source_field provenance, and fixed skip reasons keyed by affected parameter/
  resource. At least `disabled`, `workflow_defaults`, `caller_override`, `conflict`,
  `unsupported_value`, `unsupported_parameter` are fixed reason codes as applicable;
  missing/invalid projected metadata must not be invented or copied into raw notes.
  The manifest documents the exact finite public schema. Do not label caller or
  workflow fallback values as resource recommendations, or duplicate arbitrary raw
  metadata into provenance. Existing prompt/sampling recording carries the actual
  graph values; the application snapshot records what was applied at admission.
- Snapshot once, detach all nested structures and keep it consistent through
  submission, queued/running/failed status, canonical image recording, fresh DB
  Session and Gallery detail. Later row/response/selector edits cannot change
  compiled prompt/parameters or saved application. Old binding/artifact snapshots
  with null/absent application remain readable. Use additive nullable metadata,
  no new table/state engine. Backend alone derives provenance; caller-supplied
  application/resource_binding must not be accepted. Exact held keys/signed locators/
  auth/internal notes stay absent using the settled projection/filtering boundary;
  do not add credential-looking-text recognition.
- Preserve all 34 MCP names/risks, exact resource/path/family/manifest checks,
  explicit empty LoRAs, ordinary legacy/custom generation, multipart 422 and exact
  legacy cancellation response, seed/revision/status/wait/read/reuse and retained
  SDK/content/lineage/recovery/interruption behavior. Update resource/MCP/API docs.
  This task explicitly replaces only p2-07's pending-default assertion that resource
  metadata never changes prompt/sampling. Update obsolete expectations to check
  this approved behavior; retain all other feature guards and historical reports.
  No blanket supersession, quarantine or weakening of those compatibility guards.

Excluded: new graphs/nodes/CLIP-skip support or generalized model families/multi-LoRA,
worker readiness, custom-workflow/character-style defaults, recipe engine, unknown-
local identification/registration, aggregate budget/reservations/cancel, Civitai
removals, UI/video/training, provider/model-body reads, deployment/live generation
and Phase 2 real-flow qualification. These remaining phase requirements are not
waived. No new file-hash verification, restart durability or artistic claim.

Open questions: no reserved owner choice. Independent kickoff must check that the
current projection, parameter/seed controls, graph compiler and binding reader can
meet these bounded rules. Return AMBIGUITY for a material mismatch before Coding;
do not silently invent a prompt or recommendation framework.

Read first: [verification scope](../../decisions/verification-scope.md),
[p2-07 acceptance](../p2-07-resource-workflow-selection/acceptance.md),
[actual review 2](../p2-07-resource-workflow-selection/review.md),
[resource topic](../../resource-records.md), [MCP](../../mcp.md),
[explicit LoRAs](../../memory/explicit-lora-list-semantics.md),
[exact-ID resolution](../../memory/resource-id-loader-resolution.md),
[distinct collection](../../memory/pytest-distinct-module-collection.md),
[registered MCP validation boundary](../../memory/registered-mcp-validation-boundary.md),
[owner Phase 2 direction](../../requests/2026-11-26-phase-2-start-and-key-file.md),
[owner continuation](../../requests/2026-11-27-fresh-producer-continuation.md) and
[current source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Inputs: resource_generation/resources schemas and public projection, existing
`civitai_sampling` helpers, generate schemas/router/registered MCP adapters, queue/
workflow compiler, canonical recording/artifact detail, actual default/default_lora
JSON and manifests. Starting accepted source is `6ddcedb05e145a0781878bfadc2aec72589c9d74`.

## Done when

- [ ] **D1 / P1:** Registered resource-ID generate with omitted default controls
  applies ordered unique projected triggers and compatible normalized recommendations
  to actual positive CLIP text/KSampler/latent graph inputs, for checkpoint-only
  and checkpoint+LoRA. IDs/loaders/strengths remain exact; missing suggestions keep
  existing fallback. Check: test. Evidence: registered MCP -> real HTTP/FastAPI/
  SQLite -> actual queue/compiler, captured submitted graph; synthetic models/
  ComfyUI/output transport, no live-generation claim.
- [ ] **D2 / P1:** Explicit overrides, false controls, workflow-default/seed modes,
  null/omitted parameters, conflicts and unsupported/missing/filtered suggestions
  follow the specified precedence/skip rules without silent caller replacement.
  Invalid closed controls/caller provenance fail safely before admission/effects;
  no provider/download/resource-write/hash/inventory side effects. Check: test.
  Evidence: real route/queue/state counters, actual compiled values, fixed error/
  hint and synthetic held-value tests at the received/projected boundary.
- [ ] **D3 / P1:** Backend-owned application matches the applied graph changes and
  stays detached/identical through status/failure and canonical artifact/Gallery
  fresh-session reads after row/selector/response mutations; old application-less
  snapshots still read. No raw internal metadata/held key/signed transport reaches
  public or persisted application. Check: test. Evidence: real queue/recording/
  SQLite/artifact detail plus mutation/privacy assertions; no fabricated provenance.
- [ ] **D4 / P2:** All 34 names/risks and retained legacy/custom/template/LoRA/
  seed/revision/multipart/cancel/wait/catalog/read/reuse/SDK checks continue; only
  the explicitly pending-default expectations change. Check: test. Evidence:
  affected existing feature and registered-client regressions with retained guards.

## Delivery

- Artifact: local immutable final full candidate SHA including lean `manifest.md`,
  D1–D4 evidence matrix, exact applied/skip public schema, commands/counts/limits
  and matching topic docs. Build only after actual independent kickoff CLEAR in
  canonical primary main; no linked worktree, management/library edit or product
  push before independent exact-commit QA and Producer acceptance.
- QA: one final-candidate full Backend/MCP/frontend/build qualification and one
  complete active-REGISTRY invocation, including historical executable guards;
  non-test mutation/packaging scripts are not tests. Verify actual module origins
  or run same-basename layer tests separately. Attribute retained historical full
  results and skips accurately; never inflate distinct coverage with duplicates.
  Update only obsolete pending-default assertions/meanings under the explicit
  supersession above; retain all other existing guards. Sensitivity follows one
  smallest violating change per test item; no extra catalog/full suite per fault.
  Corrections check findings/affected tests/active guards, not repeated full suites.
- Evidence: <=2 MB/task, <=1 MB/file, review <=150 lines; no raw logs, inventories,
  helper copies, bundles or fingerprint/restore audits. Report offline tests,
  running service, real generation and artifact retrieval separately. No phase/
  artistic acceptance. Third rejected delivery of this task stops for CTY before
  another correction; counts persist across cards/runs, further same-class finding
  after rejection two returns AMBIGUITY for Producer redesign.
