# Phase 9 — Shared image styles

**Role.** Save one image recipe through MCP or Prompt Workbench and make it
selectable in Discord `/draw` on the next read.

**Depends on.** Phase 8 production acceptance through registered Windows MCP.
The [owner acceptance record](../PROGRESS.md#phase-8-owner-acceptance) records
the 3/3 decision and permission to start against an isolated Windows stack.
Use the Windows-local CUDA stack and [approved release intake](PHASE-6.5.md).

**Design.** The adopted [shared image styles plan](../../plans/shared-image-styles.md)
defines the product contract, the Windows First check, and the cutover and
recovery sequence. The [requirements](../../plans/shared-image-styles.req.md)
record the owner's fresh-start instruction.

## Scope

MCP and Workbench can designate a versioned image recipe as a shared style.
Workbench can create, edit, archive and restore it. Discord discovers ready
styles for each fresh `/draw` and uses the selected revision, with editable
prompts, dimensions and count for that draw. The Backend owns resource pins,
admission, per-image seed capture and canonical Gallery provenance.

## Remove

Once the replacement passes rehearsal, retire the legacy preset routes,
schema, clients and active data together, including `001`. Preserve the exact
legacy recipe and workflow bytes in a verified recovery copy. The [retirement
inventory](../../plans/shared-image-styles.md#legacy-retirement-inventory)
defines the affected paths.

## Unknowns and First check

Confirm the installed releases and API targets, same-store style visibility,
draw defaults and canonical capture, along with the live recipe, workflow and
Discord ledger handoff. After the dependency is met, hand-run the [Windows
First check](../../plans/shared-image-styles.md#windows-first-check) before
writing task specs. Record the initial manual-fix count and any blocked steps.

## Verification

Use one focused test per changed business rule uncovered by the First check.
Cover shared save and fresh discovery, one-draw edits, stale and unavailable
selection, unsharing with a missing resource, independent batch capture, and
Workbench authoring. Discord coverage is limited to shared-style selection,
confirmed rejection and override forwarding. Follow the [Windows verification
policy](../decisions/verification.md) for applicable suites and baseline failures.

**Exit.** Three consecutive real Windows runs with zero manual fixes and
canonical Gallery original retrieval. Rehearse retirement and paired recovery
before proposing the exact production candidate for approval.

The production transition uses a confirmed Phase 8 release that tracks the
exported preset files. Verify the loaded tree and live recipe, workflow and
sidecar inventories before proposing retirement. The Phase 7 incumbent has
live-only files, including `preset-001.json` and `style_001.json`. A direct
switch from Phase 7 must first account for those files in the release handoff.

**Demo.** Ask an agent to save one style through registered MCP. Open it in
Workbench and use it in Discord `/draw` with changed settings. Retrieve the
result through `/result`, edit the same style in Workbench and create a second
style there. The next `/draw` shows both styles, including the saved revision.
