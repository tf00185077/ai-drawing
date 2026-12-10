# Phase 6.5 managed activation

Use the existing Windows service and the
[Phase 6.5 deployment plan](../../roadmap/PHASE-6.5.md). CTY deferred
functional tests, installation and GPU work during implementation.

## Recipe and data continuity

- Export recipes from the drained checkout to a protected revision-bound
  snapshot and an operator-readable Git patch. A temporary repository keeps
  the export out of the incumbent's Git index.
- Compare live, approved incoming and base bytes per recipe and generated
  workflow path. Preserve changes made since the recipe export when the
  approved content is unchanged. Report conflicts before changing the live
  binding. Preserve work arriving at the watcher as files in the existing
  input roots. The old process can replay observed inputs after an aborted
  drain. A full cross-process replay of filesystem events remains a separate
  verification concern.
- Back up SQLite with writers drained. Start the staged candidate held on
  a separate private loopback port, with its own copy of the database. Verify
  readiness and equivalent schema and database contents. This implementation
  admits unchanged schemas and rows. Managed live startup uses the verified
  schema without running DDL. A future migration policy can admit separately
  verified compatible changes.

## Approved bootstrap and routine activation

- Receive an ordinary-account installation probe over the fixed Git source.
  Retain the original release as the first confirmed binding. A separately
  approved `bootstrap` request must match the administrator-installed Git
  commit, tree and approval reference. It proceeds in the one-time attended
  maintenance window, with the legacy child stopped before capturing its
  mutable checkout or using its SQLite binding for the candidate.
- Routine activation requires a live admission gate and matching export ID.
  Check managed drain, persisted queue status and local ComfyUI idle state.
  Keep the old child online with admission held during candidate data
  validation, then verify it relinquishes the production listener before
  starting the candidate.
- Record the pending trial separately from the confirmed binding. Verify
  startup, listener and release receipt, Gallery reads and recipe reads before
  confirming the new boot target and opening admission. Recover the confirmed
  binding on reboot. A failed trial restores the predecessor binding and
  keeps the verified backup. If an open command may have admitted work,
  require a fresh closed and drained receipt before rolling back a confirmed
  candidate.
- Expose `-Current` and per-request results. An interrupted status update
  recovers from the protected confirmed request ID.

## Verification

Business coverage is authored for export and handoff, checked SQLite copies,
request validation, immutable executable source and confirmed-versus-pending
journal recovery. Python 3.11 parsed all 18 changed or new Python source and
test files, the PowerShell parser accepted both entrypoints, and whitespace
checks passed. Static review addressed Windows workflow line endings, omitted
exported recipes, durable trainer idle checks, restoration status, and
isolation of protected inbox write failures from the healthy incumbent.

Installation, service-account Git and ACL checks, functional tests, live
release switching, and GPU acceptance were deferred during implementation.
See the [Phase 6.5 owner acceptance record](../../PROGRESS.md#phase-65-owner-acceptance)
for the subsequent Windows checks.
