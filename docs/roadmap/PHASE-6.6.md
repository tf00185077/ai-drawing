# Phase 6.6 — Unified Windows deployment and version management

**Implementation authorized · 2026-12-17.** [Design and decisions](../superpowers/specs/2026-12-17-unified-windows-release-design.md)
· [Plan](../superpowers/plans/2026-12-17-unified-windows-releases.md)
· [Implementation review](../tasks/p66-01-unified-releases/evidence.md)
· [Operator procedure](../unified-releases.md).
The owner approved implementation and review in parallel with [CURRENT](../CURRENT.md).
The Windows host has adopted the unified release path. Full phase exit verification remains pending.

## Role

Extend [Phase 6.5](PHASE-6.5.md) so the owner can see what actually runs
after approving the current `main`. Complete independent checks even when
one fails. Under the [2026-12-18 owner direction](../unified-releases.md),
one confirmation covers the whole routine deployment. Codex restores the
approved capabilities automatically and verifies admission. Report exceptions
such as a lost prerequisite or changed scope. Keep unverified writers closed.

## Depends on

The accepted Windows deployment path, [Phase 7](PHASE-7.md) service readiness,
the existing [Discord ledger](../../discord-bot/README.md), [publishing](../publishing.md)
and [editable folder](../publishing-folders.md) protocols. Keep the Windows
RTX 4070 Ti, existing service identities, local CUDA ComfyUI and paused LAN workers.

## Scope

- One verified Git commit and tree, identified builds and installed runtime
  requirements, a protected activation record and an operator-readable result.
- Backend and workers, built Workbench, production MCP registration, Discord
  and unchanged project Skill files. File checks are informational. Leave
  Codex tasks and Patreon accounts outside verification. Keep the existing
  API usable without release tags for open operations. A tagged client must
  match the current activation. No five-minute timeout, GPU model or
  settings fingerprint is required for unified activation.
- [Patreon scheduling](../superpowers/specs/2026-12-17-unified-windows-release-design.md#patreon-scheduling-and-outcomes)
  follows Codex alone. The default is one daily run when enabled. Additional
  invocations can publish further ready batches that day. No Backend daily
  quota or Codex execution-ID check. During a switch, stop new claims and
  wait for the active attempt to finish or settle under its original terms.
  Keep uncertain outcomes pending review.
- Separate recorded commands under one approval, a read-only version panel and a status path
  independent of the UI. Preserve recipe export and handoff. No overall
  deadline or automatic rollback. Persist the approved subset across reboots.

## Remove

After successful adoption, retire production use of the developer Vite server,
checkout-bound MCP and Bot launches, manual Skill file copies and duplicated
scheduling instructions. Freeze old publishing launchers as inactive history.
Retain development tools, user-managed Skills, recovery bundles and all data.

## Unknowns

1. Can a held candidate prove a fresh registered MCP connection, accurate Skill
   file copies and Bot readiness without admitting work or sending anything?
2. Can the service and operator exchange version evidence with separate Windows
   permissions and recover safely across a crash or logout?
3. Can the previous bundle read every retained format and resume the existing
   Discord ledger, open jobs and publishing records without replay?

## First check

Before writing task specs, hand-run the [Windows rehearsal](../superpowers/specs/2026-12-17-unified-windows-release-design.md#first-check).
Start from read-only inventory, then use an isolated copy for the riskiest
switch and recovery. Record manual fixes, elapsed time, missing evidence and
hard limits. Keep the live schedule paused. The [rehearsal record](../tasks/p66-00-first-check/evidence.md)
documents the first check and the live observations still needed during adoption.

## Verification and exit

Use the [phase rules](ROADMAP.md#phase-rules) and [test scope](../../AGENTS.md#what-tests-to-keep).
Keep focused tests for changed release admission, job handling and recovery
business rules only. Compare affected suites to unchanged Windows `main`.
Use the focused Phase 6.5 launcher suite for managed release changes. No
schema, documentation, migration, cross-layer parity or harness tests.

Require **three consecutive real switches to distinct approved revisions with
zero manual fixes**. A partially open release is a valid operating state.
For the full exit, exercise all intended entries and retain the complete
checklist, then use MCP `generate_from_recipe`,
`wait_for_job` and `gallery_get` to retrieve the original PNG. Include a saved
and exported Workbench recipe in one release. Record the first run's baseline.
Record the deployment approval, stage receipts and any exception decisions.
**For Phase 6.6 only**, CTY excludes the single planned deployment approval
from the manual-fix count. Any unplanned retry, manual repair, workaround,
extra elevation or new session opened to recover a failed probe counts as
a manual fix and resets the streak. A failed run also resets the streak.

Demonstrate failure recovery and a controlled reboot separately. Record offline
checks, running components, actual generation and artifact retrieval separately.
A release check never authorizes a Patreon post or Discord message.

## Demo

Show an approved release, the versions that answered, a stale tagged client refused
before writing, a fresh Codex session and the retrieved original. Show a failed
Discord check alongside a passing generation check, CTY's partial opening
and a later recheck. Demonstrate a separately confirmed rollback, retained
records and unchanged schedule state. After reboot show the same confirmed
release and any external capability still waiting for login.
