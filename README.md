# AI Drawing

AI Drawing lets AI agents and people generate images through a local ComfyUI. A FastAPI Backend owns jobs, artifacts and provenance; an MCP server gives agents intent-level tools; a React UI covers prompt composition, generation, the Gallery and LoRA training.

## Goal

A user says one sentence to an agent. Through this project's MCP tools the agent finds and downloads the checkpoint and LoRAs it needs on Civitai and registers them; this project picks the matching workflow, runs it on ComfyUI and returns an image or a short image-to-video clip with frame interpolation. LoRAs trained from the owner's datasets keep characters and styles consistent. A dashboard saves reusable prompt recipes.

Codex, AI Drawing and ComfyUI run on the same Windows RTX 4070 Ti machine for deployment and real-machine verification. Phase 3 and 3.5 LAN worker work is paused. See the [roadmap](docs/roadmap/ROADMAP.md) and [current state](docs/CURRENT.md).

## Components

| Component | Path | Role |
|---|---|---|
| Backend | `backend/` | FastAPI + SQLAlchemy. Job queue, ComfyUI REST/WebSocket client, Gallery, Prompt Library, image recipes, Civitai, LoRA training, worker routing |
| Frontend | `frontend/` | React + Vite + Tailwind. Dashboard, Generate, Gallery, Prompt Workbench, LoRA pages |
| MCP server | `mcp-server/` | Python MCP SDK, stdio. Calls the Backend; a few tools call ComfyUI directly |
| Windows worker | `worker/windows/` | Optional LAN proxy to a remote ComfyUI. Worker development is paused. |
| Discord bot | `discord-bot/` | `/draw` from shared image recipes, optional [private series and results](discord-bot/README.md#private-series), fixed video commands, result delivery for MCP |
| Workflow templates | `backend/workflows/` | ComfyUI API graphs with `.meta.json` form metadata |
| Prompt library | `prompt_library/` | Versioned prompt fragments, combinations and saved image recipes shared by MCP, Workbench and Discord |
| Launcher | `setup.sh`, `setup.ps1`, `scripts/launcher/` | Bootstrap, start and stop the stack |

## Quick start

Follow the [Windows-local setup](docs/setup.md#windows-local-deployment) to start the native Backend alongside CUDA ComfyUI, then [connect Codex](docs/mcp.md#install-and-connect). The optional [Compose launcher](docs/setup.md#docker-compose-launcher) is available on Windows, macOS and Linux and uses a host ComfyUI.

| Service | Default URL |
|---|---|
| Frontend | http://127.0.0.1:5173 |
| Backend | http://127.0.0.1:8001 (`/docs` for the API) |
| ComfyUI | http://127.0.0.1:8188 |

## Data

The Windows-local deployment uses the paths configured in its private settings.
The Compose launcher uses the repository paths below.

| Location | Contents |
|---|---|
| `data/` | Database, Gallery, outputs, logs, datasets |
| `prompt_library/` | Prompt library (back it up together with `data/`) |
| `.env` | Private settings and secrets — never commit |
| `.ai-drawing/compose.local.yaml` | Generated ComfyUI mounts |

## Development

See [AGENTS.md](AGENTS.md#verification) for offline test commands, isolated test data and baseline comparisons. Launcher tests live in `scripts/tests/`.

## Documentation

Start at the [document map](docs/INDEX.md). Agents start at [AGENTS.md](AGENTS.md).
