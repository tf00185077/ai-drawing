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
- Allow edits to working images and batches at any time, including while
  publishing, awaiting confirmation and after success. Keep the published
  record and archive independent of later edits.
- Marking ready authorizes the daily run. Capture the folder immediately
  before upload. Missing Gallery members do not veto the upload. Never
  fetch replacements from Gallery at upload time.
- Only after confirmed publication, archive the uploaded version and
  automatically withdraw omitted members' original approvals. Preserve
  subsequent changes. Keep Gallery originals available for reselection.
- Filter the Gallery by one publishing status at a time. Within assigned or
  published images, optionally select a particular batch.

**Example.** The owner selects 30 images. At upload, two are missing and five
have been retouched. Patreon receives 28 images including the five edits.
Without intervening edits, all 30 approvals remain until success. Then 28
images appear as published and two return to ordinary, unapproved Gallery
results. Neither enters the approved pool.

## Approaches

1. Reading Gallery originals directly keeps storage simple but misses retouches.
2. Blocking edits through upload and verification prevents some conflicts
   but stops the owner from organizing the batch when needed.
3. **Chosen.** Keep an editable working copy and save a separate version for
   each upload. This needs temporary storage and explicit handling of later
   changes. It lets the owner edit throughout the process.

## When changes take effect

The current Backend permits edits to draft, ready and failed batches and
blocks them during publishing, pending confirmation and after publication.
The proposal removes these status restrictions for working copies across all
clients. Windows files stay editable. The daily job queues work without
preparing future drafts, so there is no advance upload lock.

| When | What the owner can change | Effect on publication |
| --- | --- | --- |
| Before the upload version is saved | Edit files, add, remove, move, reorder, withdraw, rename or change tier. | Completed edits enter this run if still ready and authorized. Returning to draft before capture takes it out of the queue. |
| During upload or verification | Continue editing the same working batch. | The active attempt uses its saved images, order, title and tier. Edits stay local to the working version. |
| Outcome unknown | Continue editing. | Reconcile the original attempt before any further publication. |
| After success | Continue editing the batch. If only the archive remains, create an independent working copy on first edit. | Preserve the post, its ID, original title, tier, image list and archive. A local edit never changes Patreon or queues another post. |

**Important.** Withdrawing image 7 after capture can succeed in the working
copy while image 7 still goes live in this post. Each editing interface
must show when capture occurred and whether the change affects this post.
Show the working list and the submitted list separately. Editing grants
no permission to republish, change the remote post or rewrite its archive.
Explicit pause, daily limits, duplicate checks and the exclusive claim
continue to govern publication.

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
| Rename a batch | Rename its working folder and keep the batch ID. A title captured for upload omits the filesystem suffix. |
| Withdraw approval | Remove the working copy from future selections. Keep any retouch in private recovery storage. Leave Gallery, saved uploads and archives untouched. |
| Reapprove after withdrawal | Start a fresh copy from Gallery. Never silently restore a withdrawn edit. |

Use a safe Windows directory name with the batch ID suffix, including after
truncation or replacement of reserved characters. Keep a mapping from managed
filenames to Gallery IDs. A retouch overwrites the same filename. Use real
copies so in-place edits cannot change originals. Never overwrite an existing
edit when replaying an operation. Record pending filesystem changes durably
and complete those accepted before capture. If an edit races with the
folder scan, check the working revision again before committing the
snapshot. Refresh the affected selection if necessary without blocking edits.

Show the path, folder previews, actual count and pending changes on the
owner's publishing page. Keep local paths out of publishing tool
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
| 未核准 | Never approved or withdrawn, including withdrawals made after upload. |
| 已核准 | Approved and unassigned, corresponding to the shared pool. |
| 已有批次 | Assigned to an active working batch, including unnamed drafts, ready, publishing, failed and needs-check batches. |
| 已發布 | Confirmed publication with no newer approval or assignment change, including pending local archival. |

Each image belongs to exactly one of the four groups. An approval flag
alone does not distinguish them. Match the card badge and show a count
on each control. Use the group label alongside gray, green, amber or blue
respectively. Filtering alone never changes approvals or files.

A later approval or assignment change takes precedence for the single
filter. Keep a separate "Previously published in #…" link on the card and
preserve the full list in post history. Retouching a file or renaming a
batch alone never clears its publication status.

### Choosing a batch

For 已有批次 and 已發布, show a dropdown starting at 全部批次. List
batches for that status by stable ID, name (未命名 if blank), matching
Gallery count and batch state. Include empty drafts. Use current assignments
for 已有批次 and recorded post identities for 已發布.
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
  Keep editing available in every view. An edit applies to the working
  version. Opening post history always shows the saved publication details.
- Without later edits, all 30 stay in 已有批次 while the post is pending.
  After confirmed success, 28 move to 已發布 and two return to 未核准.
  A retouch retains its Gallery original. One extra file without a Gallery ID
  would raise the post count to 29 while Gallery would still show 28.
  If the post is confirmed but individual membership awaits reconciliation,
  keep unresolved IDs under 已有批次 with a pending-verification label.

## Upload and publication

1. **Queue.** Marking ready places a batch in the queue. The daily Codex
   job starts at 09:00 Taipei time. It takes one exclusive claim and checks
   for an existing post. No advance draft is created. Before capture,
   recheck eligibility and any changed title or tier against authorization.
   Repeat the duplicate check if the title changed.
2. **Select.** At the start of upload, read the batch folder in natural
   filename order. Use regular top-level still PNG, JPEG and WebP files.
   Exclude links, hidden files, subdirectories and non-images. Extra valid
   images participate even without Gallery IDs. Keep unrelated files and
   ComfyUI intermediate output elsewhere.
3. **Capture.** Before sending any bytes, the Backend saves the attempt ID,
   batch revision, title, paid tier, original assignments and approval
   revisions, ordered filenames, hashes, optional Gallery IDs and exclusions.
   Save independent, durable copies of the exact files to send. Skip and
   report unfinished or changing files individually without waiting for
   ComfyUI. Do not require a match with Gallery count, paths or hashes.
4. **Upload and verify.** Use the first included image as the cover and
   the rest in order as inline images in the paid body. Bind the upload
   record to the Patreon post ID. Verify the saved layout, order, access
   and locked preview against this attempt's version. Immediately before
   clicking, recheck the live claim, deadline, pause state, creator and
   exact paid tier. Changes to the working copy alone cannot invalidate
   the saved version. Any mismatch with Patreon requires reconciliation.
5. **Settle once.** For automatic success or confirmed manual resolution,
   record the post and the actual sent list in one Backend transaction
   keyed by attempt and upload version. Count files without Gallery IDs.
   Never infer identity from position or pixels. Apply the rules below.
6. **Archive.** Move the matching version to `已發佈`, with batch ID and
   verified Taipei publication date when available. If the working folder
   changed, archive from the saved upload and leave the working files in
   place. An archive failure retries only the local operation.

### Protecting edits made during publication

Compare each original member's approval and assignment revisions with the
versions saved at capture. Record publication history independently. A
rename or reorder alone does not count as a new approval or assignment.

| Situation at success | Result |
| --- | --- |
| Original member unchanged and sent | Show as published. |
| Original member unchanged and omitted | Remove its working assignment and withdraw the original approval. Keep the Gallery original. |
| An omitted image moved from A to B, or was withdrawn and approved again | Preserve the newer assignment and approval even if it returned to A. |
| A sent image was later withdrawn | Record its inclusion in the post and keep the later withdrawal. |
| An image was added after capture | Keep it in the working copy. Exclude it from this post and from automatic withdrawal. |
| The same filename was retouched later | Keep the new file. Archive the bytes actually sent. Preserve any replacement in working or recovery storage even if the original approval is withdrawn. |

Later edits stay unqueued. No completion or retry can overwrite a newer
working title, tier, order or approval. A possible publish click or a
30-minute claim expiry with no result requires checking the same post.
Reconcile the exact attempted version before a retry. Bind retries to the
same remote draft when one exists. Never treat the latest folder contents
as proof of an earlier send.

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
- Verify large ComfyUI edits with memory-bounded previews. Test above
  the former publisher's 16-million-pixel threshold. Do not discard,
  downsize for delivery or withdraw a complete edit solely for exceeding
  that threshold. Report a format, decoder or platform rejection for
  correction and retain approvals. Distinguish this from an unfinished file.
- Failure, expiry, uncertainty or confirmed non-publication causes no
  automatic withdrawal or archival. Preserve working edits. Returning to
  an eligible state never authorizes a second post or an automatic retry.
- If publication is verified but the upload record is missing, record the
  post to prevent another click. Defer withdrawal and exact archival until
  the uploaded set can be verified.

## Backfill and first verification

Coordinate the Backend change with the daily Codex automation and its
Gallery instructions. Update claim and final checks together to use the
saved upload version. Suspend automated uploads for the cutover and
reconcile open attempts. Inventory approvals, batches, remote draft IDs,
available upload evidence and free space. Keep earlier records intact.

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

For an earlier draft, retain the original Patreon ID and evidence. Before
resuming, require explicit recovery authorization and verify creator, batch,
title, tier, order and media against that draft. Mark reconstructed archives
as such. Never create a replacement post based on backfill alone.

Follow [Phase 10 verification](../../roadmap/PHASE-10.md#verification).
Exercise a retouch, a move, an omission below the selection minimum, a late
file change, positive and negative resolutions, and an archive retry. Check
that the actual published count is correct and withdrawn originals remain
selectable. Check counts across pages, an unnamed batch, a status change
that empties the last page, and switching filters with checked images.
Verify that withdrawal before capture changes the upload. During a
send, move an omitted image to B, withdraw a sent one and add a new one.
Confirm all edits survive success, failure and delayed reconciliation.
Check that an edit after success changes neither history nor queue.
Report offline tests, Windows service checks, file readback and
real publication separately. Design review and backfill grant no permission
to create or publish a test post.

The builder may choose the persistence layout, file operation recovery
mechanism and preview cache strategy within the current Windows stack.
