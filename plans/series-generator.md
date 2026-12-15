# Series Generator for Prompt Workbench

**Revised after CTY review · 2026-12-15**

**Confirmed product choices** — Start in Workbench with XLSX import and a user-editable combination catalog. Default to one outfit with varying actions. Let the user set or change both independently. Use private and shared saved styles, default to three images and limit each series to 25. Leave prompt conflicts to the user.

The catalog lifecycle and dispatch details below are implementation recommendations. See the separate [tradeoffs and reasons](series-generator-tradeoffs.md). This revision does not schedule implementation or a deployment.

## Role

Enter the subject once, pick a saved style and generate a series. Each image uses one complete catalog prompt immediately after the subject. An imported entry starts with column E. The user can maintain entries directly in Workbench and trace a Gallery result to the exact entry version used.

**Everyday use** — Import the workbook once. Pick a preset, action and outfit settings, and count. Workbench remembers these choices locally and shows them on return. For the next subject, type the prompt, inspect the automatically refreshed preview and press **Generate N images**. No per-image confirmation or recipe edit is needed.

## Depends on

Use the Windows RTX 4070 Ti, local CUDA ComfyUI, existing FastAPI Backend and SQLite database, React Workbench, versioned [image recipes](../docs/prompt-dashboard.md#image-generation) and Gallery. Reuse the shared-style work from [Phase 9](../docs/roadmap/PHASE-9.md). Keep [Phase 10](../docs/roadmap/PHASE-10.md) publishing independent. This proposal leaves [current priorities](../docs/CURRENT.md) unchanged.

## What the source establishes

The requested worksheet is `全部組合` (Google sheet ID `1773921860`). The original link opens a simulator on a different tab. Match the **sheet name** in the XLSX and check that E1 is `prompt`. Start at row 2. A identifies the action, B the exposure level, C the outfit and D the undergarment. E supplies all text to append. A–D are filters only.

| Read-only observation on 2026-12-15 | Design consequence |
| --- | --- |
| E2 through E70907 contained 70,906 distinct nonblank prompts. | Keep a searchable local catalog and load only selected rows into a series. |
| Rows 2 through 1863 shared one action. | Sequential selection can yield little pose variety. |
| There were 25 actions and 4,590 distinct B/C/D groups. Of those, 857 covered all 25 actions. | Report the available action count for each group. Never promise 25 for every outfit. |

These are observations of the online sheet. Recount the actual XLSX on import. The last Backend check found six shared styles, five with a replaceable part. All six reported `recipe_inventory_unavailable`. This establishes the need for a live readiness check. No GPU result has been verified for this feature.

## Scope

### 1. Import and manage combinations

Accept a local XLSX in Workbench. The Backend reads A–E as data with bounded file, decompression and row limits. Never run formulas, macros or external links. Accept text or an available cached text result. Report missing results, errors, blank prompts, missing labels and duplicate prompts by row. Rows without complete labels stay available for explicit selection only if E is valid.

**Combination manager** — Add a searchable, paginated table in Workbench. The unit of editing is one combination with five fields corresponding to A–E. Filter, count and paginate in the Backend so users can work with the full catalog without loading every entry into the browser.

| User action | Workbench behavior |
| --- | --- |
| Create | Add an entry directly. Select or enter the four labels and type the complete prompt. Assign a stable local ID without inventing an Excel row number. |
| Read | Search by prompt text, filter by A–D, and open the full entry. Show the current values, local revision and original sheet and row when available. |
| Update | Edit any of A–E on an imported or locally created entry. Changing labels leaves the prompt untouched. Save a new revision and refresh affected choices and counts. Reject an outdated edit with a reload hint. |
| Delete | Remove the entry from active selection and counts. Offer restore from a Deleted view. Completed and running series keep their captured content and Gallery links. |

Store catalog data in the Backend database outside Git. Preserve the imported source digest, sheet, row and original E text separately from the editable values. A local edit never writes back to the XLSX or Google Sheets. Manage the catalog even while ComfyUI is offline.

**Reimport proposal** — Stage each new workbook as a separate catalog. Show the import date, counts and number of local changes in the current catalog before switching. Let the user activate the new catalog or keep working in the existing one. Previous catalogs remain selectable with all local additions, edits and deletions intact. Changes stay in their own catalog. Do not merge by row number or silently carry edits into a new file. A rejected or cancelled import leaves the active catalog untouched.

### 2. Choose actions and outfits independently

Show **Action (A)** and **Outfit (C)** side by side. Each control can be left open, fixed to a value or varied across a user-selected set. For a fixed value, the user can pick it directly or let Workbench pick one for the series. B and D remain optional filters. Changing either control preserves the other control, subject and style, and refreshes the counts and preview without submitting images.

| Action | Outfit | Result |
| --- | --- | --- |
| Vary | Fixed | **Default.** Keep one matching B/C/D group with at least N distinct actions. Draw one entry per action. |
| Fixed | Vary | Keep one action and select distinct outfits. Show any changes in B and D. |
| Fixed | Fixed | Select distinct entries matching the exact pair. Narrow the list further with B and D if needed. |
| Vary | Vary | Restrict both lists independently and sample existing pairs. For exact pairings and order, pick individual entries. |
| Vary | Open | Choose distinct actions and allow the other labels to change. |
| Open | Open | Sample random, distinct E texts without replacement within the filters. |

**Explicit selection** — Pick active entries in order, including local additions, or specify an inclusive range of original XLSX rows. Show missing or deleted rows before starting. Manual choices override automatic defaults. Use only entries matching the selected labels. Never construct a new prompt by combining unrelated rows.

Apply filters before sampling. Show the available count, labels, entry IDs, source cells where available and final prompts. For a shortfall, offer a smaller count or different filters. For zero matches, also offer **Add combination** with the selected labels prefilled and E left for the user to write. Never silently substitute a different choice. **Resample** changes only unlocked choices. **Generate** uses exactly the previewed entries.

Default to **three images** and allow **1–25 per series**. Preview shows text and settings without using the GPU. Only Generate submits work, one image per selected entry.

### 3. Compose and bind the style

Offer active saved image recipes, including private ones, with the same workflow and resource checks as shared styles. Show the recipe ID, revision, model, LoRAs, dimensions and seed policy. Keep any unsaved Workbench draft intact and make the choice to use the saved revision explicit when edits exist.

For a style with a designated character part, the positive prompt has this order.

```text
kept prefix → user's subject → selected entry's current E text → kept suffix
```

Replace the designated snapshots at the first removed position. Without a designated part, retain all saved positive fragments and append the subject and E. Never infer which saved words to remove.

Use one Backend composition path for preview and execution. Normalize only separators between blocks. Preserve internal commas, emphasis, word order, repeated terms and kept fragment weights. Preserve the negative prompt, workflow, resource IDs and hashes, ordered LoRAs and strengths, existing trigger text and sampling settings. Fixed seeds remain fixed. Random seeds are recorded per image as decimal strings.

**User review only** — Show the final text with its sources. Users decide whether the subject, preset, negative prompt and selected entry work together. The first release includes no prompt conflict detection, warnings, blocking, deduplication of terms or automatic rewriting. Existing input format and resource readiness checks still apply. Keep the saved preset unchanged.

### 4. Run, pause and recover

The Backend owns the series. Workbench can close after submission.

1. Look up the Start request key first. Return the existing series on a matching replay, even if the catalog has since changed. Reject reuse with different input. For a new request, check the active catalog ID, selected entry IDs and revisions, recipe revision and ETag, resolved workflow and resource readiness. Refresh a stale preview if a selected entry changed or was deleted. An unrelated edit leaves the preview usable. Atomically bind the request key to the frozen inputs and order.
2. Keep **one outstanding series image at a time** on the local queue. Reserve the row, attempt and job ID durably before dispatch. Record the ComfyUI prompt ID when known. Keep unsubmitted rows in SQLite. Wait for capacity when the queue is full.
3. Pause stops new dispatches and lets the admitted image finish. Resume uses the same rows and settings. Recheck resource pins and workflow identity before dispatch. A missing dependency pauses the run with a recovery hint. Never silently switch models or use a newer preset.
4. After timeout or restart, check the existing job ID and exact persisted evidence before retrying. Missing history or uncertain output becomes **Needs review**. Never replay it automatically. Reconcile known results, then allow remaining unsent rows to continue. Retry a confirmed failure as a new linked attempt for that row only.
5. Stop dispatch before managed service drain. Include active writes and admitted jobs in the existing idle checks. Paused rows may survive a release without blocking shutdown.

Show per-entry progress, failures and review items in Workbench, with links to the canonical Gallery originals. Store the effective recipe, seed and model binding through existing image capture. Link the job and artifact to the series and attempt IDs, subject, catalog and entry IDs, entry revision, labels, effective E text and optional source cell. Once started, the series uses this snapshot through edits, deletions, catalog switches and retries. A completed job with a missing original needs review. A partial run must show its outstanding count.

Keep the subject and catalog suffix separate in series history. Do not pass the combined text as the recipe's replaceable character or infer a new replacement split from the words.

## Remove

Freeze the historical combination JSON and retired preset paths. Leave ordinary one-prompt generation and its count control unchanged. Keep series data out of Prompt Library entry files. This proposal adds no worker, workflow engine, automatic publication or new shared-style visibility. Retire any temporary First check helper once its finding is covered by the product path.

## Unknowns, riskiest first

1. Can the real workflow preserve all kept text and apply the intended action without the preset or subject overpowering it?
2. Can a crash between queue admission and Gallery capture be reconciled without a duplicate dispatch?
3. Does the exported XLSX preserve complete text and usable row labels? How quickly can the host import, filter and refresh counts after edits at the observed catalog size?
4. What are the observed seconds and disk bytes per image for the chosen preset? Use measurements to revisit the series limit.

## First check

After approval, hand-run the riskiest path on Windows **before writing task specs**. Record the baseline manual interventions separately from exit runs.

1. Compare the owner's XLSX tab, counts and sample cells against the online observations. Measure filtering by action and outfit, including a pair with no match. Record discrepancies without committing source data. Verify Backend and ComfyUI readiness and a pinned saved recipe for the generation steps.
2. Use three neutral, fully clothed example rows with one outfit and three actions in the same column layout. Hand-compose three single-image Workbench drafts with the saved recipe's exact settings. Verify kept tags on both sides of the insertion and preview the no-slot fallback. A draft tests composition and generation. Verify series identity and replacement metadata later on the candidate.
3. Retrieve all three canonical PNGs, compare effective prompts, seed strings, loader bindings and settings, and confirm the original recipe is unchanged. Ask CTY to judge identity and pose variation. Record time and output size. Distinguish a composition defect from a model limitation.
4. On an isolated candidate, inspect what survives interruption around admission and recording. Identify which outcomes can be proved by exact IDs. Resolve any remaining design gaps before task breakdown.

## Verification and exit

At adoption, align the [test scope](../AGENTS.md#what-tests-to-keep) with approved business rules. Retain one focused test per new rule or fixed behavior. Cover local creation and editing, deletion and restoration, reimport isolation, independent action and outfit choices, shortfalls, literal prompt preservation, stale previews, duplicate Start, pause and recovery, confirmed retry and Gallery linkage. Keep schema, migration, documentation, parity and harness tests out of scope.

In Workbench, create and locate an entry without a source row. Change its labels and confirm E is unchanged. Edit E, delete and restore the entry, then switch catalogs and back. Check that deleted entries disappear from new selections and that existing series still show their original text. Exercise both fixed, both varying and each mixed action/outfit setting, including a missing pair. Check that one image and 25 images are selectable and 26 cannot start.

Exercise a controlled interruption and managed drain on an isolated Windows candidate. Compare applicable Backend and frontend suites and build with unchanged Windows `main`. Include the [focused release tests](../docs/roadmap/PHASE-6.5.md#verification-exit-and-demo) when managed admission or recovery changes. Update [Workbench documentation](../docs/prompt-dashboard.md) with the behavior when implemented.

**Exit** — Complete three consecutive real Windows runs with zero manual fixes using the planned Workbench flow. Each run generates three images from a frozen preview. Cover a fixed outfit with varied actions, a manually fixed action with varied outfits, and three explicitly chosen entries including a local addition. Use both private and shared presets across the runs. Retrieve all nine originals and verify one-to-one entry mapping, prompts, resource bindings, seeds and unchanged presets. Any workaround, unexpected retry or repair resets the streak. Report offline checks, live services, generation and artifact retrieval separately. CTY judges visual quality.

## Demo

Import the workbook and add a combination. Choose one style and generate three actions with the same outfit. Fix an action and switch outfits manually. Trace a Gallery original back to its entry. Edit or delete the entry and show that the original stays unchanged. Demonstrate a missing pair and a safe pause separately from the exit runs.

## Later options

After the local flow is proven, consider manual Google Sheets refresh, reusable filters, favorites, cross-series exclusion and a dedicated Gallery view. MCP and Discord entry points, advanced pose control and publishing integration each need a separate owner decision. No future option is required for the first release.
