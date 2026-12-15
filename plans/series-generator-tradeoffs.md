# Series Generator — tradeoffs and reasons

**Revised after CTY review · 2026-12-15**

Companion to the [Workbench plan](series-generator.md). CTY confirmed the product choices below. The catalog lifecycle and dispatch policy remain design recommendations.

## Confirmed first release

Start with **one local workbook import, one saved style and three different actions with the same outfit**. The user can maintain combinations and override both action and outfit from Workbench. The preview shows the final prompt. The user decides whether its parts fit together.

| Product choice | Reason | Cost accepted |
| --- | --- | --- |
| XLSX import plus local create, read, update and delete controls | Users can maintain combinations without round trips through Excel. | Local edits and the external workbook can diverge. |
| Fixed outfit with varying actions by default, with both controls independently adjustable | The default favors continuity. Manual choices also support outfit comparisons and exact pairings. | The chosen pair may be absent or have too few entries. Show counts and offer entry creation. |
| No prompt conflict handling | The user knows the intended emphasis. Automated checks would add interpretation rules and interruptions. | Contradictory prompts pass through unchanged. The user reviews the preview. |
| Workbench with both private and shared saved styles | Keep style selection, editing and comparison together without changing access. | Applying readiness checks to private recipes requires additional Backend work. |
| Three images by default, 25 per series maximum | The default keeps a comparison small. The maximum covers the observed action vocabulary. | Longer random or ordered runs must be split. |

**Why 3 and 25?** Three different actions make drift visible at low cost. The observed catalog has 25 action labels. A qualifying outfit can cover the entire set in one run. The limit also applies to modes that could draw more. It is a launch choice, independent of the Backend queue capacity.

For scale, at an illustrative 10 seconds and 2 MB per image, 25 images take about 4 minutes 10 seconds and 50 MB. Rendering 70,906 rows would take about 8.2 days and 142 GB before overhead. The Windows First check will replace these assumptions with actual measurements.

## How I would implement these choices

### Keep edits separate from workbook refreshes

Treat each imported workbook as a local catalog with stable entry IDs. Save imported cell references for traceability. A locally authored combination can exist without a workbook row. Keep deletion reversible so an accidental removal is recoverable, and snapshot the version each generation actually used.

On reimport, stage a separate catalog and let the user choose whether to switch. A spreadsheet row number can change after sorting, and the prompt itself is editable. Neither makes a reliable key for merging. Replacing the old catalog in place could lose the user's edits.

**Cost** — Previous catalogs occupy disk space. Changes remain in their original catalog, so a fresh import may include a previously deleted entry again. Show this before switching. If users frequently alternate between editing Excel and Workbench, revisit a stable ID column and an explicit merge preview.

### Choose existing combinations and preserve E

Changing A or C in the generator narrows which entries can be drawn. Editing A or C in the combination manager changes how the entry can be found. Only editing E changes its prompt. This separation avoids inventing text when a user changes a filter or corrects a label.

For the default series, keep B/C/D together and sample distinct actions. If the user pins A and C, use only entries with both values. A missing pair can be added directly with those labels. Require the user to supply the complete E text. The system does not generate missing combinations.

**Cost** — Labels and prompt text can disagree. The user can inspect and edit both in the same form. Input format, missing rows and model availability remain operational checks. The system never checks whether words conflict within or across prompts.

### Reuse the saved style without overwriting it

Use active saved image recipes in Workbench, including private recipes. The shared-only picker would reuse more of the current discovery logic, but it could force a personal style to become visible to Discord users. Apply readiness checks to private selections without changing their sharing state.

Insert the subject and E together where the preset marks a replaceable character. Preserve kept words on both sides. When the preset has no slot, append both blocks. This keeps simple lighting-only styles useful. Guessing which tags to remove could silently delete a LoRA trigger or intentional emphasis.

**Cost** — A retained character, pose or outfit can still influence the image. The user decides whether to edit the input or choose another style. A fixed seed helps comparisons but cannot guarantee an identical face or correct anatomy. Assess those visually before considering extra pose-control workflows.

### Use a series of single-image jobs

The existing [recipe batch](../docs/prompt-dashboard.md#prompt-workbench) produces several seeds from one prompt. The [queue](../backend/app/core/queue.py) currently accepts up to 50 pending entries. I recommend one outstanding image per series and durable storage for the remaining entries. This leaves space for unrelated work and makes pausing predictable. Each entry gets an independent job and one canonical result. The browser can close while the Backend continues.

**Cost** — There may be a small gap between images. Increase the number of outstanding jobs only if measured idle time justifies it. A lost response can occur after ComfyUI accepted work and single-job history may disappear on restart. Keep uncertain attempts in **Needs review**. Exactly-once GPU execution cannot be guaranteed.

### Keep the first release local

Workbench provides the place to inspect row choices, prompt changes and output. Reuse Gallery originals without copying image files or enrolling results in publishing. Keep prompt data local, out of Git and out of diagnostic logs. Users with access to Gallery may still see the effective prompt.

**Cost** — The first release has no agent command, Discord control or dedicated series gallery. Add an MCP entry point when the selection and recovery contract is proven. If the main daily entry point must be a one-sentence chat request, prioritize MCP ahead of these other extensions.

## What would change my recommendation

- If real images already drift on three rows, investigate the style and prompt split before increasing volume.
- If the XLSX lacks cached E values or refreshes are frequent, prioritize a read-only sheet connector that creates the same local snapshot.
- If the Backend cannot distinguish an interrupted attempt from a completed one, keep the affected row in review and prove recovery before unattended expansion.

The review records the first-release product choices. Scheduling the Windows First check and deploying the feature remain separate from this document revision.
