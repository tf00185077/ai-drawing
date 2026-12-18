# Unified Windows releases

## One approval per deployment

CTY's direction of 2026-12-18 replaces the earlier per-stage prompts.
Ask once whether to deploy the current `main`. After approval, Codex executes
the complete routine release, including maintenance, backups, the Discord
handoff, checks, selection, opening and acknowledgement. **Do not send
progress messages or ask for more approvals during normal execution.**
Report completion once the approved services accept work. Interrupt only
for an exception.

The Windows service verifies each command independently. Codex submits the
commands and checks their receipts under that one approval. Pushing Git
changes alone leaves the running release unchanged. For a host without
[Phase 6.6](roadmap/PHASE-6.6.md), see [attended adoption](#attended-adoption).

## Read the current release

From the ordinary operator account use PowerShell 7. The evidence in
`-Current` is available when the UI or the Backend is unavailable.

```powershell
$submit = '.\scripts\windows-release\Submit-WindowsRelease.ps1'
$current = & $submit -Current | ConvertFrom-Json
$current | Select-Object active,tree,build,kind,authorized,opened,choices,error
$step = $current.decision
$step | Select-Object request_id,commit,epoch,previous,stage,enabled,selected
$step.checks | Format-Table id,status,observed,source,checked_at,reason,hint
```

`active` is the selected service binding. `decision.commit` identifies the
target of the next decision and `build` identifies its sealed manifest.
During preparation the active and target versions can differ. Verify the
actual Backend via `GET /api/system/release`, including `loaded_commit`,
`loaded_epoch`, `prepared` and `admitted`. The Dashboard shows the running
checks and next choices. `authorized` is the maximum confirmed subset for
recovery. `opened` is the last acknowledged subset. A worker can become
unavailable before the next service poll. Treat an offline service or a
missing, stale or contradictory status as unverified.

## Prepare and confirm once

1. Export live recipes with `-ExportRecipes -Expected $current.active`.
   Verify the receipt, apply any changes and reconcile workflows. Test and
   push the reviewed changes and export to `origin/main`.
2. Save the incumbent version, approved capability list and existing exclusions
   before draining. Default to the incumbent's authorized operations. Include
   dependencies and any intended changes in the proposed scope. A feature
   already excluded from that scope stays excluded.
3. In one question summarize the changes, planned service interruption,
   scope, any [migration](setup.md#approved-database-additions) and recovery
   target. Ask whether to deploy the current `main`. Wait for approval.

## Complete the approved release

Fetch and resolve `origin/main` after approval. Check ancestry and that the
changes match the approved proposal. Submit `-Expected`, `-Commit`, `-Tree`,
`-ExportId`, `-ApprovalRef` and any approved `-MigrationId`. Wait for the
prepared receipt and verify the exact staged build and copied-data trial.
Keep the incumbent serving until preparation succeeds.

Codex advances each step below automatically. Read `-Current` before each
command. Check the target, activation, stage, prior receipt and offered
`choices`. Keep the exact observed challenge. Use a new command ID for
each action. Reference the same chat approval in every `ApprovalRef`, with
the action as a suffix for traceability. Keep it printable and within 256
characters. The following example uses the scope saved before maintenance,
`$approvedCapabilities`, and the original approval reference, `$releaseApproval`.

```powershell
$current = & $submit -Current | ConvertFrom-Json
$step = $current.decision
$commandId = [guid]::NewGuid()
$decision = @{
    Expected = $current.active
    Commit = $step.commit
    ActivationId = $step.request_id
    Epoch = $step.epoch
    Stage = $step.stage
    Challenge = $step.challenge
    RequestId = $commandId
    ApprovalRef = "$releaseApproval / select"
}
& $submit @decision -Decision select -Capabilities $approvedCapabilities
& $submit -Status -RequestId $commandId
```

Poll `-Status` with the same request ID through a terminal receipt, including
after a timeout. Never repeat an effect to infer its outcome. Preserve the
approval, IDs, receipts and observations across a session change.

| Routine command | What Codex does and verifies |
|---|---|
| `drain` | Cleanly stop the incumbent Bot and verify its exit, drain receipt and paired backup. Stop admission through the launcher, let accepted work settle, and verify idle checks and the database backup. |
| `load` | Verify the final file handoff and copied-data trial. Load the target with admission closed. Match the answering Backend's commit and epoch. |
| `check` | Collect the [client evidence](#clients-and-independent-evidence) below, including the verified Discord rebind and held startup. Run all independent probes. Allow normal startup and evidence refresh. |
| `select` | Submit the whole approved list after every required check passes. Verify the computed selection, dependencies and exclusions match that list. |
| `open` | Revalidate the grant. Match the launcher's `opened` and the Backend's `admitted` to the approved scope. A `partial` state is expected when only previously excluded features remain closed. |
| `ack` | Acknowledge the matching result. Verify the receipt, running version, effective admission and readiness of the approved clients. Report completion once. |

## Exceptions

Report a changed target or scope, a failed or unresolved required check,
conflicting data, uncertain delivery, stale decision or unexpected loss of
admission. Include the last verified step, what can still accept work and the
available recovery choices. Continue independent checks. Ask only for the
decision needed to resolve the exception. Routine waiting, a previously
excluded capability and informational file checks do not require another
approval. Never silently expand or reduce the approved scope.

Use only the offered `choices`. Refresh evidence with `recheck` as needed.
Before draining, `cancel` discards the staged change. For exceptional recovery,
`repair` verifies the current binding again and `rollback` stages the retained
predecessor against current data. Obtain the owner's recovery decision before
changing the target. Never roll back automatically.

Before selecting a predecessor without Gallery retouch support, pause scheduled
publishing and keep both `automation` and `publishing` closed. Verify that no
upload attempt is active. Older consumers cannot enforce outstanding derivative
requirements or recover enhanced captures. Preserve the private files and
database. Reopen publishing only after restoring a compatible reader and
verifying the effective delivery choices with the owner.

A failed or interrupted change stays held after maintenance begins.
A committed subset can resume after ordinary
reboot as its dependencies return. An outage suspends only affected work.
When a reboot interrupts a drain, first verify the old owner is gone and
the GPU queue is idle. A confirmed drain recheck lets the held incumbent
settle known interrupted local records without issuing generation or download
requests. Keep unresolved outcomes held. Review the original IDs and do
not resubmit a job or publication to clear a drain.
Resuming a failed switch or adding an entry outside the confirmed scope
requires fresh evidence and an owner decision. Keep the journal, activation
records, snapshots, pending bundles, fallback, live recipe changes and
Discord history. Never restore
an old database or erase a receipt to simulate rollback.

## Clients and independent evidence

The stable operator commands use the protected Python 3.11 interpreter,
`-B -s -X utf8` and the installed `release_clients.py` beneath
`%ProgramFiles%\AI Drawing Services`. Keep `PYTHONPATH` and `PYTHONHOME`
unset. All evidence must refer to the actual current activation. Allow a
supervisor refresh (normally 30 seconds) or explicitly recheck. Observations
are tied to the activation and have no time limit. Read the recorded time
when deciding whether to repeat a check. A client that silently goes away
may still show its last successful result until a new observation arrives.

- **Workbench** — Use a fresh tab at `http://127.0.0.1:5173/` and verify
  navigation, reload and original retrieval at `/gallery`. The production
  JavaScript pins its build and API activation at the first handshake. An old tab stops writes. Preserve unsaved edits before reload.
  For separate development set `AI_DRAWING_ISOLATED_DEV=1`, run Vite on
  15173 with a separate Backend on 18001 and isolated storage.
- **MCP** — Register the installed `release_clients.py mcp` stdio command.
  Retain private Gallery and operator configuration. Call `health` in the
  real registered session. Match the client name, commit, epoch and Backend.
  An old process requires a fresh session. A stand-alone stdio test only
  proves the test transport. The name check detects drift among cooperating
  clients and supplies no authentication.
- **Discord** — Use the existing private `DISCORD_CONFIG_FILE` and absolute
  ledger location. Verify the stopped owner, paired backup and proposed
  [ledger binding](../discord-bot/README.md#approve-an-offline-rebind) with
  `inspect-ledger`. The deployment approval covers the expected version
  change. If the trial passes with zero unfinished attempts and only expected
  differences, use the exact returned digests for `rebind --ledger <digest>
  --checkpoint <digest> --target <digest>` when a rebind is needed. Verify
  the resulting pair and target. Start `discord` held. Verify the
  local operator endpoint, guild commands, gateway and ledger without syncing
  commands or sending messages. Stop the prior owner cleanly during drain.
  Reconcile an unpaired ledger, an uncertain delivery, a missing drain receipt,
  a remaining Bot marker or a busy direct-effect marker before proceeding.
  Verify the actual external outcome and process ownership before clearing
  any stranded marker. Never replay a send to resolve uncertainty.
- **Direct API** — Use `direct GET /api/system/release` to prove the installed
  client. The same command accepts API paths and JSON on stdin for supported
  writes. Legacy clients can omit all release headers. They still need an
  open operation and its normal authentication. The launcher cannot tell
  which version sent an untagged request. Partial or mismatched release
  tags on managed clients are rejected.
  Direct ComfyUI administration and Discord delivery have separate permits.
- **Project Skills** — The copy under
  `%ProgramData%\AI-Drawing-WindowsRelease\clients\project\.agents\skills`
  contains the committed [patreon-publish](../publisher/codex/patreon-publish/SKILL.md)
  and [civitai-to-template](../.agents/skills/civitai-to-template/SKILL.md)
  files. The optional checklist rows compare file contents only. They do
  not affect authorization, confirm Skill selection in a session or replace
  the user's installed Skills. The [local publishing setup](../publisher/README.md#production-gallery-workflow)
  links the Windows user Skill directly to the project source. A change
  to that directory affects local Skill reads before a service deployment.
  The versioned build copy is a release snapshot.
- **Codex task** — Codex owns the schedule, prompt, account and permissions.
  The release process leaves them alone. The automation row reports Backend
  capability only. A passing result says nothing about the external task,
  Patreon sign-in, or availability of individual images. Keep the task paused.

Never claim, capture, upload, publish, send or change the task as a probe.
The [Gallery workflow](../publisher/codex/patreon-publish/references/gallery.md)
follows the Codex trigger. Each authorized invocation can take the
first ready batch, including after another success that day. No date or
execution-ID lock applies. An accepted claim retains only its original
deadline during drain. It can still read the queue and attempts, capture,
bind a draft and report its result. A confirmed post leaves
the queue and archives the capture under `已發佈`. Retry an archive failure
alone. Preserve `needs_check` until the owner resolves an uncertain result.

## Attended adoption

1. Use the existing Phase 6.5 service to deploy an approved compatible
   revision containing the new Backend and launcher sources first. Confirm
   the release, installation probe, current data and rollback reader. Record
   WinSW, service account, protected launcher and settings digests, CUDA,
   drivers, ComfyUI, custom nodes, training tools and browser integration.
   Keep Phase 7 capability checks at point of use. Rehearse a stopped-service
   recovery on a copy, including launcher files, ACLs, options and private
   binding journal. This is required before a managed fallback exists.
2. Configure Python 3.11, Node and the npm CLI for service access. The
   operator needs read/execute access to the base Python runtime. Provide
   `uv` if desired. Otherwise the build uses Python venv and pip. Set
   `wheelhouse` and `npm_cache` to use prepared offline packages. If either
   is omitted, the corresponding package manager can fetch locked dependencies.
   Prepare each of `backend.lock`, `mcp.lock` and `discord-bot.lock` with
   `python -m pip download --only-binary=:all: --require-hashes -r <lock> -d <wheelhouse>`.
   Populate the npm cache with `npm --prefix frontend ci --ignore-scripts --cache <cache> --no-audit --no-fund`
   in a disposable checkout. Keep the confirmed and fallback builds.
3. In a separately approved window stop new work, settle accepted work
   and back up data. Stop conflicting instances of Vite,
   old MCP sessions, Bot and duplicate launchers. Verify ports and process
   ownership. Stop the registered Backend after drain. Preserve its identity.
4. Place the reviewed installer, `service_runtime.py` and all `release_*.py` modules in
   the protected `release-bootstrap` directory. Use exact approved Git bytes.
   Prepare private `unified.json` there with `enabled` and absolute tool paths
   for `python`, `node`, `npm_cli` and any optional inputs above. Set `mcp_client`
   for the registered transport check and `discord_token_file` for Discord's
   operator endpoint when needed. Keep credentials out of the JSON. An
   unavailable integration affects its own checklist. A valid settings
   change allows restart. Only previously authorized operations still
   enabled with their prerequisites can resume. New permissions require
   owner selection. Build inputs are used for new builds. Existing bundles
   retain their interpreter and sealed files.
5. Run `Install-UnifiedRelease.ps1 -ExpectedCommit <current-sha> -OperatorAccount <account> -WhatIf`
   from that protected directory in elevated PowerShell 7. Verify access and
   the exact revision before running the same approved command without
   `-WhatIf`. The installer backs up protected modules and settings and
   leaves the service stopped. Verify inherited rights. The service owns `clients`, the
   operator reads it and can submit observations separately. Rehearse
   service reads, operator reads, denied writes and exports before restart.
   If the installer fails, keep admission closed and inspect the backup
   and partially provisioned directories. Never blindly rerun the installer.
6. Start the existing service in the approved window. The first adoption
   starts held at `loaded`. Check the client bindings above and use the same
   `check`, `select`, `open` and `ack` decisions. Keep the task paused.
   Record [production acceptance](roadmap/PHASE-6.6.md#verification-and-exit)
   separately, including manual interventions, reboot and artifact retrieval.

| Configuration group | Capability names |
|---|---|
| Required | `backend`, `data` |
| Managed clients | `workbench`, `mcp`, `discord`, `direct` |
| Optional file checks | `patreon`, `civitai` |
| Services | `comfy` for `generation` and `history`, `generation` for `series` |
| Independent operations | `library`, `resources`, `training`, `caption`, `publishing`, `automation` |
| Additional controls | `delivery` requires `discord`, `comfy_admin` requires `mcp` and `comfy` |

A missing prerequisite holds only the affected operations. The ComfyUI
check reads its queue. Phase 6.6 adds no GPU device or model requirement.
A tagged client needs both entry and operation approval. An untagged client
still needs the operation. The file checks do not count as grants.
