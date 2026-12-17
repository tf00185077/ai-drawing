# Daily Patreon publishing

The Backend owns publishing state. The computer UI, Discord bot, MCP and the daily Codex
job use the HTTP API under `/api/publishing`. Domain rules live in
`backend/app/services/publishing.py`. See the [original design](superpowers/specs/2026-12-10-daily-patreon-publishing-design.md)
for the Backend design and [current setup and recovery](../publisher/README.md) for operation.
See [publishing folders](publishing-folders.md) for the activation procedure,
Gallery filters, versioned upload contract and recovery.

## Daily Gallery run on Windows

The per-invocation behavior below describes the offline candidate. It requires
the matching Backend, skill and automation prompt. The installed job and service
retain their original daily rules until those components are updated together.

1. Review the title, cover, order and paid tier in Gallery. **標為就緒** authorizes a batch
   for a future daily run. This action only queues the batch. No Patreon draft or upload
   is made in advance. **重試** returns a failed batch to `ready`.
2. Codex controls the schedule, currently 09:00 Asia/Taipei. Each invocation starts a
   separate job in the `ai-drawing` project. Read the installed `patreon-publish` and
   `ego-browser` skills. Observe the first ready batch in `next_run.batch_id` and use
   that ID for a single `POST /claims?codex_head=<id>`. Stop on pause, an empty queue,
   an unresolved check, an open claim or a changed head. The job has no second clock
   window. A previous success, failure or skip on the same date does not block it.
3. Codex checks for a duplicate on Patreon and performs all work in this run in Ego Lite.
   Use the claim's title (the Taipei date for an unnamed batch), exact paid tier and
   ordered files. For a folder claim with `capture_required`, use the saved upload
   returned by `POST /attempts/{id}/capture` after checking for duplicates. Bind the
   editor via `POST /attempts/{id}/draft` and recheck `GET /attempts/{id}/capture`
   before publication. Disable individual sales, notifications and Patreon scheduling.
   Upload only the first image above the title. Insert each remaining image in the body
   in order, one inline block per image, with no prose or attachments.
4. Reopen the saved editor by ID. Verify one cover and the remaining images in order
   against the actual upload list in both the editor and unlocked preview. A different
   image count in the working Gallery batch does not invalidate that list.
   Check the locked preview for exposed paid content.
   Verify the settings and live claim immediately before clicking once. Report the
   result to the Backend. The post goes live after the upload and verification steps.

Check Patreon before resolving an uncertain attempt or retrying a failure. A post made
manually can leave its batch marked failed. Never requeue a batch already published.

## Approving a Gallery selection

Select images in the desired order and open the bulk approval dialog. Choose one action.

- **Approve images only** (default) keeps existing batch assignments. Newly approved
  images appear in the unbatched pool.
- **Create a new batch** requires a name. Use the intended Patreon draft title.
  The first image selected becomes the cover.
- **Add to an existing draft** lists editable drafts only. New images are appended
  in selection order without duplicating existing members.

Confirmation saves approval and any batch assignment in one request. A conflict leaves
the selection intact. Cancel closes the dialog without saving. Creating a Gallery batch
leaves it in `draft` and does not create a post on Patreon.

## Concepts

- **Approval**: the owner marks a Gallery image as fit for publishing. Only approved images join a batch.
  The approval pool is the approved images that are in no batch.
- **Batch**: one future Patreon post, an ordered list of approved images. An image is in at most one batch.
- **Queue**: batches in `ready` or `failed` status, ordered by `queue_position` (1 is next).
- **Settings**: `publish_time` (local `HH:MM`), `default_tier`, `min_images`, `max_images`, `paused`.
  A batch can override the tier with `tier_override`. Image counts must satisfy
  `10 <= min_images <= max_images <= 60`. Partial updates validate the resulting pair.
- **Claim**: the daily Codex job asks for the next ready batch at the configured time. At most one
  claim is open at a time; it expires 30 minutes after it started.
- **Attempt**: one publish run (with a batch) or one recorded skipped day (without a final post).
  Finished attempts are announced to the owner through notifications until acknowledged.

Scheduling and daily accounting use Asia/Taipei. The Backend reads its clock after reserving the
SQLite writer for a claim. `publish_before` is an exclusive offset-aware timestamp at the earlier
of Taipei midnight or the end of the 30-minute lease. The publisher must check it immediately
before clicking. The full lease remains available to report a click made before the deadline.
Attempt history timestamps include the Taipei offset. `next_run.time` and daily slot accounting
describe the original polling client. For Codex, the first ready ID is a precondition on the queue
head. A stale request cannot take the following batch. Older servers may ignore extra query
parameters and retain daily limits until the updated Backend is deployed.

## Batch statuses

| Status | Meaning |
|---|---|
| `draft` | being assembled; not in the queue |
| `ready` | in the queue, claimable |
| `publishing` | One job holds the claim. The working copy stays editable in folder mode. |
| `published` | The post is confirmed. Saved history is independent of later working edits. |
| `failed` | the publisher reported `failed_before_publish`; stays at the front of the queue until retried |
| `needs_check` | outcome unknown (`unknown_after_publish` or an expired claim); the owner must check Patreon |

Before folder adoption only `draft`, `ready` and `failed` batches can be edited.
With folders enabled all working selections remain editable. After capture any
changes affect the working selection alone. A published batch cannot be requeued.

## Behaviours to know

- Skips (`skipped_paused`, `skipped_nothing_ready`, `skipped_blocked`) are recorded at most once per local
  date per outcome, so a publisher that retries during the day does not spam notifications.
- Claiming rechecks selection bounds and tier. Only legacy claims read Gallery originals.
  Folder claims return an empty initial file list until capture. A blocked queue
  head records a `skipped_blocked` attempt with the batch id and stable error code.
- An expired lease becomes `needs_check`, even when a late success report is the first request
  after expiry. The owner must check the post and resolve that attempt. A recorded draft and a
  confirmed post must share the same post ID and, when both links name a creator, the same creator.
- A success report or owner confirmation may include a `published_at` timestamp with an explicit
  offset taken from the verified Patreon post. Its Taipei date consumes the daily slot. Without a
  verified timestamp, the Backend retains the URL and leaves `published_at` empty. `finished_at`
  records when the Backend received the report or recorded expiry. When either of
  two dates is plausible, it reserves the claim date and the following date. A delayed owner check
  does not consume the date of the check itself.
- An ambiguous click whose lease reaches midnight blocks future claims until the owner checks
  Patreon. Resolving with `published=false` returns a folder attempt to draft for explicit
  authorization. Legacy attempts return to the queue front.
- Batch reads expose the raw `tier_override`, the effective `tier` and any `last_error_hint`.
  For an in-progress or completed attempt, including failures awaiting retry, `tier` is the tier
  captured when claimed. Failed and uncertain batches carry `recovery_attempt_id`. Supply that positive integer as the required
  `expected_attempt_id` when retrying or resolving from a notification or an earlier state read.
- Editing, claiming, reporting and recovery reserve the SQLite writer before inspecting eligibility.
  A failed edit or multi-image approval rolls back the entire request.

## Error body

Every business-rule failure returns `{"error": {"code", "message", "hint"}}`. The status is 404 for codes ending in
`_not_found` and 409 for everything else. Request shape errors are the usual FastAPI 422.

| Code | Meaning and hint |
|---|---|
| `image_not_found` | The image id is not in the Gallery. Use an existing Gallery image id. |
| `image_not_approved` | Approve the image before adding it to a batch. |
| `image_already_published` | A legacy published selection is locked until folder adoption. |
| `batch_not_found` | List batches and pick an existing batch id. |
| `batch_locked` | Check the destination or requested queue transition. Adding to a draft requires it still be a draft. |
| `batch_too_small` | Add images until the batch has at least `min_images`. |
| `batch_too_large` | Remove images until the batch has at most `max_images`. |
| `tier_not_set` | Set a default tier in publishing settings or a tier override on the batch. |
| `image_file_missing` | An image has no file inside the Gallery folder; restore it or remove the image from the batch. |
| `not_due` | Another claim is open or a check is unresolved. Polling clients also wait for the configured time and day. |
| `queue_changed` | The first ready batch changed since the Codex job read the queue. End this run. |
| `paused` | Publishing is paused; resume it in publishing settings. The publisher exits quietly. |
| `nothing_ready` | Mark a batch ready to queue it. The publisher exits quietly. |
| `attempt_not_open` | Refresh the batch and review the existing attempt. Expired claims require an owner check on Patreon. |
| `attempt_not_found` | Acknowledging a notification: list pending notifications and use an existing attempt id. |
| `invalid_outcome` | Report one of `published`, `failed_before_publish`, `unknown_after_publish`. |
| `post_url_required` | Give the Patreon post URL with a `published` report or a `published=true` resolve. |
| `batch_not_failed` | Only `failed` batches can be retried. |
| `batch_not_needs_check` | Only `needs_check` batches can be resolved. |
| `invalid_settings` | Supply a valid clock time, pause flag and effective bounds from 10 through 60. |
| `attempt_id_required` | Read the current recovery attempt ID before retrying or resolving. |
| `post_draft_mismatch` | Verify the post ID and creator against the known Patreon draft. |
| `batch_members_changed` | Refresh the batch before applying an ordered edit or moving an image. |
| `attempt_mismatch` | Refresh the batch and verify its latest actionable attempt. |
| `invalid_destination` | Choose one existing draft or one new draft. |
| `image_in_other_batch` | Review the original batch before moving the selected image. |
| `invalid_post_url`, `invalid_draft_url` | Use the HTTPS Patreon post URL or its matching draft editor route. |
| `invalid_published_at` | Supply a verified timestamp with offset within the observed publishing dates. |

## Routes

All routes are under `/api/publishing` and use JSON.

| Route | Purpose |
|---|---|
| `GET /state` | settings, pool of unbatched approved image ids, all batches, and `next_run`; first expires stale claims |
| `POST /approvals` `{image_ids, via, batch_id?, new_batch_name?}` | Approve all images. One optional destination places them into an existing or new draft in the same transaction. Images already in another batch cause a conflict. Returns `{image_ids, batch?}`. |
| `POST /approvals/withdraw` `{image_ids}` | Withdraw all selected approvals together. Returns `{image_ids}`. |
| `DELETE /approvals/{image_id}` | withdraw an approval (removes the image from its editable batch) |
| `POST /batches` `{name?, image_ids?}` | create a draft batch |
| `PATCH /batches/{id}` `{name?, tier_override?}` | edit name or tier override |
| `POST /batches/{id}/images` `{image_ids}` | append images |
| `PUT /batches/{id}/images` `{image_ids}` | set the full image order, optionally conditioned on `expected_image_ids` (observed destination order) and `expected_sources` (image ID to previous batch ID, or null for the pool). Both checks precede any move. |
| `POST /batches/{id}/ready`, `/draft` | queue or unqueue a batch |
| `POST /batches/{id}/retry` `{expected_attempt_id}` | `failed` back to `ready` |
| `POST /batches/{id}/resolve` `{published, post_url?, published_at?, expected_attempt_id}` | settle a `needs_check` batch |
| `PUT /queue` `{batch_ids}` | move the listed queued batches to the front, in order |
| `PATCH /settings` | change any of the settings |
| `POST /claims?codex_head=<id>` | Claim the observed first ready batch for one Codex invocation. Omit the parameter for the original daily polling contract. |
| `POST /attempts/{id}/report` `{outcome, post_url?, published_at?, error_code?, draft_url?}` | finish a claim |
| `GET /job-images/{job_id}` | Gallery image ids, paths and publish state of one job |
| `GET /attempts?limit=50` | Read 1 through 100 recent attempts, newest first, including acknowledged or open attempts. |
| `GET /notifications` | reconcile expired leases, then list finished attempts awaiting announcement |
| `POST /notifications/{attempt_id}/ack` | mark one announced |

The Gallery list items also carry `publish_state` (`approved`, `batch_id`, `published`).
