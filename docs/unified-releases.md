# Unified Windows releases

[Phase 6.6](roadmap/PHASE-6.6.md) is opt-in. A Git update alone leaves the
existing service, client registrations and task unchanged. Use the
[Windows release procedure](setup.md#windows-service-release-setup) until
the attended upgrade below. The [first check](tasks/p66-00-first-check/evidence.md)
records the gaps to verify on this host.

## Reading a decision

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

1. Export live recipes with `-ExportRecipes -Expected $current.active`.
   Read the receipt, apply the patch and reconcile workflows. Include the
   export and reviewed changes on `origin/main`. Report proposed changes,
   recovery target and enabled features. Ask CTY to deploy the current main.
2. Only after approval, fetch and resolve `origin/main` and its tree. Submit
   the usual `-Expected`, `-Commit`, `-Tree`, `-ExportId` and `-ApprovalRef`
   with the [approved migration](setup.md#approved-database-additions) if needed.
   The service stages that exact tree and trials a copy. Show the staged result
   and any scope changes. The incumbent can keep working during preparation.
3. For **each** step show actual results, admission, the proposed action and
   alternatives in chat. Wait for the owner's decision. Preserve the exact
   displayed `$current` and `$step` when submitting it. Use a separate reference
   and command ID per decision. For example, after explicit selection of the
   Workbench, MCP and generation, submit just that choice.

```powershell
$commandId = [guid]::NewGuid()
$decision = @{
    Expected = $current.active
    Commit = $step.commit
    ActivationId = $step.request_id
    Epoch = $step.epoch
    Stage = $step.stage
    Challenge = $step.challenge
    RequestId = $commandId
    ApprovalRef = $recordedOwnerDecision
}
& $submit @decision -Decision select -Capabilities workbench,mcp,generation
& $submit -Status -RequestId $commandId
```

Read `-Status` again after a timeout. A terminal receipt describes the
command. Refresh `-Current` for the next decision. Never silently replace
the challenge, retry an effect, auto-open or roll back. A disconnected
conversation can read the same status. Waiting has no overall deadline.

| Choice | Outcome to report before the next choice |
|---|---|
| `drain` or `cancel` | Stop new work, wait for current work and retain a database backup, or discard the staged change before draining. A held drain can be rechecked. |
| `load` | Repeat the final file handoff, database trial and idle checks. Load the target held with a fresh activation. Report evidence of the answering process. |
| `check` | Run independent probes, including the external observations below. Keep failed, paused and unverified rows closed. |
| `recheck` | Optionally name capabilities to refresh. Report newly lost prerequisites and earlier failures. No expansion beyond the confirmed subset. |
| `select` | Supply the **whole** desired subset. Show the computed prerequisites, exclusions and effect on existing admission. |
| `open` | Revalidate, prepare, record the grant and require acknowledgement. Check effective admission and every exclusion. |
| `ack` | Record receipt of the result. Acknowledging cannot grant additional access. |
| `repair` | Drain and verify the currently bound release again with a fresh activation. Available also when the rollback reader cannot load retained data. |
| `rollback` | Drain and stage the retained predecessor against current data. Confirm `load` separately. Repeat checks, selection and opening. |

Use only the offered `choices`. A failed or interrupted change stays held
after maintenance begins. A committed subset can resume after ordinary
reboot as its dependencies return. An outage suspends only affected work.
When a reboot interrupts a drain, first verify the old owner is gone and
the GPU queue is idle. A confirmed drain recheck lets the held incumbent
settle known interrupted local records without issuing generation or download
requests. Keep unresolved outcomes held. Review the original IDs and do
not resubmit a job or publication to clear a drain.
A new binding or an entry that never acknowledged needs fresh evidence
and owner consent. Keep the journal, activation records, snapshots, pending
bundles, fallback, live recipe changes and Discord history. Never restore
an old database or erase a receipt to simulate rollback.

## Clients and independent evidence

The stable operator commands use the protected Python 3.11 interpreter,
`-B -s -X utf8` and the installed `release_clients.py` beneath
`%ProgramFiles%\AI Drawing Services`. Keep `PYTHONPATH` and `PYTHONHOME`
unset. All evidence must refer to the actual current activation. Allow a
supervisor refresh (normally 30 seconds) or explicitly recheck. External
proofs expire after five minutes. A pending owner decision can wait longer.

- **Workbench** — Use a fresh tab at `http://127.0.0.1:5173/` and verify
  navigation, reload and original retrieval at `/gallery`. The production
  JavaScript pins its build and API activation, then renews its browser
  observation. An old tab stops writes. Preserve unsaved edits before reload.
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
  [ledger binding](../discord-bot/README.md) with `inspect-ledger`. Rehearse on
  a copy first. After explicit approval use `rebind --ledger <digest>
  --checkpoint <digest> --target <digest>`. Start `discord` held. Verify the
  local operator endpoint, guild commands, gateway and ledger without syncing
  commands or sending messages. Stop the prior owner cleanly during drain.
  Reconcile an unpaired ledger, an uncertain delivery, a missing drain receipt,
  a remaining Bot marker or a busy direct-effect marker before proceeding.
  Verify the actual external outcome and process ownership before clearing
  any stranded marker. Never replay a send to resolve uncertainty.
- **Direct API** — Use `direct GET /api/system/release` to prove the installed
  client. The same command accepts API paths and JSON on stdin for supported
  writes. Legacy scripts without pinned headers cannot start new work.
  Direct ComfyUI administration and Discord delivery have separate permits.
- **Project Skills** — Use `%ProgramData%\AI-Drawing-WindowsRelease\clients\project`
  as the stable production working directory. In the actual Codex session
  verify the uniquely resolved `ai-drawing-patreon` and `civitai-to-template`
  sources. From that project run
  `python -I -B -X utf8 .agents/skills/production.py "<absolute selected SKILL.md>" verify`.
  Stop there for deployment checks. A correct file alone cannot establish
  which instructions the model executed. Retain the returned pin only for
  the current invocation.
- **Codex task** — Keep the existing task paused. With separate consent,
  preserve ID, recurrence, model, reasoning, permissions and pause while
  changing only the working directory and prompt to the project and
  [short instruction](../.agents/skills/ai-drawing-patreon/task-prompt.txt).
  Keep the private creator mapping and account outside the release. Verify
  before and after through supported controls. Pass a fresh JSON readback
  on stdin to `verify-task --expected-id <existing-id>`. It uses `id`, `status`
  (`PAUSED` or `ACTIVE`), `executionEnvironment` (`local`), `cwds`, `prompt`,
  `rrule`, `model`, `reasoningEffort` and `permissions`. Preserve their values
  and types when normalizing the readback. Missing evidence stays unverified.
  The installer uses the original `task-fingerprint` from the same readback.
  Do not save raw task data or infer a successful future run from this check.

Never claim, capture, upload, publish, send or change the task as a probe.
An authorized future invocation refreshes the Skill and active task readback
before claiming. Codex controls frequency. Each invocation can take the
first ready batch, including after another success that day. No date or
execution-ID lock applies. An accepted claim retains only its original
deadline and ID-bound completion path during drain. A confirmed post leaves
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
2. Provision administrator-owned local Python 3.11, uv, Node, npm CLI and
   an offline wheel directory. Give the service read/execute access. The
   operator needs read/execute access to the base Python runtime. From a
   trusted build host prepare wheels for each of `backend.lock`, `mcp.lock`
   and `discord-bot.lock` in `scripts/windows-release` with Python 3.11 on
   Windows using `python -m pip download --only-binary=:all: --require-hashes -r <lock> -d <wheelhouse>`.
   Seed a dedicated npm cache from the approved `frontend/package-lock.json`
   with `npm --prefix frontend ci --ignore-scripts --cache <cache> --no-audit --no-fund`
   in a disposable checkout. Retain just cached packages and integrity data.
   Rehearse offline builds. Keep the protected incumbent and each sealed
   export. Do not patch environments in place.
3. In a separately approved window stop new work, settle accepted work
   and back up data. Isolate the specific old Vite instance, direct writers,
   old MCP sessions, Bot and duplicate launchers. Verify ports and process
   ownership. Stop the registered Backend after drain. Preserve its identity.
4. Place the reviewed installer, `service_runtime.py` and all `release_*.py` modules in
   the protected `release-bootstrap` directory. Use exact approved Git bytes.
   Prepare private `unified.json` there. Use absolute protected paths for
   `python`, `uv`, `node`, `npm_cli`, `wheelhouse` and `discord_token_file`
   (only the operator endpoint token, readable by the service). Include
   `enabled` as the reviewed list below. Set `mcp_client` to the actual
   registered client name and `task_binding_sha256` to the original
   `task-fingerprint` result. Missing external bindings stay unavailable.
   Optionally increase `min_free_bytes` above the 2 GiB default. Do not copy
   secrets into the JSON. A settings change after adoption requires attended
   reconciliation with the stored configuration digest.
5. Run `Install-UnifiedRelease.ps1 -ExpectedCommit <current-sha> -OperatorAccount <account> -LegacyWritersIsolated -WhatIf`
   from that protected directory in elevated PowerShell 7. Verify access and
   the exact revision before running the same approved command without
   `-WhatIf`. The installer backs up protected modules and settings and
   leaves the service stopped. Seed the created `npm-cache` with the prepared
   packages. Verify inherited rights. The service owns `clients`, the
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
| Entrypoints | `workbench`, `mcp`, `discord`, `direct`, `patreon`, `civitai` |
| Services | `comfy` for `generation` and `history`, `generation` for `series` |
| Independent operations | `library`, `resources`, `training`, `caption`, `publishing` |
| Additional controls | `automation` requires `patreon`, `delivery` requires `discord`, `comfy_admin` requires `mcp` and `comfy` |

Include all dependencies in `enabled`. A dependency never authorizes an
excluded entry. Every new writer requires its own entry and operation.
