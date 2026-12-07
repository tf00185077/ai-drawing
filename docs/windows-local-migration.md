# Windows-local ComfyUI migration checklist

CTY chose to run Codex, AI Drawing and ComfyUI directly on the Windows RTX 4090
machine. The Phase 3 remote-worker path is paused. The Windows setup uses
local generation and has no Paperclip or Hermes dependency.

## Mac inventory · 2026-12-07

| Item | Verified location or state |
|---|---|
| Model library | `AI-Drawing-16T/ai-drawing/models` on the USB external disk. The inventory counted 290 regular weight files, about 547 GiB including MLX weights. All 95 registered resource paths resolved to files on the disk. |
| File links | The model library has 13 absolute Mac symlinks and one relative symlink. All resolved to the external disk. Account for each link and its target when copying the library. |
| ComfyUI inputs and outputs | The running Mac ComfyUI uses `ai-drawing/comfyui/input` and `ai-drawing/comfyui/output` on the external disk. |
| Node assets and workflows | `ai-drawing/comfyui/migration-assets-2026-12-07` holds 23 custom-node weight or cache files, 5 personal workflows and 2 configuration files. All 30 files matched `SHA256SUMS`. The Mac `extra_model_paths.yaml` in the snapshot is a reference for the Windows configuration. |
| Gallery and Backend state | Gallery media is on the external disk and the active `auto_draw.db` is in the Mac project checkout. SQLite `quick_check` passed. The three Phase 2 originals were present. For 74 historical artifact records the file was absent at its current Gallery path. |
| Other project data | Training outputs and datasets are on the external disk. Private configuration, the Civitai key file, and local project data outside the external disk need a separate copy. |

The source disk is APFS. Choose a writable storage location Windows can use
for models and media. Keep the source disk available until the destination
files and the Windows application have been verified.

## Copy and verify the data

- [ ] Record the Windows paths for the checkout, external model library,
  ComfyUI inputs and outputs, Gallery, datasets and training output. Record
  where the Backend SQLite database will live.
- [ ] Take a consistent SQLite backup with the SQLite backup API or with the
  Backend stopped. Preserve `.env`, the Civitai key file and any local output
  or work needed for the move in private storage. Restore the database to a
  separate destination and run `PRAGMA quick_check` there.
- [ ] Copy the model library, ComfyUI inputs and outputs, Gallery, required
  datasets and training output. For each symlink, copy its target or recreate
  a valid destination-relative reference. Keep existing files and Gallery
  records, including the pre-existing missing-file entries.
- [ ] Copy the staged node assets and personal workflows. Verify the staged
  files against `SHA256SUMS` on Windows. Reinstall ComfyUI custom nodes and
  their dependencies for Windows, then restore the applicable node assets.
- [ ] Check the 95 resource IDs against the restored model files. Rebind
  `local_path` and applicable `storage_root` values on the restored database
  using the model role, original locator and SHA-256. Preserve resource IDs,
  Gallery IDs and existing provenance. Report missing or ambiguous matches.

## Configure the Windows-local stack

- [ ] Install the Windows CUDA ComfyUI environment. Configure
  `extra_model_paths.yaml` with the actual external model paths and set the
  intended input and output directories. Confirm CUDA and the model loaders
  through the Windows ComfyUI API.
- [ ] Start AI Drawing with the [Windows setup](setup.md) or its documented
  host-native Backend path. Point the Backend at same-host ComfyUI, leave
  `NVIDIA_WORKER_URL` empty, and set the Windows model, Gallery, output and
  SQLite paths. For Compose, mount the external folders and configure the
  Backend with container paths. For a host Backend, use Windows host paths.
- [ ] Register `scripts\run-mcp-server.bat` with Codex. Set
  `MCP_BACKEND_API_URL`, `MCP_COMFYUI_API_URL` and `MCP_GALLERY_DIR` for the
  Windows machine. Configure `CIVITAI_API_KEY_FILE` privately on the Backend.
  Use the existing local resource-selection path for `generate`. See
  [MCP setup](mcp.md) and [Civitai credentials](civitai.md#credentials).
- [ ] Remove Mac-specific defaults from the Windows launch configuration.
  Review the hard-coded `/Volumes` paths in Backend video settings and
  Anima tools, the MCP Gallery default, and the Homebrew/tmux service script.
  Review FILM, Apple Silicon Argus MLX, LoRA training and the Discord file
  lock after the Windows-local image flow works.

## Accept the Windows image flow

- [ ] Confirm Backend health and that ComfyUI reports the RTX 4090 with CUDA.
- [ ] From Codex, submit one image request through MCP using an existing
  checkpoint and LoRA by resource ID. Record the job, Gallery and artifact
  IDs. After a timeout, check the same job ID before resubmitting.
- [ ] Retrieve the new original PNG and one of the three known Phase 2
  originals from Gallery through MCP. Confirm both files open and the
  records resolve to the expected files on Windows.

Current status is Mac inventory and staging verified. Windows deploy, resource
rebinding, generation and artifact retrieval await the destination and a real
Windows run. The [current state](CURRENT.md) records the worker pause.
