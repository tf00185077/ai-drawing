# Ego Lite procedure for the claimed batch

## Verify the creator

Use one authorized task space. Read the current UI before acting and use the
current locale's labels. Never replay old references. Use only the designated
local profile, account and secure sign-in integration. At
`https://www.patreon.com/` verify the expected creator and creator controls
such as `創作` or `編輯頁面`. Stop on a different or ambiguous account.

If signed out, use the owner's private sign-in procedure. Verify the selected
account and the exact HTTPS origin `https://accounts.google.com` before any
Google secure fill in the tab or popup. Never choose the first account by
position, extract browser secrets, copy cookies, request passwords in chat
or expose filled fields. Without authorized secure fill, on rejection,
unexpected consent, CAPTCHA, 2FA, device approval or a challenge, follow the
Ego handoff procedure. Report the stop promptly and end this invocation.
Never wait on an open claim or resume a closed one.

## Build only the authorized editor

1. Complete the [duplicate and capture checks](gallery.md) first. For a new
   editor use `建立文章` or `＋ 創作` → `文章` once. Immediately verify and bind
   its numeric ID, including for an empty editor. Never open a second new-post
   route to recover a timeout.
2. Before uploading, set `受眾` → `付費瀏覽` → `付費會員`. Restrict access
   to the exact approved tier. Inspect actual checkbox states for **all**
   tiers. Require free access unselected, `銷售此文章` off, scheduling off,
   and `電郵和通知` → `允許會員在此文章發佈時收到通知` off. Recheck after closing
   each panel. Stop if access is unclear. Fill only the exact saved title.
3. Recheck the active saved capture. Choose the main media `圖片` picker
   above the title with only the **first saved file**. Wait for upload and
   save. Do not use `新增圖片` or `建立圖片庫` for any other file.
4. Insert files 2 through N individually into the paid body. Use an empty
   paragraph after the preceding image in `文章內容文字輸入欄位` below the
   title. Use the body's `插入內容` → `點選下方新增` → `圖片` **menu item**.
   Start `page.waitForFileChooser()` before the observed click and give that
   chooser just the next saved file. Use `page.setInputFiles` only on a
   uniquely identified inline field. Never use an unscoped file input,
   bulk paste, attachments, extra text, links or captions.
5. Wait for each image and check one new block at the end, earlier blocks
   unchanged and still one cover. Keep the sequence of verified source
   positions and media identities or local content signatures privately.
   For uncertain insertions inspect the saved editor and stop if ambiguous.
   Never repeat an insertion on a guess.

## Reopen and verify both previews

Wait for `已儲存` and no failed or pending uploads. Reopen that creator and
editor ID. Load lazy content. Count actual top media and body blocks
separately, ignoring UI copies and placeholders. Count repeated blocks
even when their media ID matches. Require one cover matching file 1 and
exactly N−1 separate paid body images, each position k matching source
k+1. For one file the body is empty. Verify against the per-insertion
identities and sources. If renamed or resized, compare locally decoded
images at a common resolution with unique matches. Filenames and totals
alone cannot prove order. Reject extra media, embeds, prose or attachments.

Verify title, cover and the same ordered body in the unlocked preview.
Check the locked/non-member preview separately. Require the intended lock,
no exposed protected cover, images or readable paid content. Check any
preview divider. Return to the same saved editor and confirm identity,
layout, audience, sale, notifications and scheduling again.

## Publish once

Perform the [final claim and capture check](gallery.md#verify-and-settle).
Click `發佈` once only if everything still matches. Verify a success
message and the same creator and numeric post ID in the live URL or
published list. A promotional card alone is insufficient. A spinner,
timeout or lost response after a possible click is uncertain. Never click
again, recreate or share. Settle promptly in Gallery. Preserve the task
space for handoff or unresolved outcomes.
