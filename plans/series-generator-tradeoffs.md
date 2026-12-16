# Series Generator — tradeoffs and reasons

**Revised after CTY review · 2026-12-15**

Companion to the [Workbench plan](series-generator.md). The first section records CTY's choices. The implementation notes explain how to protect those choices. This proposal leaves [current priorities](../docs/CURRENT.md) unchanged and schedules neither the Windows First check nor a deployment.

## Confirmed first release

| Product choice | Reason | Cost accepted |
| --- | --- | --- |
| Import an XLSX once, then maintain one local catalog in Workbench | Users can add, find, edit, delete and restore entries without reopening Excel. | Later workbook changes stay separate. Local edits depend on a recoverable database backup. |
| Default to one outfit and different actions. Allow independent action and outfit controls. | The default favors continuity. Users can also compare outfits or select exact entries. | A filtered set may yield fewer usable rows than the estimate. The preview shows what was selected. |
| Set group count and images per group separately, with a 200-image total limit | A single subject or combination can produce variations. Automatic selection starts with three actions. | A 200-image series may need repeated prompts. Only 857 of the 4,590 observed B/C/D groups covered all 25 actions. |
| Default to a distinct random seed per image and keep overrides local to the series | A saved fixed-seed style can produce variations without a recipe edit. | Choosing a fixed seed can produce identical images of a repeated prompt. |
| Use private and shared saved styles in Workbench | A personal recipe can be used without sharing it. | Without a separate private-style preflight, a missing model may surface at submission. |
| Leave prompt interpretation to the user | The preview shows exactly what will be sent, including repeated terms and conflicting descriptions. | The user decides whether to change the text or style. |
| Save the subject by position when deriving a style | Later character swaps preserve the action, outfit and identical words elsewhere. | Starting another series with that style retains both the old and new E text. |
| Allow one outstanding image across all series | Pausing stays predictable and ordinary jobs can still use the queue. | Later series wait behind earlier runnable series. There may be a gap between images. |
| Automatically continue definitely unsent rows and list uncertain results for review | Losing a reply does not establish whether ComfyUI executed a request. | Some rows may need a human decision after recovery. |

At an illustrative 10 seconds and 2 MB per image, 200 images take about 33 minutes 20 seconds and 400 MB before overhead. Measure actual time and disk use during the Windows First check.

## Implementation notes

### Make the first successful import durable

Read the workbook within the import limits and stage the rows privately. Show the summary before activation. A failed, interrupted or cancelled attempt can be retried before activation. Commit the catalog and its initialized state together so concurrent tabs cannot activate it twice. A lost success response can be resolved by reading that state. Deleting every active row leaves the catalog initialized. There is no subsequent import, refresh, merge or catalog switch.

Keep the original source references and E text alongside editable revisions in SQLite. Local additions have stable IDs and revisions without a spreadsheet row. The workbook cannot reconstruct later edits. Rehearse restoring the initialized catalog, edits, deletions, series snapshots and Gallery links from backup.

### Select existing rows

Apply B and D filters first. For each axis, **Open** leaves values unrestricted, **Fixed** keeps one value throughout, and **Vary** uses a distinct allowed value per selected group. When both vary, cross combinations use each available A/C pair at most once. Choose a random eligible row per pair before sampling pairs, so extra B/D variants do not increase a pair's chances. The individually distinct option requires N actions and N outfits for N groups. Varying only the action with a fixed outfit keeps B/C/D together. When both are open, sample distinct E texts. Fixed pairs can use different entries with the same A and C. Each group can then produce multiple images. Subject-only mode skips selection and creates a single group.

Count available pairs exactly for cross combinations. The other modes can show the matching row count. Preview the actual choices and preserve locked rows on resampling. If the selection falls short, offer fewer images or different filters. A zero match can open the entry editor with labels filled in and E blank. Changing a label never rewrites E. There is no requirement to compute the maximum possible pairing.

### Preserve the subject boundary

Insert the subject followed by the current E at the first removed character position. Without a designated part, append both. Keep inner punctuation, emphasis, repetitions and weights intact. Use the existing submission checks for input format and resources. Add no private-style preflight, prompt completeness check, conflict warning or automatic rewrite.

A word can occur in the character, style and outfit. A text match would replace every occurrence. Record which fragments belong to the new subject and preserve that identity through saving and editing. A normal swap leaves the saved E alone. A new series inserts its E immediately after the new subject, before the saved E. Verify older readers can still load the recipe collection before enabling writes in a new format.

Catalog and series history stay outside Git. An explicit recipe save follows the normal [Workbench release handoff](../AGENTS.md#workbench-saves-and-windows-releases) and its prompt can enter Git. Keep catalog provenance and operational history out of that file. Users with Gallery access may see the effective prompt.

### Recover without duplicate jobs or originals

A [recipe batch](../docs/prompt-dashboard.md#prompt-workbench) varies seeds for one prompt. A series uses a separate single-image job for each image of each group. Keep unsent rows in SQLite. Serve runnable series in submission order under one global limit of one queued or running series image. Ordinary jobs keep their [existing queue](../backend/app/core/queue.py). A user pause stops further dispatch for that series and lets an admitted image finish.

Persist the attempt, job ID, actual seed, workflow and dispatch intent before sending. Record the ComfyUI prompt ID as soon as it arrives. After a timeout or restart, reconcile exact IDs and existing originals. Keep unresolved attempts in **Needs review** without automatic replay. Once the earlier job can no longer occupy the slot, automatically continue definitely unsent rows of runnable series. Respect explicit pauses and include unresolved rows in the final summary.

Coordinate the external history watcher with Gallery recording so a late result cannot be imported twice or logged as an external prompt. If the PNG survived a recording interruption, verify its identity and repair the link where possible. Reuse the canonical original. Series generation does not enroll images in publishing.

### Protect the managed Windows release

The [Windows launcher](../scripts/windows-release/release_trial.py) compares the trial database against an approved snapshot. New tables and indexes need an approved additive migration and a corresponding update to the installed launcher. Follow the [managed release procedure](../docs/setup.md#windows-local-deployment) and rehearse predecessor recovery with the added data intact. Start with ordinary indexes compatible with the trial checks.

Keep series dispatch disabled during held startup and trial runs. Stop dispatch before drain. Both the Backend and launcher must account for active writes and admitted jobs while allowing paused rows and inactive review records to survive a restart.
