# Series Generator

Open **Prompt Workbench → Series generation**. This runs on the local Windows Backend. The editor keeps its unsaved draft when you switch tabs. If a draft has edits, explicitly choose the saved revision in the preview to use it for this series.

## Set up the combination list

1. Export an XLSX containing the worksheet named in the [source specification](../plans/series-generator.md#what-the-source-establishes). Use the original five columns in order. Cell E1 must be `prompt`.
2. Select the workbook and inspect the accepted count and problem rows. Cancel to discard the staged import. Confirm to initialize this Backend once. A lost activation response can be checked by reloading. Deleting all combinations does not enable a second import.
3. Use **Combinations** to search prompt text, filter labels, create or edit a row, or restore it from **Deleted**. Edits check the current revision. Reload before reapplying a stale edit. Changing labels leaves the prompt untouched. A local entry has its own ID and no spreadsheet row.

The Backend accepts at most 16 MiB uploaded, 96 MiB expanded, 100,000 data rows, 512 characters per label and 32,767 per prompt. It reads text and cached text results without executing formulas or following links. Unusable prompts are excluded. Duplicate prompts keep their separate rows. Incomplete labels require explicit selection.

## Preview and generate

Choose an active shared or private image recipe. Enter the subject and choose 1–25 images. The default selects three distinct actions in one matching B/C/D group. Each axis can be open, fixed or varying. Both varying means distinct actions and distinct outfits in observed pairs. The two open axes sample distinct E texts. B and D can further restrict the result. Manual selection follows the order selected, or an inclusive range of original worksheet rows. Explicit filters still apply.

Review the actual selected count. A short draw can be resampled or reduced. A zero match offers a new combination with selected labels prefilled. Lock rows to keep their positions during resampling. The browser remembers the style, count and axis modes. It retains an unacknowledged submission in tab session storage where available. Retry that submission with its existing key if the reply was lost.

The preview shows the exact positive prompts, common negative prompt, model, LoRAs and sampling settings. No image is submitted during preview. The subject and E replace the designated character at its first occurrence, or are appended when there is no designation. The user judges content and conflicts. A saved series result tracks replaceable subject fragments by position. An ordinary swap leaves E intact. A subsequent series inserts its new E before the retained E. See [recipe editing](prompt-dashboard.md).

**Generate** freezes the displayed rows in order. A changed selection or recipe requires another preview. Each random seed is assigned once. Closing the browser leaves the series on the Backend.

## Progress and recovery

Open **Generation history** to review progress and follow a result to its original PNG. The local queue admits one series image across all runnable series. Ordinary generation keeps its queue. Pausing lets an admitted image finish and skips the remaining rows until resumed. A changed model or workflow pauses the series. Restore the original dependency before resuming.

A lost response is reconciled against the local job ID, ComfyUI queue, history and Gallery receipt. The Backend holds the slot while earlier work might still be running. When idle is established, it can continue untouched rows. An unknown result stays in **Needs review** without automatic resubmission. Check its job ID and ComfyUI history before taking any separate action. Late uniquely identified originals can still be linked. Missing or changed PNGs also appear under review. Only confirmed failures offer a retry. Each retry has a new attempt ID and the same frozen seed and settings.

## Backup and restore

1. Pause all series and let the current image finish. Close admission and drain writers through the installed Windows service procedure. Check ComfyUI is idle. Keep the service registration and the active release in place.
2. Take a consistent SQLite backup using the SQLite backup API or the installed launcher's verified snapshot mechanism. Copy the matching Gallery tree, including `series/`, and the active recipe files and revisions while writes remain closed. Keep these private. The database includes the one-time marker, original and edited entries, revisions, deleted rows, run snapshots and attempts. An XLSX alone cannot restore them.
3. Restore to separate directories and a separate database first. Keep dispatch disabled while inspecting the copy. Verify SQLite integrity, the active catalog, an edited entry, the deleted view and a completed row's image and artifact IDs, original path and SHA-256. Reconcile outstanding attempts against the original ComfyUI before allowing any restored instance to generate.
4. Preserve the current live data if a release rolls back. Never replace it automatically with a trial snapshot. See [Windows setup](setup.md#series-generator-release) for launcher and recipe compatibility.

The [implementation plan](../plans/series-generator.md) and [Windows verification record](tasks/series-generator/evidence.md) cover scope and acceptance.
