# Daily Patreon publishing

The Backend owns publishing state. The computer UI, Discord bot, MCP and publishing clients
use the HTTP API under `/api/publishing`. The domain rules live in
`backend/app/services/publishing.py`. The reasons behind the design are in
[the design spec](superpowers/specs/2026-12-10-daily-patreon-publishing-design.md).

## Local Codex schedule

The [offline templates](../publisher/README.md) describe a separate local Codex job for
each invocation. The scheduler controls the start time, normally 09:00 in Asia/Taipei.
Marking a batch ready only queues it. No draft or upload is prepared ahead of time.

Read `next_run.batch_id` from the state and request `POST /claims?codex_head=<id>`
once. This local request requires the same first ready batch under the database lock.
A changed head, a paused queue, another open claim or a pending owner check stops
the run. A previous success, failure or skip on the same date does not block it.
Do not retry a lost claim or move to a second batch in the same job.

Create at most one draft. Use the first file above the title and insert the rest in
order as individual images in the paid body. Verify the reopened editor, exact paid
tier, locked and unlocked previews and live claim. Compare the layout and media order
with the actual upload list. Do not use the working Gallery count as a second check.

The polling client still uses `POST /claims` without parameters. Its start time,
daily slot and `next_run.time` rules below apply to that client. Both modes retain
batch eligibility, the exclusive claim, expiry, reporting and duplicate checks.

## Concepts

- **Approval**: the owner marks a Gallery image as fit for publishing. Only approved images join a batch.
  The approval pool is the approved images that are in no batch.
- **Batch**: one future Patreon post, an ordered list of approved images. An image is in at most one batch.
- **Queue**: batches in `ready` or `failed` status, ordered by `queue_position` (1 is next).
- **Settings**: `publish_time` (local `HH:MM`), `default_tier`, `min_images`, `max_images`, `paused`.
  A batch can override the tier with `tier_override`. Image counts must satisfy
  `10 <= min_images <= max_images <= 60`. Partial updates validate the resulting pair.
- **Claim**: the publisher script asks for the next batch once the publish time has passed. At most one
  claim is open at a time; it expires 30 minutes after it started.
- **Attempt**: one publish run (with a batch) or one recorded skipped day (without a final post).
  Finished attempts are announced to the owner through notifications until acknowledged.

Scheduling and daily accounting use Asia/Taipei. The Backend reads its clock after reserving the
SQLite writer for a claim. `publish_before` is an exclusive offset-aware timestamp at the earlier
of Taipei midnight or the end of the 30-minute lease. The publisher must check it immediately
before clicking. The full lease remains available to report a click made before the deadline.
Attempt history timestamps include the Taipei offset. `next_run.time` shows the configured Taipei
schedule. A paused queue, open claim or pending owner check can defer the run.

## Batch statuses

| Status | Meaning |
|---|---|
| `draft` | being assembled; not in the queue |
| `ready` | in the queue, claimable |
| `publishing` | claimed by the publisher; locked |
| `published` | posted; images keep their approval |
| `failed` | the publisher reported `failed_before_publish`; stays at the front of the queue until retried |
| `needs_check` | outcome unknown (`unknown_after_publish` or an expired claim); the owner must check Patreon |

Only `draft`, `ready` and `failed` batches can be edited.

## Behaviours to know

- Skips (`skipped_paused`, `skipped_nothing_ready`, `skipped_blocked`) are recorded at most once per local
  date per outcome, so a publisher that retries during the day does not spam notifications.
- Claiming rechecks the current image bounds, tier and on-disk Gallery files. A blocked queue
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
  Patreon. Resolving with `published=false` returns the batch to the queue front and releases the
  overnight hold. Its original claim date remains reserved.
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
| `image_already_published` | The image is already published (or in a published batch) and cannot move or be withdrawn. |
| `batch_not_found` | List batches and pick an existing batch id. |
| `batch_locked` | The batch is `publishing`, `published` or `needs_check`, or is not in the queue; it cannot be edited or reordered. |
| `batch_too_small` | Add images until the batch has at least `min_images`. |
| `batch_too_large` | Remove images until the batch has at most `max_images`. |
| `tier_not_set` | Set a default tier in publishing settings or a tier override on the batch. |
| `image_file_missing` | An image has no file inside the Gallery folder; restore it or remove the image from the batch. |
| `not_due` | An open claim or unresolved check blocks publishing. Polling clients also check the start time and daily slot. |
| `queue_changed` | The observed first ready batch changed. Stop the current run. |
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
| `POST /claims` or `POST /claims?codex_head=<id>` | Claim the next batch and receive `{attempt_id, batch_id, title, tier, files, publish_before}` |
| `POST /attempts/{id}/report` `{outcome, post_url?, published_at?, error_code?, draft_url?}` | finish a claim |
| `GET /job-images/{job_id}` | Gallery image ids, paths and publish state of one job |
| `GET /attempts?limit=50` | Read 1 through 100 recent attempts, newest first, including acknowledged or open attempts. |
| `GET /notifications` | reconcile expired leases, then list finished attempts awaiting announcement |
| `POST /notifications/{attempt_id}/ack` | mark one announced |

The Gallery list items also carry `publish_state` (`approved`, `batch_id`, `published`).
