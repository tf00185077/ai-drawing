# Phase 4.5 — Finish the Windows-local migration

**Role.** Qualify the permanent Windows RTX 4070 Ti deployment before the first
Phase 5 training run. **Depends on** the accepted Phase 4 Windows flow.
**Status.** The [Windows production exit](../windows-local-migration.md#phase-45-production-acceptance)
was verified on 2026-12-08. The
[candidate record](../windows-local-migration.md#phase-45-candidate-verification)
covers the isolated baseline and trainer readiness checks.

The [owner direction](../requests/2026-12-08-phase-4-5.md) calls for direct
Backend verification and an intent-based MCP surface. The
[Backend audit](../backend-windows-audit.md) records 52 directly checked
operations. The [MCP catalog history](../mcp-windows-audit.md#catalog-history)
records 33 public tools after p2-14 and 34 after Phase 4 added
`image_to_video`. Phase 4.5 keeps those 34, including the existing
`resource_register` name, and qualifies registration for use. The owner also
requires native Windows Discord, retirement of the two historical scripts
listed below, and two image acceptance runs with change-triggered video tests.
The [owner direction](../requests/2026-12-08-phase-4-5.md) records the
request and acceptance decisions.

## 1. Record the Windows baseline and verify deployment paths

- Run the [direct Backend matrix](../backend-windows-audit.md) against an
  isolated Windows database, Gallery and model roots. Record the method,
  path and behavior for each check. Stub external effects such as CUDA,
  provider downloads and the paused LAN worker. Compare the targeted regression
  results with unchanged Windows source before the implementation.
- Compare the effective settings in `backend/app/config.py`,
  `mcp-server/mcp_server/config.py` and `scripts/run-mcp-server.bat` with the
  [Windows runbook](../setup.md#windows-local-deployment). Check
  `DATABASE_URL`, `GALLERY_DIR`, `OUTPUT_DIR`, the configured ComfyUI model
  and input roots, `MCP_BACKEND_API_URL`, `MCP_COMFYUI_API_URL`,
  `MCP_GALLERY_DIR`, `NVIDIA_WORKER_URL` and the effective `ffprobe`.
  Correct a startup binding in private configuration if it resolves to a
  Mac-only, nonexistent or unintended location or selects a different host.
  Keep worker configuration empty for the native stack. Adjust the launch
  path or defaults only if the documented setting fails to reach the active
  process. Restart and confirm `/health`, `/openapi.json`, CUDA and loaded
  nodes through ComfyUI, and retrieval of a known migrated original.
- Follow the [migration checklist](../windows-local-migration.md#copy-and-verify-the-data)
  for a consistent SQLite backup and restore to a separate candidate file.
  Run `PRAGMA quick_check` on the backup and candidate. Inventory
  `downloaded_resources` by resource ID, role, original path and verified hash,
  and verify `generated_images.image_path` and
  `generated_artifacts.gallery_path` against existing media without guessing
  identity from filenames. Use the 95 imported resource rows as the migration
  inventory, and report missing or ambiguous matches as unresolved.
- When a resource has a single verified role-and-hash match, record the proposed
  before/after values for `downloaded_resources.local_path` and
  `storage_root` before applying any rebinding. Apply only those verified
  bindings on the restored candidate in a transaction and confirm the row
  counts, IDs, hashes, Gallery paths and provenance. Trial the candidate
  through a private database override. Use the candidate as the active Windows
  database for both exit runs once it passes the checks, and keep the previous
  database in place. A failed check rolls back the candidate transaction or
  restores the previous database binding with the Backend stopped. Missing,
  conflicting and historical Gallery records stay intact.
  This phase does not use cleanup deletes, overwrite originals or modify
  production Gallery rows.

## 2. Make Gallery and wait regression checks portable

- Fix the four cases in `mcp-server/tests/test_gallery_content.py`. The
  root-alias test `test_exact_png_metadata_default_and_root_symlink` should
  always exercise normal configured-root reads and add the alias assertion
  with Windows directory-junction or supported symlink coverage.
  `test_content_failures[fifo-unavailable]` runs a FIFO where supported
  and exercises Windows rejection of a non-regular file via the native
  reader boundary. Preserve the native path-containment behavior in
  `test_opened_file_race_and_symlink_escape` and
  `test_intermediate_directory_swap_detects_actual_open` with Windows
  reparse-point fixtures where permitted or an injected open/handle
  resolution result when privileges are unavailable. Keep the POSIX path
  cases where supported. A Windows fixture must still exercise the
  behavior the POSIX fixture checked.
- For `test_pending_timeout_then_same_id_recovery_without_mutations` in
  `mcp-server/tests/test_wait_for_job.py`, control the deadline so the first
  call deterministically reports the pending job. Assert the recovery returns
  the same completed ID and records only reads. Remove the exact total poll
  count tied to a 25 ms scheduling window. Preserve the overall deadline
  coverage in the separate deadline tests and repeat the four
  generation/training and queued/running combinations on Windows.
- Keep canonical artifact IDs distinct from legacy Gallery image IDs. If the
  native read reveals a product regression, correct the failed mapping at
  `backend/app/core/gallery_paths.py`, `backend/app/api/gallery.py`, or
  the applicable MCP boundary in `tools/gallery.py`, `media_locators.py`
  or `gallery_content.py`. Use the current normalization and containment
  logic and add one regression per changed behavior. Compare a migrated
  original PNG and a fresh PNG by ID, host path and decoded bytes. Exercise
  Gallery JSON and CSV exports directly. Apply the video trigger below to
  changes that affect shared Gallery or media retrieval.

## 3. Qualify the existing resource registration tool on Windows

- Approve the registered `resource_register` workflow for Civitai-known
  local files and keep its existing POST, resource roles, idempotency and
  Civitai file-by-hash identity. In
  `backend/app/services/resource_registration.py`, use the Windows binary
  read flag at the existing descriptor open in `work`. Preserve the file
  identity, live byte-count and role-root checks. Add a Backend regression
  through the existing registration boundary with a Windows fixture whose
  raw byte count and SHA-256 must match what reaches the lookup. Stub the
  Civitai response to prove the resulting registration record.
- In `mcp-server/tests/test_intent_boundary.py`, supply
  `resource_register` with a valid host-native absolute fixture path, a
  supported role and a valid idempotency key. Require the three
  `test_catalog_registered_success_failure_envelope` instances
  `[None-resource_register]`, `[http-resource_register]` and
  `[connection-resource_register]` to reach the real MCP wrapper transport
  and pass. Preserve SDK rejection before HTTP for invalid arguments.
- On Windows, verify one known installed Civitai resource through the
  registered Codex MCP server. Capture the registration job ID, follow it
  through `wait_for_job`, and match the registered ID, role and hash through
  `resource_records`. Repeat the same registration key to verify reuse.
  Keep the list, wrapper registry and `docs/mcp.md` aligned and confirm
  the same 34 names after the change. Update the active frozen-status wording
  and failing-test backlog once the exit verifies this tool.
- Verify the hard-link destinations used by
  `backend/app/services/civitai_safe_download.py` and `lora_delivery.py`
  using bounded scratch files in the intended model storage. Check the
  acquired file's role directory and hash. If the probe fails on Windows,
  bind the staging and publication locations to the same local NTFS
  volume and re-run the probe without relocating existing files as cleanup.
  Leave registration of newly trained, non-Civitai LoRAs to Phase 5.

## 4. Keep direct Backend coverage and fix caption locators

- Keep the no-MCP Backend operations independent of the tool catalog. Re-run
  the [52-operation matrix](../backend-windows-audit.md), including Gallery
  exports, queue and workflow reads, Prompt Library, presets and dataset
  preparation. Exercise legacy generation and paused LAN-worker routes with
  isolated state.
- In `backend/app/api/lora_docs.py`, serialize nested caption locators in
  `_resolve_image_and_caption` and `list_folder_files` with forward-slash
  relative paths. Use resolved Path containment for the file access guard
  in the same resolver. Add a direct Windows regression that lists a nested
  caption, reads and updates it by the returned locator, and checks the
  saved bytes and the dataset root boundary. Compare JSON and ZIP paths
  against the existing fixture. Probe the configured caption LLM's access to
  the Windows source path through the existing caption endpoint and record
  its result separately from Offline tests.
- In `mcp-server/mcp_server/tools/comfyui_nodes.py`, replace the retired
  `mcp_ping` recovery hint with the existing `health` tool. Verify the
  restart hint through the registered wrapper and use `health` after an
  attended native ComfyUI restart.

## 5. Run the existing Discord bot on native Windows

- Port `discord-bot/bot/attempt_store.py` to a platform-specific
  nonblocking ownership lock while preserving the existing ledger and
  checkpoint schema. Use a Windows byte-range lock on the same owner
  sidecar, retaining its handle until close and releasing it on failed
  startup. Keep the POSIX lock for POSIX deployments. Use Windows-compatible
  no-follow/reparse-point and file-identity checks at this protected storage
  boundary. Flush the temporary file, then use the native equivalent of
  same-directory durable replace for the ledger and checkpoint. Preserve
  failure holds and the existing check that detects a replaced/restored
  ledger. In `discord-bot/bot/main.py::run_bot`, route Windows console stop
  handling to the existing async drain and shutdown path instead of using
  the POSIX-only loop signal registration.
- Use an isolated bot ledger and explicit process settings or absolute
  `DISCORD_CONFIG_FILE`. Configure the Windows Backend URL and keep the
  operator listener on loopback with the configured token and allowlisted
  aliases. Follow the [ledger rules](../memory/discord-bot-config-and-ledger.md).
  Provision only a fresh ledger, and preserve any existing ledger and
  checkpoint as a paired backup. For history whose binding changes with
  migration, verify the backup and preserve its ledger ID, attempts and holds
  in any proposed rebind on an isolated copy. Keep the live bot closed until
  its intended ledger passes validation.
- Verify native import/start/stop, two-process single ownership, reopen after
  a normal stop, and held or incomplete delivery recovery with Windows
  fixtures. Record duplicate-delivery protection and an allowlisted delivery
  through the existing operator path using isolated or explicitly authorized
  Discord test destinations. Confirm access outside the allowlist is rejected.
  Update the native start/stop and ledger configuration in
  `discord-bot/README.md` and `docs/setup.md`. The existing image and result
  commands are in scope. Frozen Argus MLX and legacy Discord video commands
  remain outside the native Windows qualification.

## 6. Retire old entry points and verify Phase 5 readiness

- Remove `scripts/tmux-services.sh` and `scripts/mcp_smoke_mac.py` during
  implementation. Use the documented native process startup and registered
  Codex MCP verification. Check active references with `git grep` and
  update `docs/mcp.md`, `docs/mcp-windows-audit.md` and the
  [migration checklist](../windows-local-migration.md) to identify the
  supported route. Close the legacy smoke-driver backlog entry when the
  script is removed. Preserve historical Phase 2 logs, evidence and task
  records as recorded runs. Keep `scripts/run-mcp-server.sh` for macOS and
  Linux clients. It launches the stdio server with Bash and uv.
- Historical Mac Anima helpers stay archived on the Mac path. Legacy
  `/Volumes` video staging settings, FILM MPS/CPU selection and Argus MLX
  remain scoped to the frozen legacy video callers. Phase 3 and 3.5
  LAN-worker work stays paused.
- Identify one small owner dataset, one installed base model and the
  writable Windows data, output and LoRA publication roots. Verify
  `SD_SCRIPTS_PYTHON`, CUDA and the required model components. Use direct
  dataset inspection and the existing `lora_training_decision_preflight`
  for readiness. The first actual training run, native cancellation of a
  running trainer, and registration of its non-Civitai record are Phase 5
  work. Prompt-dashboard changes remain outside this phase.

## Exit and demo

- The seven recorded Windows failures and the targeted same-ID wait
  regression cases pass. The changed behavior in resource registration,
  caption locators, ComfyUI recovery and native Discord has a passing focused
  Windows check. Applicable offline checks introduce no additional failures
  compared with the unchanged Windows baseline. Report offline checks,
  service startup, actual generation and artifact retrieval separately.
- Complete **two** consecutive native Windows runs with zero manual fixes.
  Each submits one resource-ID image using the registered Codex MCP server,
  retrieves the persisted original PNG, and exercises a planned direct
  Backend or browser case from the coverage matrix. Include a native restart
  and retrieval of a migrated original across the two runs. Capture each job
  ID and query it after a timeout before considering a resubmission.
- Run a fresh fixed Phase 4 image-to-video check **each time relevant
  functionality changes**. This includes changes to video submission,
  workflows or model binding, encoding or probe behavior, and recording or
  Gallery/MCP retrieval paths shared by video. Generate the MP4, open it and
  its linked original still from Gallery, and record the evidence for the
  affected change. An image run may include that check. The two image runs
  carry no independent MP4 requirement.
- Record native Discord readiness, the registration evidence and Phase 5
  dataset, base model and trainer readiness. Show the running Windows
  stack, direct Backend result and returned media. Include the MP4 evidence
  when the video trigger applies. Phase 5 starts after the exit is recorded.
