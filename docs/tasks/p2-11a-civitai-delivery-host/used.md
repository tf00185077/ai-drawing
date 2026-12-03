# Real MCP acquisition evidence

2026-12-03 · [AID-256](http://127.0.0.1:3100/AID/issues/AID-256).
Product candidate: `96a81cea7fce6ccca6db349ab417db977c9ca7f7`.
Real Python MCP SDK sessions initialized the stdio server using
`bash scripts/run-mcp-server.sh`, Backend `http://127.0.0.1:8001`, Gallery
`/Volumes/AI-Drawing-16T/ai-drawing/gallery`. The following are actual calls,
in order; no acquisition was repeated.

| Call | Tool arguments | Returned evidence |
|---|---|---|
| 1 | `civitai_search(query="watercolor", resource_type="lora", base_model="SDXL 1.0", limit=5)` | Included model 121538, version 132247, safe version, 11,860,808 bytes. |
| 2 | `civitai_inspect(version_id=132247)` | Safe (`nsfw_level=1`), file 96085, `watercolor_v1_sdxl.safetensors`, SafeTensor, SHA-256 below. |
| 3 | `resource_records(sha256="d375ae7e68e1377305c168b0550a0fda33925421f570f87870fb19278786e9ac")` | Empty items, total 0. Target filename also absent from the configured LoRA root before acquisition. |
| 4 | `civitai_resource_acquire(source="https://civitai.com/models/121538?modelVersionId=132247", idempotency_key="aid-256-p2-11a-initial-132247")` | Initial durable job `dl_985ec1ff66ce41eab6d70dd8a0e3aa30`, resource 84, queued/downloading at zero bytes. |
| 5 | `wait_for_job(job_id="dl_985ec1ff66ce41eab6d70dd8a0e3aa30", timeout_seconds=50)` | Completed, component `download_verified`, downloaded/selected/result bytes all 11,860,808, `resume_used=false`, verified SHA-256 below. |
| 6 | `resource_records(resource_id=84)` | Installed, path available, `sha256_verified=true`, declared/measured bytes 11,860,808; version 132247 / file 96085. |

## Initial job and registered file

- Created `2026-12-03T10:14:11.286146Z`, finished `2026-12-03T10:14:31.117753Z`.
- SHA-256: `d375ae7e68e1377305c168b0550a0fda33925421f570f87870fb19278786e9ac`.
- Registered path: `/Volumes/AI-Drawing-16T/ai-drawing/models/loras/watercolor_v1_sdxl.safetensors`.
- Independent local size/hash read after MCP completion matched. No manual
  download, provider request outside MCP, acquisition retry or existing-file adoption.

## Runtime preparation and preservation

Checked Backend generation/download/training and ComfyUI queues before the
controlled relaunch: no active work. Training's 408 untracked durable queued
rows were preserved. Relaunched the existing host command/interpreter from
canonical `backend`, preserving its inherited private environment and effective
database, model, output, Gallery and training paths. PID 49855 loaded the candidate;
provider source SHA-256 `cbdfdeb9e1b424ba3fdfdb4c0183223730518f48cafaf9ed1d201e6e2c9f51c0`.

Live download-job schema was present. Private SQLite snapshot comparison found
no schema or preexisting-row changes at relaunch. After acquisition all
preexisting rows still matched; only one resource, job and component were added.
The original failed job and installed resources 82/83 remain unchanged. No
existing model, dataset, output or Gallery record was removed. No generation or
artifact retrieval was part of this card.

Actual acquisition path retained for p2-14: MCP Civitai acquire → Backend Civitai
router → `civitai_resource_acquire`, `civitai_provider`, `civitai_download_policy`,
`civitai_safe_download`, `download_jobs`, `resource_records`; MCP wait and resource
reads used the Backend's durable job/resource endpoints.
