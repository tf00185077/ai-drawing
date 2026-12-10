# Phase 9 — Shared image recipe, draw and authoring

The [Windows First check](../p9-00-first-check/evidence.md) verified the
same-store discovery gap. The [adopted plan](../../../plans/shared-image-styles.md)
specifies the shared API, branch-specific error semantics and coordinated
retirement. Run developer checks on Windows against scratch data.

- [x] Save opt-in state through MCP and Workbench. Verify a newly saved style
  appears in a fresh ready catalog with its original pins. Verify a missing
  resource cannot prevent cancellation of sharing.
- [x] Draw the selected shared revision with temporary prompt, size and count
  edits. Verify pre-admission failures and that the saved revision stays
  fixed. Verify one public ID and distinct child seeds and original captures
  for an independent two-image draw.
- [x] Verify Workbench creates and edits shared image recipes using the usual
  editor and preserves character fragments and resource pins.
- [x] Make a verified recovery copy, retire legacy data and code in the
  candidate, and restore pre-field and shared recipes in scratch storage.
- [ ] Rehearse and verify the paired service cutover and recovery when the
  operator can approve the exact release. Run native Discord acceptance in
  an authorized test channel.

Run the focused Backend recipe and queue suites, MCP recipe checks, Workbench
tests and build, and Discord shared-style checks. Full phase acceptance uses
the three real Windows runs in [Phase 9](../../roadmap/PHASE-9.md#verification).
See [rehearsal evidence](evidence.md) for the completed checks.
