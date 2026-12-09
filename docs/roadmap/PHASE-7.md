# Phase 7 — Windows service startup and job resources

> For implementation, use superpowers:subagent-driven-development or
> superpowers:executing-plans once the First check supports the task specs.

**Role and goal.** Deployment reliability. The registered ComfyUI and Backend
services and the Codex MCP server start with usable service paths, including an
empty model inventory. When an operation requires an unavailable resource, it
reports the affected dependency and a recovery hint.

**Architecture.** Keep the Windows-native supervisor, ComfyUI, FastAPI,
SQLite and stdio MCP on the RTX 4070 Ti host. The supervisor validates executable
and storage readiness. Each feature owns its resource admission and runtime
errors. MCP presents those results through its existing tool contracts.

**Owner direction.** See the [creation intent](../requests/2026-12-09-phase-7-service-startup.md)
and the [owner wording for review](../../plans/PHASE-7.req.md).

**Depends on.** Existing Windows-local service and MCP operation, accepted image
and Gallery contracts, and the owner's E: handoff below. CTY authorized Phase 7
to proceed on the installed Windows services after that handoff. Phase 6.5
installation and verification can remain pending. Use the current
administrator-approved Windows service procedure while the legacy binding is
active and the approved release procedure if Phase 6.5 is already active.

**Status.** Technical exit met 2026-12-09. CTY approved the exact Windows
Backend revision `75418e7`. The
[production acceptance](../tasks/p7-06-windows-production-exit/evidence.md)
records the registered-service demonstration, fresh NTFS publication, three
consecutive production runs and post-reboot readiness. See the
[First check](../tasks/p7-00-windows-first-check/evidence.md) and the
[reviewed implementation plan](../../plans/phase-7-implementation.md).

## Scope

- Native `AIDrawingComfyUI`, `AIDrawingBackend` and the existing Codex stdio MCP
  registration. Keep the same host, service identities, ports, local CUDA
  target, SQLite records and tool contracts. Keep `NVIDIA_WORKER_URL` empty.
- Use the post-migration configuration as the source of paths. Keep usable,
  appropriately permissioned core paths for the active installation. Model
  contents, workflow-specific packages, utility executables and optional work
  directories belong to the operations that use them.
- Preserve usable resources, saved recipes, resource IDs, artifact metadata and
  Gallery records. Keep read and write permissions, Civitai credential handling,
  hash verification, no-overwrite publication and SQLite single-writer and
  download ownership rules. LAN-worker work remains paused. Frontend, Discord
  and Compose changes are outside this phase.

## Owner E: handoff before Phase 7 implementation

CTY will initialize E: for Windows and move the registered ComfyUI service and
its app-owned files to E: first. Back up and verify the authoring checkout,
production SQLite and other retained E: data, effective private settings and
service bindings before disk initialization. Restore at the agreed paths and
verify the NTFS volume, its availability at boot, service identities, read/write
permissions and the intended ComfyUI and model-publication locations. Retain
rollback copies until the new bindings are verified. Disk initialization,
formatting, data relocation and old-copy cleanup are separate owner work.
See the [Windows migration rules](../windows-local-migration.md).

Record the actual registered paths, file lists, service accounts, volumes and
port owners at handoff. The handoff can provide a verified E: layout and service
binding while legacy model checks still block a cold start. Its completion does
not require staged copies of deleted model weights. Carry that mismatch into
the Phase 7 baseline. Codex keeps a verified copy of the planning documents in
`%LOCALAPPDATA%\AI-Drawing\phase-7-plan-backup-2026-12-09` before initialization.

## Startup and operation responsibilities

| Surface | Startup and readiness | Operation-time validation |
| --- | --- | --- |
| ComfyUI | Installed Python and packages, core application and configuration, readable configured model roots, writable runtime directories and its own loopback listener. The current Windows production profile verifies CUDA on the RTX 4070 Ti through `/system_stats`. | Resolve the workflow's nodes, inputs and model files at validation or execution. FILM, Anima and other workflow resources can be absent at startup. |
| Backend | Installed Python and application, usable SQLite database and ownership lock, core storage paths and its own loopback listener. Preserve the read-only `/health` and database-backed Gallery readiness probes. | Resolve selected resources from their actual paths, validate feature tools and feature directories, and report missing or unusable dependencies through the existing generation, download, training or video error contract. |
| MCP server | Existing Codex stdio registration, runnable Python and dependencies, and a successful MCP initialize and tool list. The registered Windows host uses `python -B -m mcp_server.server`. | Existing health results describe dependency reachability. Backend and ComfyUI calls preserve structured errors. An empty inventory remains a successful `list_resources` response. |

An empty usable directory is valid for model discovery. A missing or
inaccessible configured core root can stop the owning service with a path or
readiness error. For an optional workflow or feature path, report the path
problem through that operation. A readiness pass makes no promise that a
specific workflow or model can run. Check direct file access when verifying
absence, since long-lived model listings may be stale.

### Target Windows storage checks

Each role retains all three array keys. The existing supervisor and Phase 6.5
binding code index them directly. Use an empty array when a role has no such
startup requirement.

| Key | ComfyUI | Backend |
| --- | --- | --- |
| `required_files` | The installed ComfyUI `main.py` and active extra-model-path YAML. | The active `app/main.py` and SQLite database file. |
| `writable_dirs` | Configured input, output, user, temp and cache roots. | SQLite parent, Gallery, output, ComfyUI input, Prompt Library, workflow, temp and recipe roots. |
| `hardlink_dirs` | `[]`. | `[]`. The publication operation continues to require a capable destination. |

This table specifies logical resources. Resolve exact paths from the active
post-migration binding. Keep executable, core directory, listener and readiness
checks already performed by the launcher or child. Keep unrelated service
settings and path mappings in place.

## Remove

- Remove FILM and Anima weights from the ComfyUI instance's `required_files`.
  Remove the Anima weight, Qwen encoder and VAE, `ffprobe`, the trainer
  executables, sd-scripts entry point and training tokenizer from the Backend
  instance's `required_files`. Keep essential application and SQLite entries.
- Retire blanket boot canaries for optional capability directories in the
  production manifests. Move `VIDEO_STAGING_DIR`, `FILM_WORK_DIR` and model
  publication hard-link checks to the operations that actually use them. Keep
  the supervisor's generic path and process checks for core readiness.
- Remove duplicate preflight checks where the First check demonstrates that
  the operation already owns the same check. Remove superseded tests with the
  behavior they cover.

## Unknowns, riskiest first

1. Which current gates are in the effective machine-local WinSW bindings, the
   Phase 6.5 launcher, native ComfyUI or the FastAPI lifespan after the move.
2. Which feature directory and utility failures already have structured
   diagnostics, and which currently escape as a generic failure.
3. Whether a fresh Codex stdio MCP session discovers model additions or removals
   during the lifetime of the same service processes. Trace discrepancies from
   MCP `list_resources` through the Backend available-resources route and the
   ComfyUI inventory. Compare each result with the actual file locator.

## First check on Windows

Hand-run these checks after the E: handoff and before writing task specs.

1. Inspect the exact WinSW registrations and protected manifests on the Windows
   host. Inspect the installed launcher and `scripts/windows-release/`
   separately. Record the live Backend revision, process owners, configured
   ports, ready probes, accessible core directories and missing optional files.
   Use the WinSW service executable and XML to locate the effective settings.
   Use `Get-CimInstance Win32_Service`, `Get-Acl`, and read-only checks on the
   listed file and directory paths. Record the before/after entries for
   `required_files`, `writable_dirs` and `hardlink_dirs` for each role, using
   the target table and the actual post-migration paths. Redact credentials
   and signed URLs. Record whether Phase 6.5 is active to select the deployment
   path below.
2. Reproduce the legacy gate with an isolated copy of the binding, scratch
   SQLite and unused loopback ports on Windows. Use known usable core paths
   with a controlled missing optional model path. Capture the error before
   child launch. If the host blocks the isolated run, record the blocker and
   the read-only findings, then resume the hand run when unblocked. Leave
   production data, registrations and files in place.
3. On the same test layout, pass only service-level startup requirements to the
   existing supervisor in the scratch manifest. Observe ComfyUI CUDA and the
   Backend readiness probes with empty model roots. Initialize fresh MCP and
   issue `health` and `list_resources`. Use the fixed acceptance fixture below
   for the missing Anima model and the compatible SDXL control. On the same
   running processes, add or publish the control and observe its discoverable
   resource ID. Record the job or admission error, each manual intervention and
   any missing evidence. A scratch change used here provides baseline evidence
   only.

### Fixed Windows acceptance fixture

The Phase 7 verifier records one reusable fixture checklist in the task spec
after the First check. Before each counted request, verify the configured
roots, absence of the main model, presence of the encoder and VAE, the SDXL
resource ID and hash, and fresh service and MCP readiness. Reuse the verified
fixture files across runs and record each check before the first MCP call.

- For the separate empty-inventory startup check, use empty readable model
  roots and unchanged core paths.
- For each counted run, provision the Anima graph's Qwen encoder and VAE in
  fixture roots. Leave `anima_baseV10.safetensors` absent from every loader root
  visible to that instance. Record the absence from the filesystem. Through
  MCP call `generate` with `mode="template"`, `template="anima"`,
  `execution_target="local"` and
  `diffusion_model="anima_baseV10.safetensors"`. An admission error or an
  accepted job's terminal error must identify the missing main model and give
  a recovery hint. Follow any returned job ID through `wait_for_job` and
  preserve the existing error envelope. A service restart is a failure.
- Provision `sd_xl_base_1.0.safetensors` as the SDXL Base 1.0 control in the
  fixture and bind the exact registered resource ID from the Backend. Record
  the file hash and ID. Use MCP `generate` with `resource_selection` and no
  LoRA, `wait_for_job` on the accepted job, then `gallery_get` for the
  canonical original PNG. Use the same named control and negative selection
  in all three counted runs. Record the prepared fixture and the service PIDs
  before the first call. For the separate hot-add check, provision or publish
  the SDXL control after the empty start through the normal operation.

## Implementation sequence after the First check

- **Windows deployment policy.** Apply the target storage checks through the
  effective binding found in the First check. On the installed legacy path,
  follow the [approved direct Windows service procedure](../tasks/p6-09-windows-production-exit/evidence.md).
  Export live recipe changes into the candidate commit before an intended
  Backend deployment. Present CTY with the exact candidate revision and
  the redacted role-by-role configuration diff. After approval, the Windows
  deployment maintainer uses an administrator session to update the protected
  manifest for the existing WinSW registrations. Capture its SHA-256 and ACL
  and preserve exact copies of the manifest and service XML privately. Stage
  the parsed candidate beside the active manifest on the same NTFS volume.
  Verify the role arrays and unchanged code, account, port and other settings,
  confirm the active file still matches the captured SHA-256, and replace it
  atomically with the original ACL. Re-read the file and ACL before starting
  the affected service. Confirm the expected child process and ready probes.
  If the Phase 6.5 monitor is already active, use its approved candidate and
  protected confirmed binding procedures. Prove the effective confirmed and
  trial bindings receive the reviewed storage policy before rollout. Keep its
  existing authorization, fencing and recovery in `release_child.py` and
  `release_trial.py`. Validate a candidate and a startable fallback on scratch
  bindings before interrupting a running incumbent. Keep exact prior config
  restoration distinct from service recovery, which requires a working
  binding and observed readiness.
- **Job checks, conditional.** Apply the startup policy first and keep the
  existing operation code wherever the First check proves a bounded,
  actionable failure. Only open the corresponding task for a demonstrated
  gap in a supported Windows operation.
  - **Generation or video.** Reuse the checks in `backend/app/api/generate.py`,
    `backend/app/services/phase4_video.py` and `resource_generation.py`. If
    missing selected resources, `ffprobe` or an optional work directory escapes
    without a useful error, extend only the owning operation. Keep status and
    failure timing compatible with its current admission contract.
  - **Training.** Reuse `lora_trainer.py` validation. If the interpreter,
    script, tokenizer or Anima components fail without an actionable response,
    cover the missing check through the existing bounded training capability
    and public failure-code paths. Keep worker startup and recovery of
    existing persisted jobs.
  - **Civitai or trained LoRA publication.** Preserve current atomic no-overwrite
    publishing and durable ownership. If the First check shows inaccessible
    or hard-link-incompatible storage causes a generic failure or unnecessary
    transfer, add a bounded destination check only in the affected operation.
    For a new Civitai transfer, check the actual bound destination after durable
    ownership and identity checks and before reading the provider body. Leave
    metadata reads and package admission preflight read-only. Retain adoption,
    replay, interruption recovery and commit-time atomic checks in
    `civitai_resource_acquire.py`, `civitai_safe_download.py` and
    `lora_delivery.py`.
- **MCP and operations.** Inspect `mcp-server/mcp_server/server.py`,
  `tools/health.py` and the existing generation and job adapters. Keep stdio
  registration, empty inventory and structured-error behavior when the First
  check confirms it. Fix demonstrated startup or response gaps in those
  existing paths. Update the Windows-local setup and applicable MCP, Civitai,
  video or LoRA guidance only where behavior changes.

## Verification, Exit and Demo

- **Offline.** The Phase 7 implementer records the permitted narrowly scoped
  test cases with the First check and task specs, before adding retained tests.
  Present any change to the governing `AGENTS.md` test policy to CTY for
  approval. Retain one focused test per changed business rule. For example,
  exercise the existing startup path with an empty usable model root and a
  missing optional resource if the startup boundary changes. If Civitai
  admission changes, exercise one real download worker path with an
  unusable publication destination, showing a stable failure, zero provider
  body reads, and no newly installed resource. Reuse existing hash, replay,
  collision and recovery tests. Keep schema, documentation, parity and
  harness tests out of the suite. Run affected Windows release, Backend and MCP
  suites on the final candidate per `AGENTS.md` and compare any failure with
  unchanged Windows `main`. Keep a negative essential-path case in the Windows
  verification procedure when it exercises deployment configuration only.
- **Real Windows service checks.** After exact-revision approval, verify the
  same registered services and intended paths on E: using the actual service
  accounts. Start from fresh child processes and a fresh MCP stdio session.
  Demonstrate startup with empty model roots and an unavailable optional tool
  path. Verify healthy process listeners and accurate dependency status,
  an empty inventory, and a stable missing-resource result. Add a compatible
  resource and observe it through the normal path on the same running services.
  Verify a fresh Civitai transfer, terminal hash-verified publication to the
  intended NTFS destination, and an exact resource lookup there. Record this
  alongside the actual GPU and Gallery evidence. Run a controlled Windows
  reboot to verify availability of E: before the configured services start.
- **Exit.** Three consecutive real Windows-local runs with zero manual fixes.
  The planned startup and fixed fixture setup precede each MCP request. Each
  run observes the three services, submits the fixed missing-main-model Anima
  request and then generates an image with the fixed SDXL Base 1.0 control.
  The agent follows accepted jobs and retrieves the canonical original PNG
  with `gallery_get`. The expected Anima error is part of the run. Count extra
  human actions,
  retries, workarounds and out-of-path calls as manual fixes. Record service
  readiness, actual CUDA generation and original-byte retrieval distinctly.
  Direct administrative and API-only checks belong to their own planned
  verification paths. Reset the series on a failed run.
- **Demo.** CTY sees ComfyUI, Backend and MCP start with an empty model library.
  Show one actionable job error, add a model, then generate and retrieve an
  original PNG through MCP without restarting the services. Record the result in
  [CURRENT](../CURRENT.md) and [PROGRESS](../PROGRESS.md) after acceptance.
