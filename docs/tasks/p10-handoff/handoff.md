# Phase 10 handoff: daily Patreon publishing

> Historical handoff. The publisher setup and claim rules below have been
> superseded by the [Patreon skill](../../../publisher/codex/patreon-publish/SKILL.md)
> and [Gallery reference](../../../publisher/codex/patreon-publish/references/gallery.md).

Status on 2026-12-10, branch `phase-10-patreon-publishing`. The branch is pushed and not merged into `main`.

- **Spec:** [design](../../superpowers/specs/2026-12-10-daily-patreon-publishing-design.md)
- **Plan:** [plan](../../superpowers/plans/2026-12-10-daily-patreon-publishing.md)
- **Phase:** [PHASE-10](../../roadmap/PHASE-10.md)
- **First check:** [evidence](../p10-00-first-check/evidence.md)

The plan runs tasks in the order 0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 9 → 8. Every task had an implementer, then a task review, then a fix loop if needed.

## Done

| Task | Commits | Result |
|---|---|---|
| 0 First check | `b53f3f6` | Owner confirmed the post is locked; `max_images` = 60 |
| 1 Approvals and batches | `8550b41..648e2f8` | Review clean |
| 2 Claims, reports, notifications | `648e2f8..4f5a14d` | Review clean |
| 3 API, Gallery `publish_state`, `docs/publishing.md` | `4f5a14d..fd6fce6` | Review clean |
| 4 MCP `publishing_status` / `publishing_manage` | `fd6fce6..d0774b1` | One fix round (`client.patch()`) |
| 5 Publishing page and Gallery approval | `d0774b1..9754fd4` | One fix round (bulk refresh) |

## Remaining

1. **Task 6: Discord.** The brief is in the plan. It edits only these files:
   - new: `discord-bot/bot/publishing_api.py`, `publishing_views.py`, `publishing.py`
   - existing: `config.py`, `delivery.py`

   Do not edit `main.py`, `api_client.py`, `views.py` or the README; Task 9 wires them. Before starting, check whether `main` changed `config.py` or `delivery.py` since `313c18d`. Not yet checked: the bot test baseline on this branch.
2. **Task 7: the publisher, in `publisher/patreon/`.** Use the selectors and pitfalls in the First check evidence:
   - It uses the installed Chrome (`channel="chrome"`) with the profile `C:\ai-drawing-publisher\chrome-profile`.
   - Wait for `已儲存` before closing.
   - Verify that the notify switch `允許會員在此文章發佈時收到通知` is off. Find it by its label and check `aria-checked`. The First check probe published with this switch left on by mistake.
   - Use no detection evasion, and never store the password.
3. **Task 9: rebase on the latest `main` and do the final wiring.** This covers:
   - `register_publishing` in `discord-bot/bot/main.py`;
   - the publishing router in `backend/app/main.py`;
   - `frontend/src/types/api.ts`, if needed;
   - the README and the CURRENT, PROGRESS and ROADMAP docs.
4. **Final whole-branch review on the most capable model.** It must triage the deferred items below.
5. **Task 8: release and 3 exit runs.** The owner must first approve the exact revision (Phase 6.5).

## Rulings made during execution

- **Images:** delivered Discord images carry only `gallery_path`. The new route `GET /api/publishing/job-images/{job_id}` maps them to image IDs.
- **No tier:** `mark_ready` raises `tier_not_set` when there is neither a tier override nor a default tier. `update_batch` moves a READY batch back to DRAFT when its tier no longer resolves.
- **Missing image file:** claiming raises `image_file_missing` before it takes the lock.
- **Blocked queue head:** `claim_next` records a `skipped_blocked` attempt at most once per local date. Notifications then announce it.
- **Rollback:** every API route rolls back whatever is uncommitted, so a failed request leaves no partial change.
- **`docs/mcp.md`** was edited in Task 4, because Phase 9 had already landed. Task 9 may need to resolve a trivial rebase conflict there.
- **The PHASE-10 Remove field** still waits for the owner's decision. Ask the owner at the end.

## Deferred minor findings (for the final review)

- **Task 2:**
  - `report_attempt`, resolve and ack use mixed time bases.
  - A late `published` report that arrives after the lease is discarded.
  - A PUBLISHING batch keeps a stale `queue_position`.
  - `test_failure_before_publish_returns_to_front` does not prove the batch returns to the front.
- **Task 3:**
  - `SettingsPatch` accepts null for fields that cannot be null, and accepts min > max.
  - `/state` imports the private `_attempts_today`.
  - `next_run` ignores pause; this is not documented.
  - Settings are read once per batch (N+1).
  - `ImageDetail` inherits `publish_state: null`.
- **Task 4:**
  - The withdraw loop does not report a partial failure.
  - `set_tier` cannot clear a tier override.
  - Batch errors show a code without a hint.
  - The docs list actions without each action's arguments.
  - No test covers the PATCH error path.
  - `publishing_manage` uses mutable list defaults.
- **Task 5:**
  - The grid flashes "loading" on every reload.
  - The batch name input does not update after a rename made elsewhere.
  - The tier input does not show the current value.
  - The UI cannot clear a tier.
  - When a cross-batch move fails, the image is left in the pool.
  - The page never polls.
  - The `needs_check` labels are in English on a Chinese page; the brief required these strings.
  - After a partial bulk failure, the selection is not cleared.

## Environment

- The worktree `.venv` uses Python 3.11 from uv. It has the backend, MCP and bot requirements, pytest-timeout, pytest-asyncio and `mcp<2`. Use it as `MCP_TEST_PYTHON`.
- Test baselines on this host:

  | Suite | Baseline |
  |---|---|
  | Backend | 83 failed / 709 passed before Phase 10, all pre-existing Windows failures. The failing ids are in [baseline-backend-failures.txt](baseline-backend-failures.txt). Compare ids, not counts. |
  | MCP | 338 passed, 0 failed, before Task 4 |
  | Frontend | 33 tests before Task 5; 34 now |

- The publisher environment is under `C:\ai-drawing-publisher\`: `venv`, `browsers` and the signed-in `chrome-profile`.
- Not yet done by the owner:
  - delete the test post `posts/test-177811400` and the unpublished 60-image draft `177811832` on Patreon;
  - delete the leftover `%LOCALAPPDATA%\ms-playwright`.
