# Phase 6.5 — Approved Windows Release Deployment Implementation Plan

> For implementation, use superpowers:subagent-driven-development or
> superpowers:executing-plans once the First check supports the task specs.

**Role and goal.** Deployment foundation. One owner confirmation to deploy
the current `main` starts a verified switch of the existing Windows Backend service.
That service starts the last accepted release after a Windows reboot.

**Architecture.** Keep the existing Backend service registration and extend
its stable launcher once. After CTY confirms deploying the current `main` in
Codex chat, the ordinary Windows operator resolves the current `origin/main`
tip and submits it to the launcher's local inbox. The same launcher verifies
the release, supervises the change of its
Backend child process, and records the last confirmed release for boot recovery.

**Stack.** Native Windows Service Control Manager, WinSW, PowerShell,
Python 3.11, Git, NTFS and the existing Windows RTX 4070 Ti application stack.

**Spec.** [Creation intent](../requests/2026-12-09-phase-6-5-approved-windows-releases.md)
and [owner wording for review](../../plans/PHASE-6.5.req.md).

**Depends on.** The existing Phase 4.5 Windows services and the managed
[Phase 6 recipe cutover and exit](PHASE-6.md). The managed Phase 6
[technical exit](../tasks/p6-09-windows-production-exit/evidence.md) met its
gate on 2026-12-09.

**Status.** The original phase plan passed [Claude review round 3](reviews/PHASE-6.5.r3.md). The
[owner decision](../../plans/PHASE-6.5.req.md#owner-decision-after-review-round-1-2026-12-09)
uses Codex chat approval. After the Phase 6 technical exit, CTY chose
[direct Windows switching](../requests/2026-12-09-phase-6-5-approved-windows-releases.md#direct-windows-switching)
through the existing service for the First check. Its
[recorded findings](../tasks/p65-00-windows-first-check/evidence.md) determine
the implementation task specs under `docs/tasks/`.
CTY deferred the service SID's Git and directory-access checks to the one-time
installation. Implementation preceded the live Windows checks. CTY confirmed
that the 2026-12-09 Windows acceptance checks passed. See the
[owner acceptance record](../PROGRESS.md#phase-65-owner-acceptance).

## Scope and constraints

- Manage releases of the Backend, its bundled workflows, and the Phase 6
  checkout data it uses. Version evidence comes from the loaded service
  process. The registered Codex MCP server and the separately started Vite UI
  keep their client source bindings across Backend switches. Preserve read
  access to the existing `mcp-server` source path. When an update is needed,
  point the existing client setup at a reviewed commit in the operator's
  authoring checkout. Compare the client catalog and relied-on API contracts
  with the candidate source before approval. The launcher performs fixed
  read-only API compatibility probes against the held candidate. Exercise
  both installed clients, including an already running MCP session, during
  acceptance after admission opens. Any required client update is part of
  preparation before approval.
- Preserve the installed CUDA ComfyUI, production ports, Backend startup
  type, database and media roots, registered resources and service credentials.
  Verify on the Windows RTX 4070 Ti with `NVIDIA_WORKER_URL` empty. LAN-worker
  Phases 3 and 3.5 remain paused.
- One elevated installation sets the stable launcher and directory ACLs.
  A normal release takes one CTY approval in chat. Staging, waiting for idle,
  switching and verification then run automatically without a UAC prompt.
  Codex is the trusted local operator acting on that approval. Windows
  identifies its account through the inbox ACL. Chat approval is the operating
  procedure. The launcher uses the ACL, the recorded request, and the verified
  revision to admit the deployment. Routine deployment uses the existing service.
- Keep deployment local to Windows. Use its direct operator workflow for
  release control and existing MCP intents for acceptance of the user flow.
  Apply the [operating policy](../OPERATING-POLICY.md) to backups, media, logs
  and credentials. Retain all Gallery records, outputs, models and datasets.

## Unknowns, riskiest first

1. Whether the existing Backend service SID can read the operator inbox and
   materialize a deployable NTFS Git checkout while the normal operator is
   limited to submitting requests, publishing approved Git commits, and
   reading status.
   Verify the path from a real Codex chat approval to the intended revision
   running under the existing Windows service.
2. Which current writes can start after the idle check, which processes can
   touch the production DB, and whether a pending switch can recover across
   service failure and host restart without duplicating writers or losing data.
3. Which checkout directories must stay writable for Phase 6 recipes and
   workflow backfill, and which MCP/UI versions can coexist during a switch.

## 1. First check on the Windows host

- [x] Read the live service config and rights for `AIDrawingBackend`, the
  installed WinSW XML, `service_runtime.py`, `deployment.json`, and
  `release-source.txt` under `C:\Program Files\AI Drawing Services`.
  Record the approved and loaded revisions, service identity and SID, start
  mode, port owners, writer processes, and effective NTFS rights. Inventory
  the recipe, workflow, SQLite, Gallery, trainer and MCP/UI paths. Identify
  credential locations without copying values. Confirm the host-local
  scripts named under Remove. Classify volume capabilities and keep atomic
  activation state on NTFS.
- [x] Use the actual approved Phase 6 production switch and the recorded
  rollback following the first staging failure. Verify the approval tree,
  deployed service identity, listener ownership, SQLite backup and retained
  records. Record the queue observations and operator token rights. Inspect
  actual Workbench changes and the existing checkout's Git diff. Adopt the
  running release and its checkout as the initial confirmed binding so that
  the Workbench edits remain available for export.
- [x] Record Git object and tree comparisons, startup and shutdown boundaries,
  and which facts the direct switch can establish. Use the established Phase 6
  copied-DB startup evidence and read-only production schema comparison for
  the migration baseline. Record the Git version and the outstanding
  service-account fetch check. If Git requires `safe.directory`, set it for
  the fixed bare source path in the launcher's trusted configuration.
  Record outstanding admission race, candidate startup failure, pending
  activation recovery and reboot probes for their verification steps.
- [x] Record every human action, retry, elapsed time, observed boundary and
  baseline manual-fix count. Capture which routes and running workers need
  fencing, which exact runtime data must move with a switch, and whether
  existing clients need a compatible handoff. Use that evidence to write
  the implementation task specs, beginning with the smallest runnable switch.

## 2. Authorize and stage a release

- [ ] Bring the stable Windows launcher into version control as
  `scripts/windows-release/service_runtime.py` after auditing the installed
  copy. Keep its process ownership, single-listener check, and shutdown
  behavior. Use `scripts/windows-release/Install-WindowsRelease.ps1` for
  the one-time setup and `scripts/windows-release/Submit-WindowsRelease.ps1`
  for unelevated submission and status. Document installation and recovery
  in [Windows setup](../setup.md).
- [ ] Provision the NTFS inbox, release source and status paths once. Grant
  the trusted CTY/Codex Windows account write access to the inbox and local
  bare Git release source, and read access to status and exported recipe
  changes. Grant the existing `AIDrawingBackend` SID access to consume
  requests, fetch from the release source and maintain service-owned
  checkouts, journal and status. Protect these copies and the journal from
  operator inbox writes. The launcher and its admitted Backend child share
  the existing service token and are trusted application code. Normal
  application writes are scoped by the installed data configuration. The
  launcher and base service configuration stay administrator-managed. Keep
  the existing service identity and operator
  `QUERY_STATUS`, `START`, and `STOP` rights. The launcher chooses the
  executable, arguments, environment and working directory using fixed
  installed settings and the verified release ID. The operator input is
  release metadata at a fixed location. Other local accounts receive no
  inbox write access. [Windows service permissions](https://learn.microsoft.com/en-us/windows/win32/services/service-security-and-access-rights).
- [ ] During the one-time installation, exercise the ordinary operator's
  publication and inbox path and the running service SID's local Git fetch,
  staging and status writes using the approved incumbent revision. Keep
  the existing binding during that check. Enable admission of releases
  after recording a successful probe. A failed probe preserves the existing
  service and records the check that failed.
- [ ] Adopt `fd06cc7` as the initial confirmed binding for the installation
  probe. Start the updated launcher at the planned installation restart in
  an owner-authorized window and keep the incumbent's checkout and client
  access intact. Its existing checkout ACLs remain in place as a legacy
  recovery and client source. Use protected ACLs for new release checkouts.
  `fd06cc7` predates live admission control. Before enabling routine switches,
  use the same installation session to establish a separately approved
  admission-capable Backend as the confirmed binding. In the approved
  maintenance window, pause Workbench and MCP submissions, observe idle
  queues, and stop the legacy Backend. Check that its child and listener have
  exited and that the persisted queues are terminal. With writers stopped,
  take the verified SQLite backup and capture recipes and generated workflows,
  including untracked files. Use the exact legacy commit as the base for a
  path-by-path comparison of legacy, live and bootstrap contents. Preserve
  live edits with an unchanged incoming path, and restore the incumbent on
  conflicts or failed startup. Count the exit series from the resulting
  admission-capable binding. Routine requests use a live admission receipt.
- [ ] Ask CTY to confirm deploying the current `main` in chat. After
  confirmation, fetch and resolve `origin/main` and read the running release
  through `-Current`. Codex submits the resolved pair using the ordinary
  operator account. Include a request ID and chat approval reference,
  expected incumbent, exact commit/tree, and supported migration identifier
  when needed. One `Submit-WindowsRelease.ps1` invocation publishes that
  commit to the fixed local bare Git source and submits the request. The
  launcher fetches from that source
  only, verifies the requested Git object and tree, and checks out the
  commit in service-owned NTFS storage with its history. The request supplies
  version metadata and an incumbent check. The installed launcher chooses
  the Git executable, source and destination. A published commit becomes a
  deployment candidate when the launcher processes its approved request.
  Repeating the request ID reads the recorded result. An absent object,
  different tree, or stale predecessor leaves the incumbent active.

## 3. Switch, verify and recover

- [ ] Use the First check findings in the initial implementation task to
  add live admission control in `backend/app/maintenance.py` and wire it
  through `backend/app/main.py` and the affected request and worker entry
  points. The launcher issues a request through a service-local control
  file and waits for a closed-admission receipt before checking queues. The
  gate rejects new work through generation, training, download, registration,
  recipe and other library entry points. It pauses autonomous producers and
  allows already accepted work to finish. Validate required queue status,
  ComfyUI activity and writer ownership before replacing the child. Reuse
  existing shutdown behavior where it meets the hand-run observations. One
  business-logic test submits work after admission closes and checks that
  it was refused before enqueue. A drain timeout reopens the incumbent and
  records the request result.
- [ ] Resolve application paths from a protected machine-local service
  configuration at bootstrap. Supply absolute values for SQLite, Gallery,
  outputs, Prompt Library, digest cache, video/film staging, model
  publication, trainer files and logs, watched directories, and temp space.
  Supply credential file references privately to the Backend service and
  use the approved runtime dependencies. Keep per-release `.env` files
  outside the loading path. Compare incumbent and candidate resolved paths
  before switching, allowing only the expected Git checkout and its designated
  writable subdirectories to vary. Refuse a candidate that resolves a new
  empty DB or Gallery path.
- [ ] Preserve the stable SQLite path and Gallery and model data. Take a
  consistent verified backup once writers have drained. Preserve live
  recipes and generated workflow data through the handoff. Keep Workbench
  recipes at `prompt_library/recipes` inside the loaded Git checkout, with
  normal application writes to that directory and the required workflow
  data subtree. Keep the external Prompt Library root stable. Before
  proposing a release, Codex uses `Submit-WindowsRelease.ps1 -ExportRecipes`.
  The launcher collects a revision-bound, recipe-only Git patch while recipe
  and workflow writers are fenced, including new untracked recipe files.
  The first managed export establishes the snapshot for the first proposed
  routine switch after bootstrap.
  The launcher exports it to the operator-readable status
  directory, and reopens admission. A repeated export request ID returns its
  recorded snapshot. Codex applies that patch in the ordinary
  authoring checkout, and commits the recipe changes through the normal
  review and `main` integration path. Push those changes before requesting
  deployment confirmation. This gives Workbench edits Git history through the same
  account and workflow as other edits.
- [ ] During activation, collect the final checkout changes while writers
  are fenced. Compare them with the snapshot and the approved incoming
  checkout. Use a three-way path comparison with the snapshot as the base.
  This preserves recipes edited between approval and the drain.
  Carry forward a live edit if the approved content at that path equals the
  snapshot. Report a conflict when both sides changed that path and their
  results differ. Keep carried edits as a working diff in the new checkout
  and export them for the next authoring commit. Conflicts leave the incumbent
  active before changing any release binding. Preserve the prior checkout,
  Phase 6 conversion history, migrated recipes and replay sidecars.
  [SQLite backup semantics](https://sqlite.org/backup.html).
- [ ] Treat `backend/app/db/database.py::init_db` and its startup DDL as a
  migration boundary. Start the candidate against a SQLite copy, compare
  schema and relevant records to the incumbent, and test the incumbent
  reader against the candidate result. Admit only the demonstrated
  compatible startup changes or a named, verified migration. Run the
  application step under the Backend identity. Prefer binding rollback
  while retaining compatible additive changes. Hold destructive or unknown
  changes before activation. Keep the verified snapshot for recovery and
  preserve all data accepted by a live writer.
- [ ] Use a protected journal with the last confirmed revision and a pending
  activation. First verify application reads and startup effects on a copied
  database. Then start the candidate against the live bindings with admission
  and background writes held. The activation-aware lifespan runs only the
  approved, backward-compatible `init_db` work and initializes dependencies
  while producers remain paused. The launcher verifies the exact loaded
  revision, service and PID ownership, health and live database readiness.
  It also checks the bounded read-only health, Gallery and recipe-list API
  responses used by the clients. Any startup or probe failure restores the
  predecessor. The launcher confirms the boot target atomically after those
  checks, then releases admission. An interrupted
  pending activation or failed live startup restores the predecessor, even
  after the submitting process exits. After a reboot the stable launcher
  selects the last confirmed release. Keep compatible startup changes and all
  live data through automatic rollback. The verified snapshot is a recovery
  reference, and routine rollback changes the binding only.
- [ ] Show approval ID, expected, attempted and active revisions, state and
  bounded failure result through local status. Include the deployment proof
  in the phase evidence. Bootstrap and migration errors preserve evidence and
  expose a recovery path without echoing private runtime configuration.

## Remove

- Freeze the host-local installers
  `%LOCALAPPDATA%\AI-Drawing\phase-5-production-8766df2\Install-Phase5Backend.ps1`
  and
  `%LOCALAPPDATA%\AI-Drawing\phase6-cutover-review-efa7c0f7\Activate-Phase6.ps1`
  with its `Run-ApprovedPhase6.ps1` wrapper after acceptance. Retire them
  from the operator's normal release path and keep them with the recorded
  release evidence. Replace their use with the single approved-release
  procedure under the Windows-local deployment section of [setup](../setup.md).
- End temporary foreground Phase 6 preview use as a production cutover path.
  Keep intentional isolated test previews and the stable boot service.

## Verification, exit and demo

- **Offline checks.** In the first implementation task, update the
  [AGENTS.md test scope](../../AGENTS.md#what-tests-to-keep) for the deployment
  behavior exercised by the First check. Retain one business-logic test per
  approved rule that needs coverage, including unapproved or altered
  release refusal, stale or duplicate request handling, absent Git objects or
  tree mismatch, and recovery of an unconfirmed trial. Exercise admission races
  in focused tests. Verify live permissions, migration and reboot on the Windows
  host through the managed service at their deployment steps. Compare any
  affected application suite with the unchanged Windows baseline. Keep
  the Windows operator and acceptance procedures outside retained tests. Put
  launcher business tests in `scripts/windows-release/tests` and add their
  Windows pytest command to [AGENTS.md](../../AGENTS.md#verification).
- **Exit.** Three consecutive real owner-approved release switches on the
  Windows host with zero manual fixes. Use three distinct approved revisions.
  Each run starts with CTY's approval and includes automatic switch and
  exact live release confirmation, with the same service identity and
  registration. The agent then calls MCP `generate_from_recipe` on an
  accepted recipe, follows its job with `wait_for_job`, and retrieves its
  canonical original PNG with `gallery_get`. Record the hashes and
  release/recipe/job/artifact IDs, and verify each run's data continuity.
  Include a recipe saved in Workbench and exported into a reviewed `main`
  commit before one approval, and verify it survives that switch. Recipe
  export and the authoring commit happen before approval. The planned
  direct deployment path is one chat approval and one Codex submission that
  publishes and submits the commit. The MCP acceptance path starts with the agent
  generation request after the deployment reports its result. Count extra
  interventions, retries, elevation or out-of-path calls as manual fixes.
  A failed switch or generation resets the series.
- **Boot and recovery verification.** Separately perform a controlled Windows
  reboot after a confirmed switch and observe the same registered service
  load the accepted revision without an interactive launch. Record a
  forced candidate failure and compatible automatic rollback separately
  from the three successful runs. Confirm the active version and preserved
  records after recovery.
- **Demo.** CTY confirms one deployment of the current `main` and reads the
  result. Show the live service, a recipe-generated PNG and the
  observed post-reboot version. Record this phase's results in
  [PROGRESS](../PROGRESS.md) and its current state in [CURRENT](../CURRENT.md).
