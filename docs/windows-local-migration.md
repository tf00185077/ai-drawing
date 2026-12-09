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
  paths. Phase 4.5 retires the Homebrew/tmux launcher and Mac smoke driver.
  Use the native Windows startup and registered MCP tools. The hard-coded Mac
  Anima helpers and the Apple Silicon Argus MLX recipe remain platform-specific.
  Confirm the Windows trainer and Discord configuration separately.

## Phase 4.5 candidate verification

The native Windows candidate used separate loopback listeners and a separate
SQLite database on the RTX 4070 Ti host. It published models on NTFS and kept
the existing model folders in ComfyUI's search path. The candidate Backend
restarted and reopened its database successfully.

### Database and storage

- SQLite backup and candidate both passed `PRAGMA quick_check`. The current
  database and backup matched across all 22 tables before the changes.
- The inventory checked all 95 imported resource IDs by role and hash. It
  rebound 25 unique matches on the candidate, verified 2 existing bindings,
  and reported 63 missing or hash-mismatched rows and 5 ambiguous matches.
  The existing 96th record stayed intact. Resource IDs, hashes and all
  Gallery/provenance rows were verified unchanged before new acceptance jobs.
- Existing Gallery paths resolved under the configured host root. The inventory
  found 287 absent image files and 91 absent canonical artifact files. Their
  records were retained.
- The exFAT source drive rejected hard links. Isolated NTFS probes passed
  publication, directory placement and SHA-256 verification for all eight
  Civitai download roles and trained LoRA delivery. The candidate points new
  publications to NTFS and uses the exFAT model roots for existing files.

### Offline and service checks

- Windows Backend candidate had 629 passes and 1 skip. The same 82 test IDs
  failed on unchanged `2f2da838`, which had 627 passes and 1 skip.
- All 52 direct Backend operations passed with isolated fixtures. Windows MCP
  had 356 passes and 2 existing skips. Frontend had 27 passes and built.
- The native Discord suite passed 10 tests. An isolated Windows console start,
  Ctrl+C drain and ledger reopen passed. An in-process delivery fixture verified
  the allowlist and duplicate protection. Live Discord login and remote delivery
  were outside those checks.
- The Windows batch launcher discovered all 34 registered MCP tools.
  Backend health, OpenAPI, ffprobe and CUDA passed on the candidate.
  The caption endpoint reported that no caption provider URL is configured.

### Real GPU runs and artifact retrieval

| Run | Generation job | Gallery image | Canonical PNG | Linked MP4 |
|---|---|---:|---:|---:|
| 1 | `47f730de-2b91-482d-a230-d7ff2f6d678e` | 4486 | 3905 | 3906 |
| 2 | `96fa5488-76f4-43ca-8116-4cab765104f3` | 4488 | 3908 | — |

Both fresh Codex MCP sessions finished without manual job corrections. The
video job `5c2e59f4-8718-4393-86ca-38094184bcb5` finished after same-ID waits.
The original PNG bytes matched the saved files and decoded, including migrated
artifact 3886. The linked MP4 opened from Gallery. ffprobe decoded 49 frames
at 512 × 512 and 16 FPS, and the recorded source was PNG artifact 3905.
Direct JSON and CSV exports passed for both fresh Gallery image IDs.

The Civitai version for installed LoRA 75 requires explicit mature metadata
handling. The default request was refused after reading the complete file.
The explicit public-version lookup completed registration
`reg_02686edb96b44f098a6f4be8fcbce4be`, confirmed the existing LoRA identity
and SHA-256 through `resource_records`, and reused the job on replay.

### Phase 5 readiness

The candidate read the owner's `first_test` dataset of 20 images with 20 valid
captions and an Anima character profile. The dedicated Windows Python 3.10.11
environment used sd-scripts revision `c162e9039cc3228057b3fc6ae64ce770b87ab9bf`,
PyTorch 2.6.0+cu124 and Accelerate 1.6.0. The local Qwen3 and T5 tokenizers and
trainer imports passed. A CUDA tensor operation and BF16 support check passed on
the RTX 4070 Ti. The registered preflight returned a compiled recipe, the
`train` recommendation and zero blockers or warnings. The training queue
remained idle.

## Phase 4.5 production acceptance

On 2026-12-08, the first elevated activation installed `AIDrawingComfyUI` and
`AIDrawingBackend` under `NT AUTHORITY\LocalService` with delayed automatic
startup. Release `8b1c91a` used the verified candidate database. The activation
took a fresh SQLite backup and kept the previous database at its existing path.
The services owned the loopback listeners on ports `8188` and `8001`, ComfyUI
reported CUDA on the RTX 4070 Ti, and Backend health, OpenAPI and a migrated
Gallery record passed. The regular operator account could query, start and stop
both services. The later [Phase 6 reboot check](tasks/p6-09-windows-production-exit/evidence.md#windows-restart-result)
verified delayed automatic startup for both registrations.

| Generation job | Gallery image | Canonical PNG | Linked MP4 |
|---|---:|---:|---:|
| `cc435358-68dc-4f0e-a2d5-443f6b4a0b23` | 4515 | 3935 | — |
| `f36aef82-89e2-483d-ad86-0517d64960c2` | 4517 | 3937 | 3938 |

Both consecutive resource-ID generation runs completed without manual
corrections. MCP retrieved both 512 × 512 originals and migrated PNG artifact
`3886`. The PNGs decoded and their SHA-256 hashes matched the saved files.
Direct Backend JSON and CSV exports passed for both new Gallery images.

Video job `089c85ec-f858-4167-8986-48cc5be791ad` linked MP4 artifact `3938` to
PNG `3937` with profile `wan22_ti2v_film_v1`. The Gallery MP4 matched the saved
file. ffprobe decoded all 49 H.264 frames at 512 × 512 and 16 FPS.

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
