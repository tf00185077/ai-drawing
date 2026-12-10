# Daily Patreon Publishing Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Publish one owner-approved, owner-arranged, tier-locked image-only Patreon post per day from the Windows host, controlled from the computer, Discord and MCP.

**Architecture:** The Backend owns approvals, batches, the queue, publish attempts and notifications (new `publishing` service + `/api/publishing` router over existing `GeneratedImage` rows). Frontend, Discord bot and MCP are thin clients of that API. A scripted Playwright publisher on the same host, started daily by Windows Task Scheduler, claims a batch, drives the Patreon web page and reports back. No LLM sees images.

**Tech Stack:** Python 3.11, FastAPI, SQLAlchemy (SQLite, `create_all`), FastMCP, React + Vite + Tailwind + vitest, discord.py, Playwright for Python.

**Spec:** [docs/superpowers/specs/2026-12-10-daily-patreon-publishing-design.md](../specs/2026-12-10-daily-patreon-publishing-design.md)

## Continuation from `54c6c18`

Tasks 0–5 are implemented on the feature branch. See the recorded results and
commits in the [handoff](../../tasks/p10-handoff/handoff.md). The checklists under those tasks describe the
original implementation. The open Task 0 item is the owner's Phase 10 Remove
decision, which remains deferred to phase close. Start implementation with Task 6.

On 2026-12-10, `origin/main` was `313c18d` and the feature branch was 12
commits ahead with no divergence. On this Windows host, the unchanged Discord
suite ran with 14 passed and one sandbox-denied junction test
(`test_native_delivery.py::test_reparse_root_rejected_before_ledger_is_opened`).
Keep the unchanged-main comparison and rerun applicable full suites on the final
candidate. Phase 9 native Discord verification and production transition remain
pending in [CURRENT](../../CURRENT.md).

The exact-schema guard in the installed release flow is a release blocker.
Task 9 qualifies the schema transition before Task 8 can request deployment.
Tasks 6 and 7 can proceed in the isolated worktree.

The successor code and isolated Windows checks are recorded in the
[candidate verification](../../tasks/p10-candidate-verification/evidence.md).
The exact production release and external acceptance remain Task 8 work.

## Global Constraints

- The owner requires at least 10 images. Use `10 <= min_images <= max_images <= 60`
  until a higher cap is established and adopted. Task 0 verified that 60 images
  can upload to a draft. Patreon's hard limit remains unknown.
- One post per day; a missed day is never made up by posting twice.
- Title: batch name, else publish date `YYYY-MM-DD` in host local time (Asia/Taipei).
- Tier: batch `tier_override`, else `default_tier` in settings.
- No body text. No LLM in the publisher. No publishing tool or MCP result contains image bytes, thumbnails, image URLs or local paths.
- No Patreon password stored or typed by code; the publisher uses a dedicated persistent browser profile the owner logged into by hand. Profile path and config live outside the repo.
- The script never touches Patreon account/page settings (18+ is set by hand).
- Publishing controls in Discord: owner account only; approval components and publishing messages only in age-restricted (NSFW) channels.
- Error codes are stable strings with a recovery hint (project convention).
- Tests: one per business rule (AGENTS.md "What tests to keep"); no tests for schemas, docs, migrations or harnesses.
- Backend changes reach the running service only through an approved Windows release (Phase 6.5).
- Documentation in English; Discord UI labels in Traditional Chinese exactly as in the spec.

## Review Focus

1. Publisher crashes or times out after the publish click → batch must end `needs_check`, never re-claimed. Pinned by `test_lost_claim_becomes_needs_check` (Task 2) and `test_failure_after_click_reports_unknown` (Task 7).
2. Two publisher runs at once (manual run + scheduled run) → only one claims. Pinned by `test_claim_is_exclusive` (Task 2).
3. Owner withdraws approval of an image that sits in a `ready` batch → image leaves the batch and the batch drops to `draft` if below minimum. Pinned by `test_withdraw_removes_from_batch_and_demotes` (Task 1).
4. A non-owner presses an approval button in Discord → rejected, nothing changes. Pinned by `test_non_owner_interaction_rejected` (Task 6).
5. Bot offline when a run finishes → the notification stays pending until a send
   succeeds. Pinned by `test_notification_acked_only_after_send` (Task 6). A
   restarted poller can repeat a message if it lost the acknowledgment after
   Discord accepted the send. This affects notifications only.
6. A ready batch falls outside the new size limits, or a claim goes stale before
   the click → no upload for the invalid batch and no click on the stale claim.
   Cover both business rules in Tasks 7 and 9.

## Parallel work: shared-image-styles

Phase 9 ([shared image styles](../../roadmap/PHASE-9.md)) landed on `main` in `313c18d`. Its native Discord checks and production transition are still pending, so its agent may still change Phase 9 docs and Discord bot files. This work is **Phase 10** and runs on branch `phase-10-patreon-publishing` in its own worktree, branched from `313c18d` or later.

Files Phase 9 may still touch are edited only in Task 9, last, after rebasing on the latest `main`:

`discord-bot/bot/main.py`, `discord-bot/bot/api_client.py`, `discord-bot/bot/views.py`, `discord-bot/README.md`, `backend/app/main.py`, `frontend/src/types/api.ts`, `docs/CURRENT.md`, `docs/PROGRESS.md`, `docs/roadmap/ROADMAP.md`, `docs/roadmap/PHASE-9.md` (never), `docs/decisions/roadmap.md`, `AGENTS.md`.

Order: Task 0 → 1 → 2 → 3 → 4 → 5 → 6 → 7 → 9 → 8. Where a task needs a listed file, it creates a new file instead and Task 9 wires it in.

Phase 10 starts while Phase 9 acceptance is pending. Task 0 records the owner's go-ahead as a new request file, `docs/requests/2026-12-10-phase-10-patreon-publishing.md`.

---

### Task 0: First check (by hand, gates every other task)

Phase rules require a hand run of the riskiest part before task specs. Tasks 1–8 are provisional until this evidence exists; revise them if it contradicts their assumptions.

**Files:**
- Create: `docs/tasks/p10-00-first-check/evidence.md`
- Create: `docs/roadmap/PHASE-10.md` (fields: Role, Depends on, Scope, Remove, Unknowns, First check, Exit, Demo, copied from the spec's "Proposed phase fields"; **Remove** is filled in with the owner)
- Create: `docs/requests/2026-12-10-phase-10-patreon-publishing.md` (the owner's direction in the owner's words: daily image-only tier-locked post, individual approval, owner-arranged batches of at least 10, computer + Discord + MCP control, start while Phase 9 acceptance is pending)
- ROADMAP and CURRENT entries wait for Task 9.

- [ ] **Step 1:** Owner confirms Patreon's current rules on AI-generated adult content and automated posting; record the outcome (not the rules text) in evidence.
- [ ] **Step 2:** Create a dedicated Chromium profile directory outside the repo and outside `%APPDATA%`/`%LOCALAPPDATA%` (e.g. `C:\ai-drawing-publisher\profile`); owner logs in to Patreon in it by hand.
- [ ] **Step 3:** In the session scratchpad, write a throwaway Playwright script that opens the new-post page with that profile, uploads 10 Gallery originals, sets a title and paid-tier access, and stops before publish; then run once more and publish to a test tier.
- [ ] **Step 4:** Record in evidence: max images per post, file size/format limits (does PNG upload work), the selectors/flow used, what a non-patron sees on the locked post, how login expiry and challenges appear, and every manual step. Set `max_images` for Task 1 from it.
- [x] **Step 5:** Commit the First check, phase outline and owner direction.
  The Remove field remains open for the owner at phase close.

```bash
git add docs/tasks/p10-00-first-check docs/roadmap/PHASE-10.md docs/requests/2026-12-10-phase-10-patreon-publishing.md
git commit -m "Record Phase 10 publishing first check"
```

---

### Task 1: Approvals and batches (Backend domain)

**Files:**
- Modify: `backend/app/db/models.py` (append models)
- Create: `backend/app/services/publishing.py`
- Test: `backend/tests/test_publishing_batches.py`

**Interfaces:**
- Produces (models, `create_all` creates them; no `_ADDITIVE_COLUMNS` entries needed):
  - `PublishApproval(image_id: int PK/FK generated_images.id, approved_at, approved_via: str)`
  - `PublishBatch(id, name: str|None, status: str, queue_position: int|None, tier_override: str|None, post_url: str|None, published_at, last_error_code: str|None, created_at, updated_at)`
  - `PublishBatchMember(batch_id FK, image_id unique FK, position: int)`
  - `PublishSettings(id=1, publish_time: str "HH:MM" default "20:00", default_tier: str|None, min_images: int 10, max_images: int 60 (Task 0 evidence), paused: bool False)`
- Produces (in `publishing.py`):
  - `class PublishingError(Exception)` with `.code: str`, `.hint: str`
  - Status constants `DRAFT, READY, PUBLISHING, PUBLISHED, FAILED, NEEDS_CHECK`
  - `approve_images(db, image_ids: list[int], via: str) -> list[int]`
  - `withdraw_approval(db, image_id: int) -> None`
  - `create_batch(db, name: str | None = None, image_ids: list[int] = ()) -> PublishBatch`
  - `append_to_batch(db, batch_id: int, image_ids: list[int]) -> PublishBatch`
  - `set_batch_images(db, batch_id: int, image_ids: list[int]) -> PublishBatch` — full ordered membership; dropped images return to the pool; images in another editable batch are moved
  - `update_batch(db, batch_id: int, *, name=UNSET, tier_override=UNSET) -> PublishBatch`
  - `mark_ready(db, batch_id: int) -> PublishBatch` (appends to queue end), `mark_draft(db, batch_id: int) -> PublishBatch`
  - `reorder_queue(db, batch_ids: list[int]) -> None`
  - `get_settings(db) -> PublishSettings`, `update_settings(db, **fields) -> PublishSettings`
  - `publish_state_for(db, image_ids: list[int]) -> dict[int, dict]` → `{"approved": bool, "batch_id": int|None, "published": bool}`
- Error codes: `image_not_found`, `image_not_approved`, `image_already_published`, `batch_not_found`, `batch_locked`, `batch_too_small`, `batch_too_large`, `tier_not_set` (`mark_ready` when neither `tier_override` nor `default_tier` is set).

- [ ] **Step 1: Write the failing tests** (use the autouse `isolated_database` fixture; create images with `app.core.recording.save`)

```python
def test_only_approved_images_join_a_batch(): ...
    # create_batch(db, image_ids=[unapproved]) -> PublishingError code "image_not_approved"
def test_image_moves_instead_of_duplicating(): ...
    # A has img1; set_batch_images(B, [img1]) -> img1 only in B, A no longer lists it
def test_ready_requires_min_and_max(): ...
    # 9 images -> mark_ready raises "batch_too_small"; max_images+1 -> "batch_too_large"; 10 -> READY with queue_position
def test_withdraw_removes_from_batch_and_demotes(): ...
    # READY batch of 10; withdraw_approval(one) -> batch DRAFT, 9 members, queue_position None
def test_locked_and_published_are_immutable(): ...
    # batch status PUBLISHING or PUBLISHED: append/set/update/mark_draft -> "batch_locked";
    # withdraw_approval on a published image -> "image_already_published"
```

- [ ] **Step 2:** Run `python -m pytest -c pytest.ini backend/tests/test_publishing_batches.py -q --timeout=60` → FAIL (module missing).
- [ ] **Step 3:** Implement models and the functions above. Editable statuses are `DRAFT`, `READY`, `FAILED`; any edit that leaves a `READY` batch below `min_images` demotes it to `DRAFT`. Queue positions are contiguous from 1 over `READY` and `FAILED` batches.
- [ ] **Step 4:** Run the same command → PASS.
- [ ] **Step 5:** Commit `git commit -m "Add publishing approvals and batches"`.

---

### Task 2: Publish runs, claims and notifications (Backend domain)

**Files:**
- Modify: `backend/app/db/models.py`, `backend/app/services/publishing.py`
- Test: `backend/tests/test_publishing_runs.py`

**Interfaces:**
- Consumes: Task 1 models and functions.
- Produces:
  - `PublishAttempt(id, batch_id: int|None, started_at, finished_at, outcome: str|None, error_code: str|None, post_url: str|None, draft_url: str|None, notified_at)` — `draft_url` is the Patreon draft left behind by a failure before publish — outcomes `published`, `failed_before_publish`, `unknown_after_publish`, `skipped_nothing_ready`, `skipped_paused`
  - `@dataclass Claim(attempt_id: int, batch_id: int, title: str, tier: str, files: list[str])` — `files` are absolute paths resolved inside `gallery_dir`, in batch order
  - `claim_next(db, now: datetime) -> Claim` — raises `PublishingError` `not_due` (before today's `publish_time`, or today already published / claim open / unknown; records nothing), `paused` / `nothing_ready` (records a skipped attempt at most once per local date)
  - `PublishSettings` gains `active_attempt_id: int|None` (claim lock)
  - `report_attempt(db, attempt_id: int, outcome: str, *, post_url: str | None = None, error_code: str | None = None, draft_url: str | None = None) -> PublishBatch`
  - `expire_stale_claims(db, now: datetime, lease: timedelta = timedelta(minutes=30)) -> list[int]`
  - `retry_batch(db, batch_id: int) -> PublishBatch` (`FAILED` → `READY`, keeps position)
  - `resolve_needs_check(db, batch_id: int, *, published: bool, post_url: str | None = None) -> PublishBatch`
  - `pending_notifications(db) -> list[PublishAttempt]`, `ack_notification(db, attempt_id: int) -> None`
- Error codes: `not_due`, `paused`, `nothing_ready`, `attempt_not_open`, `post_url_required`, `batch_not_needs_check`.

- [ ] **Step 1: Write the failing tests**

```python
def test_claim_is_exclusive(): ...
    # two READY batches; two sessions claim at the same moment -> exactly one Claim, the other "not_due";
    # after report "published", a later claim the same day -> "not_due"; next day -> second batch
def test_claim_waits_for_publish_time(): ...
    # publish_time "20:00"; claim at 19:59 -> "not_due"; at 20:00 -> Claim; at 23:00 on a day the PC slept -> Claim
def test_failed_today_can_publish_after_retry(): ...
    # failed_before_publish at 20:00; retry_batch; claim at 20:15 same day -> Claim
def test_claim_uses_title_and_tier_fallbacks(): ...
    # unnamed batch, no override -> title == now.strftime("%Y-%m-%d"), tier == settings.default_tier
def test_failure_before_publish_returns_to_front(): ...
    # report "failed_before_publish", error_code="login_required" -> FAILED, queue_position 1, not claimable until retry_batch
def test_lost_claim_becomes_needs_check(): ...
    # claim, no report; expire_stale_claims(now+31min) -> NEEDS_CHECK; report "unknown_after_publish" -> NEEDS_CHECK;
    # claim_next next day never returns it
def test_resolve_needs_check(): ...
    # published=True without url -> "post_url_required"; with url -> PUBLISHED; published=False -> READY at front
def test_paused_and_empty_days_are_skipped_and_notified(): ...
    # paused -> "paused"; no READY -> "nothing_ready"; repeated claims the same day leave exactly one pending notification
def test_notification_ack_is_once(): ...
    # pending_notifications lists attempt until ack_notification; then empty
```

- [ ] **Step 2:** Run `python -m pytest -c pytest.ini backend/tests/test_publishing_runs.py -q --timeout=60` → FAIL.
- [ ] **Step 3:** Implement. Serialize claims with a conditional `UPDATE publish_settings SET active_attempt_id=:new WHERE id=1 AND active_attempt_id IS NULL` and require `rowcount == 1`; `report_attempt` and `expire_stale_claims` clear it. A batch-level conditional update alone is not enough: two runs could claim two different batches. "One post per day" (local date): `not_due` when today has a `published` or `unknown_after_publish` attempt or a `NEEDS_CHECK` batch from today. A `failed_before_publish` today does not block a later claim. `expire_stale_claims` runs at the start of `claim_next` and when state is read.
- [ ] **Step 4:** Run → PASS.
- [ ] **Step 5:** Commit `git commit -m "Add publish claims, reports and notifications"`.

---

### Task 3: Publishing API and Gallery publish state

**Files:**
- Create: `backend/app/api/publishing.py`, `backend/app/schemas/publishing.py`
- Modify: `backend/app/api/gallery.py` and `backend/app/schemas/gallery.py` (add `publish_state` to `GalleryItem`)
- Not here: `backend/app/main.py` registration waits for Task 9. The test mounts the router on its own `FastAPI()` app (`app.include_router(publishing.router)` inside the test module).
- Create: `docs/publishing.md` (topic doc: concepts, statuses, error codes and hints, API routes); add it to `docs/INDEX.md`
- Test: `backend/tests/test_publishing_api.py`

**Interfaces:**
- Consumes: Tasks 1–2.
- Produces routes under `/api/publishing` (all JSON; `PublishingError` → HTTP 409 for state conflicts, 404 for `*_not_found`, body `{"error": {"code", "message", "hint"}}`):
  - `GET /state` → `{settings, pool: [image_id], batches: [{id, name, status, queue_position, tier, image_ids, post_url, last_error_code}], next_run: {time, batch_id}}`
  - `POST /approvals` `{image_ids, via}`; `DELETE /approvals/{image_id}`
  - `POST /batches` `{name?, image_ids?}`; `PATCH /batches/{id}` `{name?, tier_override?}`; `POST /batches/{id}/images` `{image_ids}` (append); `PUT /batches/{id}/images` `{image_ids}` (full order)
  - `POST /batches/{id}/ready`, `/draft`, `/retry`, `/resolve` `{published, post_url?}`
  - `PUT /queue` `{batch_ids}`; `PATCH /settings`
  - `POST /claims` → `Claim`; `POST /attempts/{id}/report` `{outcome, post_url?, error_code?, draft_url?}`
  - `GET /job-images/{job_id}` → `[{image_id, gallery_path, publish_state}]` (the `GeneratedImage` rows of one job, by `gallery_path`), so Discord can map delivered attachments to Gallery image IDs
  - `GET /notifications`; `POST /notifications/{attempt_id}/ack`

- [ ] **Step 1: Write the failing test**

```python
def test_conflicts_return_stable_code_and_hint(client): ...
    # POST /api/publishing/batches/{id}/ready on a 3-image batch -> 409,
    # body["error"]["code"] == "batch_too_small" and body["error"]["hint"]
```

- [ ] **Step 2:** Run `python -m pytest -c pytest.ini backend/tests/test_publishing_api.py -q --timeout=60` → FAIL.
- [ ] **Step 3:** Implement router, schemas, Gallery `publish_state` (via `publish_state_for`), and `docs/publishing.md`.
- [ ] **Step 4:** Run the test, then the full Backend suite from AGENTS.md → PASS (compare any failure with unchanged `main`).
- [ ] **Step 5:** Commit `git commit -m "Expose publishing API and Gallery publish state"`.

---

### Task 4: MCP publishing tools

**Files:**
- Create: `mcp-server/mcp_server/tools/publishing.py`
- Modify: `mcp-server/mcp_server/tool_catalog.py`, `mcp-server/mcp_server/server.py`, `docs/mcp.md` (catalog block)
- Test: `mcp-server/tests/test_publishing_tools.py`

**Interfaces:**
- Consumes: Task 3 routes.
- Produces two intent-level tools:
  - `publishing_status() -> str` (risk `read`, `GET /api/publishing/state`): returns envelope with settings, pool IDs, batches (IDs, names, statuses, counts, tier, post URL, error code + hint), next run. For each image ID includes only `prompt` and `created_at` from Gallery so an agent can group by prompt.
  - `publishing_manage(action: Literal["approve","withdraw","create_batch","append","set_images","rename","set_tier","ready","draft","retry","reorder_queue","pause","resume","resolve"], image_ids: list[int] = [], batch_id: int | None = None, batch_ids: list[int] = [], name: str | None = None, tier: str | None = None, published: bool | None = None, post_url: str | None = None) -> str` (risk `mutate`, the corresponding write routes; `approve` sends `via="mcp"`)

- [ ] **Step 1: Write the failing test**

```python
def test_publishing_tools_never_return_image_locations(fake_backend): ...
    # backend state includes gallery rows with image_path/image_url;
    # json.loads(publishing_status()) contains no key in {"image_url","local_path","image_path","thumbnail"} at any depth
```

- [ ] **Step 2:** Run with `MCP_TEST_PYTHON` per AGENTS.md: `python -m pytest -c pytest.ini mcp-server/tests/test_publishing_tools.py -q --timeout=60` → FAIL.
- [ ] **Step 3:** Implement following `tools/gallery.py` (`_get_client`, `exception_error_json`, envelope `{"ok", "tool", "data"}`); register both and add catalog entries; update the `docs/mcp.md` block.
- [ ] **Step 4:** Run the test and the full MCP suite (catalog/registration parity tests already exist) → PASS.
- [ ] **Step 5:** Commit `git commit -m "Add MCP publishing tools"`.

---

### Task 5: Computer UI (Gallery approval + Publishing page)

**Files:**
- Create: `frontend/src/api/publishing.ts`, `frontend/src/pages/Publishing.tsx`, `frontend/src/types/publishing.ts` (all publishing types, including `PublishState` and `type GalleryItemWithPublish = GalleryItem & { publish_state?: PublishState }`; `types/api.ts` is not edited)
- Modify: `frontend/src/pages/Gallery.tsx` (per-image and bulk approve/withdraw, badge for batch/published), `frontend/src/App.tsx` (route `/publishing` + nav link)
- Test: `frontend/src/pages/Publishing.test.tsx`

**Interfaces:**
- Consumes: Task 3 routes.
- Produces: page sections — Unbatched pool, Batches (draft/ready/failed/needs_check/published), Queue, Settings, Attempts/errors. Reordering images and batches uses native HTML5 drag-and-drop plus up/down buttons; no new npm dependency. Moving an image between batches calls `PUT /batches/{id}/images`. `needs_check` shows "Published (enter URL)" and "Not published, return to queue".

- [ ] **Step 1: Write the failing test**

```tsx
it("resolving needs_check as published requires a post URL", async () => {
  // state with one NEEDS_CHECK batch; click "Published"; submit disabled until URL entered;
  // then fetch called with POST /api/publishing/batches/7/resolve {published:true, post_url}
});
```

- [ ] **Step 2:** Run `npm --prefix frontend test -- Publishing` → FAIL.
- [ ] **Step 3:** Implement page, API helper, Gallery controls and route.
- [ ] **Step 4:** Run `npm --prefix frontend test` and `npm --prefix frontend run build` → PASS.
- [ ] **Step 5:** Commit `git commit -m "Add publishing page and Gallery approval"`.

---

### Task 6: Discord approval, /publish and notifications

**Files:**
- Modify: `discord-bot/bot/config.py` (`owner_user_id: int | None` from `DISCORD_OWNER_USER_ID`, `publishing_channel_id: int | None` from `DISCORD_PUBLISHING_CHANNEL_ID`; publishing is off when `owner_user_id` is unset), `discord-bot/bot/delivery.py` (attach view per attachment chunk)
- Create: `discord-bot/bot/publishing_api.py` (publishing HTTP calls; `api_client.py` is not edited), `discord-bot/bot/publishing_views.py`, and `discord-bot/bot/publishing.py` with `register_publishing(tree, guild, client, config) -> None` that adds `/publish` and starts the poller
- Not here: calling `register_publishing` from `main.py` and the README section wait for Task 9.
- Test: `discord-bot/tests/test_publishing.py`

**Interfaces:**
- Consumes: Task 3 routes. Pass the destination's age-restricted status explicitly
  to `ResultDeliveryService.deliver`. Task 9 wires both existing callers.
  Pair attachments and `outcome["urls"]` by index before chunking. If the
  lists differ in length, omit approval controls. Otherwise decode each URL relative
  to `/gallery/` and use `GET /api/publishing/job-images/{job_id}` to approve
  only paths with exactly one match. Preserve unmatched positions and attachment
  ordinals through chunking. Link-only results get no approval options. Use the
  existing delivery path when publishing is disabled.
- Produces:
  - `ApprovalView(image_ids: list[int], drafts: list[dict], owner_user_id: int)` — multi-select `選擇要核准的圖（可多選）`, select `放進哪一批` (`未分批`, `＋新批次…`, drafts as `名稱（n/min）`), buttons `✅ 核准選取`, `✅ 全部核准`; `＋新批次…` opens a name modal. On success edits the message to `✅ 已核准 #a #b → 「名稱」現在 n/min 張`.
  - `PublishStatusView` for `/publish` with `✅ 標為可發布` select (drafts meeting minimum), `⏸ 暫停發文` / resume, `🔄 重新整理`; text layout exactly as in the spec.
  - `NotificationPoller(api, channel, interval_s=60)` reads `GET /notifications`
    and sends success, failure (`🔁 重試`, `⏸ 暫停發文`), needs-check
    (`已發出（貼網址）` modal, `沒發出，退回佇列`) and skip messages.
    Join with `GET /state` for the current batch label, count, tier and queue
    position when available. Use the attempt ID and stable error code when batch
    detail is absent. Include the documented recovery hint for known failures.
    Acknowledge after send and retry only the acknowledgment for messages the
    current poller already sent.
  - Check the owner and age restriction for the command, components and modal
    submissions. When publishing is enabled, refuse image delivery to destinations
    whose age restriction cannot be verified, per the design. Validate the
    configured guild and age-restricted notification channel before polling.

- [ ] **Step 1: Write the failing tests**

```python
def test_non_owner_interaction_rejected(): ...
    # interaction.user.id != owner_user_id -> ephemeral "沒有權限", api not called
def test_approval_view_only_in_nsfw_channels(): ...
    # publishing enabled: non-NSFW rejects image delivery; NSFW chunks each get their own matched IDs
    # publishing disabled: the existing non-publishing delivery path still works
def test_notification_acked_only_after_send(): ...
    # send raises -> no ack; next poll sends and acks once
```

- [ ] **Step 2:** From `discord-bot/`, run `python -m pytest tests/test_publishing.py -q --timeout=60`
  using the selected Python 3.11 environment with the bot requirements and
  pytest-timeout installed. Expect a failure attributable to missing Task 6 behavior.
- [ ] **Step 3:** Implement. Tests construct views, `register_publishing` and the
  poller directly. Keep the external report poll and all mutations inside the
  bot's existing admission lifecycle when wired in Task 9.
- [ ] **Step 4:** Run `python -m pytest tests -q --timeout=60` from `discord-bot/`.
  Compare any failure by test ID with unchanged `main` on the same Windows setup.
- [ ] **Step 5:** Commit `git commit -m "Add Discord publishing approval, status and notifications"`.

---

### Task 7: Patreon publisher and daily schedule

**Files:**
- Create: `publisher/patreon/__init__.py`, `publisher/patreon/run.py`, `publisher/patreon/page.py`, `publisher/patreon/config.py`, `publisher/requirements.txt` (`playwright`, `httpx`), `publisher/register-task.ps1`, `publisher/README.md`
- Test: `publisher/tests/test_run.py`

**Interfaces:**
- Consumes: `POST /api/publishing/claims`, `POST /api/publishing/attempts/{id}/report`.
- Produces:
  - `config.load() -> PublisherConfig(backend_url: str, profile_dir: Path, browsers_path: Path, headless: bool, failure_dir: Path, creator_slug: str)`; launches installed Chrome with `channel="chrome"` and sets `PLAYWRIGHT_BROWSERS_PATH` from `browsers_path` (Task 0: bundled Chromium cannot sign in) from the file named by `PUBLISHER_CONFIG_FILE` (outside the repo).
  - `class PatreonPage` protocol in `page.py`: `prepare(title: str, tier: str, files: list[str]) -> None` (everything up to, not including, the publish click), `publish(publish_before: datetime) -> str` (clicks within the deadline, returns post URL). Raises `PageError(code)` with codes `login_required`, `challenge_detected`, `layout_changed`, `upload_failed`, `timeout`, `profile_in_use`, `notify_switch_on`. `prepare` exposes `draft_url`. Selectors and the step order come from the "Editor flow" in Task 0 evidence; `prepare` must turn off the switch labelled `允許會員在此文章發佈時收到通知` inside the `電郵和通知` panel, select only the batch tier, wait for `已儲存`, and raise `notify_switch_on` if the switch still reads on.
  - `run_once(api, page_factory) -> str` in `run.py`: claim → prepare →
    publish → report. Open Chrome only after receiving a valid claim and attempt ID.
    `not_due`, `paused` and `nothing_ready` exit successfully.
    Blocked claims already have a Backend record. A lost claim response ends the
    process without opening Chrome, calling report, or immediately reclaiming.
    A preparation error with a valid claim reports `failed_before_publish`
    with its code and any known draft URL. Once `publish()` starts, an
    ambiguous result reports `unknown_after_publish`. Confirm the configured
    creator slug on the editor redirect before uploading. Success requires the
    same creator and post ID on the published page. If reporting fails, leave the
    attempt for Backend reconciliation. The publish click happens at most once.
    The claim carries `publish_before`, an offset-aware ISO 8601 deadline defined
    in Task 9. Pass it to `publish(publish_before)` and enforce it at the
    actual click as well as in the runner. Treat expiry proven before entry as a
    preparation failure. Exercise the deadline in Task 7 with fake claims.
  - `register-task.ps1`: registers task `ai-drawing-patreon-publisher` to run every 15 minutes with `StartWhenAvailable`. The Backend decides whether a run is due, so changing `publish_time` in any interface needs no re-registration, a PC that slept through the time publishes on wake, and a retried batch publishes on the next tick.

- [ ] **Step 1: Write the failing tests**

```python
def test_failure_after_click_reports_unknown(): ...
    # fake page: publish() raises -> report outcome "unknown_after_publish"
def test_failure_before_click_reports_code(): ...
    # fake page: prepare() raises PageError("login_required") -> report "failed_before_publish", error_code "login_required"
```

- [ ] **Step 2:** Run `python -m pytest -c pytest.ini publisher/tests -q --timeout=60` → FAIL.
- [ ] **Step 3:** Implement against a local fake editor fixture first. Confirm the
  intended count and order, empty body, exact paid tier, saved state after the
  final edits, and the labeled notification switch off. Keep failures before
  the click on the same draft. Store optional screenshots only in the configured
  local failure directory. On Windows, bind the scheduled action to the dedicated
  profile's Windows user, absolute accepted source, venv and private config paths,
  with a single running instance. Check the registration script and settings
  offline here. Task 9 verifies logged-off execution on an isolated schedule.
- [ ] **Step 4:** Run → PASS. (The hand run against a real Backend waits for Task 9, which registers the router.)
- [ ] **Step 5:** Commit `git commit -m "Add scripted Patreon publisher and daily task"`.

---

### Task 9: Final wiring (rebased on the latest `main`)

Runs after Task 7. Task 8 runs last, after this task.

**Files:**
- Modify: `discord-bot/bot/operator_api.py` (supply the destination channel's
  age-restricted status to delivery).
- Modify: `backend/app/services/publishing.py`, `backend/app/db/models.py`,
  `backend/app/api/publishing.py`, `backend/app/schemas/publishing.py`, and
  `docs/publishing.md` for the claim deadline and settings and settlement rules.
  Extend `backend/tests/test_publishing_runs.py` for the changed business rules.
- Modify: `backend/app/main.py` (`app.include_router(publishing.router)`), `frontend/src/types/api.ts` (add optional `publish_state` to `GalleryItem`, re-exported from `types/publishing.ts`; drop the local intersection type), `discord-bot/bot/main.py` (call `register_publishing(tree, guild, client, config)` inside the client factory), `discord-bot/README.md` (the two env settings and the NSFW channel requirement), `docs/roadmap/ROADMAP.md` (Phase 10 entry), `docs/decisions/roadmap.md` (order after Phase 9), `docs/CURRENT.md`, `docs/PROGRESS.md`, `docs/roadmap/PHASE-10.md` link, `AGENTS.md#what-tests-to-keep` (Phase 10 publishing business rules), `docs/ARCHITECTURE.md` (router list)

- [ ] **Step 1:** Rebase `phase-10-patreon-publishing` on `main`; resolve conflicts keeping both sides.
- [ ] **Step 2:** Register the publishing router and update the Gallery type and
  documentation as listed above. Wire both Discord delivery callers. Register `/publish` before
  guild sync. Start a single poller after channel resolution and close it during
  the existing admission drain, before closing the shared clients. Exercise the
  bot's existing revision-bound ledger history handoff and recovery on Windows.
- [ ] **Step 3:** Before the wired candidate can publish, verify two Backend rules.
  Reject settings outside the configured image bounds and ensure claim cannot
  return a now-invalid ready batch. Give the publisher a Backend-issued click
  deadline inside the active lease and Asia/Taipei day. Check it immediately
  before the click and bound Playwright's action timeout to the remaining window.
  Hold new claims when a publish may have landed across midnight. Let the
  publisher report an optional `published_at` with offset from a verified
  Patreon timestamp, and use its Asia/Taipei date. When a published resolution
  or a success report has only a URL after a cross-day attempt, conservatively
  count the post against both possible dates.
  Release the cross-day hold when the owner confirms there was no post. Add one
  focused business test per changed rule, including expired and cross-day claims.
  Quiesce the external producer and settle its active claim before a release
  switch or recovery.
- [ ] **Step 4:** Fix or record dispositions for the deferred findings in the
  [handoff](../../tasks/p10-handoff/handoff.md). Run the applicable full Windows
  Backend, MCP, frontend, Discord and publisher suites and frontend build once on
  the final candidate. Compare failures by ID with unchanged `main`.
- [ ] **Step 5:** On the isolated Windows Backend, verify the router over its
  normal entry point, Gallery reads, MCP workflows and the Discord lifecycle.
  Use the scheduled launcher against that isolated Backend under the intended
  Windows user and logged-off mode. Rehearse Patreon with harmless placeholders and the owner's explicit approval
  for the actual account/tier. The First check's requested test tier was absent.
  Record post ID, image order, tier, the disabled notification switch, and what
  outsiders can see in the locked preview and share surface. Patreon documents
  [separate locked-post preview emails](https://support.patreon.com/hc/en-us/articles/48638197166605-How-preview-emails-work-for-your-locked-posts)
  and [post access settings](https://support.patreon.com/hc/en-us/articles/37807653033997-Setting-post-access-for-your-Patreon-audience).
  Confirm both preview surfaces before enabling real content. Account settings
  remain owner-managed.
- [ ] **Step 6:** Rehearse a supported additive database transition from a
  restored copy of the actual incumbent database. The current
  `verify_database_compatibility` in `scripts/windows-release/release_trial.py`
  rejects any schema change as `release_database_schema_changed`. Managed
  live startup skips `init_db()` and ordinary Gallery reads need the five
  publishing tables. Record the exact allowed additive schema, old row
  preservation, Gallery readback and compatible rollback. Complete feature
  integration first, then implement and verify the bounded additive release
  change in the same worktree, as CTY directed on 2026-12-10. Task 8 still
  requires approval of the exact release and verification of the migration and
  recovery. The isolated rehearsal uses a separate database and can proceed
  independently.
- [ ] **Step 7:** Commit `git commit -m "Wire publishing into Backend, bot and docs"`
  and complete the whole-branch review before proposing a release.

---

### Task 8: Release and exit runs (last)

See the [production cutover and acceptance checklist](../../tasks/p10-production-cutover/task.md) for the observed Windows binding, rehearsal, exact rollout order and remaining gates.

**Files:**
- Modify: `docs/CURRENT.md`, `docs/PROGRESS.md`, `docs/roadmap/PHASE-10.md`
- Create: `docs/tasks/p10-exit/evidence.md`

- [ ] **Step 1:** Confirm the Phase 9 release status and the coordinated release
  order. Review Task 9 migration, recovery and whole-branch review evidence.
  Carry forward the final candidate's offline suite
  results by revision. Record Windows service, Discord and Patreon rehearsal
  results separately. If the revision changed, verify the affected behavior.
- [ ] **Step 2:** Export the incumbent's live recipe changes into the candidate
  commit. Present the running and incoming revisions for owner approval, then
  follow Phase 6.5 and the rehearsed bot ledger handoff. Verify the matching
  Workbench build, the registered MCP in a fresh session, and the resynced bot
  against the accepted Backend before reopening client writes. Confirm the
  creator, paid tier, Discord owner and age-restricted channel, then enable
  the production schedule.
- [ ] **Step 3:** Verify three consecutive real Asia/Taipei daily posts, each
  approved and arranged through the supported interfaces, with zero manual
  fixes. Record revision, local date, batch and attempt IDs, post URL, count,
  order, tier and manual fixes. Restart the count after any manual fix.
- [ ] **Step 4:** Run the demo, record the owner's verdict and settle the Phase 10
  Remove field. Update docs and commit `git commit -m "Record Phase 10 publishing exit"`.
