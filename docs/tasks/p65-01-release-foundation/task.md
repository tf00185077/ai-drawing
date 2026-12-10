# Phase 6.5 release foundation implementation plan

> Use Superpowers subagent-driven development. CTY deferred all functional
> and GPU tests for this session. Author focused coverage where needed and use
> static source checks only. Leave the production service running.

**Goal.** Add the trusted release admission and staging boundaries for the
existing Windows Backend service.

**Architecture.** The production launcher and the ordinary operator exchange
strict, request-bound JSON through protected NTFS paths. The managed Backend
exposes a private file-based admission gate and keeps accepted work draining
when new work is blocked.

**Stack.** Python 3.11, FastAPI, PowerShell, Git, NTFS and the existing WinSW
registration.

**Spec.** [Phase 6.5](../../roadmap/PHASE-6.5.md) and the
[direct First check](../p65-00-windows-first-check/evidence.md).

## 1. Backend admission and hold

- [x] Extend `backend/app/maintenance.py` and `backend/app/main.py`. Preserve
  the startup-only `closed` mode and ordinary development startup. Use pure
  ASGI admission tracking across the response and its background work.
- [x] For managed children, require `AI_DRAWING_RELEASE_CONTROL_DIR`,
  `AI_DRAWING_RELEASE_ID` and `AI_DRAWING_RELEASE_START_HELD`. Keep managed
  `.env` loading disabled in `backend/app/config.py`.
- [x] Poll `control.json` for `schema_version: 1`, `command_id` and `action`
  (`close` or `open`). Atomically publish `status.json` with `schema_version`,
  `command_id`, `pid`, `release`, `ready`, `admission_closed` and `drained`.
  The directory is unique to one child. Allow explicit health and Gallery
  readiness reads when closed. Pause autonomous file and history watchers,
  drain the generation and training workers, and count durable download,
  registration and batch work. Held startup delays ownership reconciliation
  and producers until open. Report uncertainty as undrained.
- [x] Add focused business tests for admission closing before enqueue and
  for resuming the incumbent's observed watcher inputs.
  Preserve the prior Backends' existing test scope.

## 2. Operator requests, staging and checked status

- [x] Put release request parsing, staging and ledger support in
  `scripts/windows-release/release_store.py`. Accept revision-bound JSON with
  `schema_version`, `request_id`, `action`, `expected`, `commit`, `tree`,
  `approval_ref` and `export_id` as relevant to the action. The actions are
  `probe`, `release` and `export-recipes`. Supported migration IDs are reserved
  for a later reviewed registry. The installation probe uses the incumbent
  commit and tree, and returns its verification through the normal status
  directory without changing the binding.
- [x] Use `<root>/inbox`, `<root>/source.git`, `<root>/status`, `<root>/private`
  and `<root>/releases`. Receive `refs/releases/<commit>` only from the fixed
  local source with a trusted Git executable. Verify exact commit and tree,
  refuse symlinks, gitlinks and tracked `.env`, and materialize a detached
  checkout in the protected release root. Protect request status from inode
  substitution and record a repeated ID as the existing result without a
  second fetch or activation.
- [x] Bring the installed `service_runtime.py` into source, preserve the
  ComfyUI role, and connect the protected release queue to the Backend role.
  Keep the current production binding as the initial confirmed release.
- [x] Add focused business tests for stale or repeated approvals and exact
  Git object checks. Record the Windows test command in `AGENTS.md`.

## 3. Installation and handoff boundary

- [x] Implement `Install-WindowsRelease.ps1` and `Submit-WindowsRelease.ps1`
  over the existing service registration and direct local Git source. Grant
  the service SID and ordinary operator the distinct planned rights. The
  installer must keep the incumbent available and record the installation
  probe before enabling new bindings. The installed legacy incumbent needs
  an exact approved admission-capable bootstrap release before routine
  switches can drain it. Preserve the original service runtime for recovery.
- The [managed activation task](../p65-02-managed-activation/task.md) continues
  the foundation with revision-bound export and rebase, copied-DB validation,
  the pending journal, child startup and recovery.

## Verification

Python 3.11 syntax parsing covered 11 source and test files. PowerShell
parsed both scripts, and whitespace checks passed. Static review prompted
bounded watcher shutdown, preservation of the incumbent's watcher backlog
on reopen, Windows Job Object ownership for staging Git, and an administrator-
protected NTFS bootstrap package. At this stage, functional tests were
deferred and the production service ran the accepted Phase 6 release.

Effective ACL, Git access, drain behavior, generation and boot recovery
were left to Windows verification of the managed activation path. See the
[Phase 6.5 owner acceptance record](../../PROGRESS.md#phase-65-owner-acceptance).
