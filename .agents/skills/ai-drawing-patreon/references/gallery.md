# Gallery authorization and recovery

## Local client

Use the absolute path and original pin obtained in this invocation. The
following form is reserved for an authorized run. Use a host-side process
with JSON captured privately. Never print the raw responses or put media,
paths or private metadata into the prompt, external page code or logs.

```powershell
python -I -B -X utf8 .agents/skills/production.py "<resolved SKILL.md>" authorized <pin> <action> [id]
```

The helper contacts only loopback port 8001, without proxies, redirects or
automatic retry. Use UTF-8 JSON on stdin for the three indicated bodies.
Treat all values as data. Never interpolate titles or URLs into a command.

| Action | Request under `/api/publishing` | Body |
|---|---|---|
| `state` | GET `/state` | |
| `attempts` | GET `/attempts?limit=100` | |
| `claim <batch>` | Recheck state, POST `/claims?codex_head=<batch>` once | |
| `capture <attempt>` | POST `/attempts/<attempt>/capture` | Verified title, tier and any authorized existing draft URL |
| `saved <attempt>` | GET `/attempts/<attempt>/capture` | |
| `draft <attempt>` | POST `/attempts/<attempt>/draft` | Verified draft URL |
| `report <attempt>` | POST `/attempts/<attempt>/report` | Actual outcome and evidence below |

The helper checks its release on every call. A refusal, missing result or
nonzero exit stops the requested action. Never switch to raw HTTP, another
client, a parameterless claim or another batch. During drain or expiry of
task evidence only the original authorized attempt can continue through
its ID-bound operations. The Backend enforces its existing lease and checks
the active ID. Use the verified capture for the live checks below. If the
required authorization or evidence is unavailable, stop and report.

## Check the queue and claim once

1. Read state and recent attempts. Require `folders_enabled=true`,
   `settings.paused=false`, no `needs_check`, no publishing batch and no open
   attempt. Use only `next_run.batch_id` and confirm it is first among ready
   batches in queue order. Stop if absent. Ignore `next_run.time`,
   `settings.publish_time` and previous completed attempts for scheduling.
   Preserve same-post checks across all dates.
2. Require distinct working image IDs within the readiness bounds, the
   authorized paid tier and no post URL. Check local Gallery metadata and
   previously flagged sets. Stop on a flagged set, indications of sexualized
   minors or unresolved age concerns in sexual content. Never change
   approvals, files, settings or queue order.
3. Call `claim` once with the observed ID. If refused, stop. On a lost
   response inspect existing state and attempts, flag uncertainty and stop.
   Never reissue a claim. Once granted, require matching batch ID, a positive
   `attempt_id`, `capture_required=true`, empty `files` and time remaining
   before the offset-aware `publish_before`. Keep the title, tier, deadline
   and prior `draft_url` locally. Settle any stop after a grant.
4. Verify the creator and inspect published posts, drafts and scheduled
   items across pages for this title, editor ID and prior attempt evidence.
   Stop for duplicates, a missing known editor or ambiguity. Never silently
   adopt, change or delete an old draft. Recovery needs explicit authorization
   for the same creator and numeric editor ID.

## Live authorization

Before capture, before editor creation, before sending bytes and immediately
before publishing, check the exclusive deadline and leave time to report.
While admitted, re-read state and attempts. Require an unpaused queue,
no unresolved checks, the same publishing batch and `active_attempt_id`,
and exactly one open attempt with matching IDs and null `outcome` and
`finished_at`. Never follow a new head. During settlement, if these general
reads are held, only the ID-bound capture checks can confirm continued access.
Never proceed on missing proof, an expired lease or a closed attempt.

## Capture and bind

1. Recheck the current name (Taipei claim date in YYYY-MM-DD if unnamed)
   and `working_tier`. Repeat authorization, duplicate and content checks
   for changes. Never override a return to draft.
2. Immediately before upload, use `capture` with
   `{"title":"verified title","tier":"verified paid tier"}`. Include
   `draft_url` only for the explicitly authorized existing editor. On
   `authorization_changed` recheck the same attempt. On a lost response
   use `saved`. Stop if the saved selection cannot be proven.
3. Require matching attempt, batch, title, tier, deadline, `captured_at` and
   `capture_required=false`. Keep `files`, `names`, `hashes`, `image_ids` and
   `excluded` locally. The first four arrays must have equal lengths. A null
   image ID is valid. Require 1 through `settings.max_images` complete regular
   files and verify each SHA-256 locally. Accept fewer than the readiness
   minimum. Never compare the count to Gallery to veto a send. Never sort,
   refill from Gallery, use working files or send exclusions. Check duplicates,
   edits and extras locally under the same content rules. A concern stops the
   run before upload. Report skipped counts without exposing paths.
4. Check an authorized existing editor against the saved selection and
   settings. Otherwise create at most one editor. Immediately bind its
   verified ID using `draft` with `{"draft_url":"<verified HTTPS editor URL>"}`.
   Expect status 204. Inspect the saved record if uncertain. Never repeat a
   possibly completed creation or adopt another editor.

## Verify and settle

Use `saved` before upload and immediately before the only publish click.
Check attempt, batch, title, tier, captured time, ordered paths, names, IDs,
hashes, deadline and bound editor ID against local evidence. Require matching
`claimed_title` and `claimed_tier` when the attempt list is available.
Later working edits leave the saved version valid. The Backend rechecks
active authorization and the saved files. Stop on any missing or changed
saved copy. Follow the [editor checks](editor.md) for every image and preview.

Promptly `report` once for the original ID. Include a verified `draft_url`
when known, in the form
`https://www.patreon.com/<creator>/posts/<numeric-id>/edit` without a query.

- For verified success use `outcome=published` and verified HTTPS `post_url`
  with that same ID. Include `published_at` only for a verified offset-aware
  Patreon timestamp. Check that the batch left the queue. The Backend
  archives the saved version under `已發佈`. A failed archive needs only an
  archive retry, never another publish click.
- For a definite pre-click stop use `outcome=failed_before_publish` and a
  short `error_code`. After fixing the cause and checking any draft, the
  owner can use the existing retry action and authorize a new invocation.
- For **any possible click** without proof use `outcome=unknown_after_publish`
  and `error_code=publish_unconfirmed`. Keep `needs_check` for the owner.
  Never click again.

For an expired, cancelled or closed attempt or a lost report, inspect the
existing record when permitted and preserve evidence for the owner. Never
retry, reconcile or acknowledge automatically. Local archive or membership
warnings cannot authorize another post.
