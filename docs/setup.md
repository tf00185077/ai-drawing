# Setup

The deployment and real-machine verification target is a Windows RTX 4070 Ti running Codex, the host-native Backend and CUDA ComfyUI on the same machine. The [Compose launcher](#docker-compose-launcher) is also available on Windows, macOS and Linux.

## Windows-local deployment

Install Git, Python 3.11, `uv`, and an NVIDIA driver. Use Node.js and npm if you run the Frontend. Start Windows CUDA ComfyUI with its configured model search paths, input and output directories. Use the [migration checklist](windows-local-migration.md) when restoring an existing deployment or moving data from the Mac.

The Backend reads the private `.env` in the repository root. Keep the existing deployment's settings when restarting it. For a new local setup, configure the following with the actual Windows paths.

| Settings | Windows-local values |
|---|---|
| `COMFYUI_MODE`, `COMFYUI_BASE_URL`, `COMFYUI_WS_URL` | `external` for an independently started ComfyUI, with its loopback URLs such as `http://127.0.0.1:8188` and `ws://127.0.0.1:8188/ws` |
| `DATABASE_URL`, `GALLERY_DIR`, `OUTPUT_DIR` | Intended host database and media paths. For example, an absolute SQLite URL has the form `sqlite:///E:/ai-drawing-data/database/auto_draw.db`. |
| `COMFYUI_CHECKPOINTS_DIR`, `COMFYUI_LORAS_DIR`, `COMFYUI_INPUT_DIR` | Host paths that match the paths visible to ComfyUI |
| `COMFYUI_OUTPUT_DIR` | ComfyUI's `--output-directory`. When set, the Backend removes ComfyUI's copy of each image after recording it, so the Gallery holds the only PNG. Leave empty to keep both copies. Files already in the folder are not touched. |
| `COMFYUI_DIFFUSION_MODELS_DIR`, `COMFYUI_TEXT_ENCODERS_DIR`, `COMFYUI_VAE_DIR`, `COMFYUI_FRAME_INTERPOLATION_DIR` | Host model roots for the applicable split-model workflows and the fixed video profile |
| `LORA_TRAIN_DIR`, `LORA_TRAIN_LOGS_DIR` | Intended host dataset and trainer log paths when configured |
| `NVIDIA_WORKER_URL` | Empty for same-host execution |
| `CIVITAI_API_KEY_FILE` | Private host path readable by the Backend, if needed. See [Civitai credentials](civitai.md#credentials). |

For recipe writes, run the Backend from the intended Git checkout. The
imported application code determines the checkout root. Give the Backend
account read and execute access to the checkout and write access to
`prompt_library/recipes/`. A managed deployment can precreate that directory
and grant its service account access there. On Windows, use an NTFS checkout
when the service SID needs scoped write access to that directory. `PROMPT_LIBRARY_DIR` continues to
locate the separate library of entries and categories.

Keep the recipe JSON and generation workflow templates in the checkout
alongside the deployed version of the source. Preserve the
configured Prompt Library, runtime DB, model files and Gallery media with the
deployment so saved IDs and artifact references resolve. Stop Backend writers
before switching Git revisions, restoring files, or performing other Git
operations that change the recipe directory.

For fixed image-to-video, install FFmpeg with `ffprobe`, verify `ffprobe -version` in the shell that starts the Backend and provision the pinned weights using the [Phase 4 instructions](tasks/p4-01-local-video-workflow/task.md#provisioning). The Backend image also includes the probe for Compose setups.

Put new model downloads on NTFS. For each download role, list the NTFS
publication directory first in its comma-separated `COMFYUI_*_DIR` setting and
keep the existing model roots later in the list. Add the same NTFS folders to
ComfyUI's extra model paths. Use the NTFS LoRA directory for `COMFYUI_LORA_DIR`.
The download and trainer publishers create their staging files beside the
destination and require same-volume hard links.

From the repository root, prepare the Backend environment and start it on loopback port `8001`.

```powershell
Set-Location backend
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

From the repository root in a separate PowerShell window, start the optional Frontend. Its Vite proxy expects the Backend on port `8001`.

```powershell
Set-Location frontend
npm ci
npm run dev
```

[Register the MCP server in Codex](mcp.md#install-and-connect) against the same Backend port. Check `http://127.0.0.1:8001/health`, the live `/openapi.json`, and the CUDA device reported by `http://127.0.0.1:8188/system_stats`. Verify a persisted MCP generation and original Gallery retrieval on this host. For fixed video, use the [Phase 4 live checks](tasks/p4-03-windows-local-exit/task.md#before-the-live-series).

### Windows service startup checks

The installed WinSW bindings validate the files and write paths each service
needs to start. Keep all three storage arrays in each role's manifest. For
ComfyUI, `required_files` includes the installed `main.py` and active extra-model
YAML. `writable_dirs` includes input, output, user, temp and cache. For the
Backend, `required_files` includes `app/main.py` and the database file.
`writable_dirs` includes the SQLite parent, Gallery, outputs, ComfyUI input,
Prompt Library, workflow, temp and recipe directories. Both roles use an
empty `hardlink_dirs` array.

An empty model inventory is valid. Configure the model roots so the processes
can read them. The operation using a model, trainer, video utility or optional
work directory reports the missing dependency. Civitai downloads and trained
LoRA publication require a usable hard-link destination when they publish.
`VIDEO_STAGING_DIR` errors come from the fixed-video upload operation.
`FILM_WORK_DIR` errors come from the affected job's recording stage.
See the [Windows First check](tasks/p7-00-windows-first-check/evidence.md) for
the verified role paths and the [Phase 7 plan](roadmap/PHASE-7.md) for
the verification sequence.

### Windows service release setup

On the unified Windows host follow the [single-approval release procedure](unified-releases.md).
After one confirmation Codex completes the switch and verifies admission.
For a host being upgraded, see [attended adoption](unified-releases.md#attended-adoption).
The Phase 6.5 procedure below applies before that upgrade.

Phase 6.5 keeps the existing `AIDrawingBackend` registration and Windows
service identity. Its [release foundation](tasks/p65-01-release-foundation/task.md)
adds a one-time installer and a local approval inbox. The service retains
the current release while the installation probe checks Git staging and
directory access.

During an authorized installation window, place the reviewed
`Install-WindowsRelease.ps1`, `service_runtime.py` and all six
`release_*.py` files from `scripts/windows-release` in the existing service
directory's administrator-managed `release-bootstrap` folder. Run the
packaged `Install-WindowsRelease.ps1` with elevated PowerShell 7, the intended
`-OperatorAccount`, `-ExpectedCommit` and `-ExpectedTree`. The installer
verifies the current release binding, keeps a backup of the trusted launcher,
and restarts the existing service to load the new launcher. From a checkout
containing the incumbent commit, the
operator runs `Submit-WindowsRelease.ps1 -CheckInstallation` to submit the
exact local Git commit for the running service account to stage. Use the
returned ID with `Submit-WindowsRelease.ps1 -Status -RequestId <id>` and verify
`installation_verified`. Private settings live in the existing administrator-managed
service directory. The operator reads results in the installation's `status` folder.

The attended first transition requires an exact admission-capable Git commit,
tree and approval reference. Supply those with `-BootstrapCommit`,
`-BootstrapTree` and `-BootstrapApprovalRef` during the one-time installation.
After the ordinary-account installation probe succeeds, run
`Submit-WindowsRelease.ps1 -Bootstrap -Expected <incumbent-sha> -Commit <bootstrap-sha> -Tree <bootstrap-tree> -ApprovalRef <reference>`
using the same bootstrap approval. Pause new work during this legacy
transition. The launcher verifies the held candidate before confirming it and
opening admission.

For later releases, use `-Current` for the confirmed binding. Request
`-ExportRecipes -Expected <active-sha>` before planning a release, and apply
the returned request's `status/<request-id>.patch` to the authoring checkout.
Include the exported changes on `origin/main` and ask the owner to confirm
deploying the current `main`. After confirmation, fetch and resolve the
current `origin/main` tip, then supply the export request ID as `-ExportId`
with `-Expected`, `-Commit`, `-Tree` and `-ApprovalRef`. Read the deployment result
with `-Status -RequestId <id>`. The launcher keeps the verified SQLite snapshot
and restores the previous binding on a failed trial. See the
[Phase 6.5 plan](roadmap/PHASE-6.5.md) for the Windows verification sequence.

### Approved database additions

An administrator installs the generic release launcher once. For an already
managed installation, refresh its protected modules from reviewed sources,
back up the current launcher and restart the existing service. Verify the
confirmed predecessor is healthy again. The bootstrap installer refuses to
overwrite an existing installation. Staging a Backend checkout alone leaves
the launcher unchanged.

Once the launcher supports Git definitions, use the ordinary release command
for new supported database changes. Include the named definition in the
approved Git tree and add `-MigrationId <id>` to the request. Omit this option
when the schema stays unchanged. See the
[definition format](../scripts/windows-release/migrations/README.md). The
operator can submit an approved revision and cannot replace launcher files.
Changing that program, the supported operation set or protected service
configuration still requires administrator maintenance.

The launcher reads the selected blob from the exact staged Git tree and
validates it before closing admission. It retains a SQLite snapshot in
`private/trial-<request-id>/before.db`. The held candidate's startup on a copy
must produce the exact schema and rows of a separate copy prepared by the
launcher. After draining the predecessor, the launcher reserves the SQLite
writer, checks the live database against the original snapshot and applies
the same validated plan. A mismatch blocks activation. A failure after commit
restores the previous Backend binding and preserves compatible additions and
new rows. An exact retry accepts a fully applied definition.

For the first publishing upgrade use `-MigrationId phase10-publishing-v1`.
The receipt must name the requested definition. Each release must contain
the startup code for its approved transition.

### Series Generator release

Use the same managed handoff and approval process as above. Confirm the
publishing schema is already installed. Include the approved
`-MigrationId series-generator-v1` with the
exact release tuple for the first series upgrade. Verify the receipt.
The launcher adds six tables and four explicit indexes. Partial or conflicting
objects, changed snapshot rows and an occupied series slot prevent a switch.
Queued rows with no active attempt can survive the switch. A held startup
does not dispatch images. A failed activation must establish both durable
and ComfyUI idleness before restoring a confirmed predecessor.

Managed recipe files need a compatible rollback reader. Leave
`AI_DRAWING_RECIPE_POSITION_WRITES` unset for the first reader release.
It can read both formats and keeps new position metadata in Gallery.
After verifying the rollback target can also list, edit and export both
formats, set `AI_DRAWING_RECIPE_POSITION_WRITES=1` in the approved service
environment for a subsequent activation. Verify saving a series result and
an ordinary character swap on an isolated copy before enabling writes.
Follow the [paired backup and restore procedure](series-generator.md#backup-and-restore)
before switching. A rollback preserves new database rows and originals.

### Discord series release

Use the managed handoff above on a host that already has the Series Generator tables. Submit the approved release with `-MigrationId discord-series-v1`. Verify the receipt, commit and tree. The migration adds `series_presets`, `discord_series` and the scope index. The original catalog, run data and recipe files remain in place.

Set a dedicated `DISCORD_SERIES_TOKEN` through the private Backend service environment and configure the [Bot's matching token, owner and destination](../discord-bot/README.md#discord-series). Presets in Workbench work even when Discord is disabled. The new bot source requires a verified ledger handoff. Leave pending series and notification records intact across recovery. A previous Backend cannot process the new notification queue. Keep the matching bot stopped during rollback.

### Discord series image selection release

On a host with the publishing and Discord series tables, first verify the
launcher supports Git definitions. For the first release with image selection, submit the
managed handoff with `-MigrationId series-picks-v1` and verify the receipt,
commit and tree. This adds only `series_picks`, keyed by Discord scope and
series ID. It preserves selections and the last receipt across Bot restarts.
Use the matching Bot after verifying the Backend. A rollback leaves the table
and saved selections intact.

### Native Discord bot

Run the bot from its own PowerShell window in `discord-bot` with Python 3.11. Set `BACKEND_BASE_URL=http://127.0.0.1:8001` and configure its token, guild and absolute ledger path in the process environment or an absolute `DISCORD_CONFIG_FILE`. An operator token and destination allowlist enable delivery on `127.0.0.1:8765`. Start with `.\.venv\Scripts\python.exe -m bot.main` and press Ctrl+C to drain and release ownership.

Provision only a new history. For an existing history, stop the owner and verify a paired ledger/checkpoint backup before any migration. A held or invalid history keeps admission closed. See the [native install, provisioning and validation commands](../discord-bot/README.md#setup).

## Docker Compose launcher

The launcher runs the Backend and Frontend with Docker Compose and connects a host ComfyUI. Set up MCP and the optional Discord bot separately. Phase 3 and 3.5 worker work is paused.

### Requirements

- Git and a running Docker daemon with Compose 2.24+ (`docker compose`).
- Network access for the first bootstrap and image build.
- A GPU driver on the host if ComfyUI should use the GPU. The launcher does not install drivers.

The launcher bootstraps its own pinned `uv`/Python in the user cache; no global Python or Node is needed.

### Start

```bash
git clone https://github.com/tf00185077/ai-drawing.git
cd ai-drawing
./setup.sh            # macOS / Linux
```

```powershell
.\setup.ps1           # Windows (if blocked: powershell -ExecutionPolicy Bypass -File .\setup.ps1)
```

The first run performs `setup`; later runs perform `start`. Setup checks Docker and ports, asks how to use ComfyUI, validates Compose and starts the services.

| Service | Default URL |
|---|---|
| Frontend | http://127.0.0.1:5173 |
| Backend | http://127.0.0.1:8001 (API docs at `/docs`) |
| ComfyUI (host) | http://127.0.0.1:8188 |

If a port is taken, setup offers another. Use the reported port for the API and MCP.

### ComfyUI modes

| Mode | Behavior |
|---|---|
| `external` | Use a ComfyUI you already run. `stop` leaves it alone. |
| `managed` | The launcher starts ComfyUI from an existing folder (needs `main.py`, `models/` and Python) or from its own install. `stop` stops it. |
| `disabled` | Run without generation. |

The launcher never installs models or custom nodes. Device is chosen automatically; override with `--device nvidia|mps|cpu`.

### Launcher commands

Same arguments on `setup.sh` and `setup.ps1`.

| Command | Purpose |
|---|---|
| `setup` | Configure, validate and start |
| `start` / `stop` | Start or stop with the saved configuration |
| `status` | Read-only diagnostics |
| `reconfigure` | Choose modes, paths, devices or ports again |
| `logs` | Launcher, ComfyUI, relay and Compose logs (secrets masked) |
| `update-comfyui` | Update a stopped launcher-installed ComfyUI |
| `dry-run ...` | Show the plan without changing anything |

Non-interactive examples:

```bash
./setup.sh setup --non-interactive --comfyui-mode disabled
./setup.sh reconfigure --backend-port 8011 --frontend-port 5183
```

### Running without Docker on macOS or Linux

From the repository root, use the following commands in separate shells. Use
host paths in the Backend settings and register the [Unix MCP launcher](mcp.md#install-and-connect).

```bash
cd backend && python3.11 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8001
```

```bash
cd frontend && npm ci && npm run dev
```

## Configuration

| File | Role |
|---|---|
| `.env.example` | Example values |
| `.env` | Local settings and secrets (private) |
| `docker-compose.yml` | Services, ports, mounts |
| `.ai-drawing/compose.local.yaml` | Generated ComfyUI mounts |
| `data/bootstrap/state.json` | Launcher state and process identity |

The Compose launcher commands `setup` and `reconfigure` rebuild `.env` from a fixed list of launcher keys. Worker, trainer, caption-provider and other custom settings are dropped (only `CIVITAI_AUTHORIZATION` is kept). Copy `.env` first and re-add custom keys afterwards.

Backend settings are defined in `backend/app/config.py`.

Civitai key file: see [Civitai credentials](civitai.md#credentials).

### Relaunching an existing host Backend

A long-running host Backend can keep older imported code after its checkout changes;
`/health` or the process cwd does not tell you which source is loaded. Before
relaunching: identify its command, interpreter and open database; check the
generation, training and ComfyUI queues; keep the private configuration and every
resolved data path (database, Gallery, outputs, models, training data). After
relaunch, check the live `/openapi.json` and one persisted generation round trip.
Startup (`init_db`) adds tables/columns to an older database, so check the
table/column delta as well as row values. Do not infer the loaded commit from
health, process cwd or a later checkout.

## Data and backups

| Host path | In container | Contents |
|---|---|---|
| `data/database` | `/data/database` | SQLite database, digest cache |
| `data/gallery` | `/data/gallery` | Gallery files |
| `data/outputs` | `/data/outputs` | Generation output |
| `data/lora_train` | `/data/lora_train` | Datasets and training runs |
| `data/logs` | `/data/logs` | Logs |
| `prompt_library` | `/workspace/prompt_library` | Prompt Library and versioned image recipes |

Keep shared image recipe files in the active Backend checkout under
`prompt_library/recipes/`. Export live recipe changes before proposing a
Windows release. Discord `/draw`, MCP and Workbench must use the same
Backend for style saves and reads. [Shared styles](prompt-dashboard.md#shared-image-styles) ·
[Windows release handoff](roadmap/PHASE-6.5.md)

Back up the effective database, Gallery, outputs, datasets, prompt library and private settings together with the stack stopped. For Compose, include the launcher state in `.ai-drawing/` and the paths in the table. For a host-native Backend, check the configured paths for data stored outside the checkout.

## Troubleshooting

Start with `status` and `logs`. Logs are in `data/logs/` (`bootstrap.log`, `comfyui.log`, `comfyui-relay.log`).

`GET /api/system/status` reports `not_configured`, `unreachable`, `no_models`, `connected` or `degraded`.

| Problem | Fix |
|---|---|
| Docker unavailable | Start Docker; check `docker info` and `docker compose version` |
| Port in use | `reconfigure` with other ports |
| Mount failure | Check Docker file-sharing permissions and paths, then `reconfigure` |
| `no_models` | ComfyUI is running but has no models; add them yourself |
| Device error | Fix the driver, or choose `--device cpu` or `disabled` |
| Changing a managed ComfyUI | `stop` first |
