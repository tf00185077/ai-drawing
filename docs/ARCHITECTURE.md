# Architecture

## Overview

The Windows RTX 4070 Ti is the deployment and real-machine verification host. Codex, the MCP server, the native Backend and CUDA ComfyUI run on that machine.

```
Codex ──stdio──► MCP server ────► Backend (FastAPI) ──queue──► ComfyUI (CUDA)
                                      ▲  ├──► SQLite and Gallery
Browser ──► Frontend ─────────────────┘  └──► sd-scripts subprocess
```

The MCP server also calls ComfyUI directly for administration.

Docker Compose is an alternative for the Backend (host port 8001 to container port 8000) and the Frontend (5173 to 80). ComfyUI, the MCP server, the optional Discord bot and LAN worker run outside Compose. [Phase 3 and 3.5 worker work](windows-worker.md) is paused.

## Components

### Backend — `backend/app/`

FastAPI app started in `main.py`. On startup it initializes the database and starts four background services:

| Service | Source | Purpose |
|---|---|---|
| Generation queue | `core/queue.py` | Runs generation jobs against ComfyUI |
| ComfyUI history watcher | `services/comfyui_history_watcher.py` | Imports images made directly in the ComfyUI web UI into the Gallery |
| Dataset folder watcher | `services/watcher.py` | Auto-captions new training images with WD Tagger |
| LoRA trainer worker | `services/lora_trainer.py` | Runs training jobs |

Routers (`api/`): `generate`, `gallery`, `publishing`, `prompt_library`, `prompt_recipes`, `prompt_templates`, `workflow_catalog`, `civitai_discovery`, `civitai_easy` (acquisition), `lora_train`, `lora_docs`, `comfyui`, `workers`, `system`, `analytics`.

Storage:
- SQLite at `backend/auto_draw.db` by default (`config.py`). Main tables: `generated_images`, `generated_artifacts`, `generation_batches`, `lora_training_jobs`, `downloaded_resources`, plus Civitai alias/variation tables (`db/models.py`).
- Image and video files under `data/gallery`.
- Prompt library as versioned files in `prompt_library/`.

### Generation queue — `core/queue.py`

- In-memory: pending list, one running job at a time, failed-job cache. A loop polls every 2 s to submit the next job and check the running one.
- Jobs are written to SQLite and the Gallery only when they finish.
- The Windows deployment uses `execution_target=local` through `core/comfyui.py`. The retained LAN path uses `execution_target=worker` through `services/nvidia_worker.py`. A failed worker job is not retried locally.
- The queue tracks its own ComfyUI prompt IDs so the history watcher skips them.

Completion rules (`_check_running_complete`):
- A prompt still in ComfyUI's running or pending queue is in progress.
- Completion comes from the history `status_str`, not from whether images exist. `error` → failed with the structured execution error; success with outputs → saved and completed; success without outputs → failed.
- If the prompt has left the queue but history has not appeared yet, the queue waits a bounded number of polls before failing.
- A failure while saving outputs marks the job failed with a reason. Every finished job ends either completed (in SQLite) or failed (in the failed cache, with a reason).

Records:
- Each generated image stores the full submitted workflow (`workflow_json`). Gallery rerun resubmits that workflow verbatim (re-uploading source images); older records without it fall back to rebuilding from stored columns.
- Outputs of any kind (images, videos) are stored in `generated_artifacts`; job status returns `artifacts[]`, readable with `gallery_get(artifact_id=...)`.

### Workflows

- Templates: `backend/workflows/*.json` (ComfyUI API format) with `*.meta.json` describing form fields and capabilities. Served by `GET /api/workflow-catalog/generation-forms`.
- `core/workflow.py` and related modules fill templates with prompts, models, LoRAs, sampler settings and seeds.
- Prompt recipes (`prompt_library/recipes/`): versioned prompt drafts and image recipes. Shared image recipes are the common style catalog for Workbench and Discord.
- Custom workflows can be submitted as full graphs (`/api/generate/custom`).
- Optional `resource_selection` resolves registered resource IDs before queueing,
  picks the matching template and records what was applied in `resource_binding`.
  See [Civitai](civitai.md#generating-from-resource-ids).

### MCP server — `mcp-server/`

Python MCP SDK over stdio. Tools are listed in `mcp_server/tool_catalog.py`. Most tools call the Backend (`MCP_BACKEND_API_URL`). The `comfyui_admin` tool calls the configured local ComfyUI directly (`MCP_COMFYUI_API_URL`) for `free_memory`, `install_node` and `restart`. Every registered tool returns `{ok, data}` or `{ok: false, error: {code, message, hint}}`, with one catalog risk label. Discord delivery calls the bot's operator endpoint (`MCP_DISCORD_OPERATOR_URL`).

### Frontend — `frontend/`

React + Vite. Routes: `/` (status), `/generate`, `/gallery`, `/publishing`, `/prompt-library/workbench`, `/prompt-library/categories`, `/lora-docs`, `/lora-train`. Talks only to the Backend.

### Windows worker — `worker/windows/`

The retained LAN service proxies a remote Windows host's ComfyUI (`/prompt`, `/queue`, `/history`, `/view`, `/upload/image`) and exposes PowerShell submit/status/cancel. The Backend supports one `NVIDIA_WORKER_URL` with optional `/24` LAN discovery. Leave it empty on the Windows-local deployment.

### LoRA training

`services/lora_trainer.py` runs kohya sd-scripts as a subprocess of the Backend's environment (SD1.5, SDXL, Anima). Recipes are compiled by `lora_training_recipe.py`; datasets are handled by `lora_dataset*.py`. Training always runs on the Backend host.

### Discord bot — `discord-bot/`

Slash commands that call the Backend directly, plus an operator HTTP endpoint (`/operator/v1/deliver-result`) used by MCP to post finished results to allowlisted channels.

### Patreon publisher — `publisher/`

Codex schedules publication and uses the [Patreon skill](../publisher/codex/patreon-publish/SKILL.md)
in Ego Lite. Workbench, Discord and MCP share the Backend's approvals, queue,
exclusive claims and outcomes. See [Gallery claims and results](../publisher/codex/patreon-publish/references/gallery.md)
and the [publishing API](publishing.md).

## Known limitations (to optimize)

| Limitation | Effect |
|---|---|
| The generation queue lives only in memory | A Backend restart loses pending and running generation jobs |
| The generation queue runs one job at a time | Generation jobs cannot run in parallel |

## Main flows

**Agent generates an image**
1. Agent calls `list_resources`, then `generate`.
2. Backend validates, builds the graph and enqueues; returns a job ID.
3. Queue submits to same-host ComfyUI, then polls for completion.
4. Outputs are saved to `data/gallery` and recorded in SQLite.
5. Agent polls `job_status`, then reads the result with `gallery_get(image_id=...)` / `gallery_get(artifact_id=...)`.

**User composes prompts in the dashboard**
1. Workbench reads fragments and combinations from the Prompt Library API.
2. User orders and weights fragments, saves a combination.
3. `GenerationPanel` picks a generation form and submits to `/api/generate/`.

**LoRA training**
1. Dataset folder is prepared; the watcher captions new images.
2. `lora_training_decision_preflight` checks the dataset and recipe.
3. `lora_train_start` launches sd-scripts; status and logs are read by job ID.
4. A completed Anima job links its published LoRA to a resource ID.
   `resource_records` resolves the name and `generate` applies the LoRA by ID.

## Configuration

| Setting | Where |
|---|---|
| Backend settings (ComfyUI URL, paths, worker, DB) | `.env` → `backend/app/config.py` |
| MCP server | `MCP_*` process environment (not `.env`) |
| ComfyUI mounts | `.ai-drawing/compose.local.yaml` (generated by the launcher) |
| Discord bot | `discord-bot/.env` |
