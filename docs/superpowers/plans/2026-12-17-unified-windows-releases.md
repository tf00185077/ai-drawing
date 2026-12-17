# Phase 6.6 unified Windows releases implementation plan

> **For agentic workers** · Use superpowers:subagent-driven-development.
> Check off each completed step and arrange independent review.

**Goal** · Stage one exact release and let the owner open verified capabilities.

**Architecture** · A protected Windows service owns durable decisions. Managed
processes pin identities, perform independent probes and enforce the selected subset.

**Tech Stack** · Windows, PowerShell, Python 3.11, FastAPI, React, Vite, MCP, Discord.

**Spec** · [Approved design](../specs/2026-12-17-unified-windows-release-design.md)
· [First check](../../tasks/p66-00-first-check/evidence.md) · [Phase and exit](../../roadmap/PHASE-6.6.md)

**Operating update · 2026-12-18** · For routine deployments after adoption,
follow the [operator procedure](../../unified-releases.md). After export and
push, ask once to deploy current `main`. Codex submits the individual steps
through `ack` under that approval. The launcher validates each step. Preserve
the entire approved scope and existing exclusions. The approval covers a
verified Discord ledger rebind limited to the new version's directory and
source. Skip interim updates and prompts. Report completion once, or stop
and report an exception for changed scope, failed required checks or unsafe
changes. Rollback requires a separate owner decision.

## Global Constraints

Work under the isolated Windows checkout only. Preserve Phase 6.5 and unmanaged
behavior when the new mode is absent. Use the existing service, Python 3.11,
React/Vite and stdio. No real switch, login, message, claim, generation, task
change or secrets. The launcher cannot open or roll back pending maintenance
on its own. Keep independent checks and the owner-approved scope. No age-based
expiry, scheduler binding, Skill edits, additional GPU check or configuration
fingerprint. A disabled operation stays closed. Keep code and docs in English and test business behavior only.

## Review Focus

- Restart after loading a candidate must preserve maintenance.
- Stale clients cannot acquire a new identity just by reading status.
- An inaccessible Bot leaves independent operations selectable.
- A claim started before drain keeps its original authorization.
- Failed archive or uncertain remote sends must never replay the external action.

### Shared contract

An opt-in admin setting `unified` on windows-release.json names a protected
configuration. The coordinator owns `status/unified.json` and the matching
private journal. Inject `AI_DRAWING_RELEASE_STATE` (absolute JSON path),
`AI_DRAWING_RELEASE_EPOCH` (unique activation string) and `AI_DRAWING_RELEASE_ID`
(full Git commit) into managed processes. No new state variable means legacy.
Each process pins its identity at startup. Read the current snapshot again
before effects. An unreadable snapshot or mismatch closes managed effects.

`GET /api/system/release` is read-only even while held, exposing the sanitized
snapshot plus `loaded_commit` and `loaded_epoch` from Backend startup.
Top-level snapshot keys are `request_id,commit,tree,epoch,stage,challenge,
previous,enabled,selected,opened,checks` (previous is prior commit or null).
`checks` is a list of objects `{id,status,observed,reason,hint,source,checked_at}`,
status `passed|failed|unverified|paused|disabled`. The three lists contain
flat capability IDs. `stage` is `staged|draining|drained|loaded|checked|selected|opening|open|partial|blocked`.
`opened` alone governs serving. A tagged writer requires entry and operation.
Entries `workbench,mcp,discord,direct`, informational file checks
`patreon,civitai`, operations
`library,generation,series,resources,training,caption,history,publishing,automation,delivery,comfy_admin`,
shared prerequisites `backend,data,comfy`. Every request for new managed
effects carries `X-AI-Drawing-Client`, `X-AI-Drawing-Commit` and
`X-AI-Drawing-Epoch`. They select version checks in addition to existing
authentication. Untagged clients keep the operation's normal access. Reject
partial and stale tags. The original publisher can still check the queue,
read attempts and settle its active claim during drain.

Trusted launcher exports immutable clients under `<root>/clients/<commit>`.
The service calls `release_bundle.prepare(store, binding, settings) -> dict`
and `release_bundle.probe(store, binding, settings, state) -> list[dict]` for
fresh observations. Settings is the unified config dict. State is the public
snapshot above. Bundle preparation returns JSON-safe manifest, raises
`ReleaseError` on unsafe staging. Probe returns independent rows. Operator
evidence uses a separate reviewed inbox, keyed to request and epoch.
`AI_DRAWING_RELEASE_STATE` always points at the public snapshot. The
production frontend embeds `VITE_RELEASE_ID` when built. Capture the loaded
epoch once, never retag a stale client. Local clients must report actual
identity via a dedicated non-mutating path.

### Task 1 — Interactive launcher

**Files** · scripts/windows-release/release_monitor.py, release_journal.py, release_store.py, Submit-WindowsRelease.ps1, new release_unified.py and tests/test_release_unified.py

- [x] Reproduce in an isolated business test and verify failure when a pending activation restarts closed, wrong or repeated confirmations cannot advance, a failed Bot permits explicitly selected generation, rollback is owner-only.
- [x] Implement the opt-in coordinator in the monitor and PowerShell controls. Use the existing exact request, journal, candidate trial, carry-forward, migration and owned child. Persist stages, decisions, history, dependency closure, recheck, same-version repair, opening acknowledgements and rollback. Call the bundle API above. Keep legacy installations functional.
- [x] Run `python -m pytest -c pytest.ini scripts/windows-release/tests -q --timeout=60`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Task 2 — Backend admission

**Files** · backend/app/main.py, maintenance.py, new release_policy.py, backend/tests/test_release_policy.py

- [x] Verify that legacy calls work for open operations, stale tags are rejected, unrelated failures stay isolated and the existing publisher can finish during drain.
- [x] Implement snapshot reader, safe status, request classification, worker selection and drain. Preserve current auth. Serve fresh observation of identity even held. Gate autonomous producers on selection changes and avoid GET side effects in probes.
- [x] Run `python -m pytest -c pytest.ini backend/tests/test_release_policy.py -q --timeout=60`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Task 3 — Discord ownership and readiness

**Files** · discord-bot/bot/main.py, maintenance.py, operator_api.py, delivery.py, config.py, publishing.py, client modules, new release.py and discord-bot/tests/test_release.py

- [x] Reproduce in an isolated business test and verify failure when a held Bot cannot send, uncertain sends and history survive rebind, stale client cannot deliver.
- [x] Implement managed gateway/readiness without sync or sending, gated effects and tagged clients. Expose authenticated status with actual commit, epoch, ready, commands and ledger state. Implement explicit locked, recoverable ledger pair rebind with expected digests and preserved holds.
- [x] Run `python -m pytest -c pytest.ini discord-bot/tests -q --timeout=60`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Task 4 — MCP and project Skills

**Files** · mcp-server/mcp_server/, mcp-server/tests/test_release.py, scripts/windows-release/release_build.py and publisher/README.md

- [x] Reproduce in an isolated business test and verify failure when direct administration and delivery blocked when stale, health still works, outgoing requests carry pinned identity.
- [x] Tag clients, return loaded identity through health, enforce direct permits and copy the original Skill files unchanged. No execution ID or daily skip. Preserve folder capture and recovery. Report Skill file checks separately. Leave Codex tasks untouched.
- [x] Run `python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Task 5 — Workbench

**Files** · frontend/src/, frontend/vite.config.js and frontend tests

- [x] Reproduce in an isolated business test and verify failure when old tab cannot send under a new build or epoch and the checklist shows partial results.
- [x] Embed build ID, pin identity and tag managed requests including multipart. Implement read-only system panel in Traditional Chinese and visible stale tab feedback. Preserve forms and Gallery paths. Keep Vite developer workflow isolated.
- [x] Run `npm --prefix frontend test` and `npm --prefix frontend run build`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Task 6 — Verified bundles and adoption

**Files** · scripts/windows-release/release_bundle.py, release_clients.py, protected setup scripts, scripts/windows-release/tests/test_release_bundle.py, docs/setup.md

- [x] Reproduce in an isolated business test and verify failure when altered bundle cannot activate, absent client evidence leaves individual checks unknown and stale reports cannot open a capability.
- [x] Implement prepare/probe contract, fixed operator launch paths, isolated dependency builds, snapshot-bound observation and independent status, immutable exports and production static serving. Integrate actual clients and rehearsal, document protected upgrade and the external task boundary.
- [x] Run `python -m pytest -c pytest.ini scripts/windows-release/tests -q --timeout=60`. Expect the new behavior to pass. Compare existing failures with baseline.
- [x] Commit scoped paths and review the task diff.

### Final verification

See the [Windows review record](../../tasks/p66-01-unified-releases/evidence.md)
for the results and outstanding production checks.

- [x] Compare Windows regression suites with the untouched base. Review changes across all six tasks, address defects and repeat the affected checks.
- [x] Distinguish isolated evidence from the future attended deployment, three real switches, reboot and retrieval checks in the phase brief.
