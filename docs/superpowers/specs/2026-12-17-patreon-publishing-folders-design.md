# Patreon publishing from editable batch folders

Draft for owner review, 2026-12-17. This describes proposed changes to
[Phase 10](../../roadmap/PHASE-10.md). The [current publishing guide](../../publishing.md)
describes the existing workflow.

## Owner decisions

The owner retouches or upscales copies in ComfyUI before publishing. Gallery
keeps the originals. The batch folder determines the images Patreon receives.
The Backend owns approval, assignment, title, tier, queue order and publication
history across Gallery, the publishing page, Discord and MCP.

- Create independent editable copies at approval or draft creation. Put all
  approved images without a batch together. Backfill every existing batch and
  unbatched approval, regardless of how it was created.
- Marking a batch ready authorizes automatic upload and publication. Read the
  folder when uploading, including when preparing a Patreon draft in advance.
  Missing Gallery members do not veto the upload. Never fetch replacements
  from Gallery at upload time.
- After confirmed publication, archive the uploaded version and automatically
  withdraw approval for batch members omitted from it. Keep their originals
  available for reselection. A failed or uncertain outcome cannot withdraw them.
- Filter the Gallery by one publishing status at a time. Within assigned or
  published images, optionally select a particular batch.

**Example.** The owner selects 30 images. At upload, two are missing and five
have been retouched. Patreon receives 28 images including the five edits.
While the remote draft waits, all 30 approvals remain. Success marks 28 as
published and returns the other two to ordinary, unapproved Gallery results.
Neither goes to the approved pool. If the two files reappear after upload,
they cannot change this post or its history.

## Approaches

1. Reading Gallery originals directly keeps storage simple but misses retouches.
2. **Chosen.** Write editable copies immediately. Treat ready as final approval
   and capture the folder at the first actual upload. This supports early
   draft preparation and gives the owner a clear editing deadline.
3. Waiting until the scheduled publication minute permits later edits but
   leaves upload and recovery for the posting window. A separate finalization
   button would add an owner action without improving the chosen workflow.

## Proposed folder behavior

Configure one private Windows root outside Gallery, the checkout, service
release trees and watched generation directories. The Backend service and
scheduled publisher need access. Example paths use the literal folder names
shown to the owner.

```text
E:\AI-Drawing-Publishing\
  發布批次\
    未建立批次\10231.png
    未命名批次 [003]\
    夏日海邊 [005]\001_10233.png
    夏日海邊 [005]\002_10234.png
  已發佈\
    2026-12-15 冬日溫泉 [002]\001_10004.png
```

| Event | Result |
| --- | --- |
| Approve only | Copy into the shared pool if unassigned. Preserve any existing assignment and edited copy. |
| Create a draft | Make its own folder even when empty or unnamed. An unnamed batch has an ID. The pool has none and can never be posted. |
| Assign, move or reorder | Move the existing working copy and update its numeric prefix. Preserve its bytes. The first image is the cover. |
| Remove from a batch | Move the copy to the pool and retain approval. |
| Rename a batch | Rename its folder. Keep the batch ID. Use the new display name on Patreon without the filesystem suffix. |
| Withdraw approval | Remove the copy from all uploadable locations. Keep any retouch in private recovery storage. Leave Gallery untouched. |
| Reapprove after withdrawal | Start a fresh copy from Gallery. Never silently restore a withdrawn edit. |

Use a safe Windows directory name with the batch ID suffix, including after
truncation or replacement of reserved characters. Keep a mapping from managed
filenames to Gallery IDs. A retouch overwrites the same filename. Use real
copies so in-place edits cannot change originals. Never overwrite an existing
edit when replaying an operation. Record pending filesystem changes durably
and finish or recover them before reading a folder for upload. A pending
withdrawal must never leak a stale file into a post.

Show the path, folder previews, actual count and any pending changes on the
owner's publishing page. Once prepared, show the captured version and any
later local differences separately. Keep local paths out of publishing tool
responses and Discord. Keep Gallery previews tied to the originals.

## Gallery filters

The owner chose a **single status** and an optional **specific batch**.
Use the top-level Gallery page (`/gallery`) reached from Prompt Workbench.
Keep the existing image grid, original previews and multi-image selection.
Place the status row below Checkpoint, LoRA and generation dates.

In this example 74 images have a batch awaiting publication. Selecting
batch #5 narrows the grid to 30. The example counts are illustrative.

```text
[Checkpoint] [LoRA] [生成日期起] [生成日期迄] [清除篩選]

[全部 1,200] [未核准 1,062] [已核准 0] [✓ 已有批次 74] [已發布 64]
批次  [#5 夏日海邊 · 30 張 · 就緒 ▾]

共 30 張    已選 0 張    第 1 / 2 頁
```

| Status | Gallery originals shown |
| --- | --- |
| 全部 | All results matching the other search fields. Default on first visit. |
| 未核准 | Never approved or approval withdrawn. |
| 已核准 | Approved and unassigned, corresponding to the shared pool. |
| 已有批次 | Assigned with publication still unconfirmed. Includes unnamed drafts, ready, publishing, failed and needs-check batches. |
| 已發布 | Confirmed published members, including those awaiting local archival. |

Each image belongs to exactly one of the four groups. An approval flag
alone does not distinguish them. Match the card badge and show a count
on each control. Use the group label alongside gray, green, amber or blue
respectively. Filtering alone never changes approvals or files.

### Choosing a batch

For 已有批次 and 已發布, show a dropdown starting at 全部批次. List
batches for that status by stable ID, name (未命名 if blank), matching
Gallery count and batch state. Include read-only batches and empty drafts.
Browsing a batch never makes it a destination for approval.
Clear the batch when switching status. If an existing selection stops
matching after a refresh, show an empty result with a way to reset it.
Never silently widen a selected batch to all batches.

### Counts, paging and selection

- Use Backend Gallery records for filters. Calculate group counts after
  Checkpoint, LoRA and generation date filters, before choosing a status
  or batch. Calculate the grid total after applying all active filters,
  then paginate at 20 images per page. Apply a stable newest-first order.
- Changing or clearing filters returns to page one. Remember filters and
  page on a return from the publishing screen. Retain checked images in
  selection order across pages of the same result set. If a filter change
  would clear checked images, offer to cancel or clear them and switch.
  Do not apply bulk actions to selections left over from another filter.
- Refresh badges, counts and results after approval, withdrawal, assignment
  or a conflict. Fill gaps and return to the last valid page if necessary.
  Keep published or locked images viewable with their parameters. Disable
  selection for disallowed changes and explain why.
- In the 30-image example, all 30 stay in 已有批次 while the post is pending.
  After confirmed success, 28 move to 已發布 and two return to 未核准.
  A retouch retains its Gallery original. One extra file without a Gallery ID
  would raise the post count to 29 while Gallery would still show 28.
  If the post is confirmed but individual membership awaits reconciliation,
  keep unresolved IDs under 已有批次 with a pending-verification label.

## Upload and publication

1. **Ready.** Keep the current tier, schedule and batch selection controls.
   Explain that the next scheduler tick may upload a future post. An edit
   intended for a post must finish before marking ready.
2. **Select.** Both advance preparation and a first upload under a daily claim
   use the same folder reader. Take only regular, supported image files from
   the top level in natural filename order. Start with still PNG, JPEG and
   WebP files. Exclude links, hidden files, subdirectories and non-images.
   Additional valid images participate even
   without a Gallery ID. An unrelated file saved here could be published.
   Keep ComfyUI intermediate output elsewhere.
3. **Capture.** Copy readable complete images to private, durable storage
   for this upload. Skip and report incomplete or changing files individually
   without waiting for ComfyUI. Take the first included image as cover. Save
   filenames, per-file hashes, order, optional Gallery IDs, original batch
   membership and exclusions with the batch version. Record this in the
   Backend before sending any bytes, even during advance preparation without
   a daily claim. Use those exact bytes for upload. Do not enforce equality
   with Gallery count, paths or hashes.
4. **Verify.** Bind the upload record to the existing or newly created Patreon
   post ID and verified media order. Once uploaded, use that record for the
   daily claim, retry and final checks. Never rescan the working folder to
   infer what already reached Patreon. Preserve tier, locked preview, deadline,
   exclusive claim, daily limit and duplicate-post protections. A discrepancy
   between the sent list and Patreon requires reconciliation. A local omission
   before sending does not.
5. **Settle once.** Automatic success and owner confirmation of an uncertain
   publication share one Backend transaction. Match the attempt and upload
   version. Keep only included IDs as published members, remove omitted
   original members and their approvals, and record the actual item count
   including files without Gallery IDs. Never infer identity from position
   or identical pixels. Preserve the selected and sent lists for auditing.
6. **Archive.** Move the batch to `已發佈` after confirmed success, using
   Taipei publication date when verified and the batch ID in all cases.
   Archive exactly the uploaded bytes. If the folder diverged, use the saved
   upload and preserve later changes separately. A move failure means
   published with archive pending. Retry only the local operation.

### What a batch lock means today

The Backend checks the status of one batch when a client requests a change.
This controls edits through the publishing page, Gallery, Discord and MCP.
It does not lock the Windows directory, stop ComfyUI from writing files or
prevent browsing. Other editable batches remain available.

| Current batch status | Can the owner change membership, order, name, tier or withdraw approval? |
| --- | --- |
| Draft, ready or failed | Yes, via the applicable editing controls. Gallery's add-to-draft picker accepts drafts only. |
| Publishing | No. The publisher has claimed this batch for the daily run. |
| Needs check | No. Verify the outcome on Patreon first. A confirmed non-publication returns the batch to ready. |
| Published | No. Preserve the published history. |

Today, marking ready authorizes the publisher. The batch stays ready and
editable during advance draft preparation. A daily claim changes it to
publishing and permits only one active attempt. A failure before posting
returns it to an editable failed state. An unknown result or expiry of the
30-minute claim leads to needs check, with edits still blocked.

### Proposed protection during advance upload

The folder design adds a short edit restriction when preparing a future
draft. For example, if a user withdraws image 7 while the publisher is
already sending it, the UI could otherwise report a withdrawal even though
Patreon received it. This extra restriction is a proposal. It takes no
daily claim and does not run for the entire wait until publication.

Before capture, apply earlier withdrawals, verify the batch version and
finish pending file operations. From capture until upload verification,
reject competing edits and withdrawals with a visible reason. Release the
restriction once the outcome is verified. After interruption, check the
upload marker and linked post before resuming. If no send started, discard
the unused selection and read the folder again.

After preparation the owner can return the batch to draft to stop scheduling
and edit it. Keep the Patreon draft link. Before reauthorizing, reconcile
changes against that same post. Never silently replace remote media.

### Failure handling and proposed limits

- Keep the configured selection minimum when marking ready. Once authorized,
  a missing file can reduce a ten-image batch to nine. Send the nine. This
  changes the current minimum at upload and requires updating the Backend,
  publisher checks and browser checks together.
- No usable images or an inaccessible folder means no upload and no automatic
  withdrawal. Surface the reason. Preserve the current configured maximum
  and flag excess images without truncating or splitting. The [60-image
  trial](../../tasks/p10-00-first-check/evidence.md) succeeded. The platform
  limit remains unknown.
- Extend verification for ComfyUI upscales using a memory-bounded preview.
  The current 16-million-pixel threshold alone must never cause a complete
  edit to be discarded, downsized for delivery or automatically withdrawn.
  Test with a larger image before rollout. Surface a genuine format, decoder
  or platform rejection for correction and retain approvals. Distinguish
  this from an unfinished file at selection time.
- A failed attempt, expired claim, unknown outcome or negative resolution
  retains approvals and copies. Reconcile the same remote draft before
  retrying. Never create a second post to fix an uncertain first one.
- If publication is verified but the upload record is missing, record the
  post to prevent another click. Defer withdrawal and exact archival until
  the uploaded set can be verified.

## Backfill and first verification

Coordinate the Backend release and separately installed Windows publisher.
Suspend automated uploads for the cutover and reconcile open attempts.
Inventory current approvals, batches, existing draft bindings and available
space. Retain the installed publisher's draft IDs and upload markers.

Build the initial tree in a separate staging directory. Include empty drafts, the pool,
failed and ready batches, and published history. Resolve sources through
Gallery's supported paths. Report missing originals and destination conflicts
without guessing paths. Label historical copies reconstructed from Gallery
when the original upload cannot be proven. Backfill alone must never queue,
post, withdraw, or change a batch status.

Compare folder membership, ordered filenames and copied bytes with the
inventory. Run the copy again and verify zero duplicate files and no overwritten
edits. Recheck for changes made during the copy. Activate only a verified
tree. If a copy failed or a destination conflicts, leave the prior workflow
intact and report the discrepancy. A partial migration must never trigger
automatic withdrawals. Once activated, only the live folder decides inclusion.

For a legacy prepared draft, retain the verified local record and pinned
Patreon ID. Resume automatically only if the creator, batch, title, tier,
ordered IDs and fresh remote media checks all agree. Mark reconstructed
archives as such. If evidence is incomplete or the owner changed a remote
draft, require reconciliation of that post and its image mapping before
resuming it. Never upload a replacement based on backfill alone.

Follow [Phase 10 verification](../../roadmap/PHASE-10.md#verification).
Exercise a retouch, a move, an omission below the selection minimum, a late
file change, positive and negative resolutions, and an archive retry. Check
that the actual published count is correct and withdrawn originals remain
selectable. Check counts across pages, an unnamed batch, a status change
that empties the last page, and switching filters with checked images.
Verify that an earlier withdrawal wins and a later competing edit is
rejected during upload while the rest of Gallery stays usable.
Report offline tests, Windows service checks, file readback and
real publication separately. Design review and backfill grant no permission
to create or publish a test post.

The builder may choose the persistence layout, file operation recovery
mechanism and preview cache strategy within the current Windows stack.
