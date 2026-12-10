# Phase 8 — Civitai-to-template skill

> For implementation, use superpowers:subagent-driven-development or
> superpowers:executing-plans once the First check supports the task specs.

**Role and goal.** Agent workflow. The owner says one sentence about a Civitai
page; the agent acquires the missing resources, reproduces the source image,
adapts it to the owner's character and saves a reusable template.

**Design and plan.**
[Design](../superpowers/specs/2026-12-10-civitai-template-skill-design.md) and
[implementation plan](../superpowers/plans/2026-12-10-civitai-template-skill.md).

**Depends on.** The Phase 7 Windows-local stack and the committed baseline.

**Status.** The implementation is on `main`. The
[First check](../tasks/p8-00-first-check/evidence.md) is recorded on an isolated
Windows candidate. It includes three original readbacks, owner visual verdicts
and one manual retrieval fallback. CTY confirmed formal acceptance at 3/3.
See the [owner acceptance record](../PROGRESS.md#phase-8-owner-acceptance) for
the local release status.

## Scope

See the design's [Changes](../superpowers/specs/2026-12-10-civitai-template-skill-design.md#changes)
and [owner decisions](../superpowers/specs/2026-12-10-civitai-template-skill-design.md#owner-decisions-after-review-2026-12-10).
Supported families only count toward the exit; path B (unsupported families)
stays in the skill and ends at an owner-accepted `custom_workflow` image.

## Verification

Exit: three consecutive real Windows runs through MCP with zero manual fixes.
Tests: one per new business rule (generation data passthrough, family check
before download, draft generation recording, save, keep/replace survival). No
tests for schemas, docs or skill text.
