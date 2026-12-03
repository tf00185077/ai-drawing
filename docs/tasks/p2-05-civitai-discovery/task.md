# Task specification

## Task

Let an agent search Civitai models and inspect an exact model version through
registered read-only MCP tools backed by the Backend.

## Purpose

Phase 2's download foundation is accepted, but an agent still cannot find what to
download without a manual provider bridge. This delivers the next agent-facing
part of the [approved roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image),
following [verification scope](../../decisions/verification-scope.md#follow-up-work).

## Outcome

An agent searches by text, resource type and base model, compares bounded metadata,
inspects a returned version ID and passes its reconstructed source URL to the
existing acquire tool. Discovery downloads no model, submits no generation and
creates no resource/job rows. Download acceptance and local workflow support are
not inferred from a search hit.

## Scope

Included:
- Add `civitai_search` and `civitai_inspect`, both risk `read`, and matching Backend
  metadata routes under `/api/civitai`. Keep existing 31 intent names/risks and
  acquire/status/wait contracts until their coherent replacements are ready.
  Keep `tool_catalog.py`, registration and capability documentation aligned.
- Search inputs: optional `query` (1–200 trimmed characters when supplied),
  `resource_type` (`checkpoint` or `lora`, mapped to provider `Checkpoint`/`LORA`),
  `base_model` (1–200 characters), `limit` (1–100, default 10), bounded opaque
  `cursor` (at most 512 characters), and `include_nsfw` (boolean, default false).
  Use provider cursor pagination, including text search; expose the next cursor
  with the returned items, never follow an arbitrary provider `nextPage` URL.
  A filtered page may be empty with a next cursor; do not invent a total or loop
  through pages within one call. Invalid inputs fail before provider HTTP.
- Each search item identifies a model and its bounded version summaries: positive
  IDs, bounded public names/type, raw base-model label and existing mapped family,
  download count, rating/rating count when actually supplied, file size when known,
  public license and NSFW/safety information. Retain metric scope (model/version).
  Missing ratings are null/unknown, never zero or a fabricated thumbs-up ratio.
  No commercial-use license filter. Exact item/schema field names are fixed and
  documented by Coding; no arbitrary provider dict/HTML/description/image payload.
- Inspect takes a positive explicit `version_id` and `include_nsfw=false` by default.
  It returns that version's model/version IDs, source URL reconstructed from those
  IDs, base model/family, public file IDs/names/formats, validated size/SHA-256,
  availability, triggers, published recommended parameters and license. Use the
  accepted record allowlist, mapping, size parser and bounded diagnostics; missing
  or invalid metadata remains unknown with fixed diagnostics. Example-image
  generation settings are not creator recommendations. An unsupported family is
  reported as unsupported/no matching workflow without silently selecting SDXL.
- Safe default: request provider `nsfw=false`, exclude explicitly mature parent
  models, and distinguish model aggregate from selected-version safety. A model
  aggregate mask with mature bits does not by itself reject a separately safe
  version. A known safe version has a valid nonzero mask containing only PG/PG13
  bits (1/2), with no conflicting mature parent flag. Missing, malformed or unrated
  version safety is unknown, never certified safe. Search may retain an unknown
  summary with `inspect_required`; inspect refuses mature/unknown selection unless
  `include_nsfw=true` is explicitly supplied. Blocked content or provider moderation
  restrictions are never bypassed. No preview-image fetch or projection is needed.
- Use the existing bounded provider transport/20-second overall metadata deadline.
  Version/model enrichment shares one overall budget. Only public metadata GETs
  are permitted; no caller URL, custom auth, generic proxy or new credential store.
  Preserve actual held-key, signed-locator/query and auth-transport protections;
  expose neither download URLs nor upstream transport/error bodies. Stable error
  codes/hints distinguish invalid selector, not found, restricted/safety-unknown,
  rate limit, unavailable/malformed provider response and timeout. A read retry
  never starts a download. Keep all state in the existing Backend.

Excluded: new acquire API or file-selection policy; replacing/removing old MCP
tools/services; model downloads; local resource MCP list/reuse/hash identification;
aggregate budget/reservations; workflow selection/default application; UI; paid
APIs; worker/video/training work; deployment and Phase 2 real-flow qualification.
These remain later Phase 2 tasks, not acceptance inferred from discovery.

Open questions: none for this increment. Independent kickoff must return AMBIGUITY
if the observed provider contract makes the stated safe discovery path unusable;
do not silently weaken the safety or metadata contract.

Read first: [verification scope](../../decisions/verification-scope.md),
[owner continuation](../../requests/2026-11-27-fresh-producer-continuation.md),
[current source contract](../../requests/2026-12-03-git-main-round-continuation.md),
[First-check intake](../p2-00-civitai-first-check/implementation-intake.md),
[p2-02a acceptance](../p2-02a-allowlist-projection/acceptance.md),
[p2-04 acceptance](../p2-04-durable-download-jobs/acceptance.md),
[resource topic](../../resource-records.md) and [MCP topic](../../mcp.md).

## Provider evidence

Producer read these primary sources on 2026-12-03 (documentation, not a live API
qualification): [models](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/models.md)
documents query/type/base-model filters, cursor pagination, safe-default flag and
current metrics; [versions](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/model-versions.md)
documents exact-version files, triggers, availability and version metrics;
[NSFW flags](https://github.com/civitai/civitai/blob/main/docs/features/nsfw-filtering.md)
documents the bit values and unrated/blocked distinction. The explicit projection,
bounds and conservative selection rules above are this project's implementation
choice under the roadmap, not quotations or provider guarantees. The First check
already observed model-aggregate versus selected-version mask differences.

## Done when

- [ ] **D1 / P1:** An agent calls registered `civitai_search` with text/type/base
  selectors, follows a returned cursor and receives truthful bounded choice
  metadata. Default results exclude explicitly mature selections; unknown safety
  says inspect required; explicit NSFW opt-in is honored without bypassing provider
  restrictions. A safe selected version is not lost solely to an aggregate mask.
  Check: test. Evidence: registered MCP → real Backend routes, mocked provider HTTP,
  safe/mature/unknown and missing-rating fixtures, request/cursor assertions.
- [ ] **D2 / P1:** Registered `civitai_inspect` reads the requested version, exposes
  validated file/trigger/recommendation/license data and a canonical acquire source
  URL, reports unknown/unsupported data honestly and enforces default safety.
  Check: test. Evidence: real route/shared parsers with synthetic provider replies;
  verify exact-version identity and source compatibility with retained acquisition
  resolution without opening a model body.
- [ ] **D3 / P1:** Reachable provider failures, rate limits and slow/malformed replies
  terminate within the metadata budget with stable recoverable errors. The actual
  held key, received signed locators and auth transport never enter public output,
  persisted state or captured logs; public creator text follows the accepted
  allowlist. Check: test. Evidence: existing provider transport with mocked HTTP,
  configured synthetic held key and actually received locator/header values.
- [ ] **D4 / P2:** Both tools are discoverable read intents; discovery changes no
  resource/job/file state and starts no download/generation. Existing acquire,
  status/wait and other intents retain their contracts. Check: test. Evidence:
  registered discovery/API integration, state/body counters and relevant retained
  feature/catalog regressions.

## Delivery

- Artifact: implement from cleared current canonical main; exact local candidate
  SHA, updated topic docs and lean `manifest.md` with the Done-when matrix, commands,
  counts, mocked/real boundaries and limitations. Current source contract overrides
  historical worktree/branch instructions. No product push before QA/Producer PASS.
- Review: independent kickoff CLEAR, Coding, then independent exact-commit delivery
  QA. Coding runs focused tests; QA owns one final-candidate full qualification and
  active REGISTRY invocation. Corrections check findings, affected tests and active
  guards. Follow the settled evidence cap; no raw logs, inventories or bundles.
- Known limitations: provider metadata can be incomplete or change; discovery
  certifies neither file downloadability, installed state nor image quality.
  Three rejected deliveries of this product task stop for CTY before a fourth
  correction; new cards/runs do not reset counts. Phase 2 exit/art remain separate.
