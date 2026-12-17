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

### Edits while a draft is being prepared

Allow changes until the Backend reserves the batch for upload. Check its
version and finish pending file operations at that boundary. An earlier
withdrawal wins. From capture through verification, reject edits visibly
across all clients, including withdrawals. This short reservation must work
without consuming a daily claim. Release it on a verified outcome. After
interruption, check the upload marker and linked post before resuming.
If no send started, discard the unused selection and read the folder again.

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
selectable. Report offline tests, Windows service checks, file readback and
real publication separately. Design review and backfill grant no permission
to create or publish a test post.

The builder may choose the persistence layout, file operation recovery
mechanism and preview cache strategy within the current Windows stack.
