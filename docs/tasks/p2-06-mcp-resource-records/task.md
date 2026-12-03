# Task specification

## Task

Expose the Backend's registered resource catalog through one MCP read intent so
agents can find, inspect and reuse an already registered Civitai model or LoRA.

## Purpose

Phase 2 search/inspect and durable acquisition are accepted, but agents cannot
read the canonical metadata catalog through MCP. Existing `list_resources` reads
generation availability and workflow forms; it is not the Backend registry.
This supplies the next [approved agent-facing increment](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image)
without adding a second model authority.

## Outcome

An agent lists/filter-pages registered rows, reads a chosen resource ID and uses
its canonical source through existing acquire/wait to reuse verified local bytes
without a second provider download. It sees triggers, recommendations, license,
base model/family and truthful installed/path/verification evidence. Reading a row
does not download, hash-identify an unknown file or submit generation.

## Scope

Included:
- Add one `resource_records` intent, risk `read`, using existing
  `GET /api/resources` and `GET /api/resources/{resource_id}`. The Backend remains
  authority for filtering/counts/paging/projection; do not cache, reconstruct,
  re-filter a whole table in MCP or add an API/schema/registry alongside it.
- List mode (no `resource_id`): `limit` 1–100, default 25; `offset` nonnegative,
  default 0. Exact optional filters: `resource_type`, `provider`, `base_model`,
  `model_family` (`sdxl`), `status`, `sha256` (64 hexadecimal characters).
  Text filters are nonempty trimmed strings, bounded to 200 characters in MCP.
  Preserve Backend exact-match/case rules, typed metadata validity and stable ID
  ordering. Return the Backend `ResourceList` (`items`, `total`, `limit`, `offset`)
  under the common success envelope; empty/out-of-range pages are ordinary results.
- Detail mode: a strict positive integer `resource_id`, no list filters/paging,
  returns the exact Backend `ResourceRecord` under the common envelope. Reject
  mixed selectors and invalid IDs/filters/bounds before HTTP. Optional paging may
  be represented as unset internally so detail calls carry no implicit selectors.
  Preserve Backend `invalid_resource_query` / `resource_not_found` errors, the
  existing MCP validation envelope and useful recovery hints. Backend transport/unavailability errors remain stable errors,
  never an empty catalog or fabricated row. Fix no unrelated API behavior.
- Reuse the accepted typed public projection unchanged: identity/source, model
  family, SHA/verification, declared/measured size, installed/path status, triggers,
  recommendations/license and fixed diagnostics. Malformed/legacy/unsupported,
  missing-path and stale-verification rows remain readable as their existing
  projection, without invented identities, source URLs or installation claims.
  Public creator text and actual held secrets follow p2-02a; raw notes/internal
  source evidence, signed locators/auth transport are not exposed.
- Resource reads issue only the declared Backend GETs: no Civitai calls, download,
  job/resource writes, directory scan, file-body hashing or generation. Existing
  bounded path/fingerprint checks in Backend projection are allowed. Public
  status/evidence is not a fresh rehash or a compatibility guarantee.
- Demonstrate registered MCP `resource_records` → existing registered
  `civitai_resource_acquire` on the returned canonical source → `wait_for_job` for
  a valid already installed Civitai fixture. Acquire keeps the same resource ID,
  verifies/reuses existing bytes, completes its existing durable job and opens no
  provider model body. Existing metadata GETs/local verification and job history
  belong to the explicit acquire call, never the read intent. Do not add a special
  reuse submission, accept arbitrary caller paths or bypass p2-03/p2-04 verification.
- Preserve all 33 existing names/risks and old no-argument `list_resources` behavior.
  Discovery becomes 34 with exactly this one read addition. Update legitimate
  catalog/registration and retained runtime-consumer expectations, including the
  SDK smoke driver, without weakening required-tool/content/envelope/lineage/
  recovery/interruption checks. Document catalog versus generation availability
  and the explicit reuse flow. All state stays in the Backend.

Excluded: unknown-local file/hash lookup and registration; new acquire/status API
or automatic acquire inside a read; resource-ID generation/default application;
workflow selection; aggregate budget; removing old tools/services/aliases; UI;
worker/video/training; deployment, live downloads and Phase 2 real-flow qualification.
These remain later required Phase 2 work. No change to explicit LoRA semantics.

Open questions: none for this read/reuse increment. Return kickoff AMBIGUITY if the
existing API cannot provide the specified truthful read/reuse path; do not invent
another registry or silently broaden this into local scanning or generation.

Read first: [verification scope](../../decisions/verification-scope.md),
[resource decision](../../decisions/civitai-resource-record.md),
[p2-05 acceptance](../p2-05-civitai-discovery/acceptance.md),
[p2-04 acceptance](../p2-04-durable-download-jobs/acceptance.md),
[resource topic](../../resource-records.md), [MCP topic](../../mcp.md),
[runtime discovery consumers](../../memory/mcp-discovery-runtime-consumers.md),
[explicit LoRA semantics](../../memory/explicit-lora-list-semantics.md),
[owner continuation](../../requests/2026-11-27-fresh-producer-continuation.md) and
[current source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Source contracts: `backend/app/api/resources.py`, `schemas/resources.py`,
`services/resource_records.py`, retained acquisition and MCP catalog/availability.

## Done when

- [ ] **D1 / P1:** Registered `resource_records` lists/filter-pages and reads exact
  Backend resource IDs with truthful typed fields/counts/order, including empty,
  legacy/unsupported/malformed and stale/missing-file fixtures. The chosen row is
  the Backend's existing row, with no client reconstruction. Check: test. Evidence:
  registered MCP → real Backend routes and isolated SQLite, list/detail parity and
  selector/page assertions, real public projection.
- [ ] **D2 / P1:** An agent finds a valid installed Civitai fixture through the new
  read tool, passes its returned source into existing registered acquire and follows
  its real DB-backed download wait. The same resource ID and verified hash/size are
  returned without a duplicate row or provider model body. Check: test. Evidence:
  real helpers/routes and local fixture bytes, synthetic provider metadata only,
  resource/job assertions and external body counter. No live model download.
- [ ] **D3 / P1:** Resource reads leave records/jobs/files unchanged and make no
  provider/body/generation/acquisition calls; actual held keys/received signed
  locators/internal notes stay out of output/errors/logs. Invalid/mixed selectors,
  missing IDs and Backend failures produce stable useful errors. Check: test.
  Evidence: registered route/transport/state counters, actual synthetic held values
  in stored fixture metadata and fixed-error assertions; no credential recognizer.
- [ ] **D4 / P2:** Actual discovery adds exactly one read intent to the previous 33;
  generation availability, Civitai search/inspect/acquire/status/wait and retained
  SDK smoke/content/lineage/interruption contracts continue to work. Check: test.
  Evidence: registered catalog and affected retained feature/runtime-client checks.

## Delivery

- Artifact: implement from cleared current canonical main; actual immutable local
  full candidate SHA, topic docs and lean `manifest.md` with D1–D4 matrix, commands,
  counts, real/mocked boundaries and limitations. No product push before independent
  QA/Producer PASS; no linked worktree or unrelated configuration/skill change.
- Review: independent kickoff CLEAR, Coding, then exact-commit independent delivery
  QA. Coding runs focused checks; QA owns one final-candidate full qualification and
  active REGISTRY. Corrections use affected tests/guards under settled bounded rules.
  Keep evidence below 2 MB/task and 1 MB/file; no raw logs/inventories/bundles.
- Known limitations: reads reflect existing evidence, not rehash/downloadability/
  loader readiness. Reuse still requires the explicit mutating acquire intent.
  No phase exit/artistic judgment. Three rejected deliveries stop for CTY before
  another correction; cards/runs never reset task rejection history.
