# MCP coverage and Windows compatibility

Audited on 2026-12-08 for the [permanent Windows deployment](requests/2026-12-08-windows-primary.md).
The catalog and Windows stdio boundary contain 34 public tools: 19 read, 14
mutating and one administrative. The audit traced
each registered function to its Backend, ComfyUI or Discord dependency and checked
its Windows prerequisites. It uses the same-host RTX 4070 Ti deployment and the
local Phase 4 candidate based on `5d890901` as the operating context.

## Findings

- **The registered MCP server has no macOS-only tool implementation.** The
  Apple Silicon workload is the legacy MiniMax H3 image-to-video route and
  Discord command. They launch Argus MLX with its own Python, models and FFmpeg
  paths. The public MCP catalog exposes no MiniMax H3 submit tool. Its
  `image_to_video` tool runs the fixed Wan 2.2 and FILM profile that passed
  Windows acceptance. [MiniMax route](../backend/app/api/generate.py#L367) ·
  [Argus preflight](../backend/app/services/argus_mlx_i2v.py#L138) ·
  [Phase 4 live results](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08)
- **Native Discord startup.** Phase 4.5 adds Windows ledger locking and durable
  writes and verifies startup and shutdown in a separate Windows console.
  An isolated operator delivery verified allowlist enforcement and duplicate
  suppression. A configured bot and token are needed for live Discord
  delivery. [Native Discord setup](setup.md#native-discord-bot)
- **Local resource registration.** Phase 4.5 uses binary reads on Windows.
  The native test verifies the exact SHA-256 of a file containing CRLF and
  control bytes. The live registration read 69,391,576 bytes and verified
  the existing Civitai LoRA resource 75. Newly trained local LoRAs need the
  separate Phase 5 resource-record path. [Hashing](../backend/app/services/resource_registration.py#L232) ·
  [Civitai metadata lookup](../backend/app/services/registration_metadata.py#L39)
- **Mac paths and OS requirements are distinct.** `MCP_GALLERY_DIR` can override
  a Mac default. Native Gallery PNG reads have a Windows handle-based path check.
  Older video staging and FILM settings contain `/Volumes` defaults. The legacy
  FILM postprocessor selects MPS or CPU. The Bash/tmux helper and historical
  Anima scripts have Mac-oriented commands or paths. Phase 4.5 retired the
  Bash/tmux helper and the historical Mac smoke driver. Use the registered
  Windows Codex MCP server for current checks. [MCP settings](../mcp-server/mcp_server/config.py#L24) ·
  [Gallery handles](../mcp-server/mcp_server/gallery_content.py#L33) ·
  [Backend legacy defaults](../backend/app/config.py#L142) ·
  [Legacy FILM](../backend/app/services/film_postprocess.py#L95)

## Registered tools

The Windows MCP tests exercise the public tool boundary with simulated HTTP
responses. A live read proves the indicated service path and data at the time of
the audit. Phase 4 evidence covers the named image, video and Gallery paths.
Writes, administrative actions, downloads and training below are source and
offline checks unless a real run is cited.

| # | Public MCP tool | Windows behavior and evidence |
|---|---|---|
| 1 | `health` | **Live.** Backend reachable, same-host ComfyUI connected, LAN worker unconfigured as intended. Reachability does not prove every model and graph works. [Probe](../mcp-server/mcp_server/tools/health.py#L104) |
| 2 | `list_workers` | **Live.** Returns an empty list from the Backend with `NVIDIA_WORKER_URL` empty. The optional LAN service stays paused. [Route](../backend/app/api/workers.py#L51) |
| 3 | `civitai_search` | **Live.** Public metadata query returned results. Runs through Backend HTTPS and the configured Civitai credentials policy. [Discovery](../backend/app/services/civitai_discovery.py#L135) |
| 4 | `civitai_inspect` | **Live.** Read an exact version's file and model metadata through the Backend. It needs Civitai connectivity and a valid key configuration if one is set. [Discovery](../backend/app/services/civitai_discovery.py#L172) |
| 5 | `civitai_resource_acquire` | Durable download with hash validation. Needs the correct, writable model roots, free space, a hard-link-capable publication destination and credentials when required. The owner lock has a Windows branch. The existing Anima encoder routing exception is in the backlog. [Publisher](../backend/app/services/civitai_safe_download.py#L310) · [Lock](../backend/app/services/download_jobs.py#L137) · [Backlog](tasks/BACKLOG.md) |
| 6 | `generate` | **Phase 4 real run for the resource-ID template branch.** Template and custom-workflow branches default to `local`. Exact IDs require rebound files and matching loaders. Raw names, aliases, custom nodes, graph assets and optional Gallery image, pose or mask have independent compatibility requirements. [Dispatch](../mcp-server/mcp_server/tools/intents.py#L23) · [Gallery input](../backend/app/core/queue.py#L1023) |
| 7 | `image_to_video` | **Three Phase 4 real runs.** Uses the pinned local Wan 2.2 and FILM graph, a canonical still, model roots, staging and Backend `ffprobe`. [Route](../backend/app/api/generate.py#L302) · [Live acceptance](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08) |
| 8 | `job_status` | **Live.** Read a completed Windows image job and its artifact references. Supports generation jobs. [Status route](../backend/app/api/generate.py#L624) |
| 9 | `wait_for_job` | **Live for a completed Windows video.** Polls generation, training, downloads and registrations with a maximum 50-second budget. Returned media locators still need retrieval checks. [Polling](../mcp-server/mcp_server/tools/wait_for_job.py#L60) |
| 10 | `cancel_job` | Cancels queued generation. Running jobs are refused. The Backend handles queue state and staged input cleanup. [Queue](../backend/app/core/queue.py#L738) |
| 11 | `list_resources` | **Live.** Lists the Backend's model roots and workflow forms. Managed LoRA enumeration excludes reparse-point entries on Windows. Installed names and form availability alone do not prove graph execution. [Route](../backend/app/api/generate.py#L548) · [Scanner](../backend/app/core/resources.py#L61) |
| 12 | `resource_records` | **Live.** Read migrated resource `86`. Old Mac paths need rebinding, and a read can report an unknown hash after file identity changes. It does not rehash. The public `model_family` filter accepts `sdxl`. [Tool](../mcp-server/mcp_server/tools/resource_records.py#L12) · [Record evidence](../backend/app/services/resource_records.py#L256) |
| 13 | `resource_register` | **Live candidate.** Registered one matching Civitai-known LoRA and reused the same job ID on an identical request. [Hashing](../backend/app/services/resource_registration.py#L232) |
| 14 | `deliver_to_discord` | **Native isolated verification.** Operator delivery requires a configured token and allowed alias. The fixture destination verified delivery, deduplication and rejection of unlisted aliases. [Delivery client](../mcp-server/mcp_server/tools/discord_delivery.py#L11) · [Bot import](../discord-bot/bot/attempt_store.py#L9) |
| 15 | `gallery_search` | **Live.** Listed Gallery data. Search matches migrated DB records and returns locators. File existence is checked separately. [Gallery route](../backend/app/api/gallery.py#L128) |
| 16 | `gallery_get` | **Live.** Returned original PNG bytes for a new and a migrated artifact and the recorded MP4 locator. PNG reads require the effective Windows Gallery root and a canonical artifact ID. Phase 4 additionally opened and decoded the MP4. Image-ID metadata uses a separate namespace. [Artifact handling](../mcp-server/mcp_server/tools/gallery.py#L42) · [Live acceptance](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08) |
| 17 | `gallery_rerun` | Defaults to `local`. Saved graphs, model names, nodes and original inputs must still resolve. Missing recorded image or mask can block replay. [Rerun route](../backend/app/api/gallery.py#L190) |
| 18 | `comfyui_admin` | Calls the MCP-configured local ComfyUI directly. `free_memory` uses `/free`. `install_node` queues one resolved curated Manager package and leaves restart separate. `restart` uses the Manager reboot route and recovery needs a separate readiness check. Both Manager actions need the corresponding Windows installation. [Action branches](../mcp-server/mcp_server/tools/intents.py#L199) · [Manager](../mcp-server/mcp_server/tools/comfyui_nodes.py#L42) |
| 19 | `style_preset_save` | **Retired.** `fields` wrote a preset to the configured store. `successful_job` captured a stored graph from job or Gallery identity and keywords. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| 20 | `style_preset_get` | **Retired.** The historical Windows check listed preset summaries and read a full preset by ID. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| 21 | `style_preset_compose` | **Retired.** The historical Windows check rendered a generation payload from a preset and content prompt without queuing a job. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| 22 | `style_preset_test` | **Retired.** The tool queued a stored graph verbatim, using the local target by default. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| 23 | `prompt_search` | **Live.** Read the prompt catalog. The same tool also browses a category or runs filtered search. [Branches](../mcp-server/mcp_server/tools/prompt_library.py#L50) |
| 24 | `prompt_write` | Saves category, entry or combination with revision checks. Archive and restore use the current revision and ETag. Restore covers categories and entries. Requires a writable store and uses `FileLock` plus atomic replacement. [Dispatch](../mcp-server/mcp_server/tools/intents.py#L114) · [Writes](../backend/app/core/prompt_library_store.py#L147) |
| 25 | `prompt_compose` | **Live.** Rendered literal fragments using `kind` and `snapshot`. The public MCP schema accepts dictionaries, and the Backend applies the strict fragment schema. A `text`-only fragment received the expected HTTP 422. Saving is a separate call. [Dispatch](../mcp-server/mcp_server/tools/intents.py#L220) · [Fragment schema](../backend/app/core/prompt_library_models.py#L111) |
| 26 | `caption_image` | Writes a dataset caption via the Backend. The configured LLM caption service receives an absolute path and must be able to read that Windows path. [Provider request](../backend/app/api/lora_docs.py#L71) · [Write](../backend/app/api/lora_docs.py#L309) |
| 27 | `lora_training_decision_preflight` | **Live error path.** Correctly returned `dataset_not_found` for an absent folder. Positive readiness needs restored data and the configured Windows `sd-scripts` environment. [Preflight](../backend/app/api/lora_train.py#L338) |
| 28 | `lora_train_start` | Starts a Backend-host process with the approved recipe and dataset/profile hashes. The Windows launcher selects `accelerate.exe` or `python -m accelerate`. A completed CUDA training run remains Phase 5 work. [Launch selection](../backend/app/services/lora_trainer.py#L1143) |
| 29 | `lora_train_job_status` | **Live error path.** Returned `job_not_found` for a missing ID. An existing job can reconcile a prior smoke result without another submission. [Service](../backend/app/services/lora_trainer.py#L2146) |
| 30 | `lora_train_logs` | **Live error path.** Returned `job_not_found`. A positive log tail requires an existing job and log on the Backend host. [Route](../backend/app/api/lora_train.py#L552) |
| 31 | `lora_train_cancel` | Can remove queued training or terminate a launched process. Windows cleanup of child processes launched by `accelerate` still needs real verification. [Cancel path](../backend/app/services/lora_trainer.py#L2220) |
| 32 | `lora_dataset_list` | **Live.** The current Backend returned an empty dataset list. This proves the endpoint responds. Positive dataset inspection still depends on restored data and the effective `LORA_TRAIN_DIR`. [Route](../backend/app/api/lora_train.py#L230) |
| 33 | `lora_dataset_inspect` | **Live error path.** Returned `dataset_not_found`. Positive inspection reads captions, profile and hashes under the configured training directory. [Inspection](../backend/app/api/lora_train.py#L390) · [Path resolver](../backend/app/services/lora_dataset.py#L63) |
| 34 | `lora_train_smoke_test` | Submits or reuses one generation for a completed, published training job. Uses the local target by default. Anima requires native model, text encoder and VAE bindings. The output publisher needs filesystem hard-link support and currently returns a ComfyUI locator. [Smoke job](../backend/app/services/lora_trainer.py#L2278) · [Publication](../backend/app/services/lora_delivery.py#L192) |

## Catalog history

Counts are unique public names in `tool_catalog.py`. `server.py` registers by
that catalog. Retained private adapter functions and historical Backend routes
do not add public MCP names. [Registration](../mcp-server/mcp_server/server.py#L183)

| Revision | Public tools | Exact change or context |
|---|---:|---|
| `9a5e55a^` to `9a5e55a` | 40 → 29 | Phase 1 consolidated tools by intent and removed the legacy video and Civitai generate-like tools. |
| `411544f` | 31 | Phase 1 accepted. Added `wait_for_job`, `health` and `list_workers`, and removed `mcp_ping`. |
| `d50fc13`, `f22dafc`, `9460a62` | 33 → 34 → 35 | Added `civitai_search`, `civitai_inspect`, then `resource_records`. An owner-authorized WIP snapshot carried `resource_register`. |
| `ec2707a`, Phase 2 close `4f3ab5d2` and published base `5d890901` | 33 | The p2-14 cleanup removed `civitai_source_info` and `civitai_resource_status`. The existing name `civitai_resource_acquire` now uses the new download-job contract. |
| Windows Phase 4 working tree on `5d890901` | 34 | Adds only `image_to_video`, the explicit Phase 4 tool. Current discovery and catalog agree. |
| Windows Phase 5 | 33 | Trained LoRAs use `resource_records` and `generate`. Phase 5 retires the `lora_train_smoke_test` tool and retains the direct Backend smoke endpoint. |

Phase 4 added the approved video intent. Phase 4.5 keeps the same 34 public
names, qualifies `resource_register` for Civitai-known files and directs
restart recovery to `health`.
[p2-14 acceptance](tasks/p2-14-remove-unused-civitai/acceptance.md) ·
[Phase 4 scope](roadmap/PHASE-4.md#implementation-contract) ·
[Restart advice](../mcp-server/mcp_server/tools/comfyui_nodes.py#L127)

## Project functionality outside the MCP surface

The catalog declares 46 direct Backend method-and-path mappings and 7 external
ComfyUI or Discord mappings. The Backend's OpenAPI schema in the audited
checkout has 98 HTTP method-and-path pairs, including root and health. That
leaves 52 declarations without direct MCP
mapping. This is a count of HTTP declarations. A single tool can exercise several
internal behaviors, and the count excludes browser UI state, launcher commands,
static transport, watchers and other work without a Backend route.

| Area | Examples requiring its own check |
|---|---|
| Generation, node and workflow management | Legacy and custom video submits, global queue overview, node list and schema, workflow discovery, validation and administration. [Generation](../backend/app/api/generate.py#L213) · [Queue](../backend/app/api/generate.py#L608) · [ComfyUI routes](../backend/app/api/comfyui.py#L30) · [Workflow catalog](../backend/app/api/workflow_catalog.py#L60) |
| Gallery, UI and analytics | Browser and media interactions, Gallery JSON/CSV export and analytics endpoints. [Frontend routes](../frontend/src/App.tsx#L28) · [Gallery export](../backend/app/api/gallery.py#L260) · [Analytics](../backend/app/api/analytics.py#L21) |
| Prompt administration | Prompt entry moves, literal migration acknowledgment and standalone prompt templates. The audited preset validation, reindex and raw graph routes are retired. [Prompt Library](../backend/app/api/prompt_library.py#L126) · [Templates](../backend/app/api/prompt_templates.py#L37) · [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| LoRA preparation | Dataset preparation, restore, validation, assessment, curation and metadata update. LoRA Docs upload, manual or bulk captions and ZIP export. Global training status and auto-trigger checks. [Dataset routes](../backend/app/api/lora_train.py#L239) · [LoRA Docs](../backend/app/api/lora_docs.py#L133) |
| Operations | Compose launcher setup, start, stop and reconfigure. Native service lifecycle, Discord slash commands, operator maintenance and the paused LAN worker's remote lifecycle. [Setup](setup.md#windows-local-deployment) · [Launcher](setup.md#launcher-commands) · [Discord](../discord-bot/bot/main.py#L69) · [Operator API](../discord-bot/bot/operator_api.py#L40) · [LAN worker API](../worker/windows/worker.py#L60) |

Use MCP to verify the agent-facing flows. To establish Windows product coverage,
also exercise the active routes through the browser or Backend, verify files and
CUDA execution directly, and test startup and recovery on the Windows host.
Keep the Apple Silicon and paused worker paths identified when comparing results.
See the [direct Backend result matrix](backend-windows-audit.md) for the 52 operations.

## Verification record

The Phase 4.5 MCP suite on Windows Python 3.11 had 356 passes and 2 skips. Four Gallery
cases and all three resource registration envelope cases passed. The four
same-ID wait recovery cases passed five consecutive repetitions. Legacy
image-ID reads keep metadata and return null locators for an unmappable path.
The candidate live runs validated a migrated original PNG, two fresh PNGs,
and the MP4 linked to the first fresh PNG.
[Windows candidate evidence](windows-local-migration.md#phase-45-candidate-verification)

### Original Windows audit

- **Windows offline MCP suite:** the Python 3.10 run had 346 passed, 7 failed
  and 2 skipped. The isolated `5d890901` snapshot had 329 passed, the same 7
  failing test IDs and 2 skipped. The seven include four Gallery cases and
  three frozen `resource_register` cases. The registration cases reject a POSIX
  fixture path before HTTP. The binary-read reproduction checks a separate
  Backend behavior.
- **Windows Python 3.11 cross-check:** the full suite had 344 passed, 9 failed
  and 2 skipped. The snapshot had 329 passed, 7 failed and 2 skipped. In the
  two additional cases, a 25 ms `wait_for_job` fixture sometimes issued one
  extra read before timeout. Isolated repeats passed and failed on the working
  tree, and the generation case also failed on the snapshot. The Phase 4 record
  reports an earlier snapshot reproduction of the training case. [Fixture](../mcp-server/tests/test_wait_for_job.py#L313) ·
  [Phase 4 test record](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08)
- **Live reads:** called all 19 read tools on the running Windows stack. Fifteen
  returned successful responses, including the empty dataset list. Four LoRA
  tools returned expected not-found errors. Re-read existing jobs, retrieved
  two original PNGs and received the MP4 locator.
- **Real GPU comes from the recorded Phase 4 run.** This audit did not submit
  fresh image or video generation, download weights, write user data, send a
  Discord message, start training, or change ComfyUI. The audit did not run the
  full Backend and Frontend suites.
