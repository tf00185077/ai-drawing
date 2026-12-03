# Backend resource records

The existing `downloaded_resources` row is the authoritative model identity.
`resource_id` equals its existing integer primary key; provider IDs, path, SHA-256
and status stay in their original columns. A nullable `metadata_json` field adds
version 1 typed metadata and verification evidence. There is no second registry.
This Backend foundation is [accepted after exact delivery review10 PASS](tasks/p2-02-resource-record/acceptance.md).
This foundation does not deploy a running service or provide generation defaults
or Phase 2 exit. Accepted [p2-04](tasks/p2-04-durable-download-jobs/acceptance.md)
adds durable download jobs; the discovery reads below add public provider metadata
without changing this local record authority.

## Generate from registered IDs

`POST /api/generate/` and registered MCP `generate(mode="template")` accept optional
`resource_selection`. Backend resolves existing rows once before queue admission;
this mode does not acquire, download, repair or update resources. The normal queue,
compiler, ComfyUI transport and canonical artifact recorder remain the execution path.

```json
{"prompt":"a ceramic cup", "seed":123,
 "resource_selection":{"checkpoint_id":1,"loras":[
   {"resource_id":2,"strength_model":0.6,"strength_clip":0.4}]}}
```

The selector and each entry are closed objects. `checkpoint_id` and `resource_id`
are required strict positive integers. `loras` is required, ordered and contains
zero or one entry. Strengths are finite numbers from 0 to 2; booleans, numeric
strings and explicit null strengths are rejected. Model strength defaults to 1;
omitted CLIP strength uses model strength. `loras: []` explicitly selects `default`;
one LoRA selects `default_lora`. An explicit template must equal that selection.

Use local execution, one image (batch size omitted or 1) and shared batch seed mode.
Prompt/negative, seed and sampling overrides retain ordinary semantics. Worker,
custom workflow, independent batches and character/style aliases are unsupported
with selection. Non-null raw `checkpoint`, `lora`, `loras` (including `[]`),
`lora_strength`, `diffusion_model`, `text_encoder` or `vae` cannot be mixed in.
Omitting `resource_selection` preserves the existing generation paths.

Rows must have the canonical checkpoint/LoRA role and installed/available status.
Only the existing typed projection maps SDXL 1.0, Illustrious, Pony and NoobAI to
`sdxl`. Unknown or malformed metadata cannot fall back to filenames or legacy notes.
The selected stored file must be regular and readable under configured role roots.
Resolution checks that locator in every configured root, including managed
`AI-Drawing/<run>/<file>` paths; escaping links, missing files and ambiguous
namesakes are refused. If the accepted projection masks a held value in a path,
selection refuses it rather than publishing the raw value or substituting a masked
loader locator. No library scan, model-body hash or new registry is used.
The selected manifest and actual graph must support the complete checkpoint and
zero/one model+CLIP LoRA path. Family support is structural, with no image-quality
or universal member-compatibility guarantee.

| Backend error | HTTP | Recovery |
|---|---|---|
| `invalid_resource_selection` | 422 | Use the closed selector and supported local template fields; remove mixed raw selectors/aliases. |
| `resource_not_found` | 404 | Choose existing IDs from `resource_records`. |
| `resource_unavailable` | 409 | Choose installed resources with readable, unambiguous files under the configured role roots. |
| `no_matching_workflow` | 409 | Choose supported resources and the matching valid `default` / `default_lora` template. |

These errors precede admission and have fixed messages/hints without submitted
values or internal evidence. MCP schema errors may use `request_validation_failed`.
Existing revision-parent and queue-full behavior remains separate.

Submission and queued/running/completed status include Backend-owned
`resource_binding`; failed MCP status carries it in `error.details`. Version 1
contains `template`, `model_family`, `checkpoint` and ordered `loras`. Each bound
resource contains only `resource_id`, exact loader `locator`, declared `sha256`
and nullable `sha256_verified`; LoRAs also contain both resolved strengths.
No caller-supplied binding is accepted. Retained verification is stat-bound evidence,
not a fresh model-byte check. Null SHA/verification evidence stays unknown.

Selectors, binding and the admitted graph are detached snapshots. Later resource-row,
template-file or response mutation cannot reselect the graph or relabel its binding.
Successful canonical artifact `metadata_json.resource_binding` persists through real
recording and is readable in Gallery detail (`workflow_metadata.metadata_json` through
MCP) from a fresh database session. Legacy null/absent metadata remains readable.
This does not promise queued-job durability across a Backend restart.

Resource triggers and recommended parameters do not change prompts or sampling in
this accepted increment; [automatic defaults](tasks/p2-08-resource-defaults/task.md)
are the next spec, not implemented behavior. [p2-07 acceptance](tasks/p2-07-resource-workflow-selection/acceptance.md)
records exact source, review 2 and the retained first rejection. This is source
acceptance, not deployment or a real-generation claim.

## Civitai discovery metadata

Accepted [p2-05](tasks/p2-05-civitai-discovery/acceptance.md) supplies these source
contracts after exact independent review 2 PASS; the running product service is
not deployed/probed by that acceptance. Registered catalog reads/reuse through MCP
remain the separate [p2-06 task](tasks/p2-06-mcp-resource-records/task.md).

`civitai_search` and `civitai_inspect` are registered read intents backed by
`GET /api/civitai/search` and `GET /api/civitai/inspect`. They use no database
session, create no resource/job/file state, and start no download or generation.
Discovery does not certify downloadability, installation or image quality.

Search accepts optional `query` and `base_model` (trimmed, 1–200 characters),
`resource_type` (`checkpoint` → provider `Checkpoint`, `lora` → `LORA`), `limit`
(integer 1–100, default 10), opaque `cursor` (at most 512 characters), and
`include_nsfw` (boolean, default false). Omitted selectors add no provider filter.
One call requests one provider cursor page, including text searches; it never
follows `nextPage`, fills a filtered page, or invents a total. An empty filtered
page can retain `next_cursor`. Invalid/unknown/duplicate Backend query arguments
fail before provider HTTP. Backend booleans use literal `true`/`false`.

Public schemas are closed (`extra=forbid`), and OpenAPI describes inputs and
success responses. Public names/type/base labels are nullable strings, at most
200 characters without control characters. IDs are positive integers; unknown
file IDs are null. Every nullable value below remains null when absent or invalid.

| Shape | Fields and bounds |
|---|---|
| Search result | `items` (at most requested limit, maximum 100), `next_cursor` (string ≤512 or null), `items_truncated` (provider returned more than limit) |
| Search item | `model_id`, `name`, `resource_type` (raw provider type), `nsfw` (boolean/null parent flag), `nsfw_level` (parent aggregate integer mask/null), `metrics`, `license`, `versions` (first 10 provider entries, then filtered), `versions_truncated` |
| Version summary | `version_id`, `name`, `base_model` (raw label), `model_family` (`sdxl`/null), `workflow_support` (`supported`/`unsupported`), `metrics`, `file_size_bytes` (positive integer/null), `safety` |
| Metrics | `scope` (`model`/`version`), `download_count` and `rating_count` (nonnegative integers/null), `rating` (finite number 0–5/null) |
| Safety | `state` (`safe`/`mature`/`unknown`/`restricted`), `nsfw_level` (version mask 0–63/null), `inspect_required` (true for unknown safety) |
| Inspect result | `model_id`, `version_id`, `model_name`, `name`, `resource_type`, `source_url`, `base_model`, `model_family`, `workflow_support`, `availability`, parent `nsfw`/`nsfw_level`, selected-version `safety`, version `metrics`, `files`, `files_truncated`, `trigger_words`, `recommended_parameters`, `license`, `diagnostics` |
| Public file | `file_id`, `name`, `format` (raw public file metadata label), `size_bytes` (positive integer/null), `sha256` (64 lowercase hex/null), `primary` (boolean/null), `recommended_parameters` |

Metrics preserve their source scope. Missing ratings stay null even when provider
thumb counts exist. Search size is a hint from the primary or first public file
within the first 20 file entries, using the shared strict parser. Fractional-byte
`sizeKB × 1024` is unknown, never rounded. No commercial license filter is applied.
License uses the existing four-field boolean/permission allowlist; each permission
list contains each of the five allowed enums at most once. `missing_fields` has
at most four entries. Search carries no descriptions, images or provider dictionaries.

Inspect requires an explicit positive `version_id`; `include_nsfw` defaults false.
It fetches that version and its parent model under one shared 20-second metadata
budget, verifies both identities, and rebuilds `source_url` as
`https://civitai.com/models/<model_id>?modelVersionId=<version_id>`. The retained
acquire resolver accepts this URL; inspect does not invoke acquisition or select
a download file. At most the first 20 public file entries are projected, with
`files_truncated` if more were supplied. Invalid SHA-256/size remains unknown.
Explicit non-public availability, unpublished status, parent/embedded moderation
mode or blocked mask refuses inspection even with NSFW opt-in. Missing availability
is `unknown`; the typed availability enum is `Public`, `EarlyAccess`, `Private`,
`Archived`, `Unavailable`, `unknown`, with restricted selections refused before projection.

Triggers and recommendations reuse `provider_snapshot` and the resource public
allowlist: at most 32 trigger strings of 200 characters, seven recommendation
keys with range checks and fixed source provenance, and at most 64 deduplicated
`{code, field}` diagnostics from the existing resource diagnostic enums. Top-level
recommendations use `version.meta` only. Each file exposes the shared parser's
version-plus-file recommendations, omitting conflicts with a fixed diagnostic.
Diagnostics combine file/metadata problems without identifying a selected file.
Example-image settings are never recommendations. Unsupported/missing base labels
retain null family, `workflow_support=unsupported`, and `no_matching_workflow`;
supported mapping alone does not select or certify a workflow.

Default search sends provider `nsfw=false`. Explicitly mature parent flags and
mature versions are excluded. A parent aggregate mask with mature bits does not
reject a separately safe version: valid nonzero version masks containing only
PG/PG13 bits (1/2) are safe absent a conflicting mature parent flag. Missing,
malformed, zero/unrated or unrecognized masks are unknown. Search can retain
unknown summaries with `inspect_required=true`; default inspect refuses them.
Explicit NSFW opt-in permits mature/unknown metadata and sends `nsfw=true` on
search; blocked masks and provider access/moderation restrictions still win.

Only public model/version metadata GETs and metadata redirects on approved
provider origins are permitted. The shared transport keeps its overall deadline,
auth-origin, cookie, logging and held-key protections. Public names/triggers also
filter the operation's held key snapshot if the key file rotates during the call.
Opaque non-URL cursor text is preserved; a received locator or held secret in a
cursor produces a malformed-response error rather than echoing it. No download
locator, arbitrary upstream body, auth header or signed query is projected or stored.

Backend errors use `{detail: {code, message, hint}}`; messages/hints are fixed.
Registered MCP returns the same code/hint under `{ok: false, error: ...}` and
adds HTTP status information. Retrying a discovery read starts no download.

| Code | HTTP | Recovery |
|---|---|---|
| `civitai_invalid_selector` | 422 | Correct bounded selectors or the positive version ID. |
| `civitai_not_found` | 404 | Search again or check the exact version ID. |
| `civitai_restricted` | 403 | Choose an accessible selection; opt-in never bypasses provider restrictions. |
| `civitai_safety_unknown` | 403 | Choose a rated safe version or explicitly opt in to unknown metadata. |
| `civitai_rate_limited` | 429 | Wait and retry the read. |
| `civitai_unavailable` | 503 | Retry later; includes network and disallowed redirect failures. |
| `civitai_malformed_response` | 503 | Retry later or choose another version. |
| `civitai_timeout` | 504 | Retry the read after the metadata deadline/HTTP timeout. |
| `civitai_credentials_unavailable` | 503 | Repair the configured key file; no fallback for a configured invalid file. |

MCP schema rejections retain `request_validation_failed`; Backend connection
failures retain the existing MCP `backend_unavailable` contract. Source tests use
synthetic provider HTTP; they do not qualify the live provider or deploy a service.

## Local resource reads

Registered MCP `resource_records` is a thin adapter over the two GETs below.
It returns the exact Backend list/detail projection under the common `data`
envelope, with no client cache, re-filtering or second registry. A strict positive
integer `resource_id` selects detail and cannot be mixed with list filters/paging.
List text is trimmed and bounded to 200 characters; IDs/bounds/filter shapes and
mixed selectors are validated before HTTP. Backend `invalid_resource_query` and
`resource_not_found` codes/hints are preserved; transport failures remain errors.
No-argument `list_resources` continues to read generation availability/forms.

For explicit reuse, find an installed Civitai row, read its ID, pass its canonical
`source_url` to existing `civitai_resource_acquire`, then follow the returned `dl_`
job with `wait_for_job`. Acquire verifies matching local bytes and retains the
same resource ID with a completed durable job and measured hash/size, without a
provider model-body request. Metadata GETs, byte verification and job writes belong
to acquire. Reads do none of these. Retained stale verification remains truthful;
installed-acquire's job result does not promise a refreshed resource fingerprint.
Legacy/null source does not invent identity; a canonical source selects through
the existing provider-file resolver, never an arbitrary path or caller file ID.

`GET /api/resources` returns `{items, total, limit, offset}` in ascending ID order.
`limit` is an integer 1–100 (default 25), `offset` a nonnegative integer (default 0).
Exact optional filters are `resource_type`, `provider`, raw `base_model`,
`model_family` (`sdxl` only), `status` and a case-insensitive 64-hex `sha256`.
Strings are trimmed, including outer Unicode whitespace. All filters combine;
total is counted before SQL pagination. Connection-local deterministic SQLite
scalars use the projection's complete typed metadata parser and the sole family
mapping, including legacy notes fallback and Unicode case folding. Invalid typed
JSON/version/nested fields have null base/family for both filtering and projection;
they do not fall back to notes. SQL counts and bounds the query before ORM row
materialization; there is no whole-table or already-paged Python post-filter.
Unsupported valid values return no items;
malformed selectors return 422. `GET /api/resources/{resource_id}` returns the same
projection, or 404 `resource_not_found` with a recovery hint. OpenAPI describes
both typed responses. Unknown query parameters are rejected.

The projection distinguishes provider-declared size from measured size. A declared
hash, installed status or historical file stat never proves verification.
`sha256_verified` is true only when an actual successful download/adoption supplied
measured hash/size and those facts still match the authoritative columns and file
stat. Otherwise it is null with `verification_unknown`. This is retained measured
evidence, not a new read-time hash: modification that preserves all stat fields
cannot be detected without a later explicit byte-verification operation.
`installed` reflects recorded status; `path_available` separately reports a regular
file at its current path (null without a path). Reads may stat paths, but never
read model bodies, call providers, backfill, repair, or write the database.

The sole Phase 2 mapping is in `resource_records.WORKFLOW_FAMILIES`: trimmed,
case-insensitive exact `SDXL 1.0`, `Illustrious`, `Pony`, `NoobAI` map to `sdxl`.
Other/missing/malformed labels have null family and `no_matching_workflow`.
The raw label is retained. This does not establish checkpoint/LoRA compatibility.

Both current publication paths share `provider_snapshot`, `publish_metadata` and
`project_resource`: acquisition admission/background completion and retained
inspect/select/install/adoption. Strict descriptors carry an optional typed
`resource_metadata` snapshot of the actually selected version/file. Historical
inputs without it retain unknown triggers/recommendations. Repeated identical
publication retains IDs and evidence; conflicting known immutable identities are
refused. Empty identity fields may be filled after the complete conflict check. An omitted
optional identity, including AIR, preserves the known column rather than clearing
it. Non-null conflicting identities are still refused before assignments.
A failed acquisition retry reuses its same row. All preexisting notes, including
null, empty, malformed and whitespace-bearing bodies, remain byte-for-byte through
success, failed-result and exception branches. Current operation status and
sanitized errors live under metadata `source_evidence.acquisition`; status responses
read that outcome instead of a stale legacy-note error. A retry clears the current
error on admission/success without changing the old note. This reserved field is
written only by internal operation publication and retained across ordinary provider
snapshot refreshes; a supplied snapshot cannot replace it. Newly created rows keep
the established generated notes/file-identity/error behavior. Legacy acquisition/status responses
keep their established IDs and enums; no MCP tool name or risk changes.

Public metadata follows the [typed allowlist](decisions/verification-scope.md#allowlist-for-the-resource-record).
Names (`resource_name`, `resource_type`, `provider`, `air`, `base_model`) retain public
creator text with C0/C1 controls removed and a 200-character limit. Trigger words
are trimmed, ordered, unique, control-free strings, limited to 32 entries of 200
characters each. Credential-looking creator prose remains public text. The exact
configured key and its URL-encoded form are replaced wherever the shared filter
publishes or stores metadata.

`source_url` is rebuilt from valid model/version IDs as
`https://civitai.com/models/<model_id>?modelVersionId=<version_id>`; it is null when
either ID is unavailable. Stored locators are never echoed. `source_evidence` is
absent from the public `ResourceRecord` and its OpenAPI schema. Internal version-1
snapshots retain this field, including acquisition state and resume evidence.
There is no database rewrite: old snapshots are normalized in memory during reads.

Only explicit recommendations from `version.meta` and `file.metadata` are used.
Supported keys are `sampler`, `scheduler`, `steps`, `cfg`, `width`, `height`, and
`clip_skip` (provider aliases `cfgScale` and `clipSkip` are supported). Steps are
integers 1–150, CFG is a finite number 1–30, dimensions are integers 256–2048,
and clip skip is an integer 1–24. These reuse generation/recipe input bounds;
they do not provide defaults. Sampler/scheduler names match
`^[A-Za-z0-9_+. -]+$` and have at most 64 characters. Conflicting or invalid
recommendations are omitted. Provenance is one of the supported source fields;
unknown legacy provenance becomes the recommendation's own key. LoRA-strength
and arbitrary metadata keys are absent from the public recommendations.

License values contain only `allowNoCredit`, `allowCommercialUse`,
`allowDerivatives`, and `allowDifferentLicense`. Values are booleans, known Civitai
permission strings (`None`, `Image`, `Rent`, `Sell`, `RentCivit`), or lists of those
strings. Rejected or absent values appear in `missing_fields`. Model/file license
blobs are omitted; there is no commercial-use restriction. Diagnostics have closed
codes and fields drawn from the record's own fields, never raw notes or provider
paths. Invalid version-1 snapshots remain readable as incomplete records without
repair writes; supplied verification never establishes measured evidence.

`safe_evidence(value)` retains its shared interface. HTTP(S) URLs lose userinfo,
query and fragment. Received URL-only values are parsed whole; apostrophes in
embedded URLs remain part of the URL so their query suffix is removed too.
Dictionaries drop case-insensitive exact transport keys
`authorization`, `proxy-authorization`, `cookie`, `set-cookie`, `token`, `api_key`,
`apikey`, and `x-api-key`; held-key values and their URL-encoded form are replaced;
non-finite floats become null. There is no credential-label, assignment, quote,
escape, Bearer or Basic recognizer. New acquisition locator storage and HTTPX
request logs use the same URL policy. Raw httpcore transport debug events are
suppressed because their payloads include header tuples and cookies. Existing
legacy rows/notes remain untouched. A missing or unreadable credential file does
not make resource reads fail or cause a fallback credential to be loaded.

Normal startup adds the nullable column only. Explicit backfill is a caller-owned
maintenance operation, separate from startup/read routes:

```python
from app.services.resource_record_backfill import backfill_metadata
# db is an explicitly selected SQLAlchemy Session; do not use a live DB to test.
report_by_resource_id = backfill_metadata(db)
```

It fills only absent metadata from recognized legacy notes, commits that selected
session, and preserves every old column, original notes, row, alias/history and
file. It reports malformed notes, conflicts, unsupported labels, duplicates and
unavailable paths. It neither hashes nor guesses model identities from filenames
or image aliases. Repeat backfill/startup preserves counts, IDs and projections.
The supplied migration test uses a synthetic copy of all pre-task tables/schema;
no production database was migrated by this task.

The local-ledger adapter includes the same typed record under diagnostics. Its
historical status-based availability and recipe family enums remain frozen.
`civitai_resource_legacy.normalize_model_family` exists only for those enums,
AIR ecosystems and Anima split-package routing. It is never Phase 2 mapping
or evidence that an unsupported workflow/loader is compatible. Retained install
still requires its old complete descriptor safety gates; acquisition keeps its
old scan, storage, package and allowed-extension behavior. Safetensors-only future
download-job policy, byte budgets, unknown-local adoption and alias replacement
remain separate tasks.

The ledger's raw internal snapshot retains AIR and filesystem locators for exact
filters, recipe matching, hashing and filename planning. `ledger_payload` applies
the bounded shared filter to the **whole** public entry and snapshot,
including outer AIR/path/hash/kind/status copies beside typed diagnostics. Safe
AIRs, paths, IDs, hashes, state and counts retain their meaning; old storage is
never repaired or hidden. Canonical status strings use the same normalization. The embedded record diagnostic
is filtered when the ledger is built so its canonical source URL does not create a
later false unsafe-lock refusal; raw matching fields remain authoritative.

Registered resolve/resolve-local project outgoing results only after raw matching
and verification. Their internal report/lock transfer format stays raw. A ready report requiring
projection is refused with `unsafe_resource_projection` and inspect/retry guidance
rather than returning a masked path as an executable verified lock. Unavailable
reports retain their existing 409 state and safely projected diagnostics. Variant
provenance likewise refuses an unsafe report before build or queue; it cannot
rewrite a locator without changing its bound hashes. Safe variants keep their original locks and
hashes. Retained source-info/generate-like responses project public plan copies;
internal filesystem matching and execution parameters remain raw. No new recipe,
alias or generation feature is introduced.
