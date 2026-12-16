# Series Generator for Prompt Workbench

**Revised after CTY review · 2026-12-15**

**Confirmed product choices** — Use a saved style and subject alone, or add combinations from the one-time XLSX import and maintain them in Workbench. Automatic selection defaults to three different actions with one outfit. Generate one or more images per group, up to 200 images in total. Start each series with random seeds. Temporary settings apply to that run only. Users judge the prompt. All series share one outstanding image at a time.

See the [tradeoffs and reasons](series-generator-tradeoffs.md) for the cost of these choices. The storage, recovery and rollout mechanisms below are proposed designs to verify on Windows. This revision does not schedule implementation or deployment.

## Role

Enter the subject once, pick a saved style and generate a series. A subject-only series forms one group without a catalog. Each selected combination adds one complete catalog prompt immediately after the subject. An imported entry starts with column E. The user can maintain entries directly in Workbench and trace a Gallery result to the exact entry version used.

**Everyday use** — Import the workbook once. Pick a preset, action and outfit settings, and count. Workbench remembers these choices locally and shows them on return. For the next subject, type the prompt, inspect the automatically refreshed preview and press **Generate N images**. No per-image confirmation or recipe edit is needed.

## Depends on

Use the Windows RTX 4070 Ti, local CUDA ComfyUI, existing FastAPI Backend and SQLite database, React Workbench, versioned [image recipes](../docs/prompt-dashboard.md#image-generation) and Gallery. Reuse the shared-style work from [Phase 9](../docs/roadmap/PHASE-9.md). Keep [Phase 10](../docs/roadmap/PHASE-10.md) publishing independent. This proposal leaves [current priorities](../docs/CURRENT.md) unchanged.

## What the source establishes

The requested worksheet is `全部組合` (Google Sheets tab ID `1773921860`). The workbook opens on a simulator. Match the **sheet name** in the XLSX and check that E1 is `prompt`. Start at row 2. A identifies the action, B the exposure level, C the outfit and D the undergarment. E supplies the complete prompt for that entry. A–D are filters only.

| Read-only observation on 2026-12-15 | Design consequence |
| --- | --- |
| E2 through E70907 contained 70,906 distinct nonblank prompts. | Keep a searchable local catalog and load only selected rows into a series. |
| Rows 2 through 1863 shared one action. | Sequential selection can yield little pose variety. |
| Each of the 4,590 B/C/D groups covered 7–25 actions. All could supply three different actions. Only 857 covered all 25. | The default fits this source. A longer series can run short after filtering. |
| All 650 pairs of 25 actions and 26 outfits existed. A11044 with C20 matched 174 rows. Adding B20 and D20 left zero. | Use all four filters to demonstrate a missing combination on this snapshot. |

These observations describe online values. Recount the actual XLSX and verify cached formula results separately. The Windows service reported seven active shared image recipes with available resources, six with a character part, and five private image recipes on 2026-12-15. All twelve used fixed seeds. This inventory can differ from Git. No series GPU result has been verified.

## Scope

### 1. Import once and manage combinations locally

**First use** — The Backend owns one catalog. Workbench offers XLSX import until the first successful activation. Read A–E as data with bounds on upload size, expanded bytes, rows and cell lengths. Never run formulas, macros or external links. Accept text or cached text results. Show counts and row numbers for missing results, errors, blank prompts, missing labels and duplicate prompts before activation.

Exclude rows with unusable E values. Keep valid duplicate rows traceable to their own source cells. An entry with incomplete labels and valid E is available only by explicit selection. Reject a wrong sheet, wrong header or zero usable prompts. Let the user accept the valid rows or cancel.

Write the pending import in bounded batches hidden from normal reads. Publish the chosen rows and a durable initialization marker in one short transaction. Enforce one winner across concurrent tabs. If the response is lost, return the committed outcome on replay. A failure, cancellation or interruption before commit leaves import available and no partial rows visible. Once committed, reject further imports even after a restart or deletion of every entry. There is no catalog switch, merge or refresh.

**Combination manager** — Add a searchable, paginated table in Workbench. The unit of editing is one combination with five fields corresponding to A–E. Filter, count and paginate in the Backend so users can work with the full catalog without loading every entry into the browser.

| User action | Workbench behavior |
| --- | --- |
| Create | Add an entry directly. Select or enter the four labels and type the complete prompt. Assign a stable local ID without inventing an Excel row number. |
| Read | Search by prompt text, filter by A–D, and open the full entry. Show the current values, local revision and original sheet and row when available. |
| Update | Edit any of A–E on an imported or locally created entry. Changing labels leaves the prompt untouched. Save a new revision and refresh affected choices and counts. Reject an outdated edit with a reload hint. |
| Delete or restore | Remove deleted entries from selection and counts. Offer restore from a Deleted view. Both actions check and advance the revision. Existing series keep their captured content and Gallery links. |

Store the catalog and its revisions in the Backend SQLite database outside Git. Preserve the imported source digest, sheet, row and original E separately from editable values. All later changes are local, including when ComfyUI is offline. Protect these changes with the [backup and recovery procedure](#5-protect-local-data-and-windows-releases).

### 2. Choose actions and outfits independently

Show **Action (A)** and **Outfit (C)** side by side. Each control can be left open, fixed to a value or varied across a user-selected set. For a fixed value, the user can pick it directly or let Workbench pick one for the series. B and D remain optional filters. Changing either control preserves the other control, subject and style, and refreshes the counts and preview without submitting images.

| Action | Outfit | Result |
| --- | --- | --- |
| Vary | Fixed | **Default.** Keep one matching B/C/D group with at least N distinct actions. Draw one entry per action. |
| Fixed | Vary | Keep one action and select distinct outfits. Show any changes in B and D. |
| Fixed | Fixed | Select distinct entries matching the exact pair. Narrow the list further with B and D if needed. |
| Fixed | Open | Keep one action and draw distinct entries. Outfits may repeat. |
| Vary | Vary | Default to unique action and outfit pairs. Keep the option of requiring N distinct actions and N distinct outfits for N groups. |
| Vary | Open | Choose distinct actions and allow the other labels to change. |
| Open | Fixed | Keep one outfit and draw distinct entries. Actions may repeat. |
| Open | Vary | Choose distinct outfits. Actions may repeat. |
| Open | Open | Sample random, distinct E texts without replacement within the filters. |

**Explicit selection** — Pick active entries in order, including local additions, or specify an inclusive range of original XLSX rows in row order. Manual selection overrides automatic defaults. Respect explicitly selected labels. Show missing, deleted or excluded rows and over-limit selections before starting. Never splice prompts from unrelated rows or fill gaps silently.

**Preview** — Apply filters before sampling. Show matching rows separately from the number actually selected, for example “2 of 3 groups selected”. For cross combinations, show the eligible pair count and the theoretical product of selected labels. Select all available pairs within the image budget or offer an explicit capped count. If the preview falls short, offer resampling, fewer groups or different filters. Honor the selected uniqueness rule. A preview shortfall requires an explicit change before submission. With zero matches also offer **Add combination** with selected labels prefilled and E left for the user to write.

Show the labels, entry IDs, source cells where available and final prompts. **Resample** preserves locked entries and their positions. **Generate** uses exactly the complete preview in the displayed order. Ignore stale preview responses.

**Group count × images per group** — Automatic selection defaults to three groups and one image per group. Manual and spreadsheet selections supply the group count. Subject-only mode always has one group. Allow **1–200 total images per series**. Preview each prompt once, show the total, and expand groups in order only on Generate. One group of eight, eight groups of one and four groups of two each produce eight images.

### 3. Compose and bind the style

Offer active private and shared image recipes without changing their visibility or adding a private-style preflight. Use the ordinary recipe submission checks for workflow and resources. Show the recipe ID, revision, model, LoRAs, dimensions and seed policy. Keep series preview separate from the unsaved Workbench draft. When edits exist, make the choice to use the saved revision explicit.

For a style with a designated character part, the positive prompt has this order.

```text
kept prefix → user's subject → selected entry's current E text → kept suffix
```

Use the saved fragment order, stable for ties. Honor the existing designation on legacy recipes. Insert at the first removed position and keep all other fragments in order. Without a designation, keep the whole saved positive prompt and append the subject and E. In subject-only mode omit the new E and retain any previous E in the style.

Use one lossless Backend composition path for preview and execution. Normalize only separators between blocks. Preserve internal commas, whitespace, grouped emphasis, `BREAK`, order, repeats and kept weights. The existing [character parser](../backend/app/services/civitai_generation_data.py) distributes grouped weights and discards some terms. Use [literal fragment handling](../backend/app/core/prompt_atomic.py) for the inserted text. Preserve the negative prompt, workflow, resource IDs and hashes, ordered LoRAs and strengths and existing triggers.

**Run settings** — Start each series with a distinct random seed per image even for saved fixed-seed styles. Allow a single explicit fixed seed across the series. Inherit sampler, scheduler, steps, CFG, denoise, width and height unless overridden. Preview and store the effective settings on the run. Leave the editor draft and saved recipe unchanged.

**User review only** — Show the final text with its sources. Users judge completeness and conflicts. Add no required tags, semantic checks, conflict warnings, rewriting or deduplication. Existing input format rules still apply. Keep the original recipe unchanged.

**Save a result as a style** — Capture the exact positions of the inserted subject fragments separately from E, including on the append path. Carry this designation through Gallery save, copy, edit, reorder and reload. Track individual occurrences through edits and remove deleted occurrences from the designation. Never recover a split by searching for matching text. An ordinary character swap replaces only the designated subject, even when the same word also occurs in E.

When the saved result starts another series, insert the new E immediately after the new subject. The old E stays in the kept suffix. For example, saving `prefix → Alex → seated, blue coat → suffix` and starting a new series yields `prefix → Sam → standing, white coat → seated, blue coat → suffix`. Show both descriptions unchanged for user review.

### 4. Run, pause and recover

The Backend owns every accepted series. Workbench can close after submission and reopen the same progress and results.

**Start** — Reuse one request key for retries of the same Generate action. Look up the key before checking current inputs. Return the existing series for identical input even after edits, and reject a different input with the same key. For a new action, verify the ordered selection, revisions, settings and final text against the preview. A changed or deleted selection or changed recipe requires a refreshed preview and a new click. An unrelated edit leaves the preview usable.

Recipes are files and the catalog is in SQLite. Do expensive preparation outside locks. Under the [recipe writer lock](../backend/app/services/prompt_recipes.py) and a short SQLite transaction, recheck the recipe revision and ETag, the selected rows and their revisions. Bind a unique request key, input digest, ordered snapshots and series together. Resolve concurrent replays against the winning record. For each row, freeze the separate subject and E, labels, entry ID and revision, optional source cell, effective recipe, resolved workflow identity, resource bindings, seed policy and actual seed. Assign random seeds once per image and persist all seeds as decimal strings.

**Dispatch** — Serve runnable series in submission order. Across **all series combined**, at most one series image may be queued or running. Keep other rows in SQLite. Ordinary jobs retain their existing queue. Wait for capacity without duplicating reservations. Pause lets an admitted image finish and stops new dispatches for that series. Skip paused series. Resume uses the frozen inputs. Before dispatch check the pinned resources and workflow identity. If a dependency is missing or changed, pause with a recovery hint. Never silently substitute a newer recipe or model.

**Recovery** — The [single-image queue](../backend/app/core/queue.py) currently allocates IDs in memory. Reserve the global slot, row, attempt and job ID durably before queue admission. Carry that job ID through the queue. Persist the exact compiled workflow and send intent before the ComfyUI request. Record its prompt ID immediately on receipt. Check the existing job ID and durable evidence after a timeout or restart.

| Evidence | Action |
| --- | --- |
| Definitely unsent | Automatically continue runnable rows in order once the earlier series image can no longer be queued or running. Respect explicit pauses. |
| Earlier work may still be active | Reconcile the local queue and ComfyUI before releasing the slot. Wait if queue state is unavailable. An authoritative idle queue with no pending send permits progress even if the earlier result is unknown. |
| Outcome uncertain, history missing without other proof, or completed job missing its original | Mark **Needs review**. Never replay automatically. Continue other definitely unsent rows once the slot is free. A timeout, a missing job or a generic failed status alone cannot authorize a retry. |
| Exactly identified output or committed Gallery record | Verify the original and complete any missing linkage without generating again. |
| Confirmed failure | Allow a retry of this row only as a new linked attempt using the same frozen settings and seed. |

**Gallery** — Reuse [single-image capture](../backend/app/services/recipe_capture.py). Stage and validate the PNG before atomic publication. Commit the Gallery image, canonical artifact and unique attempt linkage together. Reconcile interruptions on either side of that commit by exact IDs and original file evidence. Coordinate with the [external history watcher](../backend/app/services/comfyui_history_watcher.py) so late results cannot produce duplicate originals or leak prompt text into logs. Keep series provenance in SQLite. Link each result to its frozen row and attempt even after local edits or deletion.

Show per-entry progress, failures, outstanding counts, canonical original links and a final list of unresolved items. Keep partial success visible. Return stable error codes and recovery hints for actionable failures.

### 5. Protect local data and Windows releases

**Backup** — Include the initialization marker, edited and deleted entries, revisions, frozen series, attempts and Gallery links in consistent SQLite backups. Preserve the corresponding Gallery files and recipe revisions. Restore a backup into an isolated environment and verify local edits and original links. The workbook cannot recover local changes. Never restore an old database over live changes during automatic rollback.

**Deployment** — The [installed launcher design](../scripts/windows-release/release_trial.py) currently accepts only the Phase 10 migration. Use ordinary tables and indexes. Define a separately approved additive migration in the submission and trusted launcher paths. Update the installed launcher in an authorized maintenance window while retaining the existing service. Follow the [Windows release procedure](../docs/setup.md#windows-local-deployment), including live recipe export to `origin/main`, owner confirmation and resolution of the exact commit and tree after confirmation.

Keep dispatch and recovery writes disabled during held startup and trial. Before drain, stop new dispatches. Account for active imports, writes and admitted work in both [Backend](../backend/app/main.py) and [launcher](../scripts/windows-release/service_runtime.py) idle checks. Inactive paused, unsent and review rows can survive the release. Compare the held candidate on a private database copy with the approved schema and unchanged rows. Recheck the live snapshot under the write lock before applying the approved additions. Verify predecessor recovery preserves the new data, existing Gallery originals and publishing records.

**Recipe compatibility** — Current [recipe readers](../backend/app/core/prompt_library_models.py) reject extra fields. If position metadata changes the file format, first deploy a reader that can load and preserve both formats. Enable new writes only when the rollback target also supports them. Rehearse listing, editing, handoff and recovery with both formats. An explicit recipe save can include the effective prompt and its existing artifact reference in Git through the usual handoff. Keep workbook row metadata and series history out of those files.

## Remove

Freeze the historical combination JSON and retired preset paths. Preserve ordinary one-prompt generation and its count control, with position-based swaps for newly derived styles. Keep series data out of Prompt Library entry files. This proposal adds no worker, workflow engine, automatic publication or new shared-style visibility. Retire any temporary First check helper once its finding is covered by the product path.

## Unknowns, riskiest first

1. What exact evidence survives a lost ComfyUI reply or a crash between admission and Gallery capture? Can the watcher recognize a late series result?
2. Can the real workflow preserve all kept text and apply the intended action? Can the previous release safely read derived styles and retain new data on rollback?
3. Does the exported XLSX preserve complete text and usable row labels? How quickly can the host import, filter and refresh counts after edits?
4. What are the observed seconds and disk bytes per image for the chosen preset? Use measurements to revisit the series limit.

## First check

After approval, hand-run the riskiest path on Windows **before writing task specs**. Record the baseline manual interventions separately from exit runs.

1. On an isolated Windows stack with its own database, Gallery and recipe copy, inspect what survives an interrupted ordinary submission and recording. Check whether a non-sensitive attempt identifier can be correlated through [ComfyUI extra data](../backend/app/core/comfyui.py), queue and history after a lost reply. Identify what must remain uncertain. Do not interrupt production work.
2. Compare the owner's XLSX tab, cached values, counts and sample cells against the online observations without consuming the production import. Measure filtering by action and outfit. Reproduce the four-filter zero match above or document a substitute if the workbook differs. Keep source data out of Git. Verify Backend, ComfyUI and a pinned saved recipe for the generation steps.
3. Use three neutral, fully clothed example rows with one outfit and three actions in the same column layout. Hand-compose three single-image Workbench drafts with the saved recipe's exact settings. Verify kept tags on both sides of the insertion and preview the no-slot fallback. A draft tests composition and generation. Verify series identity and replacement metadata later on the candidate.
4. Retrieve all three canonical PNGs, compare effective prompts, seed strings, loader bindings and settings, and confirm the original recipe is unchanged. Ask CTY to judge identity and pose variation. Record time and output size. Distinguish a composition defect from a model limitation. Resolve evidence and compatibility gaps before task breakdown.

## Verification and exit

At adoption, align the [test scope](../AGENTS.md#what-tests-to-keep) with approved business rules. Keep one focused test per new rule or fixed behavior. Cover first activation, local changes, independent choices, shortfalls, literal composition, position-based reuse, stale previews, duplicate Start, dispatch, recovery, confirmed retry and Gallery linkage. Keep schema, migration, documentation, parity and harness tests out of scope.

On an isolated Windows candidate, rehearse the following before the exit runs.

- Cancel or interrupt import, retry, race two activations and recover a lost success reply. Verify a second import stays unavailable after restart and after deleting all entries. Restore local additions, edits, deletions and original links from backup.
- Create a local entry, change labels without changing E, then edit E, delete and restore it. Verify existing series keep their captured values. Exercise all nine modes, locks, manual order, a missing combination and a short preview. Check all 42 pairings for a seven-by-six grid, missing pairs, repeated labels, a subset and the individually distinct option. Accept 1 and 200 images and reject 201. Check the product of group count and images per group before admission.
- Repeat one prompt, then several prompts in order. Generate without a catalog. Verify the total limit across groups, per-image seed assignment and retry, the effective workflow settings and the original recipe bytes after a temporary override.
- Save and reapply local and Discord-enabled presets. Check that a newly entered subject survives applying a preset, and that a changed preset or withdrawn shared style cannot start from a stale Discord preview.
- Exercise all four mobile modes, the group limit, same-key retries, subject swaps and fresh draws. Check owner and destination access, restart during progress, delivery receipts, uncertainties, late results and Gallery identity. Leave pause and resume in Workbench.
- Preserve an unsaved draft. Check both insertion paths, repeated words across subject and E, grouped emphasis, a retained negative prompt, random seeds and a fixed seed above `2^53`. Save a result, reload and swap the character. Confirm the old E survives and starting another series keeps both E blocks.
- Run two series alongside an ordinary job. Verify submission order, one outstanding series image globally, pause and automatic continuation. Interrupt before send, after acceptance without a reply, after PNG publication and after database commit. Check late results, confirmed retry, unresolved summaries and one original per successful attempt.
- Rehearse managed drain, held startup, additive upgrade, predecessor recovery and reactivation using isolated copies. Verify both recipe formats remain readable and existing catalog changes, Gallery and publishing data survive.

Compare applicable Backend and frontend suites and build with unchanged Windows `main`. Include the [focused release tests](../docs/roadmap/PHASE-6.5.md#verification-exit-and-demo) for managed admission and recovery changes. Update [Workbench documentation](../docs/prompt-dashboard.md) and [Windows setup](../docs/setup.md) when implemented.

**Exit** — Complete three consecutive real Windows runs with zero manual fixes using the planned Workbench flow. Each run generates three images from a frozen preview. Cover a fixed outfit with varied actions, a manually fixed action with varied outfits, and three explicitly chosen entries including a local addition. Use both private and shared presets across the runs. Retrieve all nine originals and verify one-to-one entry mapping, prompts, resource bindings, seeds and unchanged presets. Any workaround, unexpected retry or repair resets the streak. Report offline checks, live services, generation and artifact retrieval separately. CTY judges visual quality.

## Demo

Show first import on an isolated empty catalog, then add a combination. Choose one style and generate three actions with the same outfit. Fix an action and switch outfits manually. Trace a Gallery original back to its entry. Edit or delete the entry and show that the original stays unchanged. Save a result as a style and show both E blocks in a new series preview. Demonstrate a filtered zero match and a safe pause separately from the exit runs.

## Later options

The owner approved [reusable presets and owner-operated Discord series](../docs/series-generator.md#reusable-presets), with pause and resume remaining in Workbench. Favorites, cross-series exclusion, a dedicated Gallery view, MCP entry points, advanced pose control and publishing integration remain separate decisions.
