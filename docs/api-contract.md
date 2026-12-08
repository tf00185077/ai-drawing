# API contract

The running Backend's `/openapi.json` (and `/docs`) is the API contract; the
schemas in `backend/app/schemas/` define it. Older code comments point here.
Resource-ID generation rules: [Civitai](civitai.md#generating-from-resource-ids).
Agent-facing use: [MCP](mcp.md).

## Gallery media locators

Gallery-relative paths in job status and Gallery detail JSON use `/` separators.
The Backend converts legacy Windows relative paths at read time and preserves
the original job, image and artifact IDs.

Generation job status remains `running` while the Backend saves and records
outputs. Once recording finishes, the same job ID reports the result.

## Fixed image-to-video

`POST /api/generate/video/from-image` accepts `source_image_artifact_id` from
Gallery and a nonempty `motion_prompt`. It returns HTTP 202 with `job_id` and
`status: "queued"`. The Backend chooses and verifies the local video profile.

Poll `GET /api/generate/job/{job_id}` with the returned ID. A failed job may
include `failure_code` and `failure_hint`. After completion, use the clip's
canonical artifact ID with `GET /api/gallery/artifacts/{artifact_id}`. Fixed
profile videos include `video_provenance` with the source image artifact ID,
profile, local target, seed and verified model resource IDs and hashes.
