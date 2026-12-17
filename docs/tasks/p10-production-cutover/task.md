# Phase 10 Windows production cutover and acceptance

Prepared on 2026-12-10. Follow the [Phase 10 plan](../../superpowers/plans/2026-12-10-daily-patreon-publishing.md#task-8-release-and-exit-runs-last) and the [Phase 6.5 release rules](../../roadmap/PHASE-6.5.md).

## Done when

- The existing `AIDrawingBackend` has a confirmed managed binding and starts after reboot.
- The ordinary Windows operator submits approved Backend releases and recovery requests. The Windows service performs the protected work as `LocalService`.
- The migrated Backend, Workbench, MCP, Discord and unattended Patreon publisher pass the live checks below and Phase 10 completes three consecutive Taipei daily posts with zero manual fixes.

## Production preflight

| Check | Observed on Windows |
|---|---|
| Incumbent | WinSW `AIDrawingBackend`, `LocalService`, delayed automatic start. The installed marker and checkout match `75418e7818b880e99357a87bd57ee2544f03330c`, tree `058ef6cdc39a6801a04e78bb6e012d022dc5f58f`. Backend healthy. |
| Managed launcher | `-Current` returned `not_found`. The standard release root and options file were absent. The operator shell was unelevated. The installed manifest passed the held Phase 8 binding preflight. |
| Work to drain | Backend and ComfyUI queues empty. Trainer idle with 0 tracked and 408 untracked nonterminal records. The bootstrap and managed drain require durable trainer idleness. |
| Recipe carry-forward | Workbench's `/api/recipes` reports 24 checkout-backed recipes. All 24 files and all 15 live recipe/workflow deltas match the Phase 8 candidate after normalizing line endings. The configured external prompt library serves separate library data and keeps its own binding. |
| Actual SQLite copy | The launcher's read-only online snapshot and named migration passed `quick_check`. Exact existing schema and values matched across 22 tables and 9,642 rows. Five tables and five indexes were added. Reapplication matched exactly. A separate held ASGI startup on an actual-data copy matched the expected schema and rows. Health, Gallery listing and recipe listing returned 200 against scratch roots. A publish claim returned 503. Both temporary copies were cleared. |
| Former publisher | The documented dedicated Chrome profile and production schedule were absent. An ordinary-account `-PrintDefinition` validated password logon, least privilege, a 15-minute tick, `IgnoreNew` and `StartWhenAvailable`. Codex has since replaced this task. |

The prepared `phase10-release-bootstrap-a6f8e90.zip` contains eight byte-verified launcher files from `a6f8e901c4e714c5011e8b9fd38493158f1e0b83`. SHA-256 `9baf04b96e252783c6811648963ad6cde6584fbbb8f601caa5094d64cf228300`. The [candidate verification](../p10-candidate-verification/evidence.md) covers isolated service startup, original retrieval, predecessor recovery and admission drain.

## Activation order

1. **Reconcile historical trainer work.** Confirm whether the 408 untracked records are abandoned. If approved, cancel only that verified set through the existing LoRA cancellation API and retain their terminal history. Recheck for zero durable nonterminal jobs, empty Backend and ComfyUI queues, and healthy originals before opening a maintenance window.
2. **One-time administrative installation.** Pause client submissions, Workbench writes and external producers before this step and through attended legacy bootstrap. Recheck the incumbent and live recipe, workflow and legacy preset bytes. Use the protected [setup procedure](../../setup.md) to place and verify the reviewed launcher package under the existing service's `release-bootstrap` directory. Supply the incumbent commit and tree plus the separately approved Phase 8 bootstrap tuple. The candidate already incorporating observed live recipe bytes is `c953cfe351c805513b09dbde58891ec32bc6a242`, tree `8fa34dc4612b94d53a797b7a10d991a839515bda`. If the data changes before bootstrap approval, take a verified legacy file inventory and copy, then reconcile it in the authoring checkout. The ordinary managed export becomes available after bootstrap. Keep the installer backup and verify that the existing service resumes on Phase 7 after the installation restart.
3. **Ordinary-account bootstrap.** From unelevated PowerShell, use `Submit-WindowsRelease.ps1 -CheckInstallation` and verify `installation_verified`. Submit the exact approved `-Bootstrap` tuple. Record the request ID and read back `-Status`; inspect that same ID after a timeout before considering a new request. Require `-Current` to report the Phase 8 commit, managed admission and admission open. Verify Gallery original and recipe readback through the matched clients.
4. **Ordinary-account Phase 9 transition.** Export recipes with `-ExportRecipes -Expected <phase8>`, apply the export and verify the live legacy preset and workflow recovery copy. Rehearse Discord ledger rebinding on a copy. Drain and stop the incumbent bot, then take and verify a fresh ledger and checkpoint pair. Approve and submit the exact Phase 9 revision through normal intake, then pair the matching Workbench build, registered MCP and resynced Discord bot. Complete the [Phase 9 Windows acceptance and recovery](../../../plans/shared-image-styles.md) while keeping release order and data retirement explicit.
5. **Ordinary-account Phase 10 release.** Keep the external publisher disabled. Drain and stop the bot, then verify a fresh ledger and checkpoint backup for the Phase 10 rebind. Keep client writes paused during pairing. Export the confirmed Phase 9 live recipes and commit the changes in the Phase 10 authoring checkout before asking CTY to approve the predecessor, exact incoming commit/tree, export ID and `phase10-publishing-v1`. Rehearse the actual confirmed predecessor database and compatible recovery. Submit the approved tuple with `-MigrationId phase10-publishing-v1`, verify the active receipt and match the Workbench, MCP and Discord revisions before reopening client writes. Keep the verified predecessor snapshot and the publishing additions across rollback.

Evidence for unelevated switching includes the operator token, request receipts, exact revisions, `-Current`, original retrieval and a tested approved recovery request. A failed activation returns to the predecessor automatically. Recovery after a confirmed switch is a new ordinary release with a fresh export, a compatible exact revision, separate approval and a new request ID. Use a shared-format revision after Phase 9 recipe writes, and preserve the additive publishing tables and rows when recovering from Phase 10. Normal releases supported by the installed policy use the ordinary account. Changes to the protected launcher or its migration policy have their own administrative maintenance window.

## Acceptance before enabling scheduled publication

- Verify production Backend health, one Windows-local generation and the corresponding Gallery original. Verify existing recipe readback, shared-style `/draw` and `/result`, and paired Discord ledger continuity.
- Through Workbench, registered MCP and authorized age-restricted Discord, exercise owner approval, ordered batch placement, withdrawal, paid tier, pause and exact-attempt recovery. Use isolated fixtures for concurrent claims, same-day runs, lease expiry, lost response and idempotency probes. Verify notification delivery and acknowledgment separately.
- Check the local Codex job, owner session, Ego Lite login and installed skills against the [current setup](../../../publisher/README.md). Keep the legacy Windows publisher tasks disabled. Verify a paused or empty queue produces no Patreon draft.
- For an authorized live post, follow the [Patreon skill](../../../publisher/codex/patreon-publish/SKILL.md) and [Gallery reference](../../../publisher/codex/patreon-publish/references/gallery.md).
- Obtain CTY's approval for the production schedule after the paired services and rehearsal pass. Enable it with owner-approved ready batches. Record three consecutive Taipei daily runs with release, date, batch, attempt, post URL, count, order, tier and zero manual fixes. Record the owner's demo verdict and the existing Remove decision.

Exact approval of the protected installer change, the bootstrap and each release is a production action. This preparation used read-only inspection, local artifacts and scratch tests.
