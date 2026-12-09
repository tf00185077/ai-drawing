# Phase 7 Windows First check

2026-12-09 Asia/Taipei. CTY confirmed completion of the E: service migration.
The [Phase 7 plan](../../roadmap/PHASE-7.md) governs this check.

## Registered services

Both automatic delayed WinSW services run as `NT AUTHORITY\LocalService` with
unrestricted per-service SIDs. E: was a healthy fixed NTFS volume. SCM and
listener queries identified the service and child PIDs below. The current
account received access denied querying the protected child-process owners
directly. The service accounts were read from SCM.

| Role | WinSW executable directory | Effective manifest | WinSW / supervisor / listener PID | Listener and readiness |
| --- | --- | --- | --- | --- |
| ComfyUI | `E:\AI-Drawing-Service\ComfyUI` | `deployment.comfy.json` | 27208 / 36984 / 11996 | `127.0.0.1:8188`, ComfyUI 0.47.0, CUDA RTX 4070 Ti |
| Backend | `C:\Program Files\AI Drawing Services` | `deployment.json` | 33560 / 18216 / 20992 | `127.0.0.1:8001`, healthy, database-backed Gallery read |

Both WinSW XML files invoke the installed `service_runtime.py run` with the
manifest beside the respective XML. The launcher copies have the same SHA-256,
`2c3c91e49e60b872fc51cc226e7a95b908688a213ad07c1c7f5446578b16b336`.
The repository launcher differs and supports Phase 6.5. The installed Backend
uses the legacy binding and has no installed `windows-release.json`. Its
checkout HEAD is `fd06cc7e794297bfeb82999aef0f3b89faabff56`, tree
`c0d10777aa91e3e7736aee4b59a2a7492c80c8c9`, with `NVIDIA_WORKER_URL` empty.
The direct Windows service procedure applies.

The manifests are owned by Administrators. The on-disk Backend manifest
SHA-256 is `6c8f0b888128fc02a4b8a6ffc141f76d4c852d943de118811edb1129d34fa5d3`.
The on-disk ComfyUI manifest SHA-256 is
`4c49c8de08583d49dbc43e12a924116ab824be999a2ef10692158faf9ddfa869`.
The Backend WinSW configuration refers to the C: manifest. Its unused ComfyUI
section is distinct from the active E: ComfyUI binding. The child Python
executables and required files opened for reading. Directory ACLs show Modify
for the corresponding service SID on the currently bound writable directories.

The active Codex stdio registration launches Python 3.11 with
`-B -m mcp_server.server` and points `PYTHONPATH` at the installed checkout.
A fresh session with those launch settings initialized, listed 30 tools and
reported Backend and ComfyUI reachable with no worker configured.

## Storage requirements before and after

Paths below use these prefixes. `Service` is `E:\AI-Drawing-Service\ComfyUI`,
`Kit` is `C:\Program Files\AI Drawing Services`, `Local` is
`C:\Users\user\AppData\Local`, `Checkout` is
`Local\AI-Drawing\production-checkout`, `BackendData` is
`E:\windows-data\ai-drawing-backend`, `Database` is
`BackendData\phase-4-5-20261208-150256`, `State` is
`BackendData\data\windows-services`, and `Publication` is
`E:\AI-Drawing-Service\ModelPublication`.

| Role and key | Current active entries, in order | Target |
| --- | --- | --- |
| ComfyUI `required_files` | `Service\comfy-source\main.py`, `Service\extra_model_paths_windows.yaml` | Both entries |
| ComfyUI `writable_dirs` | `Database\comfy-input`, `Database\comfy-output`, `Database\comfy-user`, `Service\comfy-state\temp`, `Service\comfy-state\cache` | All five entries |
| ComfyUI `hardlink_dirs` | `[]` | `[]` |
| Backend `required_files` | `Database\auto_draw.candidate.db`, `Kit\ffprobe\ffprobe.exe`, `Checkout\backend\app\main.py`, `Local\AI-Drawing\trainer\c162e903-py310\Scripts\python.exe`, `Local\Programs\Python\Python310\python.exe`, `Local\AI-Drawing\trainer\sd-scripts-c162e903\anima_train_network.py`, `Local\AI-Drawing\trainer\sd-scripts-c162e903\configs\t5_old\tokenizer.json` | Database and `app\main.py` in the same order |
| Backend `writable_dirs` | `Database`, `E:\ai-drawing\gallery`, `BackendData\outputs`, `Database\comfy-input`, `State\prompt-library`, `Checkout\backend\workflows`, `Kit\backend-state\temp`, `State\video-staging`, `State\film-work`, `Checkout\prompt_library\recipes` | Keep all entries except `video-staging` and `film-work` in the same order |
| Backend `hardlink_dirs` | Under `Publication`: `checkpoints`, `loras`, `vae`, `embeddings`, `controlnet`, `upscale_models`, `diffusion_models`, `text_encoders` | `[]` |

The archived pre-migration manifest shows the old ComfyUI FILM and Anima file
gates and the old Backend Anima, Qwen and VAE gates. The current active
manifests already omit them. The active primary ComfyUI models directory and
both extra-model base roots were present. The shared `embeddings` and
`clip_vision` category paths were absent. ComfyUI tolerated the absent category
directories and the publication root supplied an embeddings directory.

The effective `LORA_ANIMA_T5_TOKENIZER_PATH` points to the existing
`configs/t5_old` directory. The old manifest gates startup on the
`tokenizer.json` file inside that directory.

## Isolated Windows startup

The scratch setup used a Git archive of the live Backend revision, a separate
SQLite database and writable paths, the installed launchers, interpreters and
ComfyUI code, and unused loopback ports. It ran under the interactive account.
Both scratch model roots initially held only empty category directories.

- The same scratch bindings with one absent optional file added to each
  `required_files` array failed with exit code 1 before either child started.
  The ComfyUI failure named `anima_baseV10.safetensors`. The Backend failure
  named `ffprobe.exe`. The pre-child gate is the launcher's `check_storage`,
  which opens required files, writes temporary canaries and tests hard links.
- With the target arrays the ComfyUI child PID 35256 bound port 54663 and
  reported RTX 4070 Ti CUDA. The Backend child PID 9616 bound port 54664.
  `/health` returned healthy, the Gallery returned the empty scratch database,
  and `ffprobe` was unavailable on the scratch PATH.
- A separate scratch Backend binding naming an absent essential
  `app/main.py` failed before child launch with exit code 1.
- The same configured MCP command and source with scratch URL and Gallery
  overrides initialized and listed 30 tools. `health` reported connected
  services with zero models and no worker. `list_resources` succeeded with
  empty checkpoint, LoRA, diffusion model, text encoder and VAE inventories.

An earlier scratch attempt reached both readiness probes and initialized MCP.
Its observer read the wrong JSON nesting on `list_resources`. The observer
correction preceded the E: scratch run.

## Job and inventory baseline

The fixed files were absent from the production loader roots and the searched
migration backups. The scratch observer verified distributor SHA-256 values
before placing any files in the isolated loader root.

| File | Bytes | SHA-256 | Source |
| --- | ---: | --- | --- |
| `sd_xl_base_1.0.safetensors` | 6938078334 | `31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b` | [Stability AI SDXL Base 1.0](https://huggingface.co/stabilityai/stable-diffusion-xl-base-1.0/blob/ce8cd4d6569112b0c0ad48cdd18560fe0bcc7a48/sd_xl_base_1.0.safetensors) |
| `qwen_3_06b_base.safetensors` | 1192135096 | `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba` | [Anima encoder](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/text_encoders/qwen_3_06b_base.safetensors) |
| `qwen_image_vae.safetensors` | 253806246 | `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f` | [Anima VAE](https://huggingface.co/circlestone-labs/Anima/blob/main/split_files/vae/qwen_image_vae.safetensors) |

The scratch Anima request queued job `df2dd0f3-cc21-4e40-b63e-ca5d7600f64d`.
The first `wait_for_job` returned `submission_failed`. Its `UNETLoader` node
error named the missing `anima_baseV10.safetensors`. The general inspection hint
did not say where to restore the selected model or how to choose an available
one. The Qwen and VAE files were present and ComfyUI reported only the UNET
loader error.

On the same processes the hot-added SDXL checkpoint appeared on disk, in
MCP `list_resources`, in Backend `/api/generate/available-resources`, and in
ComfyUI's `CheckpointLoaderSimple` choices. Registration job
`reg_2a98e9103f244209bc29a59f83309c8a` hashed the entire checkpoint and
returned `resource_registration_restricted`. Civitai's published version
126601 gives the model an NSFW flag of false and the version a mixed rating
mask of 7. Fixture preparation needs the explicit `include_nsfw` option for
this known version. A new fixture preparation attempt uses a fresh
idempotency key after the original job reached terminal failure.

With that input the new job `reg_dc54620a16db473ea04153e3506f2212` completed
and registered scratch resource `1` with the exact locator and verified
SDXL hash. Its three same-ID wait timeouts occurred while hashing the fixture.
The observer then hit a null error field on the successful result.
After correcting the observer and reopening the scratch services and MCP,
the same registration job returned completed. No second model registration
or generation was submitted after that observer error.

The SDXL control used resource ID `1`, an empty LoRA list, template
`default`, seed `71210`, 8 steps and 512 × 512 pixels. ComfyUI PID 36768
reported CUDA and completed job `19bf5868-30e4-49e6-9b3d-0224759a043f`.
MCP `gallery_get(include_content=true)` retrieved scratch canonical
SaveImage artifact `1`. The decoded PNG was 330544 bytes with SHA-256
`ad4fccf21e6a235fa92c68ca451cd71ec692726c937db972ab8b21cb0ffde783`.

Two manual corrections followed the Anima request during fixture setup:
the explicit Civitai rating opt-in after terminal registration failure and the
observer recovery with a scratch restart. Preparation also included bounded
same-ID status reads. The Anima request and successful SDXL generation each
needed one job submission and one terminal wait. The hot-add observation
used the original same running processes. The eventual generation used the
reopened scratch stack. The baseline contributes zero production exit runs.

## Operation probes on the incumbent

A separate set of 12 Windows probes ran against a Git archive of `fd06cc7`
using scratch SQLite and paths, synthetic provider responses and controlled
filesystem faults. None used the production database, service processes or GPU.

| Operation | Observed result |
| --- | --- |
| Civitai acquisition | A destination with working writes and no hard-link support consumed both synthetic body chunks before the durable job failed with `civitai_download_failed`. A regular file at the parent path prevented the body request but returned the same generic code. Neither left a final or installed resource. |
| Trained LoRA publication | A rejected hard link occurred after copying the checked 184-byte fixture. `lora_registration_failed` retained the source and owned registration marker. Restoring support allowed same-job publication, and a further replay reused the verified final. |
| Training prerequisites | A missing family script already returned `train_script_missing` without creating a job. A missing Qwen encoder, VAE or tokenizer each returned `unexpected_error` without creating a job. A missing configured Python executable was accepted with precision `no` and then failed as `kohya_failed` when the Windows wrapper could not launch the trainer. |
| Phase 4 image to video | Absent `ffprobe` and blocked output-derived staging each returned `503 video_profile_unavailable` with a relevant repair hint. |
| Fixed video upload and host FILM | File-as-directory faults in `VIDEO_STAGING_DIR` returned a plain HTTP 500 on the AnimeGen multipart route. The FILM finalization path returned `recording_failed` at `film_interpolation` for the same fault in `FILM_WORK_DIR`, with no recovery hint or partial Gallery MP4. |

## Offline baseline

The unchanged product code on Windows `main` at `c4ef4f5` reported 677 passed,
82 failed and 1 skipped in the Backend suite, 333 passed and 2 skipped in the
MCP suite, and 25 passed in the Windows release suite. Candidate verification
must compare failure IDs on the same Windows setup. The Backend failures were
76 guarded child-process test failures before MCP could start on Windows,
4 missing symlink privileges, 1 unavailable FIFO, and 1 Windows open-file
rename difference.

## Production verification remaining

The scratch checks used separate paths and processes. The registered service
bindings and production model library received no changes. The migration's
cold-boot check, exact-revision deployment, real Civitai transfer and
three-run Phase 7 exit series remain pending.
