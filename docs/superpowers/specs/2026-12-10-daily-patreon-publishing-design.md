# Daily Patreon publishing: design

Status: draft for owner approval, 2026-12-10.

## Intent

The owner runs an 18+ Patreon of generated images. They want one post published
every day, made only of images, locked behind a paid tier, without being at the
computer. Images are generated today from Discord `/draw`, Prompt Workbench and
MCP, and all of them land in the Backend Gallery on the Windows host.

Two facts shape the design:

- Patreon has no public API for creating posts. The v2 API reads campaigns,
  members, tiers and posts only. Publishing must drive the Patreon web page.
- LLM agents refuse to look at explicit images. No step of this flow may need an
  agent to see an image. Agents work with Gallery IDs, prompts and text only.

## Goals

- One Patreon post per day, published by a script on the Windows host, with no
  manual step on a normal day.
- Every post contains only images (no body text), at least 10 of them, in the
  order the owner chose, and is visible only to a paid tier.
- The owner approves images one by one and decides which images form each post.
  Posts can be edited until they start publishing.
- The owner controls everything from the computer (primary), Discord and MCP. All
  three operate on the same Backend state.
- A failure stops safely, is visible in every interface and is announced to the
  owner. Nothing is ever published twice or published unapproved.

## Non-goals

- No body text, captions or AI-written descriptions.
- No other platforms in this phase (X, Bluesky, Fanbox, Pixiv).
- No cloud storage or sync. The script runs on the machine that owns the Gallery.
- No automatic image content classifier in this phase. Owner approval is the gate.
  A local tagger can be added later as a second check.
- No use of Patreon's private web API by direct HTTP calls.

## Anti-goals (failure even if it works)

- An image the owner did not approve appears on Patreon.
- A batch is published twice after a crash or timeout.
- Explicit content appears anywhere publicly visible (public post preview, page
  cover).
- An agent is given image bytes or thumbnails by any publishing tool.
- Patreon or Discord credentials are stored in the repo, logs or MCP output.

## Constraints

- Windows RTX 4070 Ti host runs Backend, MCP, ComfyUI and the publisher.
- Job state and provenance live in the Backend; interfaces hold no state.
- Stable error codes and recovery hints, as for other Backend operations.
- Backend changes reach the running service through approved Windows releases
  (Phase 6.5).
- Patreon's 18+ flag is a creator-page setting. The owner sets it once by hand.
  The script does not change account or page settings.
- The Discord bot is outside the current active scope. This phase brings the
  approval and queue commands into scope.

## Approaches considered

1. **Read the Gallery directly; approve from every interface (chosen).** The
   queue is Backend state over existing Gallery records. Discord gets approve
   buttons, the computer gets a full editing page, MCP gets ID-based tools. A
   scheduled Playwright script on the same host publishes. Keeps provenance, adds
   no account that could be closed for adult content, and works away from home
   because generation and publishing both run at home.
2. **Cloud sync folder (rejected).** Approved images synced to e.g. Google Drive;
   the owner curates by moving files on the phone. Duplicates storage, detaches
   posts from Gallery records, and adds a cloud account whose content policy
   explicit images may violate.
3. **No approval, classifier only (rejected).** Fully automatic; one missed image
   can cost the Patreon account. Kept as a possible second check later.

The owner chose approach 1, with individual approval and owner-controlled batches.

## Design

### Concepts

- **Approval.** A Gallery image (`GeneratedImage`) marked approved for publishing.
  Approved images with no batch are in the *unbatched pool*.
- **Batch.** One future Patreon post: a name, an ordered list of approved images,
  an optional tier override and a status.
- **Queue.** The ordered list of `ready` batches. The publisher takes the first.
- **Publish attempt.** One run of the publisher against one batch, with its
  outcome.

### Batch rules

- An image is in at most one batch. Only approved images can be added.
- Withdrawing approval of an image removes it from its batch.
- Members are ordered; the order is the order in the post.
- Statuses: `draft` → `ready` → `publishing` → `published`, plus `failed` and
  `needs_check`.
- `ready` requires at least 10 images (configurable minimum) and no more than the
  Patreon per-post limit found in the First check.
- `draft` and `ready` batches are fully editable: add, remove, reorder, move images
  between batches, rename, change tier. A `ready` batch that drops below the
  minimum returns to `draft`.
- `publishing` and `published` batches are locked. A published batch keeps its
  post URL and time; its images cannot be unapproved or reused.
- Title: the batch name, or the publish date (`YYYY-MM-DD`) when unnamed.
- Tier: the batch override, else the default tier in settings.

### Publishing safety

- The publisher claims the first `ready` batch atomically; the claim moves it to
  `publishing` and records an attempt. Two runs can never claim the same batch.
- A failure **before** the final publish click returns the batch to the front of
  the queue as `failed` with an error code; the owner can retry or edit it.
- A failure **after** the publish click, or a lost result (crash, timeout), sets
  `needs_check`. It is never retried automatically. The owner checks Patreon and
  marks it `published` (with URL) or returns it to the queue. This follows the
  project rule of checking a job before resubmitting after a timeout.
- Login expiry, 2FA, CAPTCHA or an unknown page layout stop the run with a
  distinct error code. The script never tries to solve them.
- If no batch is `ready`, the day is skipped and the owner is told.
- Settings: daily publish time, default tier, minimum images, paused flag.
  Pausing stops future runs; it does not interrupt a run in progress.

### Interfaces

All three call the same Backend API.

- **Computer (primary).** The Gallery page gets approve/unapprove per image and in
  bulk. A new publishing page shows the unbatched pool, batches and the queue:
  create, rename, drag to reorder images and batches, move images between
  batches, set tier, mark ready, view attempts and errors, retry, resolve
  `needs_check`, pause, and edit settings.
- **Discord.** Approval happens on the message that already delivers the images;
  everything else is text. Reordering and moving images between batches stay on
  the computer. Details and sketches are in [Discord interface](#discord-interface).
- **MCP.** Intent-level tools over IDs: list queue and batches, approve or withdraw
  images, create and edit batches, mark ready, pause or resume. Results contain
  IDs, prompts, counts and statuses, never image data. `tool_catalog.py`, server
  registration and `docs/mcp.md` stay aligned.

### Discord interface

Approved by the owner on 2026-12-10. Discord allows at most 10 attachments and
5 component rows per message, so selection uses select menus, not one button per
image. Labels below are the owner's language (Traditional Chinese).

**1. Result messages.** Both `/result` and automatic delivery add components
under the existing image attachments:

```
[圖1] [圖2]
[圖3] [圖4]                      existing attachments
job 3f2a…  ·  Gallery #3964–#3967

[ 選擇要核准的圖（可多選）     ▼ ]  options: 圖1 #3964 … ; approved ones marked ✅
[ 放進哪一批                   ▼ ]  options: 未分批 / ＋新批次… / Hana 泳裝（7/10）…
[ ✅ 核准選取 ]  [ ✅ 全部核准 ]
```

- After approval the message is edited to confirm, e.g.
  `✅ 已核准 #3964 #3966 → 「Hana 泳裝」現在 9/10 張`.
- `＋新批次…` opens a modal asking for the batch name.
- Images generated outside Discord are approved on the computer or through MCP.

**2. `/publish` status.** Text only; images are never re-posted.

```
📅 下一篇：明天 20:00「Hana 泳裝」12 張 → Tier: Gold
佇列（可發布）  1. Hana 泳裝 12 張 Gold   2. Miko 浴衣 10 張 Gold
草稿            · Rin 夜景 6/10
未分批已核准：4 張
[ ✅ 標為可發布 ▼ ]  [ ⏸ 暫停發文 ]  [ 🔄 重新整理 ]
```

- `標為可發布` lists only drafts that meet the minimum.
- Reordering and moving images point the owner to the computer.

**3. Notifications** sent by the bot after each run:

- Success: batch name, count, tier and post URL.
- Failure before publish: batch name, error code, recovery hint, its new queue
  position; buttons `🔁 重試` and `⏸ 暫停發文`.
- `needs_check`: explains the result is unknown and will not be retried; buttons
  `已發出（貼網址）` (modal for the URL) and `沒發出，退回佇列`.
- No ready batch: a note that today is skipped.

**Preconditions.**

- Every publishing component and command is restricted to the owner's Discord
  account; others get a "no permission" reply.
- Image delivery and publishing messages go only to an age-restricted (NSFW)
  channel, as Discord requires for explicit images. The owner sets this on the
  channel before the phase starts.

### Publisher

- A script on the Windows host started by Windows Task Scheduler every 15
  minutes, with "run as soon as possible after a missed start". The Backend
  decides whether a run is due (after today's publish time, nothing published
  today), so a changed publish time needs no re-registration and a sleeping PC
  publishes on wake. A missed day is not made up by posting twice.
- Uses Playwright with a dedicated, persistent browser profile in which the owner
  logged in to Patreon by hand. No password is stored or typed by the script.
- Flow: claim batch → read the original files from the Gallery by path → open the
  new-post page → choose image post → upload images in order → set title → set
  access to the tier → publish → read back the post URL → report to the Backend.
- Fully scripted. No LLM, no screenshots sent anywhere. Failure screenshots, if
  kept, stay in a local folder outside the Gallery.

### Data (indicative; the builder decides exact shape)

- `publish_approvals`: image id (unique), approved at, approved via.
- `publish_batches`: id, name, status, queue position, tier override, post URL,
  published at, last error code, timestamps.
- `publish_batch_members`: batch id, image id (unique), position.
- `publish_attempts`: batch id, started, finished, outcome, error code.
- `publish_settings`: single row with time, default tier, minimum, paused.

## Unknowns, riskiest first

1. Whether a Playwright run with a saved profile can publish an image post with
   10+ images and tier access reliably, and how long the Patreon login stays
   valid without manual login.
2. Patreon's per-post image limit and file size limit; whether originals must be
   converted (e.g. PNG to JPEG).
3. What a locked post shows to non-patrons (title only, blurred preview?), so no
   explicit content is public.
4. Patreon's current rules on AI-generated adult content and on automated posting.
   The owner confirms these before the phase starts.

## Proposed phase fields

- **Role.** Publishing. **Depends on.** Phase 7 Windows-local stack.
- **First check.** By hand on the Windows host: a throwaway Playwright script
  publishes one 10-image, tier-locked post from Gallery files with the saved
  profile; record the limits from Unknowns 1–3 and every manual step.
- **Exit.** 3 consecutive real daily posts, each from a batch approved and
  arranged through the interfaces, with zero manual fixes.
- **Demo.** The owner approves images from Discord on the phone, arranges the
  batch on the computer, and the next day's post appears on Patreon with the
  right images, order and tier; its URL shows in the queue page and Discord.
- **Remove.** To be decided with the owner when the phase is planned.

## Calls made in writing (owner may override)

- Only the owner's Discord account can approve, batch or pause. Other guild
  members allowed to use `/draw` see no publishing controls.
- A batch becomes `ready` only when the owner marks it, not automatically on
  reaching 10 images, so a half-arranged batch is never published.
- Publish time uses the host's local time zone (Asia/Taipei).
- An image in a published batch cannot be published again.

## Left to the builder

Exact tables and API routes, the MCP tool split, the
publisher's location in the repo, retry of transient upload errors before the
publish click, and the notification path from Backend or publisher to Discord.
