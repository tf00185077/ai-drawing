# Phase 10 Windows candidate verification

Verified on 2026-12-10, Windows with Python 3.11.7 and SQLite 3.43.1.

> This record covers the former scripted publisher. The [Patreon skill](../../../publisher/codex/patreon-publish/SKILL.md)
> and [Gallery reference](../../../publisher/codex/patreon-publish/references/gallery.md)
> supersede its scheduling and media checks.

## Offline comparisons

| Check | Integrated candidate result |
|---|---|
| Backend | 771 passed, 1 skipped, 83 failed. The exact failure IDs match unchanged Windows `313c18d`. |
| MCP | 348 passed, 2 skipped. |
| Workbench | 35 tests passed. TypeScript check and production build passed. |
| Discord | 37 passed with native Windows permissions. |
| Publisher | 39 passed on `a8a08ad` against local fixtures, including Chrome editor checks. |
| Windows release launcher | 30 passed on `724114f` with native Windows permissions. |

The complete Backend, MCP, Workbench and Discord runs preceded the final
review corrections. Focused correction results are recorded below.

## Running isolated Backend and artifact retrieval

The [integrated wiring](../../superpowers/plans/2026-12-10-daily-patreon-publishing.md#task-9-final-wiring-rebased-on-the-latest-main)
ran as a native Uvicorn child bound to Windows loopback. It read ten synthetic
Gallery images and returned the original PNG bytes. The publishing routes placed
the images into a draft, claimed them in order with a Taipei deadline, rejected
an attempt ID mismatch and recovered the exact uncertain attempt. Workbench
attempt history survived notification acknowledgment. The registered MCP status
tool read the same batch over HTTP and omitted image paths.

## SQLite migration and predecessor recovery

Rehearsed `phase10-publishing-v1` on `6c4017d` with data created by the
`313c18d` predecessor. Both application trees came from Git. A protected
before snapshot and a separate expected database matched the candidate's
private trial using the launcher's exact schema and row comparison. Applying
the named migration to the separate isolated database preserved 22 existing
tables and two synthetic rows, and added five publishing tables and five indexes.

Managed candidate startup held admission and returned health, Gallery and recipe
listings. After an isolated open, the original PNG SHA-256 was
`e5cf79b95cd479128d2090938471d540929de4464fe75514c716ecedfcab9bbb`.
The candidate recorded an approval and draft batch. The predecessor then served
from the same migrated SQLite database and returned the same PNG and saved
recipe. The recovered binding preserved the new publishing rows. Reapplying
the named migration left the schema and rows unchanged.

## Final review corrections

`8b10237` requires the exact attempt ID for recovery. Conditional Workbench
writes preserve newer batch members and edit only the settings the owner
changed. Notification polling expires lost claims. Discord replays their
recorded owner settlement, and confirmed links must match the known draft.
During a managed drain, the active publisher can report while new claims
stay fenced. The click guard compares the approved media and cover, exact
title, empty body, audience and notification state against the current draft.

Focused checks after review passed. Backend 71, MCP 5, Workbench 3, Discord 23
and publisher 39. TypeScript and the Workbench production build passed.

The same `8b10237` revision passed native Windows HTTP drain rehearsal.
A held candidate denied claims and reports. After opening, it claimed ten
synthetic images. During close, a new claim returned 503 and a report for
an unrelated ID returned 409. The active attempt's report returned 200.
The Backend then drained, denied a repeated report, and retained exactly one
finished attempt in a healthy scratch database with the claim cleared.

## Deployment and external acceptance

The normal `AIDrawingBackend` service was running. The standard Windows release
`-Current` query returned `not_found`, so confirm or establish the protected
launcher binding before proposing production activation. The database rehearsal
used synthetic data. The exact production revision, the authorized Patreon
tier, the signed-in profile, the live editor and logged-off scheduler rehearsal,
and three consecutive real daily posts remain part of the phase exit.
