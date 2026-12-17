# Series Generator

Open **Prompt Workbench → Series generation**. This runs on the local Windows Backend. The editor keeps its unsaved draft when you switch tabs. If a draft has edits, explicitly choose the saved revision in the preview to use it for this series.

## Generate several images from one prompt

1. Choose a saved image style and enter a subject. Choose **Style and subject only** to skip the combination list entirely. This works before the first import. To include one combination, select one entry or set the automatic group count to one.
2. Set **Image count** to 8 in subject-only mode or **Images per group** to 8 with a combination. The preview updates automatically. If an automatic draw for eight groups finds just one, choose **Preview 8 images with this group** to keep the displayed prompt.
3. Leave the seed on **Random** and press **Generate 8 images**. Each image gets its own seed. History shows the actual seeds and links to each finished original.

Series start with random seeds even if the saved recipe has a fixed seed. Choose **Fixed** to reuse the saved seed or enter a different value. A fixed seed applies to every image, so repeated images of the same prompt can be identical. Seed, sampler, scheduler, steps, CFG, denoise, width and height changes apply only to this run. They leave the saved recipe and the editor draft untouched.

## Set up the combination list

1. Export an XLSX containing the worksheet named in the [source specification](../plans/series-generator.md#what-the-source-establishes). Use the original five columns in order. Cell E1 must be `prompt`.
2. Open **Combinations**, select the workbook and inspect the accepted count and problem rows. Cancel to discard the staged import. Confirm to initialize this Backend once. A lost activation response can be checked by reloading. Deleting all combinations does not enable a second import.
3. Use **Combinations** to search prompt text, filter labels, create or edit a row, or restore it from **Deleted**. Edits check the current revision. Reload before reapplying a stale edit. Changing labels leaves the prompt untouched. A local entry has its own ID and no spreadsheet row.

The Backend accepts at most 16 MiB uploaded, 96 MiB expanded, 100,000 data rows, 512 characters per label and 32,767 per prompt. It reads text and cached text results without executing formulas or following links. Unusable prompts are excluded. Duplicate prompts keep their separate rows. Incomplete labels require explicit selection.

## Preview and generate

Choose an active shared or private image recipe and enter the subject. The series limit is **200 images in total**. The group count determines how many prompts to select. Images per group determines how many times to run each prompt.

| Groups | Images per group | Result |
| --- | --- | --- |
| 1 | 8 | Eight images of the same prompt |
| 8 | 1 | Eight selected combinations, one image each |
| 4 | 2 | Four selected combinations, two images each in order |
| 7 × 6 pairs | 1 | 42 groups if every action and outfit pair has an eligible entry |
| 20 | 10 | Ten images per combination, 200 images in total |

Automatic selection defaults to three distinct actions in one matching B/C/D group. Each axis can be open, fixed or varying. The two open axes sample distinct E texts. B and D can further restrict the result. Manual selection follows the order selected, or an inclusive range of original worksheet rows. Explicit filters still apply.

When both axes vary, choose a pairing rule.

- **Cross combinations** is the default for a new selection. Each pair of action and outfit labels can occur once. The eligible count is shown against the product of the selected label counts. For seven actions and six outfits, **Select all** sets the group count to 42 when all pairs exist, or to 40 if two are missing. Requesting 20 groups draws a random subset. The Backend chooses one eligible catalog row for each pair, including its B, D and original E. It never constructs missing pairs. With repeated images the button shows the largest group count that fits within 200 images.
- **Individually distinct** uses each action and each outfit at most once. Seven actions with six outfits can produce at most six groups. Saved presets created before the pairing option retain this rule.

Review the actual selected count. A short draw can be resampled or reduced. A zero match offers a new combination with selected labels prefilled. Lock rows to keep their positions during resampling. The browser remembers the style, count and axis modes. It retains an unacknowledged submission in tab session storage where available. Retry that submission with its existing key if the reply was lost.

The preview shows the exact positive prompts, common negative prompt, model, LoRAs and effective sampling settings. No image is submitted during preview. The subject and optional E replace the designated character at its first occurrence, or are appended when there is no designation. The user judges content and conflicts. A saved series result tracks replaceable subject fragments by position. An ordinary swap leaves E intact. A subsequent series inserts its new E before the retained E. Subject-only runs keep any E already present in the style. See [recipe editing](prompt-dashboard.md).

**Generate** freezes the preview and expands each group into consecutive, individually tracked images. A changed selection, repeat count, override or recipe requires another preview. Random seeds are distinct within the series and assigned once. Closing the browser leaves the series on the Backend.

## Reusable presets

In **Create series**, select the style, the selection method, filters and counts. Choose **New preset**, enter a unique name and save. You can leave the subject blank. Select a preset to apply it or use **Manage preset** to update, copy or delete it.

A preset stores the saved style ID and images per group. It can use a subject alone, automatic filters, an ordered list of entry IDs or an inclusive Excel range. Automatic filters draw fresh entries. To keep specific entries, save a manual selection. The subject, preview locks, seeds and temporary sampling edits stay out of the preset. Applying a preset keeps the current subject and starts with random seeds.

Presets are local by default. With a ready shared image style, check **Use in Discord** to make the preset available to the configured owner. The bot reads the current list each time the picker opens. Editing or deleting a preset leaves previously admitted series untouched. Removing sharing blocks new Discord submissions.

## Generate from Discord

After [Discord series setup](../discord-bot/README.md#discord-series), the configured owner can open `/series` in the designated age-restricted text channel. The channel can be shared. Anyone who can view it sees progress and automatic original uploads, which may include prompt metadata. Select a shared style or preset, enter a subject, review the preview and press **Start generation**. Only the final confirmation submits work. The five quick modes use the following rules.

| Mode | Selection | What makes a group |
| --- | --- | --- |
| Subject only | No new catalog entry | One prompt for the entire series |
| Random combinations | Open action and outfit | One group per distinct E text |
| Fixed outfit | Select one outfit and vary actions | One group per distinct action in the same B/C/D group |
| Fixed action | Select one action and vary outfits | One group per distinct outfit |
| Action × outfit | Pick multiple actions and outfits across pages | One group per pair by default, or use individually distinct labels |

In **Subject only**, choose the total number of images. In other quick modes choose 1, 4, 8 or 12 groups or enter a custom group count. Choose 1, 2, 4 or 8 images per group or enter a custom value. Eight groups with four images each produce 32 images. Each group repeats its prompt with a fresh random seed for each image. The total must fit within **200 images** before you can enter the subject. The next quick setup remembers both counts from the last accepted quick run.

In **Action × outfit**, an empty selection includes every label on that axis. You can enter both counts directly on the pairing screen. **Select all** uses all available pairs that fit. If there are more pairs than fit, the button offers the largest sample within the limit, such as 66 groups for three images each.

Use a shared Workbench preset for B and D filters or manual entries. Each preset starts with its saved images per group. You can change that number for this run and restore the saved value before submitting. The group count, filters and order stay as saved. Opening the preset again uses its saved value. Repeating a run from history keeps the count used for that run. The preview can show the full prompts privately. An incomplete selection needs a redraw or a settings change.

Discord and Workbench share the queue and Gallery. The bot sends the originals in groups of up to ten files, using smaller groups when needed to stay within the upload limit. The bot remembers the last accepted style and mode for this user in this channel. The next subject starts empty. Use `/series_history` to reopen the channel's series after a restart or an expired button. The progress card lets you retrieve finished images during a run. After completion, repeat with new seeds, change just the subject, or redraw an automatic selection. All three reopen a preview. Changed or deleted source entries require a fresh selection. Pause, resume and confirmed-failure retries remain in Workbench.

## Pick series images in Discord

1. Open `/series_history` as the configured owner in the designated age-restricted channel. Each page lists ten series from Workbench and this Discord destination. The list and the series summary read database records only. The original channel delivery rules still apply to series started in Discord. Workbench runs appear privately and never trigger channel uploads.
2. Select a series and choose **Pick for publishing** once at least one image is complete. The bot edits a private response with a numbered contact sheet of up to nine thumbnails. Numbering starts at one and stays fixed throughout generation. A 200-image series has 23 pages. The last page contains 199 and 200. Refresh to see new results. The Backend caches downsampled tiles and verifies each original against its Gallery record and digest. A missing or changed original cannot be approved.
3. Toggle numbered buttons, select the current page or enter numbers and ranges such as `1, 5, 8, 12-20`. Jump directly to a page or open a single original by number. Original PNGs may contain prompts. Review the selected pictures separately. The Backend saves each change per owner, channel and series. Reopen the same series after a timeout or Bot restart. If another session changed the selection, refresh before continuing.
4. Choose **Approval options** to approve into the unbatched pool, create a draft or append to an existing draft. New images follow series order. Published or already batched pictures cannot be moved through the picker. Approval and draft changes commit together. A conflict leaves the selection intact.
5. Review the saved batch, tier and total. **Confirm queue** adds the batch to the end of the [publishing queue](publishing.md) for normal scheduling. A small draft can receive more images later. The current publishing settings apply, with a maximum of 60 images per batch. If the save reply is lost, reopen the picker before changing the selection. **Last draft** returns to the confirmation for an unchanged draft. If the title, order, tier or membership changed, check the current batch in Workbench or `/publish` before proceeding.

## Progress and recovery

Open **Generation history** to review progress and follow a result to its original PNG. The local queue admits one series image across all runnable series. Ordinary generation keeps its queue. Pausing lets an admitted image finish and skips the remaining rows until resumed. A changed model or workflow pauses the series. Restore the original dependency before resuming.

A lost response is reconciled against the local job ID, ComfyUI queue, history and Gallery receipt. The Backend holds the slot while earlier work might still be running. When idle is established, it can continue untouched rows. An unknown result stays in **Needs review** without automatic resubmission. Check its job ID and ComfyUI history before taking any separate action. Late uniquely identified originals can still be linked. Missing or changed PNGs also appear under review. Only confirmed failures offer a retry. Each retry has a new attempt ID and the same frozen seed and settings.

## Backup and restore

1. Pause all series and let the current image finish. Close admission and drain writers through the installed Windows service procedure. Check ComfyUI is idle. Keep the service registration and the active release in place.
2. Take a consistent SQLite backup using the SQLite backup API or the installed launcher's verified snapshot mechanism. Copy the matching Gallery tree, including `series/`, and the active recipe files and revisions while writes remain closed. Keep these private. The database includes the one-time marker, original and edited entries, revisions, deleted rows, run snapshots, attempts, presets and the Discord notification queue. Back up the stopped bot's ledger and checkpoint together. An XLSX alone cannot restore them.
3. Restore to separate directories and a separate database first. Keep dispatch disabled while inspecting the copy. Verify SQLite integrity, the active catalog, an edited entry, the deleted view and a completed row's image and artifact IDs, original path and SHA-256. Reconcile outstanding attempts against the original ComfyUI before allowing any restored instance to generate.
4. Preserve the current live data if a release rolls back. Never replace it automatically with a trial snapshot. See [Windows setup](setup.md#series-generator-release) for launcher and recipe compatibility.

The [implementation plan](../plans/series-generator.md) and [Windows verification record](tasks/series-generator/evidence.md) cover scope and acceptance.
