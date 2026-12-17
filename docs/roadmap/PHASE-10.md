# Phase 10 — Daily Patreon publishing

**Role.** Publish one owner-approved, owner-arranged, tier-locked image post to
Patreon per eligible run from the Windows host, controlled from the computer,
Discord and MCP. Codex alone sets the schedule. A later run on the same day
can take the next eligible batch.

**Depends on.** The Phase 7 Windows-local stack and Backend Gallery. Runs in
parallel with Phase 9 acceptance; it edits Phase 9's files only in a final
wiring task after rebasing on `main`.

**Design.** [Daily Patreon publishing design](../superpowers/specs/2026-12-10-daily-patreon-publishing-design.md)
and [implementation plan](../superpowers/plans/2026-12-10-daily-patreon-publishing.md).
Owner direction: [request](../requests/2026-12-10-phase-10-patreon-publishing.md).

## Scope

The Backend owns image approvals, batches (one batch is one post), the queue,
publish attempts and notifications. The computer UI, Discord and MCP are clients
of that state. The [Patreon skill](../../publisher/codex/patreon-publish/SKILL.md)
and its [Gallery reference](../../publisher/codex/patreon-publish/references/gallery.md)
define how Codex publishes and reports the result in a single run.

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

Keep one test per business rule. Cover approvals and batches, exclusive
claims, same-day runs after success, failure or a skip, reporting before
and after the publish click, and resolution of uncertain outcomes. Cover
MCP results without image locations, owner-only Discord controls in
age-restricted channels, a separate record for each skipped submission
and notification acknowledgment by attempt after delivery. Exclude schema,
migration, parity and harness tests.

## Exit

Three consecutive real daily posts, each from a batch approved and arranged
through the interfaces, with zero manual fixes. This measures reliability
across days. Additional eligible runs can proceed on the same day.

## Demo

The owner approves images from Discord on the phone, arranges the batch on the
computer and sees the next post's link on the publishing page and in Discord.
Use the recorded batch, upload order and tier for the demo.
