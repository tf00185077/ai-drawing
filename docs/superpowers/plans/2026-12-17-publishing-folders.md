# Editable publishing folders implementation plan

> **For agentic workers:** Use superpowers:subagent-driven-development. Integrate on the same feature branch with scoped commits.

**Goal:** Publish the folder's actual contents with independent history while allowing continuous local editing.

**Architecture:** The Backend owns a durable working folder map and a captured upload per attempt. Gallery and Publishing consume those records. A private root enabled by PUBLISHING_DIR isolates this from the existing Windows service until verified backfill.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy, Pillow, React, Vitest, Windows NTFS.

**Spec:** [Approved design](../specs/2026-12-17-patreon-publishing-folders-design.md)

The [Patreon skill](../../../publisher/codex/patreon-publish/SKILL.md) and
[Gallery reference](../../../publisher/codex/patreon-publish/references/gallery.md)
define the Codex workflow. Preview features in this plan belong to the owner's UI.

## Global Constraints

Preserve Gallery originals, current user edits, unrelated frontend work, legacy operation without configuration and exclusive claims. No live writes or test posts. Use isolated Windows scratch. Use the Phase 10 business test scope.

## Review Focus

Recover interrupted renames, exclude links and partial files, protect late approvals, avoid hidden selections and ensure uncertain publication never issues a second post. Verify these within each task.

## Task 1 — Working folders and immutable bytes

- [x] In backend/tests/test_publishing_files.py start with failing business tests for retouch moves/reorders, withdrawal, folder-only capture and backfill replay. Run focused pytest.
- [x] Own backend/app/services/publishing_files.py and related filesystem-only helpers plus an offline backfill CLI. Use app.config.get_settings().publishing_dir (root agent supplies config, blank disables). Read GeneratedImage and PublishApproval/Batch/Member. Use a durable local map for managed files and interrupted operations. Preserve absent externally removed files, edits, unmanaged files and every original. Include the pool, empty drafts and historical published folders. Stage initial backfill separately and verify before adoption. No automatic backfill of dirty/missing files on every scan. Use private directories, Windows-safe names, containment, no links. Handle a published folder's first subsequent edit without moving the archive.
- [x] Interfaces in publishing_files.py, all accept SQLAlchemy Session as db. sync(db) applies outstanding changes from committed DB inventory, also callable from a reserved transaction before capture. capture(db, batch, attempt_id: int) returns dict with files (list of absolute paths to immutable copies), image_ids (aligned list of int or None), names, hashes (SHA256), excluded (list of display strings), all JSON serializable. Only include valid stable PNG/JPEG/WebP. archive(db, batch, attempt_id: int, manifest: dict) archives captured bytes idempotently, preserving newer working edits. Manifest contains capture keys plus batch_name (str or None), batch_id, title, tier. Raise FolderError with safe code and hint attributes. Expose inspect_folder(db, batch) returning dict path (str), files (list of dicts with name, image_id nullable, path absolute, modified bool), pending (list of strings). Do not expose private paths to external interfaces.
- [x] Run focused tests and review the real Windows scratch backfill, including empty and conflicting inputs. Report any assumptions to the integrator.

## Task 2 — Publication lifecycle and independent history

- [x] Add focused tests for editing during/after publish, successful or uncertain settlement, later approvals and immutable history. Run failing cases first.
- [x] Own backend/app/services/publishing.py, db/models.py, db/database.py as needed, api/publishing.py, schemas/publishing.py, services/series_picks.py and corresponding business tests. Coordinate Task 1 calls. Enable new folder flow when publishing_dir configured. After all committed approvals, moves, withdrawals (including series), drive sync(db), with durable errors surfaced and recoverable. Avoid race on writer lock. Keep default legacy behavior without configuration. Add models via existing additive DB pattern. Keep one open claim at a time and prevent requeue of published work. Working edits must succeed at all stages. Retain old attempts and preserve newer work.
- [x] In folder mode POST /claims reserves the task. POST /attempts/{id}/capture saves the immutable version just before upload. Provide read-only active verification GET /attempts/{id}/capture. Update daily contract with root agent. Compare only saved revisions for auto-withdraw. Handle archive on both success paths, retry separately. Expose publishing.published_members(db) as SQLAlchemy selectable with columns image_id, batch_id for CURRENT confirmed published badges including pre-cutover. publishing.publish_state_for includes previous_batch_id (optional prior published ID when changed). Keep state IDs, counts, warnings and history available to the owner. Share storage definitions with root.
- [x] Run focused backend business suites. Report the exact API and additive tables, changes to existing flows and test results.

## Task 3 — Owner UI

- [x] Own frontend/src only. Preserve uncommitted approval dialog and all current work. Test Gallery single-status paging, batch selection, checked edits, late updates and publishing previews with Vitest before implementation.
- [x] Gallery GET /api/gallery/ accepts publish_status (all, unapproved, approved, batched, published), batch_id. Alongside items and total read status_counts with those five integer keys, and batches (array of id, name nullable, status, count). PublishState adds optional previous_batch_id. Use counts before batch choice. Preserve seed precision and existing list filters. Provide a single selection status bar, batch selector, page retention, hidden selection protection, result refresh. Use the existing visual style and Traditional Chinese.
- [x] Enable working edits across all statuses in Publishing without requeueing completed work. Show the owner working path, previews, incomplete sync or recovery, capture time, actual uploaded list vs working changes, warnings, history link and manual refresh. GET /api/publishing/batches/{id}/folder returns {enabled:boolean,path:string|null,files:Media[],pending:string[],captured:Snapshot|null,history:Snapshot[]}. Media={name:string,image_id:number|null,url:string,modified:boolean}. Snapshot={attempt_id:number,captured_at:string,title:string,tier:string,files:Media[],excluded:string[],post_url:string|null,archive_pending:boolean}. POST /api/publishing/batches/{id}/folder/retry returns same shape. No automatic live actions. Tests, typecheck and production build.

## Task 4 — Integration and review

- [x] Root owns settings, backend Gallery filter/aggregation and owner-only preview API, registration, integration tests, documentation and daily job handoff. Run Gallery filter tests before implementing. Use SQL before paging. Test missing paths and private file boundaries.
- [x] Integrate filesystem inventory, owner preview API, state transitions and captured claim protocol. Rehearse backfill with isolated Windows data. Update the operator guide and project-owned daily instructions without altering scheduled jobs or services.
- [x] Verify relevant Backend, MCP, frontend and focused Windows release suites. Review each task and the integrated changes independently, address findings and re-run affected suites. Keep old user changes separate, commit scoped changes where feasible and report limits of offline validation.
