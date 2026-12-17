# p10-00 First check: scripted Patreon image post

curated_on: 2026-12-10

> Historical trial. The [Patreon skill](../../../publisher/codex/patreon-publish/SKILL.md)
> and [Gallery reference](../../../publisher/codex/patreon-publish/references/gallery.md)
> supersede the browser and editor steps recorded here.

Hand run of the riskiest part of [Phase 10](../../roadmap/PHASE-10.md) before task
specs: can a scripted browser on the Windows host publish a 10-image, tier-locked
image post with a saved login? Throwaway probe scripts ran from the session
scratchpad; nothing here is product code.

## Owner confirmations

- Patreon's current rules on AI-generated adult content and automated posting:
  the owner reviewed them and confirmed the plan is allowed (2026-12-10).
- The creator page is 18+. A logged-out visitor gets an age interstitial on the
  creator page and on posts.
- After the test post was published, the owner opened it logged out and
  confirmed it shows as a locked post to non-patrons.

## Environment

| Item | Value |
|---|---|
| Folder | `C:\ai-drawing-publisher` (outside the repo, outside `%APPDATA%`/`%LOCALAPPDATA%`) |
| Python | `venv\` from the uv-managed CPython 3.11, with `playwright` and `httpx` |
| Browsers | `PLAYWRIGHT_BROWSERS_PATH=C:\ai-drawing-publisher\browsers` |
| Profile | `chrome-profile\`, used with the installed Google Chrome (`channel="chrome"`) |
| Re-login | open installed Chrome normally with `--user-data-dir=C:\ai-drawing-publisher\chrome-profile` |

Findings:

- Playwright's bundled Chromium could not sign in to Patreon. Signing in in the
  installed Chrome, opened normally on the dedicated profile, worked. The
  publisher must use `channel="chrome"` with that profile.
- The automated Chrome session kept the login and met no challenge during the
  check. No detection workaround was used or is planned.
- Only one Chrome process can use the profile. The owner must close a manual
  login window before the publisher runs.

## Editor flow (Patreon UI in Traditional Chinese)

1. `https://www.patreon.com/posts/new` redirects to `/<creator>/posts/<id>/edit`
   and **creates a draft on every visit**.
2. Click button `圖片`, then set files on `input[type=file][accept*='image']`
   (accepts multiple). The first image becomes the cover; the rest show as
   thumbnails with buttons named `關閉媒體按鈕`.
3. Fill textbox `標題`. `發佈` stays disabled until a title and content exist.
4. Click radio `付費瀏覽` (needs `force=True`). The section `付費會員` then shows
   a tier multi-select opened by button `所有會員等級`; each tier is a checkbox
   row with its name and price.
5. Button `電郵和通知` opens a panel with the switch
   `允許會員在此文章發佈時收到通知` (on by default) and email options.
6. Wait for the status text `已儲存`. Closing while it shows `正在儲存` loses the
   title and audience.
7. Click `發佈`. No confirmation dialog. The URL becomes
   `/<creator>/posts/<slug>-<id>?pr=true` and a share dialog
   `你的文章已經發佈並可供分享！` appears; its promo card uses the first image.

Selectors depend on the account's UI language; a language change breaks them
with `layout_changed`.

## Limits

| Check | Result |
|---|---|
| PNG upload | 512×512 PNGs upload and publish |
| Images per post | 60 uploaded to one draft without error; the true limit was not reached. `max_images` = 60 |
| Tiers | One published tier, `TOP` ($1/month, 0 members). The owner's `Test` tier did not appear; the test used `TOP` with owner approval |

## Test publish

Owner-approved: title `Test`, 10 solid-colour placeholder PNGs (not owner work),
paid, tier `TOP`. Published successfully. A second draft with 60 placeholders
was left unpublished.

Defect found: the probe's notification step used the first `switch` on the page,
which is not the notification switch, so notifications stayed on. `TOP` has no
members, so nobody was notified. The publisher must find the switch by its label
inside the `電郵和通知` panel and refuse to publish unless it reads off.

## Manual fixes (baseline)

| # | Step | Manual action |
|---|---|---|
| 1 | Login | Bundled Chromium refused sign-in; owner signed in through installed Chrome (one-time setup) |
| 2 | Launch | Owner closed the login window that held the profile |
| 3 | Tier | `Test` tier missing; owner chose `TOP` |
| 4 | Verify | Owner checked the logged-out view of the locked post |

Baseline: 4 manual actions, all one-time setup or verification. The publish
itself needed none.

## Plan changes from this check

- Publisher: installed Chrome via `channel="chrome"` and the dedicated profile;
  new error code `profile_in_use` when the profile is locked.
- Publisher: verify the notification switch by label before `發佈`.
- Publisher: a run creates one draft; a failure before `發佈` leaves that draft
  behind, and the attempt records its edit URL so the owner can delete it.
- `max_images` default 60.
- Owner cleanup: the published `Test` post and the 60-image draft remain on
  Patreon for the owner to delete.
