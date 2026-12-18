# Gallery Retouch and Publishing Implementation Plan

> **For agentic workers:** Use superpowers:subagent-driven-development or superpowers:executing-plans after owner review and the Windows first check. Checkboxes track proposed work. This draft authorizes no implementation, deployment, automation change or post.

**Goal:** Let the owner refine one picture at leisure, save those settings as a reusable preset and automatically prepare every eligible working image for the existing publisher.

**Architecture:** One Backend renderer serves the Gallery editor, manual selections and automatic publishing folders. Keep the working files editable. Resolve one verified output per eligible input when the Backend captures the upload, before the existing publisher sees any files.

**Tech stack:** Windows RTX 4070 Ti, local CUDA ComfyUI, RealESRGAN_x4plus_anime_6B, Python 3.11, FastAPI, SQLAlchemy, SQLite and React/Vite.

**Spec:** The owner request of 2026-12-18 is summarized under Scope. Extend the [folder design](../specs/2026-12-17-patreon-publishing-folders-design.md) and [Phase 10](../../roadmap/PHASE-10.md). Preserve [current priorities](../../CURRENT.md) and [phase rules](../../roadmap/ROADMAP.md#phase-rules). The choices below are proposed defaults for review.

## Global constraints

- **Role.** A Gallery editing and Phase 10 publishing extension. The owner judges visual quality. The Backend owns versions, jobs, settings, files and publishing decisions.
- **Depends on.** Existing [Gallery and working-folder semantics](../../publishing-folders.md), [claims and recovery](../../publishing.md), local GPU queue and managed release controls. Folder automation requires activated folder mode. Single-image work remains available independently.
- **Remove.** Retire the fixed-square demo graph as a production candidate. Consolidate its adjustable stages in one versioned renderer. Preserve sample files, existing originals, working edits, uploads and archives. Keep legacy publishing unchanged when retouch is disabled. Freeze unrelated Gallery redesign, LAN workers, prompt-driven edits and changes to publishing schedules.
- No prompts, text encoder, generation checkpoint, LoRA, agent or network call for normal retouch. No new scheduler for Patreon. No image review by the publisher. No publication authority follows from rendering, choosing a version or approving an image.
- All new media and paths remain host-local. Keep working and private publishing files outside the public Gallery mount and watched generation paths. Check canonical roots, regular files, links, decode limits, free space and names. Never accept a browser-supplied absolute path. Exclude prompts, local paths, EXIF and workflow metadata from delivery copies.

## Scope

**Sizing observation, 2026-12-18.** A read-only count of top-level candidate files in the Windows working tree found 44 stills in four batch directories, all 832 × 1216, and none in the unassigned pool. No publication status or eligibility follows from this count. Re-scan when enabling the policy. Use this portrait format as the first geometry case. Its native 4× intermediate is 3328 × 4864. A 4096 long edge yields 2803 × 4096 after nearest-pixel rounding. Do not force the earlier 4096-square sample dimensions.

### Single-image editing

Open **Retouch** from Gallery detail. Return to the same filter, page and checked set. Allow any still, including unapproved images and older images without canonical artifact IDs. Offer the immutable original, the current working file if present, or an explicitly chosen version as source. Show the source and its dimensions. Keep ordinary rerenders rooted at the original chosen source.

The canvas supports pan, fit, 100% inspection, zoom, before/after wipe and hold-to-view-original. Offer a local approximation for inexpensive color controls and a clearly marked ComfyUI test crop with padded edges. Only a completed full-resolution render can become a final version. Coalesce slider changes, cache the AI base, discard obsolete preview responses and prioritize the latest interactive request after the current GPU item. Preserve undo/redo, per-panel reset and a resumable draft with conflict detection across tabs.

Separate four actions. **Save version** retains the result and parameters under the source. **Save preset** stores portable settings. **Use for publishing** pins a completed version for the matching working source and approval. **Export** downloads a copy. Saving a draft or version never silently changes a post. For a manual choice before approval, allow explicit carry-forward to the next matching approval. Withdrawal clears the publishing binding. Reapproval starts fresh. Provide an explicit **Follow automatic preset** action.

### Prompt-free control inventory

| Panel | Proposed controls and constraints |
| --- | --- |
| Output | Original dimensions, 1.5×, 2×, 3×, 4×, 8×, 2K/4K/8K by long edge, short edge, custom dimensions, fit, crop or pad. Preserve ratio by default. Offer 16K only after Windows capacity qualification. Tile large jobs and support multiple export sizes with exactly one designated publishing output. |
| Restoration | Bicubic/Lanczos, anime 4× and adjustable 0–100% AI blend. Smooth edges and reduce mild compression artifacts. Independent denoising, ringing control, debanding and deblur require their own qualified stages. Avoid presenting a blend slider as separate model capabilities. |
| Structure and detail | Sharpen strength, radius, threshold, edge-only mode, halo restraint, line weight, selective detail and smoothing. Apply to hair, eyes, clothing, materials or background via masks. Keep visible warnings about altered highlights, fine text and lost texture. |
| Color | Chroma, brightness, contrast, exposure, gamma, temperature, tint, RGB, black and white points, shadows, highlights, midtones, selected hue, grayscale and reference color matching. Include source color protection and series-wide matching to a frozen reference. |
| Lighting and finish | Warm/cool gradients, local fill, shadow, rim, backlight, glow, bloom, soft light, soft focus, vignette, grain, chromatic shift, limited palette, monochrome, sepia and cinematic looks. Include LUTs, gradient maps, flare and halftones with validated local resources. |
| Regions and composition | Brush/erase, invert, feather, grow/shrink and color masks. Protect faces or signatures, adjust subject and background separately, blur, desaturate, darken, replace with a supplied plate, retain transparency or composite on a chosen background. |
| Advanced local tools | Evaluate prompt-free automatic segmentation, subject/face detection, depth blur, light estimation, relighting, stronger restoration, motion/defocus correction, automatic defect detection and adaptive settings. Each needs a real Windows example, quality review and suitable local resources. Expose capability status before use. No silent downgrade of a saved preset. |
| Delivery | PNG by default. Qualify JPEG/WebP, alpha handling and delivery-size alternatives. Preserve source dimensions and orientation in provenance, normalize orientation once, use correct encoded extensions and detect name collisions. Export and publication variants have separate identities. |

Ship a first usable preset based on the comparison run. Target 4096 on the long edge, 85% anime 4× blended with 15% bicubic, U/V contrast 1.11 and ImageSharpen radius 2, sigma 0.65, alpha 0.06 at 4K. Other effects start neutral. Qualify non-square geometry and sharpening at each output scale. AI at zero bypasses the model. The model runs at 4×, then the result is resized to the chosen output. The earlier 8K sample used a 4K source pass.

Provide editable starter presets for faithful, light, standard, high definition, strong, soft, vivid, cinematic, restoration and publishing. Validate each before exposing it. A setting that depends on an image-specific mask requires a reusable selection rule for unattended use. A portable reference asset must travel with a version and digest. Prompt-driven inpainting, anatomical correction, generative background creation and style redraw stay separate.

### Manual batches and automatic folders

Gallery provides **Retouch selection** across pages and **Automatic retouch** settings independent of current filters. For a manual run freeze selected IDs, source versions, preset revision, output sizes and destination. Show changed selection conflicts before sending. Allow a sample preview, save-only or explicit publishing selection for eligible images, progress, pause/resume, cancel outstanding items and retry failed items. Unapproved pictures stay unapproved.

1. Start disabled. Show a dry-run inventory of the approved pool and existing unpublished working folders, hand edits, extra files, matches, conflicts, estimated space and the effect on ready batches. Enable both scopes with one chosen default, backfill eligible existing files once and process future additions automatically. Allow per-batch overrides or opt-out. Offer a single explicit choice to include already-ready batches on activation, preserving their queue positions and holding claims until delivery is ready. Do not touch historical uploads or reopen published batches. Do not adopt an active or uncertain attempt.
2. On successful approval or folder reconciliation through Gallery, Discord, MCP or Series, discover stable files. Reconcile after startup, periodically while enabled, on refresh and before publishing to catch external changes even when Gallery is closed. Reconcile off the approval request path. Reuse the publishing inventory and file eligibility rules, including unmanaged still images and natural order. Never infer intent from a Gallery page or watch arbitrary directories.
3. The unassigned pool prepares images but cannot publish. A direct assignment goes straight to the destination policy. A move, reorder, rename or return to the pool re-evaluates that policy. Keep a matching result, invalidate obsolete bindings and render only changed inputs. On deactivation, present the affected publishing selections for explicit choice before switching them to working files.
4. Resolve one delivery per file. A valid manual pin wins, then an explicit single-image setting or approved working-file exception, then a batch-specific preset, then the shared preset. A pin survives moves with matching content and approval. A changed source invalidates the pin and requires resolution. Protect owner-edited working copies. When first detected, offer **Use this edit as-is** or **Retouch this edit**. Never overwrite them. Apply the folder preset to stable extra files even without a Gallery ID. Identify them by folder, entry and content.
5. Save a new preset revision without changing existing batches. Explicitly applying it to existing work shows how many files would be rerendered, keeps manual pins and skips the rest when identical. Pin the effective preset revision of a ready batch until the owner explicitly changes its policy. Update the working revision and hold claims atomically on that change. Allow normal working-file edits until capture.
6. In Gallery show retouch badges and filters separately from approval. In Publishing show effective preset, progress, failed reasons, manual locks, external edits, excluded files, cover, ordered upload preview and bytes. Separate working, proposed upload, captured and published previews.

### Publishing contract

- Keep source files intact. Store outputs privately, outside top-level working folders. A side-by-side output in a working folder would be an additional upload. Resolve the current working file before considering any derivative. Never reconstruct a missing member from Gallery.
- Keep **Mark ready** as the owner's authorization. Permit it while rendering, with a visible waiting state and the existing count/tier checks. A ready head with required unfinished or failed retouches blocks claim without skipping to another batch. Clearing the block permits the next ordinary scheduled run. Never reserve the 30-minute publishing lease for rendering. A retouch retry cannot retry a post.
- At capture reuse stable working-file selection and exclusions. A missing source follows existing omission rules. A usable source whose required delivery is missing, outdated, damaged or still running blocks the entire submission. Never drop it or silently substitute the original. If the selection races the claim, stop before upload and use existing pre-click recovery. No rendering inside the capture transaction.
- Keep the existing title, paid tier, cover, ordering, attempt ID, membership revisions, maximum and post controls. Capture a private immutable copy of each chosen delivery. Persist source names/hashes and delivered names/hashes separately, plus selected version and setting revision. Verify the final delivery digest and current selection before commit. Use the delivered files for upload, verification and archive. Use source identities and working revision to decide whether an unchanged folder can enter recovery. Retain old manifest compatibility.
- After capture, changes affect only working versions. Never alter a captured upload, archive or remote post. Preserve explicit retries for failed attempts and manual reconciliation for uncertain outcomes. Keep automation paused during verification. Any rollback to a version unaware of delivery choices must first hold publishing.

## Review focus

1. A late preview or closed editor must not change a saved version or publish a draft edit.
2. A 60-image batch must survive restart, competition with Series and a lost ComfyUI response without duplicate generation.
3. Moving a working image with an external edit or a single-image pin must preserve the right bytes without double sharpening.
4. An eligible extra file or a changed cover must never lead to duplicate, stale, skipped or mislabeled uploads.
5. Archiving an enhanced image must preserve later working changes and historical post identity even when source and delivery hashes differ.

## Unknowns and first check

Riskiest first are correct one-to-one upload selection with concurrent edits, the real upload time and file-size budget, GPU memory for varied aspect ratios, mask portability and the quality of advanced models. The earlier 1024-square tests verified rendering and retrieval only.

Before writing task specs, hand-run an isolated Windows rehearsal with a scratch publishing root and database. Record the initial manual-fix count. No production writes, new post, schedule change or deployment.

- [ ] Exercise pool → draft → reorder with a pinned picture, a hand-edited JPEG, a WebP extra, an intentionally absent member, a changed cover and a failed render. Use at least the configured minimum number of members. Rehearse one blocked claim and verify that no upload or selection loss occurs.
- [ ] Prepare a candidate manifest offline and compare ordered working hashes with intended delivery hashes. Rehearse a late edit and archive recovery. Record any gaps in the existing capture and archive code before fixing interfaces.
- [ ] On CUDA check portrait, landscape, square and alpha inputs at 2K/4K/8K. Measure preview latency, 4K and 8K output bytes, peak RAM/VRAM, scratch storage, retry behavior and throughput. Size a 60-image batch including staging and archives. Treat external Patreon upload capacity as unverified until measured in an authorized run.
- [ ] Trace a 25-file example end to end. With one owner-pinned cover and eight matching results, schedule 16 renders. A failed item blocks the upload until corrected. One retry must produce one ready set of 25, preserving the cover and file order. Changing the preset for that draft invalidates the eight old matches while preserving the cover.

## Proposed delivery order and file ownership

These are reviewable increments. Write detailed task specs only after first-check evidence. Within each increment add one failing business test per behavior, verify failure on the baseline, implement the smallest change, rerun, review and commit only that scope.

| Increment | Files and interface | Acceptance |
| --- | --- | --- |
| 1. Renderer and durable jobs | Add `backend/app/services/retouch_render.py`, `retouch_worker.py`, `backend/app/db/retouch.py` and `scripts/windows-release/migrations/gallery-retouch-v1.json`. Integrate `backend/app/core/queue.py`, `core/recording.py`, `services/comfyui_history_watcher.py`, `db/database.py` and `main.py`. | Vary aspect and source format, verify 0% bypass, no duplicate Gallery rows and correct restart recovery. |
| 2. Editor and presets | Add `backend/app/api/retouch.py`, `schemas/retouch.py`, `frontend/src/api/retouch.ts` and `components/RetouchEditor.tsx`. Integrate `frontend/src/pages/Gallery.tsx`. | Draft resumes, undo, stale previews, multiple versions, export, explicit pin or unpin and versioned preset reuse. |
| 3. Batch preparation | Add `backend/app/services/retouch_folders.py` and `frontend/src/components/RetouchBatchPanel.tsx`. Integrate `services/publishing_inventory.py`, Gallery selection, `GalleryApprovalDialog.tsx` and `GalleryPublishFilters.tsx`. | Cross-page manual selection, initial inventory, closed-browser approvals, edits, moves, missing and extra files, manual precedence and failure-only retries. Start in preparation-only mode. |
| 4. Delivery selection | Integrate `backend/app/services/publishing.py`, `publishing_files.py`, `api/publishing_folders.py`, `schemas/publishing.py`, `frontend/src/types/publishing.ts`, `pages/Publishing.tsx` and `components/BatchFolderPanel.tsx`. | Ready head waits, capture verifies exactly one version per file, post-capture edits survive, archive matches actual upload and disabled mode remains unchanged. |
| 5. Expanded tools | Extend the renderer, preset capability checks and editor panels for all remaining prompt-free controls above. Qualify optional local resources individually. Update `docs/publishing.md`, `docs/publishing-folders.md`, `docs/INDEX.md` and a new Gallery retouch guide alongside behavior changes. | Portable presets give the same single and batch results. Unavailable required components give an actionable block before processing. |

### Proposed shared contracts

- Local `/api/retouch` operations for source lookup, drafts, previews, versions, presets, runs, automatic policy and publish selection. Use opaque IDs, expected revisions, idempotency keys and bounded options. Publish only safe summaries to existing remote clients. Avoid exposing workflow JSON or a general-purpose file operation.
- Separate immutable render identity from assignment. Reuse on source SHA-256, normalized effective parameters, output geometry/encoding, mask/reference digests, model digest and renderer revision. Validate bytes before reuse. Bind independently to the current approval, assignment and selection revision. Persist source, job, ComfyUI prompt ID, result digest, dimensions, settings and lineage. No prompt data is required.
- Keep pending items in SQLite and dispatch one retouch at a time to the existing local worker, sharing capacity with Series and normal generation. Prefer interactive jobs with bounded fairness. Distinguish waiting, submitted, rendering, recording, completed, failed, canceled, superseded and uncertain. Fence new work during managed maintenance and drain accepted writes. Recover by saved job ID, prompt ID and history marker before any resubmission. Keep completed work on retry. Exclude internal outputs from ordinary Gallery ingestion.

## Verification, exit and demo

- [ ] Run focused Backend business tests in proposed `backend/tests/test_retouch.py`, `test_retouch_folders.py` and existing `test_publishing_files.py`, `test_publishing_runs.py` and `test_gallery_publishing.py`. Exercise each review-focus case. Run Gallery, Publishing and editor business tests through Vitest, then the frontend build. Use the Windows commands and scratch rules in [AGENTS.md](../../../AGENTS.md), including the focused launcher suite for changed admission or recovery behavior. Exclude schema, migration, documentation, parity and harness tests.
- [ ] Require three consecutive real Windows runs with zero manual fixes for the new flow, from manual edit and preset selection through GPU dispatch, original and derivative retrieval, batch reuse, isolated upload capture and independent hash verification. Exercise the UI/API directly for owner actions and MCP for agent actions. Separate offline, service, GPU, retrieval and publishing evidence. A capture rehearsal does not establish a live post or replace the Phase 10 exit.
- [ ] Demo one owner-tuned cover and a shared preset on the remaining files. Move images between folders, replace one externally, retry a failed item, inspect the upload and compare it with the saved archive in isolation. Keep live posting separate. Follow [unified releases](../../unified-releases.md) only if deployment is later approved.
