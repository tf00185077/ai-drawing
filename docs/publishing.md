# Daily Patreon publishing

The Backend owns publishing state. The computer UI, Discord bot, MCP and the publisher script
all use the HTTP API under `/api/publishing`; the domain rules live in
`backend/app/services/publishing.py`. The reasons behind the design are in
[the design spec](superpowers/specs/2026-12-10-daily-patreon-publishing-design.md).

## Concepts

- **Approval**: the owner marks a Gallery image as fit for publishing. Only approved images join a batch.
  The approval pool is the approved images that are in no batch.
- **Batch**: one future Patreon post, an ordered list of approved images. An image is in at most one batch.
- **Queue**: batches in `ready` or `failed` status, ordered by `queue_position` (1 is next).
- **Settings**: `publish_time` (local `HH:MM`), `default_tier`, `min_images`, `max_images`, `paused`.
  A batch can override the tier with `tier_override`.
- **Claim**: the publisher script asks for the next batch once the publish time has passed. At most one
  claim is open at a time; it expires 30 minutes after it started.
- **Attempt**: one publish run (with a batch) or one recorded skipped day (without a final post).
  Finished attempts are announced to the owner through notifications until acknowledged.

All times are host local time (naive). The Backend uses its own clock for every claim.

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
- When the head `ready` batch cannot be claimed because of `tier_not_set` or `image_file_missing`, the first
  such claim of the day records a `skipped_blocked` attempt (with the batch and the error code), then fails
  as usual.
- `POST /batches/{id}/resolve` with `published=false` returns the batch to the front of the queue, but the rest
  of that day stays blocked: the one-post-per-day rule counts the `unknown_after_publish` attempt.
- The one-post-per-day rule is keyed on the local date of the claim time. A `published` or
  `unknown_after_publish` attempt that started today makes the next claim `not_due` until tomorrow.
- Service calls commit on success; a rejected request leaves no partial change.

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
| `not_due` | Before the publish time, another run is open, or today already has a post. The publisher exits quietly. |
| `paused` | Publishing is paused; resume it in publishing settings. The publisher exits quietly. |
| `nothing_ready` | Mark a batch ready to queue it. The publisher exits quietly. |
| `attempt_not_open` | The attempt is unknown or already reported; claim the next batch again. |
| `attempt_not_found` | Acknowledging a notification: list pending notifications and use an existing attempt id. |
| `invalid_outcome` | Report one of `published`, `failed_before_publish`, `unknown_after_publish`. |
| `post_url_required` | Give the Patreon post URL with a `published` report or a `published=true` resolve. |
| `batch_not_failed` | Only `failed` batches can be retried. |
| `batch_not_needs_check` | Only `needs_check` batches can be resolved. |

## Routes

All routes are under `/api/publishing` and use JSON.

| Route | Purpose |
|---|---|
| `GET /state` | settings, pool of unbatched approved image ids, all batches, and `next_run`; first expires stale claims |
| `POST /approvals` `{image_ids, via}` | approve images |
| `DELETE /approvals/{image_id}` | withdraw an approval (removes the image from its editable batch) |
| `POST /batches` `{name?, image_ids?}` | create a draft batch |
| `PATCH /batches/{id}` `{name?, tier_override?}` | edit name or tier override |
| `POST /batches/{id}/images` `{image_ids}` | append images |
| `PUT /batches/{id}/images` `{image_ids}` | set the full image order |
| `POST /batches/{id}/ready`, `/draft` | queue or unqueue a batch |
| `POST /batches/{id}/retry` | `failed` back to `ready` |
| `POST /batches/{id}/resolve` `{published, post_url?}` | settle a `needs_check` batch |
| `PUT /queue` `{batch_ids}` | move the listed queued batches to the front, in order |
| `PATCH /settings` | change any of the settings |
| `POST /claims` | claim the next batch: `{attempt_id, batch_id, title, tier, files}` |
| `POST /attempts/{id}/report` `{outcome, post_url?, error_code?, draft_url?}` | finish a claim |
| `GET /job-images/{job_id}` | Gallery image ids, paths and publish state of one job |
| `GET /notifications` | finished attempts not yet announced |
| `POST /notifications/{attempt_id}/ack` | mark one announced |

The Gallery list items also carry `publish_state` (`approved`, `batch_id`, `published`).
