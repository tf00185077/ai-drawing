# Phase 4 — One sentence to a short clip on Windows

**Status.** CTY accepted the RTX 4070 Ti exploratory clip and approved p4-01.
The [p4-01 task](../tasks/p4-01-local-video-workflow/task.md) records the fixed
profile and Backend admission. [p4-02](../tasks/p4-02-recording-mcp/task.md) adds
the MCP intent and final clip recording. CTY confirmed the Windows RTX 4070 Ti
as the acceptance target. The [p4-03 record](../tasks/p4-03-windows-local-exit/task.md)
holds the fixed inputs and completed Windows-local image prerequisite. Three
consecutive technical runs passed on 2026-12-08. CTY accepted the functionality
and deferred judging the generated visuals against the requests.

**Role and dependency.** Extend the Phase 2 image flow on the Windows RTX 4070 Ti.
Codex, the Backend and ComfyUI run on the same Windows host, with
`NVIDIA_WORKER_URL` empty. The prerequisite is
[Windows-local image acceptance](../windows-local-migration.md#accept-the-windows-image-flow),
including an actual resource-ID image and retrieval of a new and a migrated PNG.
Phase 3 and 3.5 stay paused.

## Implementation contract

- **One intent and one workflow.** Add `image_to_video(source_image_artifact_id,
  motion_prompt)` as the only new MCP intent. Submit through
  `POST /api/generate/video/from-image` and return one queued `job_id` in the
  existing MCP envelope. A positive canonical Gallery artifact ID selects one
  still image. The caller supplies a nonempty motion prompt. The Backend selects
  the fixed workflow, resource bindings, dimensions, frame count, FPS and seed
  policy.
- **Resolve and stage the source.** Use the exact Gallery record and resolve its
  readable file inside the configured Gallery root. Stage a copy outside the
  served Gallery and apply the existing still-image upload size limit. Accept
  still PNG, JPEG and WebP inputs. Scale to cover, then center-crop to the fixed
  dimensions without stretching. Preserve the Gallery original. Return
  `video_source_unavailable` before admission for an absent record, unsupported
  media or unusable file, with a reason and a hint to select a usable canonical
  image or generate a new one through Phase 2.
- **Bind installed resources.** The fixed profile identifies the required model
  roles and expected SHA-256 values. Reuse verified rows in the existing Backend
  resource record. Use an explicit Backend-owned deployment step for assets the
  current registration flow cannot represent. It verifies their hashes, records
  their source and Windows loader locators, and reuses matching IDs on rerun or
  relocation. Include the diffusion model, encoder, VAE and any interpolation
  weights the profile uses. Check node names and loader choices through the local
  ComfyUI inventory. Treat provisioned files as immutable while clip jobs are
  active. Recheck verified file evidence at dispatch to catch changes while
  queued. Return `video_profile_unavailable` with the affected node or resource
  when the profile fails admission or dispatch. The generic registration WIP
  stays frozen.
- **Publish one final video.** Use the existing local queue, output fetch and
  artifact recording. Select only the fixed graph's final output and stage it
  outside the served Gallery. Use `ffprobe` on the Backend runtime's `PATH` to
  verify H.264, MP4, dimensions, frame count, FPS and container duration. Publish
  the validated file to Gallery before marking the job complete. Persist the
  source image artifact ID, job ID, effective workflow, prompt, seed, local
  execution, model resource IDs and hashes,
  interpolation profile and measured output metadata in the existing video
  artifact record. Reject an invalid final MP4 as `video_output_invalid`. A
  processing, validation or recording failure leaves a failed job with a recovery
  hint and no published result. Clean up only that job's unpublished files.
- **Retrieve by ID.** Reuse `wait_for_job` and `job_status` with the same `job_id`,
  then call `gallery_get(artifact_id=...)`. The clip uses its own canonical
  `artifact_id`. Return the supported local path or Gallery URL and open the MP4
  through that locator. The existing `include_content=true` path stays specific
  to bounded PNG reads. Preserve stable error codes and recovery hints across MCP.

## Implementation sequence

Use one-page `docs/tasks/<task>/task.md` specs after the First check. Keep each
task to its acceptance items and defer unrelated findings to the
[backlog](../tasks/BACKLOG.md). The sequence defines the task boundaries.

| Task | Work | Done when |
| --- | --- | --- |
| p4-00 First check | In local Windows ComfyUI, start from a verified migrated Gallery PNG. Use the existing [Wan 2.2 TI2V 5B first-frame graph](../../backend/workflows/gen_img2video_wan_first_frame.json) as the first candidate. Trial interpolation between decode and video encoding on Windows CUDA. | One interpolated MP4 opens. Record the graph, node versions, model files and hashes, source and final frame counts and FPS, dimensions, duration, elapsed time, peak VRAM and every intervention. Freeze one profile from the result before writing implementation tasks. If the candidate fails, record the blocker and evidence before choosing another approach. |
| [p4-01 Local fixed workflow](../tasks/p4-01-local-video-workflow/task.md) | Make the selected profile Backend-owned, bind its installed resources and resolve the canonical Gallery source for the existing local queue. Keep admission internal until p4-02. | In the offline checks, a valid source enters one local job with the selected graph and bindings. A source or dependency error stops admission and identifies the corrective action. |
| [p4-02 Recording and MCP delivery](../tasks/p4-02-recording-mcp/task.md) | Provide the MP4 probe in the selected Backend runtime, validate and record the final output, expose the endpoint and MCP intent, and align the catalog, registration, tool discovery expectations and topic docs. | Offline checks prove final-only publication, lineage and failure handling. The p4-03 runs supply live MCP, MP4 retrieval and playback evidence. |
| [p4-03 Phase exit](../tasks/p4-03-windows-local-exit/task.md) | Run the three prewritten one-sentence cases on the deployed candidate and present the results to CTY. | Three consecutive real runs meet every exit check below. |

**Technical choice.** Prefer interpolation inside the ComfyUI graph so one
Windows CUDA environment produces the clip. The legacy
[Backend FILM path](../../backend/app/services/film_postprocess.py) currently
selects MPS or CPU and uses Mac-oriented defaults. Reconsider it only if evidence
from the First check changes the design. Keep one production runtime.

**Timing rule.** Fix the source frame count, interpolated count and timeline span
in the selected profile. Interpolation must increase frame count and FPS while
preserving the first-to-last-frame span. Compare `(frames - 1) / fps` at source
and output within one output frame interval. Compare measured MP4 duration to
`output_frames / output_fps` within the same tolerance. Container duration and
timeline span are separate measurements. Measure the raw source count and FPS
in the First check with a temporary ComfyUI output. For each production job,
verify the graph uses the frozen source timing and interpolation settings, and
compare the probed final output with that profile. Production publishes only
the final clip.

## Verification

Run offline tests with an isolated test root. Use one test per new business rule,
with fixture cases for distinct outcomes. Exercise the real implementation
boundaries with fake ComfyUI responses and small local fixtures.

| Offline rule | Expected result |
| --- | --- |
| Valid canonical Gallery still and installed profile | One local job uses the exact source and pinned model bindings. Check framing with a mismatched aspect ratio if Phase 4 adds its own normalization logic. |
| Bad source | A missing row, unsupported media or missing/out-of-root file produces a stable source error and zero admissions. |
| Missing or mismatched profile dependency | The Backend identifies the dependency. An error discovered at admission admits zero jobs. A changed file discovered at dispatch submits zero prompts to ComfyUI. |
| Successful final video recording | One canonical video artifact links to the source and job, with actual output measurements and resource provenance. |
| Interpolation, validation or recording failure | The job fails with a recovery hint. The raw clip and partial result stay unpublished, and the source still remains available. |
| New MCP translation, when it owns distinct behavior | A registered wrapper test checks only behavior owned by the tool, such as preserving the Backend error and recovery hint. Reuse existing wait and Gallery coverage. |

Add a timing math test only if Phase 4 implements or changes that rule. Compare
failures with pre-change `main` on the same environment. Follow
[verification decisions](../decisions/verification.md) and [AGENTS](../../AGENTS.md#verification)
for the final baseline check and known Windows limitations. Record any unavailable
reference-host check as unverified. Keep results for offline tests, running
services, real generation and artifact retrieval distinct.

**Real Windows checks.** At the First check record the manual baseline. For the
exit, record the deployed commit and confirm the running Backend reaches the
expected CUDA ComfyUI and selected profile. Fix three distinct input sentences
before the first exit run. Use three fresh Codex sessions. Each sentence requests
a new image and a motion clip from that image. Installed resources may be reused.
Every counted run must meet all of these conditions.

1. Phase 2 creates a fresh Gallery image. The agent submits exactly one clip job
   from that image's canonical artifact ID. The Backend records local execution.
2. MCP reports the completed clip job and its new canonical artifact ID. The
   Gallery record links to that run's source, fixed workflow and model resources.
3. The returned locator opens the actual MP4. The measured dimensions, frames,
   FPS and duration match the fixed profile and timing rule. The player decodes
   the clip. Show CTY the source, clip and linked records for visual review.
4. Record zero manual fixes. Bounded waits and status reads on the same job ID,
   and opening the returned locator, are normal result handling. A corrective
   retry, duplicate submission, manual intervention or direct Backend/ComfyUI
   call to recover a run breaks the streak and resets the count.

## Scope exclusions

- **Runtime and product.** Remote workers, transfers, PowerShell control,
  installer automation, automatic node repair, alternate production video models,
  keyframes, longer clips, audio, batch, concurrency, custom user graphs, UI,
  Discord, training and broader registration or download changes.
- **Testing.** Worker auth and transfer, legacy video, general GPU/load benchmarks,
  macOS video generation, full Phase 2 live Civitai reruns, frontend feature
  coverage, historical artifact repair, schemas, documentation, migrations,
  cross-layer parity and test harnesses. Unchanged code uses existing regression
  coverage. CTY judges aesthetics separately from technical pass criteria.
- **Remove/freeze.** Keep legacy Wan keyframe, Argus MLX and Discord video paths
  frozen for existing callers and history. Keep hidden `discord_*_fixed` graphs
  hidden. Preserve existing models, data, outputs and Gallery records.
