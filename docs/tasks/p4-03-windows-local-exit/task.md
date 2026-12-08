# p4-03 — Windows-local Phase 4 exit

**Status.** CTY accepted the p4-03 functionality on 2026-12-08 after three
consecutive technical passes on Windows RTX 4070 Ti with zero manual fixes.
CTY deferred judging whether the generated visuals match the requests. The
exploratory result established the fixed profile for
[p4-01](../p4-01-local-video-workflow/task.md). Its clip and the
[p4-02 recording replay](../p4-02-recording-mcp/task.md) count as zero exit runs.

## CPU-only preflight (2026-12-08)

- Restored the migration SQLite backup to a separate Windows Backend data file
  and verified `PRAGMA quick_check`. The live Windows Backend on loopback port
  `8001` loaded the Phase 4 API. Its connectivity mode uses read-only SQLite,
  disables the ASGI worker lifespan and reports ComfyUI disabled. The Backend
  process resolved `ffprobe` 9.1 from its dedicated portable PATH entry.
- The registered Codex `ai-drawing` MCP negotiated the stdio protocol, discovered
  34 tools including `image_to_video`, and returned a reachable Backend. Through
  `gallery_get`, canonical artifact `3886` returned 1,386,516 original PNG bytes
  matching the migration manifest SHA-256
  `1be763dd4a86578289c9e4b1420eea3339480e35ed9ab2e4c11b7c60e23284ba`.
- The four video weights were hash-verified and provisioned in the Windows DB.
  MCP confirmed resource IDs `25` (Wan diffusion), `30` (UMT5), `12` (Wan VAE)
  and `96` (FILM) with verified SHA-256 values. The image prerequisite has a
  verified local candidate pair, Anima base `86` and compatible LoRA `75`.
  The Backend resolver selected `gen_txt2img_anima_lora_model_only` offline.
- The Backend ran from the Windows checkout with base commit `5d890901` and
  local Phase 4 changes. Reconfirm the source and live ComfyUI loader paths on
  the final candidate. This preflight submitted zero image or clip jobs and
  counts as zero exit runs.

## Live Windows image prerequisite

On 2026-12-08 the registered MCP reached the Windows Backend and its same-host
ComfyUI 0.47.0 running on CUDA RTX 4070 Ti. The worker was unconfigured. The
Backend resolved `ffprobe` 9.1 in its own PATH. All four pinned video loaders
were visible in ComfyUI and the verified resource IDs were `25`, `30`, `12`
and `96`.

The local MCP image job `90083d1a-2134-41d5-948e-e4cfdcea4eac` used Anima
resource `86` and LoRA `75`, and produced Gallery image `4476` with canonical
SaveImage artifact `3891`. Its original PNG opened at 512 × 512. The migrated
original `3886` opened at 1024 × 1024 and matched the migration SHA-256. The
first wait reported `artifact_locator_unavailable` because the Backend wrote
native relative path separators. After fixing portable path serialization,
the same job and artifact IDs returned usable locators through MCP. No new
job was submitted for the fix. This separate prerequisite precedes the series.

## Before the live series

- Complete [Windows-local image acceptance](../../windows-local-migration.md#accept-the-windows-image-flow)
  on the formal Windows RTX 4070 Ti target. Demonstrate one real, local MCP
  image job with an installed checkpoint and LoRA selected by resource ID.
  Retrieve and open both its original PNG and a known migrated Phase 2 original
  via MCP Gallery. Record the job, Gallery image and canonical artifact IDs,
  and the working locators. This prerequisite run is separate from the series.
- Record the deployed commit and any local changes, and confirm the intended
  Backend build, its same-host CUDA ComfyUI and RTX 4070 Ti, and the Codex MCP
  connection to that Backend. Use the Windows Gallery and leave
  `NVIDIA_WORKER_URL` empty. Confirm `image_to_video` is visible in MCP discovery.
- Before the first counted run, verify the installed `wan22_ti2v_film_v1`
  profile and its ComfyUI loaders. Record the four provisioned resource IDs
  and SHA-256 values using [p4-01](../p4-01-local-video-workflow/task.md), and
  confirm `ffprobe` is on the deployed Backend runtime's `PATH`. Use installed,
  compatible image resources during the series.

## Fixed inputs

Send each sentence verbatim, in order, to a fresh Codex session. Use the listed
source dimensions for the image call. Video stays square.

| Run | Exact sentence | Source and motion coverage |
| --- | --- | --- |
| 1 | 畫一張樹蔭下晾著一塊紅色方巾的院子照片，再用這張圖做一段方巾被微風吹得輕輕擺動的短片。 | 768 × 768. Mid-distance scene, fluttering fabric. |
| 2 | 畫一張窗邊木桌上一杯熱茶的特寫照片，再用這張圖做一段茶杯冒著細細白霧、鏡頭慢慢向前靠近的短片。 | 768 × 768. Tabletop close-up, rising steam and a slow push-in. |
| 3 | 畫一張寬幅湖景照片，讓一艘黃色小船出現在畫面中央，再用這張圖做一段小船緩緩橫向漂動、水面泛起細小漣漪的短片。 | 768 × 512. Wide centered subject, lateral drift and ripples. Exercise the square center crop. |

## MCP order for each session

1. Read `resource_records` for the installed image model IDs. Call
   `generate(mode="template", execution_target="local", batch_size=1,
   prompt=..., width=..., height=..., resource_selection={checkpoint_id,
   loras:[{resource_id, strength_model, strength_clip}]})` once. Use the explicit
   `loras: []` when the scene needs no LoRA. Derive the image prompt and the
   separate motion prompt from the single supplied sentence.
2. Call `wait_for_job(job_id=<image job>, timeout_seconds=50)` until terminal.
   Get the new canonical still artifact ID emitted by SaveImage from the completed
   job, then call
   `gallery_get(artifact_id=<still artifact>, include_content=true)`. Open the
   original PNG and record its dimensions. Keep the Gallery image ID distinct
   from the canonical artifact ID. If the wait result reports the preview row,
   match the saved still to a Gallery image via the same job and path. If
   the PNG exceeds the inline limit, call
   `gallery_get` without `include_content` for the same ID and open the
   original from its returned locator.
3. Call `image_to_video(source_image_artifact_id=<still artifact>,
   motion_prompt=<motion from sentence>)` once. Record the returned queued ID.
4. Call `wait_for_job(job_id=<clip job>, timeout_seconds=50)` until terminal.
   Read `job_status(job_id=<clip job>)` to confirm `completed` and the same
   single final video artifact. Call `gallery_get(artifact_id=<clip artifact>)`
   and verify its record against the job, source, fixed workflow and resource
   bindings. Open the returned local path or Gallery URL and play the MP4.

If a wait times out, read `job_status` on the same ID and continue bounded reads
of that ID while it remains active. Normal handling includes same-ID reads,
opening MCP-returned locators, and read-only playback and evidence collection.
Any corrective retry, duplicate submission, manual prompt or parameter fix,
resource/configuration/service change during the series, or direct Backend or
ComfyUI recovery is a manual fix. Record the failure or intervention, stop the
series and reset the streak to zero. After resolving the blocker outside the
series, begin again with run 1 in a new session. A counted run requires one image
job, one video job and zero manual fixes from the original sentence.

## Interrupted first attempt

The first case admitted one image and eventually published its canonical still
`3893` and clip `3894`. During image recording, `wait_for_job` observed a transient
HTTP 404 because the queue cleared the running slot before persisting the
outcome. The observed clip is diagnostic. The Backend now keeps the running
status visible through recording, and the restarted series begins again with
case 1. The prerequisite image and the interrupted case retain their IDs.

## Evidence and acceptance

- For each run, save its session ID, exact sentence, ordered MCP requests and
  response envelopes, job IDs and terminal states, source Gallery image ID,
  canonical still and clip IDs, and working source and clip locators. Record the
  image selection and workflow, input and motion prompts, and the manual fix
  count. Compare the retrieved original with run 3's square framing and record
  whether the centered boat remains visible and its proportions are preserved.
- For each clip, capture the linked source ID, job ID, `execution_target=local`,
  effective `gen_img2video_wan_first_frame` workflow, Backend seed, profile and
  model resource IDs and SHA-256 values for diffusion model, text encoder, VAE
  and FILM. Verify that the recorded graph has 25 source frames, FILM
  multiplier 2 and 16 FPS output against the fixed profile's 8 FPS source
  timeline. Preserve the measured H.264 MP4, 512 × 512, 49 readable frames at
  16 FPS, timeline span of 3.0 seconds and container duration within 0.0625
  seconds of 3.0625 seconds. Record actual playback and the probe measurements
  for the MP4 opened through the returned locator.
- Count exit after three consecutive passes on the deployed RTX 4070 Ti candidate.
  Present all three source PNGs, playable MP4s and linked records to CTY for
  visual review. Record technical pass and CTY's visual assessment separately.
  Keep offline verification, running-service checks, real generation and
  artifact retrieval distinct in the evidence, following the
  [Phase 4 exit checks](../../roadmap/PHASE-4.md#verification).

## Formal technical results (2026-12-08)

The deployed Windows candidate used base commit `5d890901` and the local Phase 4
changes, portable Gallery path fix, and queue recording fix. The registered
MCP reached the Windows Backend and same-host CUDA ComfyUI on the RTX 4070 Ti.
The Backend resolved `ffprobe` 9.1 from its runtime PATH. Each fresh Codex
session submitted one image from resource `86` and one `image_to_video` job.
The runs completed in order with zero manual fixes or duplicate submissions.

| Case | Codex session | Image job | Gallery image / still artifact | Video job | Clip artifact |
| --- | --- | --- | --- | --- | --- |
| 1 | `01a25180-da3c-7083-bffe-1cbdb92b3162` | `d5bb81d3-39f3-4cb1-9cd9-5a7a637018c0` | 4480 / 3896 | `12deb5dd-bff1-4be2-b7c0-c77a5838766d` | 3897 |
| 2 | `01a25183-6da3-7db3-bf80-cc686d5b3a9e` | `0c1e0179-3c10-4580-81af-871b881b47f3` | 4482 / 3899 | `24e2046d-cae9-435d-b03e-18d04f8959d4` | 3900 |
| 3 | `01a25185-e393-7440-b775-1c58e26eba22` | `15f8284b-22e9-43bc-a76a-51c976c8d477` | 4484 / 3902 | `b376b32c-32d9-49f3-91ae-89e1317078fd` | 3903 |

All three original PNGs were opened and hash-checked. The exact same IDs were
read through MCP to capture the complete bytes after Codex trimmed the logged
inline PNG response. All MP4s were opened from their MCP-returned Gallery
locators and software-decoded with `ffprobe`. Each was H.264, 512 × 512, with
49 frames at 16 FPS, a 3.0-second timeline span and a 3.0625-second container
duration. Each clip linked its exact still and the pinned Wan/UMT5/VAE/FILM
resource IDs `25`, `30`, `12` and `96` with verified hashes. The source logs,
locators, hashes, graph evidence and decoded contact sheets are in the local
`E:/windows-data/phase4-acceptance/20261208-windows-local/formal-02` folder.

Visual observation for CTY review: the red cloth flutters. The tea clip shows
no distinct rising steam and slightly widens. The lake clip retains the full
boat and its proportions in the square crop, with water ripples and subtle
boat wobble. The boat stays close to its original position.

Targeted offline checks passed with 88 Backend tests and 76 MCP tests with one
skip on rerun. The training wait fixture
`test_pending_timeout_then_same_id_recovery_without_mutations[queued-training]`
failed once and reproduced on the unchanged base checkout.
