# Phase 6.6 — Unified deployment and version management

**Windows design draft · 2026-12-17** · [Phase brief](../../roadmap/PHASE-6.6.md) · [Existing release procedure](../../setup.md#windows-service-release-setup)

## Owner decisions

The owner should be able to ask “What will my next action actually run?” and
see one approved version, the evidence for each entry point and what still
needs attention. A Backend receipt alone cannot answer that question.

| Situation | Decision |
|---|---|
| Changing versions | Complete every independent check. The owner decides whether to open the passed subset, recheck or roll back. Failed and unverified capabilities stay closed. |
| Waiting or failing in maintenance | Report each step in chat. Wait for the owner at stage boundaries. Individual checks run through without pauses. No overall deadline, automatic promotion or automatic rollback. Stay closed across disconnects until an explicit decision. |
| An old Codex conversation retains MCP | Allow a fresh session to verify the new server. Fence stale writers. No need to refresh every conversation. |
| Discord enabled | Require the new Bot to log in, connect and prove command readiness. An offline Bot fails its own check and prevents Discord delivery. |
| After a confirmed release, including normal reboot | Keep healthy features available. Stop affected capabilities until they revalidate. Do not roll back on an external outage. |
| Patreon cadence | Codex schedules one run per day by default when enabled. Each run handles one eligible batch. Additional runs may publish additional batches on the same day. No date quota or deduplication by Codex run ID. Keep the task paused during migration. |
| Active publication at cutover | Stop new claims first. Let the current attempt finish or settle within its original authorization and deadline before switching. Preserve uncertain outcomes for owner review. |
| Phase 6.6 acceptance | Exclude only scheduled owner confirmations between deployment stages from the manual-fix count. Log them. Corrective actions still count. |

The owner's final checklist decision supersedes the earlier all-or-nothing
gate. There is no automatic timeout action. Everything below is a
design recommendation unless marked as an existing constraint. No approval of
implementation, machine changes, scheduler edits or publication is implied.

## Approaches

The [existing Phase 6.5 path](../../roadmap/PHASE-6.5.md#scope-and-constraints)
protects the Backend checkout and verifies its process. Other clients can
still run from an edited working tree or cached session. A reporting-only
extension would expose drift while leaving those writers live. Requiring
every entry to pass together makes an external outage block
unrelated work. The owner chose **independent checks with explicit selection
of what opens**. Stage a single release, then allow only proven capabilities
from it. Never keep an older failed client writing alongside newer components.
Prepare as much as possible while the incumbent runs. Show that maintenance
can last indefinitely if the owner steps away.

## What travels together

| Boundary | Included | Evidence or handling |
|---|---|---|
| One approved Git release | Backend API, background producers, workflow defaults, built Workbench, MCP adapter and tools, Discord Bot, supported project Skills and their helpers | Exact commit and tree plus immutable build outputs. Probe the process or artifact actually used. |
| Managed production configuration | Enabled entries, required capabilities, stable paths, ports, client registrations, dependency locks, database change identifier | Version a non-secret contract. Compare the installed values privately. Record the intended set and actual open subset separately. A disconnected entry stays visible. |
| Separately installed prerequisites | WinSW, protected launcher, service settings, Python and Node runtimes, CUDA, ComfyUI, drivers, custom nodes, training tools, browser integration | Record installed identities, compatibility requirements and observed readiness. Upgrade through their own maintenance procedures. Keep Phase 7 checks for optional models and tools at point of use. |
| Third-party operation | Codex task, app session, permissions, model, trigger, Discord and Patreon services | Verify the integration to the stated boundary. Display external state separately. No automatic rescheduling, model replacement, login changes or live test posts. |
| Persistent state | SQLite, Gallery, publishing folders including private captures and archives, outputs, models, datasets, Prompt Library, recipes, generated workflows, Bot ledger and checkpoint, tokens and browser profiles | Keep existing locations and access rules. Carry mutable recipe and workflow changes forward. Release rollback preserves current data and delivery history. |

Keep the Windows RTX 4070 Ti, local CUDA service and existing Backend service
identity. LAN workers, Docker development launchers and legacy publishing
tasks stay outside production. No additional scheduling engine.

### What counts as the same release

- Preserve the [Git identity rule](../../decisions/verification.md). Record
  request ID, approval reference, expected predecessor, full commit and tree,
  recipe export ID, migration ID if any and the intended enabled set.
  A protected manifest also records resolved dependencies, build identifiers,
  artifact digests and the minimum compatible launcher, data and API versions.
  Reusing a commit with different dependencies cannot silently replace a build.
- Use a new activation number for each cutover, including rollback. Bind fresh
  process observations and operator decisions to the request, step, target,
  activation number and a one-use challenge. Separate **expected**, **staged**,
  **loaded** and **available**. A file hash proves file contents. It cannot
  prove which instructions a model followed or which code an old process loaded.
- Build from the selected Git tree in isolation. Use the frontend package lock,
  MCP lock and reviewed Windows dependency resolutions for Backend and Bot
  before the first managed release. Record interpreter, lock and output digests.
  Reuse verified unchanged artifacts. Never upgrade the active environment in
  place. Keep the confirmed and fallback bundles plus every pending bundle.
  Refuse staging on inadequate space.
- Extend the administrator-managed launcher once, with its own backup, rights
  check and predecessor rehearsal. Use immutable, service-owned application
  directories and a separate read-only client export. Only an installed,
  fixed-purpose operator helper starts user processes and probes Codex.
  The service never executes a user-writable script or accepts arbitrary paths,
  commands or credentials from chat. The helper cannot write the service journal.
  Prove Windows permissions and build provenance in the First check.
- This guards against configuration drift and stale cooperating clients.
  Version strings and model responses grant no authority. Preserve loopback,
  access controls, owner permissions and existing authentication. Keep secrets,
  private prompts, creator identifiers and raw configuration out of Git and
  status reports.

## Interactive release

Keep the current service and approved submission channel. Extend the durable
journal in [release_journal.py](../../../scripts/windows-release/release_journal.py)
and the switch in [release_monitor.py](../../../scripts/windows-release/release_monitor.py).
The current monitor confirms the Backend before opening it. The new journal
also retains the previous bundle, maintenance state, current step, observations
and each decision. Submission records intent. It cannot silently advance all steps.

| Step | Evidence reported to the owner | What the next confirmation permits |
|---|---|---|
| 1. Prepare | Read `-Current`, export live recipes, reconcile workflows, merge and push reviewed changes. Show proposed changes, current version, expected entries, rollback target and special migrations. | Confirm deployment of current `main`. |
| 2. Stage | Fetch and resolve `origin/main` after confirmation. Verify ancestry, exact commit/tree, source, locks, disk, ACLs, isolated builds, trial on copied data and rollback compatibility. Show any difference from the reviewed scope. | Approve the identified bundle and the start of maintenance. Resolve a changed scope before proceeding. |
| 3. Drain | Close new submissions and autonomous work. Report active job, publication and delivery counts, remaining holds and verified backups. | Switch to the candidate with admission closed. |
| 4. Load | Validate final handoff, approved additive database change, service identities and actual versions. Start candidate processes held. | Begin read-only checks. |
| 5. Run checklist | Run all feasible checks, report each result as it arrives and present the whole list. No failed row stops the next. | Choose the passed subset, recheck selected rows, keep waiting or request rollback. A new session can supply MCP evidence. |
| 6. Open | Show the exact requested subset, dependencies, exclusions and refreshed proofs. | Open only the confirmed passing subset. A changed selection requires a new decision. |
| 7. Confirm result | Show admission, actual running versions, preserved settings, active data roots, unsuccessful probes and recovery target. | Acknowledge the receipt. No further actions are bundled with this step. |

Each prompt states the observed result, whether new work is allowed, the
specific next action and the safe alternatives. A fresh session can read
the same request and resume through the ordinary authenticated operator path.
Replaying a step returns its receipt. Stale, conflicting or repeated approvals
cannot advance the journal. Never accept a generic reply meant for another step.
A changed `main` after staging cannot retarget the request.

**Waiting has no deadline.** Keep finite operation timeouts, job leases and
publication deadlines. A timeout triggers observation of the existing ID and
a report, never a resubmission. While waiting, monitor health, refresh
side-effect-free evidence and invalidate changed proofs. Recheck the exact
versions, data, owners and live connections immediately before opening.
Expired evidence requires another verification. Selecting a subset cannot
waive its dependencies. A previously disabled
feature cannot be enabled as a side effect of the switch.

### Maintenance and recovery

1. Freeze new work at each source and at its destination. Drain accepted
   operations, including Bot callbacks, outstanding deliveries, MCP direct
   operations, series dispatch, local GPU work, file reconciliation and claims.
   For Patreon, stop new claims first. Keep the incumbent and its existing
   claim path available to the authorized attempt, including capture, upload,
   publication and reporting within its original permissions and deadlines.
   Do not extend the lease or start a replacement run. Wait for completion
   or settlement before switching. Preserve an uncertain result as
   `needs_check` and do not repeat the external action.
   Check durable state and live workers after a crash. An empty process list is
   insufficient. Preserve unresolved outcomes and their holds.
2. Revalidate the export under the write fence. Repeat the final copied-data
   trial if the live baseline moved. Carry forward mutable files by comparing
   their previous base, live version and incoming version. On conflict show
   the paths and wait. Verify consistent SQLite and file backups and the
   separate Bot pair. Keep the [approved database rules](../../setup.md#approved-database-additions).
3. Record the owner-approved subset in one durable authorization. Before
   it, no candidate can accept work.
   Participants check the current authorization at admission and before direct
   effects. If an entry fails while opening, isolate it and its dependents,
   preserve accepted work and report exactly which entries opened. If the
   common release binding is uncertain, stop all writers using it.
   Only acknowledged entries count as open. Persist the intersection of
   authorized and acknowledged entries for ordinary restart. An entry that
   never acknowledged opening needs fresh evidence and a new owner decision
   before joining. Windows processes and
   external services cannot switch atomically.
4. If interrupted before maintenance, retain the incumbent. After maintenance
   begins, restart **held** even on reboot. Report the last proven step and offer
   recheck, continued wait or explicit return to the predecessor. Recovering
   the same release also requires confirmation to reopen after a failed switch.
   Unknown state stays closed. An ordinary reboot with a fully committed release
   follows the separate availability rule below.
5. On confirmed rollback, drain again and verify that the predecessor can read
   current data, recipes, queue formats and ledger. Restore the entire prior
   application binding under a fresh activation number. Repeat the checklist
   and ask which passing entries to reopen. A disconnected Bot stays closed
   while independent entries remain eligible. For incompatible data, hold the
   affected writers and propose a compatible repair release. Never rewind
   SQLite, erase a ledger, replay a send or republish
   to simulate recovery. Keep a distinct, recorded way to repair the **same**
   release's client binding without resubmitting its commit as a new release.

## Independent checklist and version view

Run each eligible probe to a terminal result even after another fails. Keep
local checks separate from end-to-end checks. If the Backend cannot start,
still check the UI files, MCP startup, Skill resolution and Bot ledger. Mark
their API checks **unverified** with the missing prerequisite. A failed command
has an observed error. An unexecuted probe has no result to infer.

Show this in chat, in a small read-only Workbench system panel and through
the existing operator status channel when the UI is unavailable. Example
only, using a fictional release R42 during maintenance.

| Check | Target / observed | Finding | Effect or remedy |
|---|---|---|---|
| Backend and data | R42 / R42 | Passed | Eligible for new jobs |
| Workbench build and API | R42 / R42 | Passed | Eligible for use |
| MCP generation | R42 / R42 in new session | Passed | Old session on R41 must reconnect |
| Discord connection | R42 / R42 | Failed · gateway unavailable | Retry connection |
| MCP delivery to Discord | R42 / unknown | Unverified · Bot unavailable | Delivery remains closed |
| Patreon project Skill | R42 / R42 | Passed · local probe | No posting test |
| Codex scheduled task | Paused / paused | Intentionally paused | Preserve pause |

**Owner choices** · Open Backend, Workbench and verified MCP capabilities ·
Recheck Discord and dependent delivery · Wait · Return to the previous release.

For each row include expected and observed identity, evidence source, time,
result, concise reason, affected operations, next action and actual admission.
Keep the history of failures when retrying. Update only selected rows and
affected dependencies, expiring stale proofs. Separate the release outcome
(held, fully open, partially open or returned) from component readiness.
Show the previous and target release, the last confirmed subset and the next
decision. Never display credentials or private payloads.

- Compute eligibility from the checked capability and all prerequisites.
  Common prerequisites for production writes are the approved bundle,
  unambiguous process and data ownership, compatible state and functioning
  admission. A failed shared prerequisite affects all writers that require it.
  Do not report skipped dependents as failed or open an unverified writer.
- For a partial release, persist the selected subset across reboot. Later
  recheck only missing capabilities and their dependencies against the same
  build. Ask before expanding that subset. No new Backend deployment is needed.
- After successful admission, a temporary outage suspends the affected
  capabilities. They may resume within the already approved subset after fresh
  verification. A normal reboot restores this subset under the same rule.
  Explicitly excluded, disabled and paused entries remain closed. Shared
  data or version uncertainty suspends all affected writes.

### Recommended controls for the first release

Offer two levels of selection. The owner can close an entire entry point
(Workbench, MCP, Discord, a production Skill or a supported direct client)
or deselect one of its available operations below. An operation needs both
its entry and its shared service. Show the dependency before confirmation.
Use the same decisions for background work even when no UI is open.

| Operation group | Additional dependencies and boundaries |
|---|---|
| Read-only inspection | A safe read path. The protected release status channel remains independent. |
| Gallery, recipe and library edits | Compatible storage and one writer. Keep these available separately from generation. |
| Generation and video | Backend queue and local ComfyUI. Check optional assets at use. |
| Series dispatch | Generation and the series slot. Keep the dispatcher stopped when excluded. |
| Resource acquisition, training, captioning and history import | Separate switches for the download and registration workers, trainer, caption watcher and history watcher. |
| Publishing management | Batch and folder operations. No permission to publish follows from this group. |
| Automated publishing | Verified Skill and task binding, compatible claim handling, active authorization and folder access. A paused task cannot run. |
| Discord delivery | Live Bot, verified ledger and permitted destination. This also controls MCP delivery and notification acknowledgements. |
| ComfyUI administration | Separate permit for direct MCP administrative effects. Generation can remain open without it. |

The current [Backend startup](../../../backend/app/main.py) groups several
workers. Split their admission controls before offering these choices.
Until isolation is proven, label coupled entries and hold the affected group.
The remaining independent checks still run.

## Entry contracts

### Backend, Workbench and direct clients

Retain `AIDrawingBackend` on port 8001. Serve the production build at the
familiar loopback port 5173 through a managed static server and proxy. Reserve
a different port and isolated data for Vite development. Preserve the
[Gallery route split](../../memory/gallery-document-asset-routing.md),
local publishing origin checks, API proxy, uploads and any active streams.
Verify direct navigation, reload, asset reads, actual JS build and its API
handshake. Refresh stale tabs explicitly. Preserve unsaved input and never
automatically replay a failed write.

Bind each managed writer's startup identity to the active release and
capabilities. Reject old or unversioned new production writes before effects.
Inventory direct API scripts, multipart requests, background producers and
Bot clients before enforcement. Convert supported callers to the same
admission protocol and supply a supported operator client. Preserve the
narrow, ID-bound completion and recovery paths for existing work. Treat
unsupported scripts as an explicit compatibility change in the rollout.

Only allow dedicated side-effect-free probes while held. In the current
[API](../../../backend/app/api/publishing.py) some state reads expire
claims. A GET method alone is insufficient. Validate the held allowlist in
[maintenance](../../../backend/app/maintenance.py) and check non-HTTP writers.

### MCP

Register a stable launcher once. Each new process pins a verified client
bundle and isolated interpreter. Check the actual registered transport,
loaded build, API capabilities and a read-only round trip. If this conversation
has a cached server, show its observed version and let the owner open another
Codex session. That session uses the same pending request and can verify before
opening. An unrelated command-line launch cannot certify Codex's registration.

Fence stale sessions before cutover. Include the direct Discord delivery and
ComfyUI administration paths in the [tool catalog](../../../mcp-server/mcp_server/tool_catalog.py).
Require a live capability permit before direct effects, track and drain work
already holding one, and close Bot admission independently. On first adoption
retire specifically identified legacy processes that bypass these checks.
Report any unisolated old writer and hold the capability it can affect.
Never kill all Python processes or assume that opening a new chat stopped an
old one.

### Discord

[Current startup](../../../discord-bot/bot/main.py) skips login when closed.
Add a verification mode with live login, gateway readiness, matching guild
command registration and local dispatch validation. Keep callbacks, polling,
notification acknowledgements and sends gated. Compare registered commands
read-only. If registration changes are required, report the precise external
change and obtain authorization separately. Never send a live test message.
Report readiness evidence separately from an actual user interaction.

Drain the old owner first. Verify a paired backup of the existing ledger and
checkpoint. The [binding](../../../discord-bot/bot/config.py) includes the
working directory, source, runtime and configuration. Rehearse any proposed
rebind on an isolated copy, preserve identity, receipts, attempts and holds,
then approve that specific change before installation. One owner at a time.
Unknown sends stay on hold. Never initialize over history. Repeat compatibility
checks on rollback, including queued series notifications.

### Project Skills and the Codex task

Keep one canonical project source for `civitai-to-template` and a distinct
`.agents/skills/ai-drawing-patreon/` with instructions, references and required
helpers. Publish verified read-only files into a stable local production
project visible to the operator. Check that the actual project context resolves
the intended Skill and that the selected helper can prove its build to the
Backend. Keep the editable checkout separate. Verify discovery, refresh and
duplicate names on Windows. See OpenAI's [Skills guide](https://learn.chatgpt.com/docs/build-skills)
and [scheduled tasks guide](https://learn.chatgpt.com/docs/automations?surface=app).

- Reconcile the installed private Skill, [folder guidance](../../../publisher/gallery-folders.md)
  and both [daily](../../../publisher/codex/daily-folder-prompt.txt) and
  [per-invocation](../../../publisher/codex/automation-prompt.txt) variants.
  Adopt the owner's timing decision independently of unrelated differences.
  Preserve the existing account, tier, same-post safety, captured-file, order,
  preview and uncertain-outcome checks. Keep account mapping and login private.
- In a separately confirmed one-time migration, bind the existing task to
  that project with a short instruction such as “Run `$ai-drawing-patreon`
  and report the result.” Preserve its ID, recurrence, model, permissions
  and pause. Compare through supported controls on later releases. Report
  drift or unreadable state, never rewrite the task automatically.
- Check the local Skill, helper compatibility, task binding, pause and actual
  execution separately. A paused task stays paused. A missing, stale or
  unknown active binding cannot admit new automated claims. Require current
  project-helper evidence at the Backend before a new automation claim.
  Do not trust a version repeated in chat. An old untagged request must
  have no fallback to a less restrictive production claim route.
- No deployment probe claims, captures, creates drafts, sends or publishes.
  Third-party execution and future model behavior remain outside release proof.

### Patreon scheduling and outcomes

When enabled, Codex alone sets the default daily trigger. Remove the
09:00–09:04 local window and any check that skips a run because of an earlier
attempt that day. Each run takes the first eligible ready batch and stops
after that batch. Two successive runs with two eligible batches can publish
two posts on the same day. The Backend and Skill impose no daily quota,
require no Codex execution ID and do not deduplicate runs by that ID.

Keep `codex_head` to check that the observed batch is still first. Preserve
authorization, pause, one active claim, outcome reconciliation and
[folder capture](../../publishing-folders.md) at upload. A new invocation
does not override an unresolved attempt. Release request IDs, batch IDs
and publishing attempt IDs still serve their existing purposes.

| Result | Action |
|---|---|
| Confirmed published | Mark the batch `published`, clear its queue position and archive the captured version under `已發佈`. Keep history. If archiving fails, retry the archive alone. |
| Confirmed failure before publication | Report the reason and affected batch. After correction, return the failed batch to `ready` through the existing retry action and run again, including on the same day. |
| Uncertain whether Patreon published | Keep `needs_check` until the owner reconciles the outcome. Never treat an uncertain result as permission to publish again. |

## Risks and rollout

| Failure | Containment and remaining risk |
|---|---|
| Owner away during maintenance | Prepare while live. Keep read-only status available across sessions. Downtime is unbounded after the owner chooses to drain. |
| Stale or unreachable client | Check the running process and fence all routes it can use. Show lost capabilities and the reconnect action. Old direct scripts may need migration. |
| Bot cannot connect or history is uncertain | Keep delivery closed. Continue independent checks. Ledger review or external recovery may require the owner. |
| An extra Codex invocation starts after a successful post | It can publish the next eligible batch. Control frequency in Codex. Check the prior outcome before rerunning a failed job. |
| Candidate wrote data the previous code cannot read | Require backward-readable changes or a reader-first release. Incompatible writers stay held pending repair. Restoring code cannot undo a remote action. |
| Project files resolve correctly but Codex did not load them | Keep execution evidence separate. A missing supported observation stays unknown. Verify at actual use and keep automation paused until separately authorized. |
| Checked evidence changes during a long pause | Revalidate affected proofs on each decision. Record a new checklist revision and ask again if the available set changed. |

### First check

Before any task spec, hand-run a bounded Windows rehearsal. Start with
read-only `-Current` and the actual launcher, ACLs, port owners, mutable roots,
active client registrations and enabled settings. Compare a fresh and a
long-lived MCP session. Identify all side effects that bypass the Backend.

Use isolated data, ports and a copied Bot ledger with external effects disabled.
Check whether a production-style client export can be resolved without reading
service-private paths. Rehearse one unavailable Bot, a stale MCP and interrupted
maintenance. Prove which checks can still run, which stay unknown and how the
owner can resume from another session. Record unsupported observations, timings,
manual actions and baseline counts. Any live registration change, login rehearsal
or service restart belongs in a separately approved window.

### Adoption and verification

1. Establish inventory, read-only evidence and a compatible rollback reader.
   Capture the incumbent, deployment tools and private settings by reference.
2. Rehearse the protected launcher upgrade, operator permissions and baseline
   bundle. Before first enforcement, prove that the old writers can be isolated.
   If the original launcher lacks these controls, keep a separately rehearsed
   attended recovery procedure until a compatible fallback exists.
3. Rebind production UI, MCP, Bot and project Skills in an approved window.
   Compare the Codex task before and after its one-time migration. Retain
   unpublished work, history and paused state. Retire duplicate guidance only
   after verification.
4. Exercise partial opening, selected recheck, service or chat interruption,
   owner-approved recovery, normal reboot and later external outage separately
   from the [phase exit](../../roadmap/PHASE-6.6.md#verification-and-exit).

The builder can choose manifest encoding, IPC primitives, immutable directory
names and panel layout after the rehearsal. Keep fixed commands, Windows ACLs,
a single writer for release state and evidence from actual running components.
Historical acceptance and the delivery order remain unchanged.
