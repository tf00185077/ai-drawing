# Phase 10 — Daily Patreon publishing

**Role.** Publish one owner-approved, owner-arranged, tier-locked image post to
Patreon per eligible run from the Windows host, controlled from the computer,
Discord and MCP. Under the [Phase 6.6 scheduling decision](../superpowers/specs/2026-12-17-unified-windows-release-design.md#patreon-scheduling-and-outcomes),
Codex defaults to one daily run when enabled. Additional same-day runs can
publish further ready batches. The installed workflow is documented separately
in [publishing](../publishing.md#daily-gallery-run-on-windows).

**Depends on.** The Phase 7 Windows-local stack and Backend Gallery. Runs in
parallel with Phase 9 acceptance; it edits Phase 9's files only in a final
wiring task after rebasing on `main`.

**Design.** [Daily Patreon publishing design](../superpowers/specs/2026-12-10-daily-patreon-publishing-design.md)
and [implementation plan](../superpowers/plans/2026-12-10-daily-patreon-publishing.md).
Owner direction: [request](../requests/2026-12-10-phase-10-patreon-publishing.md).

## Scope

The Backend owns image approvals, batches (one batch is one post), the queue,
publish attempts and notifications. The computer UI, Discord and MCP are clients
of that state. A [local Codex automation](../publishing.md) starts at 09:00
Asia/Taipei. It uses the Patreon and Ego Lite skills to claim one ready batch,
create and verify the post, publish it and report the outcome in the same run.
Only the first image goes above the title. The remaining images appear in order
in the paid body. Keep image comparisons local and image data out of model input.

## Remove

Pending the owner's decision.

## Unknowns, riskiest first

1. How long the saved Patreon login lasts in the Ego Lite session, and
   whether Patreon challenges repeated automated sessions.
2. The real per-post image limit above 60.
3. Patreon UI changes that affect inline uploads and verification.

## First check

[p10-00 evidence](../tasks/p10-00-first-check/evidence.md): a scripted Chrome
session with the dedicated profile published a 10-image post locked to a paid
tier; 60 images uploaded to one draft; the owner confirmed the post is locked for
non-patrons.

## Verification

One test per business rule, per the plan: approval and batch rules, exclusive
daily claims, failure before and after the publish click, needs-check
resolution, skip notifications, MCP results without image locations, Discord
owner-only and NSFW-only controls, notifications acknowledged only after send,
and the publisher's before/after-click reporting. No schema, migration, parity
or harness tests.

## Exit

Three consecutive real daily posts, each from a batch approved and arranged
through the interfaces, with zero manual fixes.

## Demo

The owner approves images from Discord on the phone, arranges the batch on the
computer, and the next day's post appears on Patreon with the right images,
order and tier; its URL shows on the publishing page and in Discord.
