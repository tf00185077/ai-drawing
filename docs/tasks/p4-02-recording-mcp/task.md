# p4-02 — Final video recording and MCP delivery

Expose the [p4-01 fixed profile](../p4-01-local-video-workflow/task.md) through
one MCP intent, and complete the existing job and Gallery flow. CTY authorized
CPU-only verification for this task. Use test fixtures and an existing MP4 for
probe checks. ComfyUI startup, GPU use and new generation are outside this run.

## Done when

- `image_to_video(source_image_artifact_id, motion_prompt)` calls
  `POST /api/generate/video/from-image` and returns one queued Backend job ID.
  The request supplies only the canonical image artifact ID and motion prompt.
  The Backend preflights `ffprobe` and preserves stable codes and recovery hints.
- Only the fixed graph's final output reaches MP4 validation. `ffprobe` checks
  H.264, 512 × 512, 49 readable frames, 16 FPS and the fixed duration tolerance.
  The Backend publishes one canonical Gallery artifact with the source ID,
  effective workflow, local profile, seed, model resource IDs and hashes, and
  measured output fields. Failed validation or recording leaves the job failed
  and its output unpublished.
- Existing job reads and `gallery_get` return the canonical clip and supported
  locator. The Gallery response projects video provenance for the fixed profile.
  The `include_content` path retains its existing PNG scope.
- Offline tests exercise submission, final-output validation and publication,
  failure cleanup, provenance reads, and the registered MCP intent. The live
  Windows-local end-to-end cases remain in p4-03.

## CPU-only verification

- The focused Backend suites passed 121 tests. The Phase 4 MCP checks passed 17.
- The full Windows Backend suite passed 625 tests, skipped one, and reproduced
  the same 82 failures as pre-change `main`. The full Windows MCP suite passed
  344 tests, skipped two, and reported nine failures. Those failure cases were
  reproduced on pre-change `main`, including intermittent timeout assertions.
- The Backend probe accepted the existing 49-frame, 16 FPS H.264 MP4 and rejected
  its existing 25-frame precursor. A recording replay returned one canonical
  artifact with source lineage and retrieved bytes matching the approved clip.
  The replay used the existing clip, an isolated Gallery and simulated ComfyUI
  output delivery.
- The deployed Windows service and real MCP generation remain to be verified in
  p4-03. This task ran without ComfyUI startup, GPU use or new media generation.
  The Dockerfile adds FFmpeg, and the CPU probe ran from a scratch Windows
  binary. A running Docker image or native Backend PATH was not changed.
