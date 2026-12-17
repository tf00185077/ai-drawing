# Daily Patreon publishing

The Backend owns publishing state. The computer UI, Discord bot, MCP and publishing
clients use the HTTP API under `/api/publishing`. Domain rules live in
`backend/app/services/publishing.py`. See the [original design](superpowers/specs/2026-12-10-daily-patreon-publishing-design.md)
for the Backend design and [current setup and recovery](../publisher/README.md) for operation.
See [publishing folders](publishing-folders.md) for the activation procedure,
Gallery filters, versioned upload contract and recovery.

## Daily Gallery run on Windows

Use the existing [Patreon Skill](../publisher/codex/patreon-publish/SKILL.md)
and [Gallery instructions](../publisher/codex/patreon-publish/references/gallery.md).
Codex controls the trigger. Leave the task paused during adoption.

1. **標為就緒** authorizes publication of a finished batch. It queues work without
   creating a Patreon draft. **重試** returns a failed batch to the ready queue.
2. On an authorized invocation use the [local Codex schedule](#local-codex-schedule)
   to claim the first ready batch once. The initial file list is empty in folder mode.
3. Capture the working folder via `POST /attempts/{id}/capture`. Upload the saved
   files in order. Keep the first above the title and the rest in the paid body.
   The working Gallery count may differ. Never fill gaps from Gallery originals.
4. Follow the unchanged Skill for editor settings, claim verification and reporting.
   Resolve uncertain results before retrying. A confirmed post leaves the queue
   and its capture moves to the published archive.

## Approving a Gallery selection

Select images in the desired order and open the bulk approval dialog. Choose one action.

- **Approve images only** (default) keeps existing batch assignments. Newly approved
  images appear in the unbatched pool.
- **Create a new batch** requires a name. Use the intended Patreon draft title.
  The first selected image starts at the front of the working folder. The first
  usable file at capture becomes the cover.
- **Add to an existing draft** lists editable drafts only. New images are appended
  in selection order without duplicating existing members.

Confirmation saves approval and any batch assignment in one request. A conflict leaves
the selection intact. Cancel closes the dialog without saving. Creating a Gallery batch
leaves it in `draft` and does not create a post on Patreon.

## Local Codex schedule

The [per-invocation templates](../publisher/README.md#production-gallery-workflow)
use the existing direct HTTP API. Codex alone sets run frequency. There is
no time window, daily quota or execution-ID check for this workflow.

Read `next_run.batch_id` from the state and request `POST /claims?codex_head=<id>`
once. This local request requires the same first ready batch under the database lock.
A changed head, a paused queue, another open claim or a pending owner check stops
the run. A previous success, failure or skip on the same date does not block it.
Do not retry a lost claim or move to a second batch in the same job.

The Backend accepts the existing parameterless claim as well. Both modes
retain eligibility, one open attempt, expiry and reporting. During a drain
an accepted attempt can settle under its original terms. The release system
does not read Codex settings or require proof that a particular Skill ran.

## Concepts

- **Approval**: the owner marks a Gallery image as fit for publishing. Only approved images join a batch.
  The approval pool is the approved images that are in no batch.
- **Batch**: one future Patreon post, an ordered list of approved images. An image is in at most one batch.
- **Queue**: batches in `ready` or `failed` status, ordered by `queue_position` (1 is next).
- **Settings**: `publish_time` (local `HH:MM`), `default_tier`, `min_images`, `max_images`, `paused`.
  A batch can override the tier with `tier_override`. Image counts must satisfy
  `10 <= min_images <= max_images <= 60`. Partial updates validate the resulting pair.
- **Claim**: the publisher requests the next ready batch. At most one
  claim is open at a time; it expires 30 minutes after it started.
- **Attempt**: one publish run (with a batch) or one recorded skipped day (without a final post).
  Finished attempts are announced to the owner through notifications until acknowledged.

Scheduling uses Asia/Taipei. The Backend reads its clock after reserving the
SQLite writer for a claim. `publish_before` is an exclusive offset-aware timestamp at the earlier
of Taipei midnight or the end of the 30-minute lease. The publisher must check it immediately
before clicking. The full lease remains available to report a click made before the deadline.
Attempt history timestamps include the Taipei offset. `next_run.time` gives today's
earliest time for a parameterless claim. It can be in the past. The automation
controls when it actually runs. Only the optional `codex_head` request
pins the first ready ID under the database lock. Older servers may ignore extra
query parameters. Verify support in the live API schema before using this mode.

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
- The Backend permits another ready batch after a success, failure or skip on
  the same date. A failed batch still needs an explicit retry. An unresolved
  `needs_check` blocks both claim modes until the owner reconciles the attempt.
  A polling client must enforce its own frequency and stop after one claim per run.
- A success report or owner confirmation may include a `published_at` timestamp with an explicit
  offset taken from the verified Patreon post. Without a
  verified timestamp, the Backend retains the URL and leaves `published_at` empty. `finished_at`
  records when the Backend received the report or recorded expiry. These dates
  are retained for history even when a report arrives after midnight.
- An ambiguous click whose lease reaches midnight blocks future claims until the owner checks
  Patreon. Resolving with `published=false` returns a folder attempt to draft for explicit
  authorization. Legacy attempts return to the queue front.
- Batch reads expose the raw `tier_override`, the current `working_tier` and any
  `last_error_hint`. For an in-progress or completed attempt, `tier` reflects the
  claim until capture fixes the verified upload tier. Failed and uncertain batches
  carry `recovery_attempt_id`. Supply that positive integer as the required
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
| `not_due` | An open claim or unresolved check blocks publishing. Parameterless claims also check the configured start time. |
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
| `POST /claims` | Parameterless claim. Returns `attempt_id`, `batch_id`, `title`, `tier`, `files`, `capture_required`, `draft_url` and `publish_before`. Folder claims require a separate [capture](publishing-folders.md#http-additions). |
| `POST /claims?codex_head=<id>` | Optional per-invocation claim for the observed first ready batch. Uses the same response format. |
| `POST /attempts/{id}/report` `{outcome, post_url?, published_at?, error_code?, draft_url?}` | finish a claim |
| `GET /job-images/{job_id}` | Gallery image ids, paths and publish state of one job |
| `GET /attempts?limit=50` | Read 1 through 100 recent attempts, newest first, including acknowledged or open attempts. |
| `GET /notifications` | reconcile expired leases, then list finished attempts awaiting announcement |
| `POST /notifications/{attempt_id}/ack` | mark one announced |

The Gallery list items also carry `publish_state` (`approved`, `batch_id`, `published`).
