---
name: video-frame-and-film-rules
description: "Duration math, Discord defaults and decisions for the existing image-to-video + FILM path."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

`total_seconds` is the span from first to last frame, not the MP4 duration, so FPS is `(frames-1)/total_seconds`. Discord defaults: 3 s, 49 source frames, 97 FILM frames. The MiniMax H3 command runs on Argus MLX (Mac), not its stored ComfyUI graph. Frame limits are in the schemas.

## Why

Treating `total_seconds` as file duration gives the wrong FPS.

## How to apply

Decision: do not add `.meta.json` to the hidden `discord_*_fixed` graphs to expose them; Phase 4 decides whether the frozen video code is removed.

## Evidence

- [Fixed video workflows](../../backend/app/core/fixed_video_workflows.py).
- [Generation schemas](../../backend/app/schemas/generate.py).
