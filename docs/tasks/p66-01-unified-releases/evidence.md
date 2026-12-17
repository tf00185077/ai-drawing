# Unified releases · Windows implementation review

2026-12-17 · [Plan](../../superpowers/plans/2026-12-17-unified-windows-releases.md)
· [Operator procedure](../../unified-releases.md)
· [Acceptance criteria](../../roadmap/PHASE-6.6.md#verification-and-exit)

## Offline checks

Base `042fd3d`, implementation through `b9b38fe`. The Windows suites used
Python 3.11, temporary roots and separate client environments.

| Suite | Result |
|---|---|
| Windows release | 69 passed |
| Backend | 933 passed, 1 skipped, 82 failed |
| MCP | 372 passed, 2 skipped |
| Discord | 93 passed |
| Frontend | 98 passed in 11 files, TypeScript check and Vite production build passed |

All 82 failing Backend test IDs occurred on both unchanged baseline runs.
The first export had Unicode extraction warnings. The complete ZIP rerun
had one additional concurrent download test failure absent from the branch.
Windows filesystem and subprocess failures remain. The suite is not green.
The launcher, MCP and Discord checks used separate scratch data with the
required Windows permissions. The administrator installer was parsed but
never applied.

## Integration and review

- Verified local Git staging, offline locked installs, the Windows child
  process tree and the matching build seal. On `7a0bf03` the build took
  58.69 seconds and the second verification 3.04 seconds. Compared the
  production Skill copies with the verified export.
- Launched a real held Uvicorn process with a scratch SQLite database and
  loopback proxy on temporary ports. Checked the process ID, Gallery page
  and test asset, stale request refusal and effective admission. Executed
  the production JavaScript in jsdom. Rehearsed an unavailable Bot, partial
  opening and subsequent expansion through the coordinator with redirected
  test ports and a temporary control channel. Journal recovery and stale
  approvals were exercised separately by the launcher suite.
- Ran a separate local stdio client against a mock Backend. Observed the
  initialized transport name and heartbeat. Tested simulated Discord
  readiness and ledger handoff, including uncertain sends and channel changes.
- Independent reviews led to fixes for recovery checkout preservation,
  stale checks, worker preparation and admission, task binding and folder
  access, operator credential handling, busy direct effects, build lifetimes
  and client export selection. The whole-branch review identified two
  additional interactions. Expanding a subset now retains busy workers.
  Rechecking a rebooted drain can settle known interrupted local records
  after ownership and GPU checks. Registration alone accepts `interrupted`
  as terminal in the unified runtime. The reviewer rechecked both fixes.

## Still pending

No production switch, privileged installation, operator ACL rehearsal,
production browser, registered Codex session, scheduled execution, live
Discord login, Patreon action, GPU generation, generated-original retrieval
or reboot was performed. Keep the task paused. Uncertain work and active
training or series slots remain held. Three owner-approved releases and
the separate recovery and reboot demonstrations remain outstanding.
