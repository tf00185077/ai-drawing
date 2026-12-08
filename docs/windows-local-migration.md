# Windows-local ComfyUI migration checklist

The Windows RTX 4070 Ti runs Codex, AI Drawing and ComfyUI directly and is the
deployment and real-machine verification target. Phase 3 and 3.5 remote-worker
work is paused. Use the [Windows-local runbook](setup.md#windows-local-deployment)
for ongoing operations. This checklist covers the data move from the Mac.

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

The [acceptance record below](#windows-acceptance) covers a restored database
copy, the resources used for the verified jobs and the original media that was
opened. The broader migration checklist remains open.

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
- [ ] Record and verify the intended deployment paths using the
  [Windows-local runbook](setup.md#windows-local-deployment). Point the native
  Backend at same-host ComfyUI, leave `NVIDIA_WORKER_URL` empty, and verify the
  Windows model, Gallery, output and SQLite paths.
- [ ] Register `scripts\run-mcp-server.bat` with Codex. Set
  `MCP_BACKEND_API_URL`, `MCP_COMFYUI_API_URL` and `MCP_GALLERY_DIR` for the
  Windows machine. Configure `CIVITAI_API_KEY_FILE` privately on the Backend.
  Use the existing local resource-selection path for `generate`. See
  [MCP setup](mcp.md) and [Civitai credentials](civitai.md#credentials).
- [ ] Review the effective Windows launch settings for remaining `/Volumes`
  paths. The Homebrew/tmux launcher, hard-coded Mac Anima helper scripts and
  Apple Silicon Argus MLX recipe remain platform-specific. Windows LoRA
  training and the optional Discord bot's file locking need their own checks.

## Windows acceptance

### Accept the Windows image flow

- [x] Confirm Backend health and that ComfyUI reports the RTX 4070 Ti with CUDA.
- [x] From Codex, submit one image request through MCP using an existing
  checkpoint and LoRA by resource ID. Record the job, Gallery and artifact
  IDs. After a timeout, check the same job ID before resubmitting.
- [x] Retrieve the new original PNG and one of the three known Phase 2
  originals from Gallery through MCP. Confirm both files open and the
  records resolve to the expected files on Windows.

The Windows Backend connectivity check restored a separate SQLite copy, verified
`ffprobe`, and retrieved migrated original `3886` through the registered Codex
MCP. It provisioned the fixed video weights and rebound the image prerequisite
pair `86` and `75`. The live image job produced Gallery image `4476` and
canonical PNG artifact `3891`. Both the new PNG and migrated original `3886`
were opened from MCP Gallery, including a same-ID retrieval after fixing
Windows path serialization. The
[p4-03 record](tasks/p4-03-windows-local-exit/task.md#live-windows-image-prerequisite)
holds the evidence. The [current state](CURRENT.md) records the worker pause.

### Accept the Windows video flow

Phase 4 completed three consecutive Windows-local Codex runs from a new still
image to a linked, retrievable MP4, each with zero manual fixes. CTY accepted
the functionality on 2026-12-08 and deferred visual assessment. See the
[live results](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08).
