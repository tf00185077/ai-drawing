# Publishing from editable Windows folders

This is the folder-mode companion to [Patreon publishing](publishing.md). The
[approved design](superpowers/specs/2026-12-17-patreon-publishing-folders-design.md)
covers the owner decisions. A checkout alone does not change the running service.

## Owner workflow

1. Approve an image in Gallery, Discord or MCP. Approval without assignment
   puts a new copy in `發布批次/未建立批次`. Reapproving an assigned image
   keeps its assignment. A draft, even an empty one, gets its own directory.
   Unnamed batch 3 uses `發布批次/未命名批次 [003]`. A named batch uses a
   Windows-safe title followed by the same stable ID. The suffix stays local.
2. Open the batch on the publishing page. Use its working path in ComfyUI.
   Replace an image under the same filename. Keep intermediate files elsewhere.
   Refresh to see the actual list and any skipped files. Use the system for
   moves, ordering, additions and removals. Removing a member returns it to
   the pool. Withdrawal keeps a private recovery copy. Reapproval starts from
   the Gallery original.
3. **標為就緒** authorizes the next eligible job. Finalize edits before this
   action. The first usable file is the cover. The Backend saves the upload
   just before transfer. At that point the version, paid tier and title are
   fixed. A withdrawal after capture can still appear in this post.
4. After verified success, look under `已發佈` for the saved version.
   Its directory includes the verified Taipei date when known. A later
   working edit preserves the archive and cannot republish the post.
   If only the archive remains, edit the batch through the app to start a
   separate working copy before retouching.

When the last image leaves a published batch with a settled or reconstructed
archive, synchronization removes its empty directory under `發布批次`.
The batch view returns to the original archive under `已發佈`. Deleting
that empty working directory yourself also leaves other batches free to
retouch and publish. If you later add images to the emptied batch, its new
working copy starts with those images only. The archived images stay in
place. Extra files (including hidden files), subdirectories and pending
assignments keep a working directory in use. Drafts keep their directories
even when empty.

### What controls the post

The working folder decides which files to send. Use top-level, visible, regular
still PNG, JPEG or WebP files in natural name order. A valid extra file counts
even without a Gallery ID. Missing, partial and changing files are listed
individually. Never repair missing files from Gallery during upload. A complete
image with a decoder error needs correction. The minimum applies to the
selection at readiness. At capture, one usable file suffices. Zero files,
inaccessible storage or more than the configured maximum stop the upload.
The saved upload is a private copy, including any high resolution retouches.

### Automatic retouch

After folder activation, open Automatic retouch in Gallery. It starts disabled.
The inventory includes the entire approved pool and editable unpublished
folders, independent of Gallery search filters. Preview a saved preset
revision, check the projected render count, edited files and exclusions, then
confirm the change. The extra-space estimate uses four bytes per new output
pixel before compression. Allow additional space for frozen sources, AI
intermediates, captures and archives.

- A shared rule covers the pool and drafts, including future approvals.
  An individual folder can opt out or use its own revision. Marking a batch
  ready freezes its effective revision. Explicitly include already-ready
  batches to update those following the shared rule. This preserves queue
  positions. Changing a saved preset alone leaves every folder unchanged.
- The Backend scans while the Gallery is closed. It reuses matching results
  across moves and reorders. A file approved directly into a draft uses its
  destination rule. The pool prepares files and has no publication authority.
- An owner-selected version takes precedence, including when automatic
  retouch is off. It follows the approval and matching working bytes across
  moves. A changed source requires a new decision. Withdrawal ends the pin.
  To remove it, choose Follow automatic settings. Reapproval starts fresh.
- For each externally edited managed file, choose the edit as-is or opt that
  edit into the preset. Each decision follows that exact content. Visible
  unmanaged images receive the folder preset unless explicitly excepted.
  Work stays in the existing folders. Private results never appear there as
  extra uploads.
- Review the ordered proposed delivery in Publishing. Resolve duplicate
  output names before claiming. The first remaining delivery is the cover.
- If a completed delivery goes missing or fails its SHA-256 check, the
  background worker automatically rerenders it once using the same frozen
  input and settings. This includes a pinned version with an unchanged
  source even when automatic presets are off. A pending or uncertain
  repair holds the ready head. No accepted GPU attempt is replayed on timeout.
- A confirmed repair failure is marked **已略過**. The next authorized run
  can send the remaining files in order. The Backend records the exclusion
  and never substitutes the original. If all files are skipped, no claim
  is granted. Use **重試修圖** before capture to try a skipped image again.
  Initial render failures, conflicting edits and unavailable storage still
  require review. No render retry retries a Patreon post.

Preview deactivation before confirming. Affected unpinned files return to
working-file delivery. A frozen ready folder retains its selected revision
until explicitly included or individually changed. Resolve open or uncertain
attempts before changing defaults. Automatic settings cannot reopen a post.

At capture, the Backend copies one verified delivery per included working
file. Its private manifest preserves ordered source names and hashes,
output names and hashes, selected jobs and preset revisions. Edited copies in
an enhanced upload are re-encoded when needed to remove private metadata and
normalize orientation. JPEG re-encoding can change compressed bytes. Legacy
uploads with no active rule or pin retain byte-for-byte copies. The Backend
rechecks the folder, working revision and private delivery hashes before saving.
Later edits cannot change the captured upload. A confirmed archive contains
the delivered bytes. Retirement verifies working hashes against the source
list. Reopening an enhanced archive starts from the retained working inputs,
so moving a member later avoids applying the enhancement twice.

Confirmed membership follows the original approval and assignment revisions.
Files skipped after a failed repair follow the same rules as other omissions.
When 28 out of 30 files are sent, only the two unchanged omitted members
lose approval. A newer assignment or reapproval survives. If a late file
was added or replaced, keep it in the working tree or recovery storage.
An uncertain outcome requires checking the exact Patreon ID. Confirmation
without a saved upload records the post but leaves membership pending for
manual verification. Do not guess the sent list from today's files.

### Gallery and recovery

Gallery always shows original images. Choose one status, then optionally a
batch for assigned or published results. Counts reflect the other search
fields before paging. A later withdrawal or reassignment takes precedence
over a previous post. Open its history to see the earlier title and saved order.
A reconstructed archive contains old Gallery copies with no proof of the
original upload bytes.

A failed disk change can leave the database edit committed. Check the warning
and resolve access, storage space, file handles or conflicting names, then use
the folder retry control. Never repeat a publish click to repair local storage.
After an uncertain result, confirming non-publication of a folder attempt
returns the batch to draft. Mark it ready explicitly after checking any
existing editor. Discord shows the resulting batch status after confirmation.
Returning a batch to draft before upload cancels that run. Discord reports the
cancellation without a retry button. A failed pre-click attempt has a separate
explicit retry action.

## Windows adoption

1. Pause the automation and reconcile open and uncertain attempts first.
   Keep the existing service registration and both retired Windows tasks
   unchanged. Coordinate a quiet window for Gallery, Discord and MCP edits.
   Preserve the database and all existing media. Confirm the normal managed
   Windows release separately. The additive release definition is
   [publishing-folders-v1](../scripts/windows-release/migrations/publishing-folders-v1.json).
   The release must apply the schema before running the CLI.
2. Choose an **absent**, private directory on a local volume outside the
   checkout, service trees, Gallery and watched paths. Restrict the parent ACL
   to the owner and service identities. Allow space for working, upload,
   recovery and archive copies. Keep the entire root, including `.private`,
   together in backups. Do not configure any part of it as a ComfyUI watched
   directory. There is no automatic media purge. An existing verified
   historical tree with its original private inventory can be adopted in
   place. The CLI rechecks the full inventory and original hashes and
   refuses conflicts without overwriting edits.
3. From the released `backend` directory, use the same Python 3.11 environment,
   absolute SQLite database and Gallery paths as the service. Initially set
   the private directory only in this maintenance shell.

   ```powershell
   $env:PUBLISHING_DIR = 'E:\AI-Drawing-Publishing'
   python -m app.services.publishing_backfill
   python -m app.services.publishing_backfill
   ```

   Inspect the private inventory report for all statuses, pool, draft IDs,
   historical copies, open attempts and capacity. It contains private URLs.
   The sibling `.AI-Drawing-Publishing.staging` holds the proposed tree.
   Each run verifies order, membership and hashes, and replays the operation.
   The second run must copy zero files. On conflicts, preserve the stage,
   resolve the discrepancy and recheck. Do not use a partial tree.
4. With the sources still stable, run
   `python -m app.services.publishing_backfill --activate`. The command
   rechecks the stage, renames it into place and commits the activation
   marker. An interrupted activation can be reverified by running the same
   command. A completed activation is idempotent. Backfill neither queues
   nor withdraws items. Existing Patreon IDs remain in the database.
5. For the fixed `AI-Drawing-Publishing` directory at the root of the
   local Windows Gallery drive, pass `--bind-volume` on both checks and
   on `--activate` in steps 3–4. This lets the service read an explicit
   activation flag on its next request without changing service settings.
   Only this location is supported by the flag. No arbitrary path is read
   from the database. A conflicting environment path stops folder access.
   For any other location use the normal commands without this flag and
   configure the same `PUBLISHING_DIR` in the managed service environment.
   Follow the [project Skill setup](../publisher/README.md#production-gallery-workflow).
   Keep the creator mapping private. Verify settings, folder paths,
   counts, history and pending operations locally. No claim or real post
   is needed to check deployment. Resume only after agreement.
6. With the setting blank before adoption, legacy Gallery delivery is
   available. After activation with no volume binding a missing setting blocks a claim. Restore
   the private root and configuration together if either is lost. Keep
   automation paused during recovery. Reverting only the executable can
   bypass this check on an older release.

Before a rollback to software that cannot read retouch selections, hold
publishing and keep the automation paused. Preserve the database, the entire
publishing tree and private `.retouch` storage beside the Gallery together.
Verify the actual delivery choices and open attempts before resuming.

## HTTP additions

All publishing paths below are relative to `/api/publishing`. Folder previews,
local retries, claims, captures, draft binding and reports require loopback.
Working paths and media URLs stay out of Discord and MCP responses.

Creating a batch, appending images and replacing a selection return
`captured_batches` when the selected images came from batches with saved
uploads. The map pairs batch IDs with capture times before the edit.
MCP includes this map and explains in `edit_effect` that moved images
may still appear in the original post. Check `folder_error` for local
sync problems even when the selection change succeeded.

| Request | Result |
|---|---|
| `GET /batches/{id}/folder` | Local path, files, preview URLs, exclusions, pending work, captured version and confirmed history. Refresh stale thumbnail URLs through this endpoint. |
| `POST /batches/{id}/folder/retry` | Reconcile approved copies and retry pending local archive for this batch. |
| `POST /folder/retry` | Retry inventory and all pending archives, including a pool without a batch. |
| `POST /attempts/{id}/capture` | Save once for this attempt. Send the verified title, tier and any authorized prior editor URL. |
| `GET /attempts/{id}/capture` | Check saved files, hashes, active lease, pause state and deadline. |
| `POST /attempts/{id}/draft` | Bind the saved attempt to one verified editor URL. |
| `POST /attempts/{id}/archive` | Retry a confirmed archive only. Check the returned upload status. |

The following additional routes require a loopback caller. For folder
requests omit `batch_id` for shared defaults and the full editable inventory,
pass `0` for the pool or supply a positive batch ID for its own rule.

| Request | Result |
|---|---|
| `GET /api/retouch/folders` | Current policy and revision, file decisions, ordered preview, progress, exclusions and estimates. |
| `POST /api/retouch/folders/preview` | Project a policy without writing decisions or submitting jobs. |
| `POST /api/retouch/folders` | Apply the reviewed policy with its expected revision. Refresh after a conflicting save. |
| `POST /api/retouch/folders/action` | Supply the current opaque item key and `use_working`, `retouch`, `reset` or `retry`. A stale file choice requires refresh. |

`GET /api/gallery/` accepts `publish_status` (all, unapproved, approved,
batched, published), optional `batch_id` and comma-separated `checked_ids`.
Results include `status_counts`, `batches` and `matching_ids` across pages.
Approval and bulk withdrawal accept `expected_scope` with the selected
status and optional batch ID. A `selection_changed` conflict requires
refreshing the selected results. Adding to a draft requires it still be
a draft when saved.
