# Phase 4.5 — Finish the Windows-local migration

**Role.** Qualify the permanent Windows RTX 4070 Ti deployment before the first
Phase 5 training run. **Depends on** the accepted Phase 4 Windows flow and the
[Windows audit](../mcp-windows-audit.md). The [owner direction](../requests/2026-12-08-phase-4-5.md)
calls for separate direct Backend verification and keeps the MCP surface based
on user intent.

**Status.** Plan and baseline checks. Implementation and exit runs are pending.

## First check

Run the direct Backend checks with an isolated Windows database, model roots
and file stores. Record each method and path with its observed behavior. Use
stubs only for external effects such as CUDA, provider downloads and the paused
LAN worker. Compare Windows test failures with an unchanged source candidate.
On the running stack, check the effective Backend, ComfyUI, MCP and Gallery
bindings and retrieve one existing local and one migrated artifact. Report the
offline result separately from the service and artifact results.

## Work and verification

| Work | Changes and boundaries | Windows verification |
|---|---|---|
| **p4.5-01 · Native startup and data paths** | Verify the [Windows setup](../setup.md#windows-local-deployment) and [migration checklist](../windows-local-migration.md) against the effective deployment. Inspect `backend/app/config.py`, `mcp-server/mcp_server/config.py`, `scripts/run-mcp-server.bat` and any setting that the active stack still inherits from the Mac. Use the project's host path settings for SQLite, Gallery, model roles, output and `ffprobe`. Document and fix the active launch path only where a restart demonstrates a bad default. Keep legacy Mac video configuration scoped to its frozen callers. | Start or restart the native Backend and reconnect Codex using the Windows guide. Check `/health`, `/openapi.json`, ComfyUI CUDA and the runtime `ffprobe`. Verify the same database, worker unconfigured, expected node names and correctly bound model files. Reconcile missing or ambiguous migrated rows without overwriting existing data. |
| **p4.5-02 · Gallery locators and Windows regression tests** | Check `backend/app/core/gallery_paths.py`, `backend/app/api/gallery.py`, `mcp-server/mcp_server/tools/gallery.py`, `media_locators.py` and `gallery_content.py`. Fix inconsistent separators or original-artifact resolution only where reproduced. Keep Gallery image IDs and artifact IDs separate and preserve path containment. Update existing Windows-incompatible fixtures where a Windows equivalent can test the same rule. For the flaky `wait_for_job` cases, assert the same-ID recovery and absence of mutations without relying on the exact poll count inside 25 ms. | Retrieve a migrated original PNG, a fresh original PNG and a linked MP4. Verify bytes or decodability, correct ID and Windows host path. Check Gallery JSON/CSV export directly. Rerun the affected fixtures and deadline scenarios against current and unchanged Windows source. |
| **p4.5-03 · Windows model storage and existing registration** | Verify the active `civitai_resource_acquire` publication directory supports the hard links used by `backend/app/services/civitai_safe_download.py`. Check the corresponding Phase 5 output location against `lora_delivery.py`. `resource_register` remains a frozen public WIP. Decide explicitly whether it stays public, is retired, or is approved for use. If approved, correct the Windows binary open in `resource_registration.py` and keep Civitai-by-hash semantics. The local LoRA resource record belongs to Phase 5. | Prove an isolated Windows binary file preserves size and SHA-256 through the registration reader if that work is opened. Use a scratch destination for a bounded acquisition/publication check and verify the role root and hash. On the real model storage, verify hard-link capability before relying on publication. Use existing `wait_for_job` and `resource_records` for a retained supported workflow. |
| **p4.5-04 · Direct Backend coverage** | Keep the [Backend-only matrix](../backend-windows-audit.md) separate from MCP. Fix the reproduced mixed separators in nested caption locators in `backend/app/api/lora_docs.py`. Keep public relative locators portable and disk paths native. Maintain direct cases for Gallery export, queue and workflow reads, Prompt Library and preset storage, and dataset preparation. Keep legacy generation and LAN-worker routes as isolated checks. | Run the applicable Backend business-logic tests or direct isolated `TestClient` checks. For a nested caption, list it and read and update it by the returned locator, then verify the saved file. Compare JSON and ZIP paths with the fixture. Include at least one direct Windows Backend or browser check in each final series. |
| **p4.5-05 · Optional Discord compatibility and legacy boundaries** | `discord-bot/bot/attempt_store.py` imports Unix `fcntl` and uses Unix-specific file-open and directory-sync behavior. If native Discord delivery is needed, port the ledger lock and atomic-write behavior while preserving deduplication, recovery and allowlisted delivery. Keep Argus MLX and legacy Discord video frozen. A ComfyUI Manager restart should refer operators to existing `health`, replacing the retired `mcp_ping` hint in `comfyui_nodes.py`. | For a Discord port, run a native import/startup with a local fixture, exercise single-owner locking, duplicate attempts and recovery, and separately record any explicitly authorized delivery. When Discord remains optional, record it as excluded from the local path. For Manager restart, verify the existing `health` tool observes recovery on Windows. |
| **p4.5-06 · Phase 5 readiness** | Identify one small owner dataset, one already-available base model and writable Windows data, output and LoRA publication roots. Verify `SD_SCRIPTS_PYTHON`, Windows CUDA availability and all required model components. Fix only environment or path blockers needed for readiness. Leave trainer recipe and resource-record implementation in Phase 5. | Use Backend dataset inspection and the existing `lora_training_decision_preflight` with a real Windows dataset. Capture the reported readiness and verify that the intended Python process sees the GPU and the dataset folders. An actual training run is the Phase 5 first check. |

## MCP boundary and exclusions

The current catalog has 34 public names, including the approved `image_to_video`
tool and frozen `resource_register`. Preserve the current names during this
phase unless CTY decides the frozen tool's disposition. Add no tools for route
coverage. Keep Phase 3 and 3.5 paused and keep legacy Mac-specific video,
deployed models, datasets, files and historical Gallery records intact. Leave
trainer changes and prompt-dashboard features to their own phases.

## Exit and demo

- Applicable Windows offline checks add no failures against the same-platform
  baseline. Record any remaining baseline and timing-sensitive failures.
- Complete three consecutive Windows runs with zero manual fixes. Each run
  uses the documented native stack, submits one existing resource-ID image
  through MCP, retrieves the PNG, and verifies a planned direct Backend or
  browser task from the coverage matrix. The planned direct calls are part of
  these cases. Unplanned workarounds count as manual fixes. Include a native
  restart, an existing migrated original and a fresh Phase 4 MP4 with its
  original still across the series.
- Record the Phase 5 dataset, model and trainer readiness. The demo shows the
  running Windows stack, direct Backend check, returned media and the preflight
  evidence. Phase 5 starts after this exit is recorded.
