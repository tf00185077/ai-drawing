# Task specification

## Task

Identify one explicitly selected already-present checkpoint or LoRA by its full
SHA-256 through Civitai, then register/reuse its existing Backend resource ID
without downloading, moving or rewriting the local model.

## Purpose

[Phase 2](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image)
requires unknown local files to be identified by hash and reused through one
resource record. Accepted [p2-08](../p2-08-resource-defaults/acceptance.md) completes
resource-bound generation/defaults, but an agent still cannot bring an unregistered
local model into that flow. Complete this missing entry point before total-budget
accounting, removals and real qualification. Large checkpoint hashing must not
occupy one MCP request or masquerade as a download.

## Outcome

An agent supplies one local role/path and an idempotency key, gets a durable
registration job ID promptly, follows it through existing wait_for_job and reads
the resulting integer ID through resource_records. Successful supported rows work
with existing resource-ID generate/defaults. Unknown/conflicting/provider-failed
files produce a truthful terminal error with no fabricated model identity.

## Scope

Included:
- Add one write intent `resource_register` and `POST /api/resources/register`.
  Closed request in both layers: required `resource_type` (`checkpoint` or `lora`),
  `local_path` (strict nonempty absolute path, <=1024 characters), required strict
  `idempotency_key` (1–128, `[A-Za-z0-9._:-]+`), optional strict `include_nsfw=false`.
  Reject null/coercions/unknown fields, caller hash/provider IDs/metadata/evidence,
  URLs, directories and arrays. Invalid MCP schemas retain fixed safe
  `request_validation_failed`/hint and zero HTTP; Backend uses fixed
  `invalid_resource_registration` without echoing rejected values. Reads remain
  reads: do not extend resource_records with writes or hash models during listing.
- Admit one readable regular `.safetensors` under the configured role roots and
  existing exact loader locator rules. Refuse missing/escaping/ambiguous paths,
  final symlinks and wrong loader roles before background work. Resolve/normalize
  identity consistently for duplicates; no library scan, filename identity guess,
  sidecar import, arbitrary-file reader or content upload. Only the selected model
  body is read. Apply the existing configured per-file maximum (measured size),
  bounded chunks <=1 MiB and a 900-second absolute registration deadline across
  hashing/lookup/publication. No aggregate budget is implied by this read-only
  model operation. Hash off the request path; do not hold a SQLite writer lock
  during file/provider I/O. Invalid admission has no model-body/provider effects.
- Return HTTP 202 with stable `reg_<32 lowercase hex>` job_id, domain
  `resource_registration`, current status and nullable resource_id. Persist queued,
  running, completed/failed/interrupted status, timestamps, progress (`hashed_bytes`
  and observed `total_bytes`), fixed stage and safe error in the existing Backend
  SQLite database. A bounded operation table is job history, not another resource
  registry. `GET /api/resources/registration-jobs/{job_id}` is DB-only and returns
  the same closed snapshot, not raw provider data. Completion has exactly one
  existing integer resource_id; other states may have null. No image locator or
  fake downloaded-byte counter. Document the exact finite schema in the manifest.
- Extend wait_for_job for that explicit prefix/domain/status endpoint, preserving
  its <=50-second overall response budget, common envelope, pending/terminal error
  behavior and same-job retry hint. A client timeout does not start another job.
  Required idempotency key binds normalized role/path/include_nsfw and admitted
  file identity: exact replay returns the original job even after completion,
  failure or restart, without rehash/lookup; changed selection conflicts. A fresh
  key is an explicit new attempt. Equivalent concurrent requests join one active
  operation, conflicting use of the same path/identity is refused with its actual
  job ID. Bound worker admission (one active local-registration worker per Backend;
  refuse excess different work with a fixed busy response, no unbounded backlog).
- Use single-Backend ownership/fencing and transactional final publication as in
  durable downloads. Coordinate active registration/download claims for the same
  canonical destination or provider identity: neither may relabel or mutate the
  other's resource while active. Never repurpose a live download job, steal claims
  or mark its row failed. Reject a second Backend with uncertain/live ownership;
  a proven new owner marks abandoned registration work interrupted, releases only
  its claims and never replays it. Stale callbacks cannot publish. The additive
  schema starts safely against older SQLite state; old jobs/IDs remain intact.
- Open read-only with lstat/open/fstat checks, measure the complete file SHA-256
  and size, verify descriptor/path identity before and after hashing and again
  before commit. Detect replacement/truncation/growth/stat changes; refuse stale
  proof. Never write/delete/rename a model or change its timestamps deliberately.
  Do not claim protection against hostile modification that preserves every
  observed stat field; this is the existing trusted local filesystem boundary.
- Look up only the measured full SHA-256 using public
  `GET /api/v1/model-versions/by-hash/{hash}`. Civitai's
  [official endpoint reference](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/model-versions.md#get-a-model-version-by-file-hash)
  (checked 2026-12-03) documents a model-version response and 404 for no match.
  Extend the existing bounded metadata transport narrowly: HTTPS Civitai metadata
  paths only, credential-file/error/log protection, response-size/redirect/retry
  limits and one <=20-second provider sub-budget within the overall deadline.
  Only by-hash, exact-version and parent-model enrichment GETs are allowed; no
  image/model download body or arbitrary redirect. Never send the local path/key
  in query strings; the measured public model digest is the lookup selector.
- Require valid positive model/version/file IDs and one unambiguous provider file
  whose full SHA-256 matches measured bytes, supported safetensors format and
  checkpoint/LoRA model type agrees with requested role. Use bounded files handling
  (at most existing 20; refuse truncation that prevents unique identification).
  A known valid provider size must match; unknown size remains unknown while local
  measured size is truthful. No first-file/primary/name/short-hash substitution.
  Preserve existing published/availability/scan gates and safe-content default;
  explicit include_nsfw permits mature/unknown metadata, never provider restrictions.
  Unsupported base model can be registered truthfully with nullable family and
  existing no_matching_workflow behavior; do not broaden generation support.
- Publish into existing DownloadedResource columns plus typed metadata/projection,
  with measured verification and canonical source URL, accepted family mapping,
  triggers/recommendations/license. One matching existing same-path/identity row
  keeps its ID; a unique consistent legacy row may be enriched without erasing
  original notes/known identity. Duplicate/conflicting candidates or an already
  installed identity at another path fail explicitly; do not merge/delete rows,
  rewrite another locator, invent identity or silently register a second copy.
  Exact retries remain idempotent. An unknown hash/provider failure adds no model
  row and leaves all existing rows/model bytes unchanged; the failed job remains.
  Publish the row and terminal result atomically after final file/owner checks.
- Use existing metadata builders/public allowlist and recorded verification shape.
  Resource reads and subsequent generation remain the sole authorities for public
  identity/defaults; no parallel catalog/ledger/alias/metadata file. Registration
  proof must not fabricate a download attempt or acquired byte count; retained
  download history stays historical. Protect actual held key/encoded value, signed
  locators/auth and raw internal evidence in job/row/public/log outputs. Public
  creator text remains public metadata, never a credential recognizer target.
- All 34 existing names/risks remain; discovery becomes 35 with the new write intent.
  Update every actual discovery/runtime consumer including SDK smoke expectations,
  required-tool/content/lineage/recovery/interruption guards and tool docs without
  weakening their existing checks. Preserve download/acquire/status/wait, registered
  reads/reuse, exact generation/default/binding/legacy multipart/cancel behavior.

Excluded: scanning/auto-importing a library, unmatched/manual metadata registration,
model downloads/file repair/moves/deletion, bulk/worker registration, aggregate
budget/reservations/cancel, automatic restart resume, Civitai tool/service removals,
new model family/workflow/node, UI/video/training, live generation and Phase 2 exit.
Those later requirements remain required. No new workflow engine or model registry.

Open questions: no reserved owner choice. Fresh independent kickoff must check the
new operation's interaction with current owner/claim/resource verification and
registered wait/discovery before Coding. Return AMBIGUITY for a demonstrated
interface/scope contradiction; do not silently generalize all Backend jobs.

Read first: [settled verification scope](../../decisions/verification-scope.md),
[resource authority decision](../../decisions/civitai-resource-record.md),
[resource topic](../../resource-records.md), [accepted p2-08](../p2-08-resource-defaults/acceptance.md),
[actual PASS](../p2-08-resource-defaults/review.md),
[durable downloads](../p2-04-durable-download-jobs/acceptance.md),
[exact-ID resolution](../../memory/resource-id-loader-resolution.md),
[registered validation](../../memory/registered-mcp-validation-boundary.md),
[distinct collection](../../memory/pytest-distinct-module-collection.md),
[discovery consumers](../../memory/mcp-discovery-runtime-consumers.md),
[additive startup schema](../../memory/backend-startup-additive-schema.md),
[owner Phase 2 direction](../../requests/2026-11-26-phase-2-start-and-key-file.md),
[owner continuation](../../requests/2026-11-27-fresh-producer-continuation.md) and
[current source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Inputs: resources schemas/router/projection, provider/discovery/acquire/safe-download
services, download_jobs ownership/claims/transactions, models/additive initialization,
registered MCP/tool_catalog/wait/SDK consumers and actual default/default_lora flow.
Starting accepted product/report source: `76dae173dcb41ee62c41803cfba46c01f3e3771f`.

## Done when

- [ ] **D1 / P1:** Registered resource_register admits an explicit local checkpoint
  or LoRA promptly, hashes the real selected bytes in background, follows the
  actual bounded metadata hash lookup and persists one truthful reusable resource
  ID. Existing resource_records and registered resource-ID generate consume that
  ID with exact loader/defaults/binding. Check: test. Evidence: registered MCP ->
  real FastAPI/SQLite/background operation/status/wait, fresh DB reads and captured
  actual compiler graph, synthetic local files/provider/ComfyUI transport only.
- [ ] **D2 / P1:** Strict selectors/root/file/size/stability/identity/safety failures,
  no match, provider errors/deadlines and ambiguous/conflicting rows terminate with
  fixed recoverable codes/hints and truthful effects; no model mutation, duplicate
  row, fake verification or held transport/internal data disclosure. Check: test.
  Evidence: received provider/path boundaries, file/DB/HTTP counters and exact
  pre/post bytes/rows, public allowlist and actually held synthetic-value guards.
- [ ] **D3 / P1:** Idempotency, equivalent/conflicting concurrent calls, active
  download overlap, client timeout, process restart and stale callbacks preserve
  one owner/job/resource result; DB-only reads neither hash nor contact provider.
  Interrupted work is not replayed or reported installed. Check: test. Evidence:
  real SQLite transactions and isolated process ownership/restart/claim checks,
  bounded registered wait plus file/provider counters and fresh-session results.
- [ ] **D4 / P2:** New 35-intent discovery and all 34 prior names/risks and actual
  runtime consumers work; existing download/read/reuse/generate/defaults/legacy/
  multipart/cancel/SDK/content/recovery/interruption guards retain their meaning.
  Old database/resources/jobs still read. Check: test. Evidence: affected existing
  features and registered SDK/HTTP regressions, no blanket supersession/new skip.

## Delivery

- Artifact: immutable local final full candidate including lean manifest, D1–D4
  matrix, exact request/job/error schemas and finite bounds, commands/counts/limits
  and resource/API/MCP topic docs. Build only after actual independent kickoff
  CLEAR in canonical primary main; no linked worktree, management/library changes
  or product push before independent exact-candidate QA and Producer acceptance.
- QA: full Backend/MCP/frontend/build once on final candidate; one complete active
  REGISTRY invocation with actual distinct module origins/unique cases and all
  historical executable guards, excluding non-test mutation/packaging scripts.
  One smallest violating production change per test item; no extra fault catalog
  or full-suite-per-fault loop. Corrections check findings/affected tests/active
  guards, not repeated full qualification. No historical results relabelled.
- Evidence: <=2 MB/task, <=1 MB/file, review <=150 lines. No raw logs, inventories,
  helpers/bundles/fingerprint/restore audits. Separate offline, running service,
  real generation and retrieval. Synthetic qualification is not live acceptance.
  Initial rejection count 0; all previous counts persist. At third rejected
  delivery of this same task stop for CTY before another correction; after the
  second, further same-class findings return AMBIGUITY for Producer redesign.
