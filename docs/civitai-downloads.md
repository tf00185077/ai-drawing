# Bounded Civitai downloads

Accepted [p2-03](tasks/p2-03-bounded-download/acceptance.md) applies the
[download decision](decisions/civitai-download-limits.md) through acquisition and
retained inspect/select/install. Accepted [p2-04](tasks/p2-04-durable-download-jobs/acceptance.md)
adds the durable job contract below after exact independent round-1 PASS on
`d558acfb`. This describes accepted source; the running product Backend has not
been deployed/probed for these changes. Aggregate budget/reservations remain open.

## Effective policy and selection

Backend Settings reads these existing configuration/environment names:

| Setting | Default bytes | Meaning |
|---|---:|---|
| `CIVITAI_DOWNLOAD_MAX_BYTES` | 8589934592 | 8 GiB per selected file |
| `CIVITAI_DOWNLOAD_FREE_SPACE_FLOOR_BYTES` | 21474836480 | 20 GiB observed destination free-space floor |

Both must be positive integers. Environment decimal integer strings are accepted;
direct booleans, floats, null, missing policy attributes and invalid/zero/negative
values refuse. Settings rejects malformed configuration rather than inventing an
unlimited or larger default. Explicit small positive fixture values are supported.
A direct incomplete settings object reports `civitai_download_policy_unavailable`.
Settings validation errors occur when configuration is loaded, before acquisition.

Provider `size`, when non-null, is authoritative bytes; otherwise `sizeKB` means
exactly 1024 bytes per unit. A finite numeric value must yield an exact positive
integer number of bytes using its decimal spelling. Fractional bytes, booleans,
strings, non-finite and nonpositive values are unknown/invalid, never rounded or
truncated. Inspect, acquisition and typed provider snapshots share this rule.
Execution additionally requires a valid 64-hex SHA-256 and size within the cap.

Ordinary checkpoint/LoRA acquisition selects a safetensors candidate even when a
pickle file is primary. A malformed primary still refuses. Retained checkpoint/
LoRA descriptors require a `.safetensors` name; extension comparisons ignore case.
No pickle fallback is submitted. Frozen Anima checkpoint packages retain their
component selection, format eligibility and diffusion/text-encoder/VAE routing.
Other retained kinds keep their existing eligibility. All selected components pass
byte/type/destination admission before any package resource row is mutated.

## Admission, stream and resume

Metadata/policy/type refusal, foreign/unsafe partials, conflicts and insufficient/
unknown admission space create no new row. Admission observes free bytes on the
actual existing destination ancestor filesystem: remaining declared bytes plus
floor must fit. Before every write it observes that free bytes minus that chunk
retain the floor. An unknown/failed observation refuses. These are observations,
not reservations or a persistent aggregate budget; another process can consume
space between observations and writes.

Acquisition commits the existing resource ID before background execution. Retained
install now also commits admission before opening a model body or creating a part.
Failures after admission publish `failed` and the current sanitized reason under
`metadata.source_evidence.acquisition` on that same ID. Old notes and known identity
columns remain evidence. Retained errors include `diagnostic.resource_id`; read it
through existing acquisition status or canonical resource detail. The p2-04 candidate links these resources to download operation tables; the
resource row remains the model registry. It adds no generation job, scheduler,
MCP intent or hidden second submission. A true pre-admission database failure returns `ledger_persistence_failed` without
publishing a new row. After admission, an unavailable database can prevent failure
persistence; the response still retains the known ID and actual provider/file
reason when available, never installation success.

An existing `downloading` row owns its pending or running operation. Retained
install refuses with HTTP 409 `civitai_resource_active`, the same `resource_id`
and inspect/wait guidance before any competing model-body request or mutation.
The ownership check is repeated on refreshed ORM state at admission, including
when an active owner or a final target appears after read-only preflight.
Acquisition reuses active IDs without publishing competing metadata. Both callers
serialize their claim sections in this single Backend process and release that
process-local lock before model-body work. This does not provide cross-process
reservations. Durable interruption handling is described below. Failed-row retry and verified inactive reuse
remain available.

A resumable `.part` needs authority from that existing row: provider, selected
version/file/resource IDs, declared SHA-256 and byte size, complete device/inode/
size/mtime/ctime fingerprint and full prefix SHA-256. Model ID is retained when
known. The helper records this proof in the row after exclusive creation and each
successful chunk. An interrupted invocation closes its handles, retains its bound
prefix and records current failure; this is safe reuse, not process restart/job
recovery. Missing legacy proofs, a different selected identity, changed bytes/stat,
symlinks, multiple links, nonregular or oversized partials refuse unchanged.

A 206 must contain `Content-Range: bytes OFFSET-(SIZE-1)/SIZE`, exactly matching
the retained prefix and selected size. Supplied Content-Length must equal coverage;
missing Content-Length permits chunked transfer. Missing/malformed/mismatched range
refuses before append. A 200 may restart only the exclusively created or verified
associated part, after full fresh-space admission and before truncation. Actual
prefix plus streamed bytes may exceed neither declared size nor cap; each violating
chunk is rejected before writing. Partial bytes count toward the final full-file
hash. Body coverage, final exact size and SHA-256 must all match before publication.

## Ownership, publication and failures

Files open without following a final part symlink; new parts use exclusive creation.
Held descriptor and pathname fingerprints are checked around writes/hash/publication.
Hash verification and the current ProviderOperation deadline precede same-filesystem
`link` creation of the final name. Link creation is atomic and fails if the final
already exists, including a target created after admission. It never replaces a
file, directory or symlink. After verified linking, only the still-owned part name
is removed. Unsupported link publication fails; there is no replacement fallback.

Preexisting exact-file adoption is an explicit full size/hash verification with
unchanged ownership. Retained adoption claims the existing row before installed
publication. A later timeout or file change, including after the actual installed
commit, publishes failed/current state and the actual sanitized code/hint on that
same known ID. Rollback alone cannot undo a commit. Genuine historical measurement
and old notes remain; the public projection certifies a hash only while its measured
file identity still matches. Adoption failures never delete the preexisting file
or a foreign replacement, and failure persistence does not extend the expired
provider deadline. Acquisition records adoption eligibility before admission;
a later collision, even with identical bytes, cannot be adopted as this download.
Known acquisition rows retain their raw recorded storage path when configured roots
change; a new-root collision cannot redirect or replace that existing identity.
Retained compensation after ledger failure removes only a still-owned publication;
a replaced final survives. Failure cleanup removes only a newly exclusively created
part with unchanged fingerprint and matching observed prefix digest. Foreign,
changed and preexisting partials survive failure. A deadline that prevents cleanup
verification leaves the part rather than extending the deadline or deleting it.

Stable download reasons include `civitai_invalid_file_metadata`,
`civitai_byte_limit_exceeded`, `civitai_unsafe_format`, `civitai_space_unavailable`,
`civitai_insufficient_space`, `civitai_unassociated_partial`,
`civitai_unsafe_partial`, `civitai_file_changed`, `civitai_invalid_range`,
`civitai_target_exists`, `civitai_verification_failed`, `civitai_invalid_body` and
`civitai_download_failed`. Deterministic refusals are not network retries. Provider
429/5xx/network request failures retain the existing three-request bound/backoff;
an interrupted body does not silently submit a fresh download. Existing provider
credential/origin/redirect/deadline codes and recovery hints remain authoritative.

[Credential-file precedence and prepared-header isolation](civitai-credentials.md)
continue through the real ProviderOperation/ProviderDownloadTransport. The same
absolute download deadline spans disk observations, prefix/final hashing, reads,
retries/backoff and publication/row measurement. Iterators, responses and descriptor
handles close on every exit. Public normalization operates on outgoing copies;
internal path/ownership decisions use raw Backend authority. Ordinary source hashes
are preserved. Measured verification is recorded only for the verified publication
or explicit unchanged adoption, never for a colliding file.

## Evidence and limits

See the [Coding manifest](tasks/p2-03-bounded-download/manifest.md) for D1–D5,
compatibility replacements, qualification and actual delivery identity. Offline
synthetic Settings/HTTP/ORM/filesystem fixtures are separate from running-service,
real generation, live model/Gallery retrieval and artistic/Phase 2 acceptance.
No production key/configuration, data, runtime, model or environment changes are
needed by this task. Native Windows behavior requires its own platform run.

Admission contention consumes the applicable existing download deadline. Acquisition
creates its admission ProviderOperation before waiting; retained install passes its
already-started route operation. Both acquire the same reentrant lock with the
remaining time, check expiration after entry and release only a successfully
acquired level in `finally`. Expired or timed-out competitors publish no row, body,
partial or owner-state changes. Retained refusal reports `civitai_timeout` with the
known resource ID and recovery hint when preflight already found that identity. An
expired existing-file observation preserves the timeout reason. Legacy direct
service calls without an operation may acquire immediately but cannot wait without
a budget. Following admission and inactive retry/reuse remain available. This is
process-local coordination, without a queue or cross-process reservation.

## Producer acceptance

[p2-03](tasks/p2-03-bounded-download/acceptance.md) is accepted at exact Coding0508ac43
and independent review3 PASS1e69e9c6. All D/C/E checks pass; two earlier rejections/
three historical P1s remain. Published source is not runtime deployment. The [p2-04 candidate](tasks/p2-04-durable-download-jobs/manifest.md) adds durable
operation identity and shared wait for independent review;
aggregate quota/reservations are subsequent work, with no current guarantee inferred.

## Durable download jobs (p2-04 candidate)

`POST /api/civitai/resources/acquire` and registered MCP
`civitai_resource_acquire(source, idempotency_key=None)` return `job_id` with
format `dl_<32 lowercase hex>` and top-level `resource_ids`. Legacy `resource`,
`resources`, `status` and acquisition IDs remain available to retained callers.
The Backend commits the job, components and exclusive resource/destination claims
before background work starts. Synchronous single-descriptor install records the
same lifecycle and refuses an active resource with its current job/resource IDs.

An optional key has 1–128 characters from `[A-Za-z0-9._:-]`. The same key and
selection replays its original job, including terminal history. A changed selection
or effective destination returns `download_idempotency_conflict`; another key
cannot steal active resources. Without a key, an active identical selection returns
its current job. Two simultaneous admissions create one download. An explicit
acquire after a failed job can create a new attempt on the same resource ID.

Jobs move from `queued` to `running`, then `completed` or `failed`. Each component
stores bytes written, update time, selected size, verified size/SHA-256 on success
and a safe failure reason. A package completes only after all files verify; a
failure retains successful component results and files. The existing policy/type/
space refusals remain before admission and create no new resource row.

`GET /api/civitai/download-jobs/{job_id}` reads only persisted status and component
measurements. It performs no provider request or model stat/hash. Invalid IDs return
422 `download_invalid_job_id`; unknown valid IDs return 404
`download_job_not_found`. Resource status includes the latest job ID and persisted
progress. Old untracked resources return `job_id: null`. All new status fields use
the accepted shared public filter; signed URLs and authentication are never job data.

Only one Backend process is supported. Its startup reconciles previous queued or
running operations to `failed` / `download_interrupted`, releases their claims and
retains files, partials, measurements and completed history. Repeated startup does
not rewrite those terminal jobs. No request is replayed and file existence cannot
turn an interrupted operation into success. A retained process lifetime lock
refuses competing Backend ownership; this is not a multiprocess lease service.
After interruption, explicitly acquire again rather than expecting automatic resume.
Schema startup is additive and does not rewrite old rows/notes or invent jobs.
An explicit acquire of a verified installed legacy file records its measured size
for the new job and rechecks the verified file identity before completed admission;
a replacement is refused without changing the old row or overwriting the file.

Use `wait_for_job` for a download ID. It returns resource IDs and per-component
verified SHA-256/size, with empty media locator lists. The same 50-second overall
budget and timeout/last-known-status contract apply; waiting again reads the same
job. No total disk budget, cancel endpoint or automatic retry is provided yet.
