# p4-01 — Local video workflow admission

CTY accepted the Windows-local image-to-video trial and approved proceeding with
Backend admission. The trial ran on RTX 4070 Ti and ComfyUI 0.47.0 from a local
portrait PNG. It verified image-to-video and interpolation on Windows CUDA. The
[p4-03 record](../p4-03-windows-local-exit/task.md) tracks the live Windows-local
image prerequisite and RTX 4070 Ti exit checks.

## Fixed profile

- Wan 2.2 TI2V 5B FP16, UMT5 XXL scaled FP8, Wan 2.2 VAE, and FILM FP16.
- 512 × 512, 25 source frames on an 8 FPS timeline, FILM multiplier 2, and
  49 final frames at 16 FPS. Both decoded frame spans were 3.0 seconds. The
  final H.264 MP4 was 3.0625 seconds and SHA-256
  `53dc4ed77a3b5f85fed1c6cfa33d6ec177fdc0572588a697b27cacfbfe55aba5`.
- One seed selected by the Backend per job. The motion prompt comes from the
  caller. Sampling follows the trial's UniPC, simple schedule, 16 steps and
  CFG 4.5. Only the final interpolated MP4 is a graph output.

The exploratory ComfyUI prompt was `d0e500da-b63f-44eb-a158-946dda63f34a`.
It took 31.9 seconds with a sampled card-wide peak of 11,519 MiB. The run used
an isolated copy of Transformers without Mac metadata sidecars and disabled
the optional asset index after startup errors. These are deployment follow-up
items. Keep them outside the application workflow implementation.

## Done when

- An explicit Backend provisioning command verifies the four pinned assets and
  uses the existing resource record. An unchanged rerun or relocation preserves
  their canonical model IDs.
- One internal admission call accepts a usable canonical Gallery still and a
  motion prompt. It center-crops a staged copy to 512 × 512 and submits exactly
  one job to the existing local queue with the fixed graph and pinned bindings.
- An unusable source, missing loader or bad resource produces an actionable
  error without queue admission. A changed resource discovered at dispatch
  produces `video_profile_unavailable` before upload or ComfyUI submission.
- Offline checks cover these rules against the real source, record and queue
  logic. A fake ComfyUI transport is sufficient for this task.

Leave the public endpoint, MCP tool, final MP4 probe and Gallery provenance
publication to [p4-02](../../roadmap/PHASE-4.md#implementation-sequence).

## Provisioning

On the initialized Backend, set `COMFYUI_DIFFUSION_MODELS_DIR`,
`COMFYUI_TEXT_ENCODERS_DIR`, `COMFYUI_VAE_DIR`, and `COMFYUI_FRAME_INTERPOLATION_DIR`
to the installed model directories. Backend paths must resolve to the files
that the local ComfyUI loader selects first. Run `python -m
app.services.phase4_video_resources` as one command from `backend` in the Backend
environment. It returns a resource ID for each role.

Keep provisioned weights immutable while jobs are active. Admission and dispatch
read the live model search order and check stored filesystem evidence. The full
hash check runs during provisioning. Run it again after relocating or replacing
a weight, since Windows stat data can miss an in-place edit that preserves size
and timestamps.

## Offline verification

The Phase 4, queue and workflow suites passed all 88 targeted tests. On Windows,
the full Backend suite reported 598 passed, 82 failed and one skipped. The 82
failure IDs exactly matched pre-change `main` (`5d890901`) on the same Windows
environment. The admission tests used isolated resource records and ComfyUI
transport fixtures. Provisioning and live Backend dispatch are pending in the
deployed environment.
