# p2-12 services and tools actually used

2026-12-04 · Input to p2-14; actual calls are attached to Coding AID-267.

| MCP tool | Calls | Actual use |
|---|---:|---|
| `resource_records` | 7 | Inspect checkpoint 83, LoRAs 82/84, installed LoRA list; final proof reads 83/82/80. |
| `civitai_inspect` | 1 | Inspect version 1843039, confirm Illustrious family and watercolor trigger. |
| `civitai_resource_acquire` | 1 | Refresh canonical metadata and verify/reuse resource 80's existing file; completed acquisition `dl_d5e984a0f4424813be5034e42e6e9fd6`. |
| `generate` | 1 | Resource-ID checkpoint plus ordered two-LoRA generation. |
| `wait_for_job` | 1 | Bounded wait for the same generation ID; no timeout. |
| `job_status` | 1 | Read completed job and canonical artifact/image IDs and binding. |
| `gallery_get` | 2 | Retrieve canonical artifact PNG bytes/graph/metadata and Gallery image record. |

Four stdio SDK sessions initialized and discovered tools via the directly
executable configured launcher. Total: 14 tool calls, including 8 in the measured
proof. No `civitai_search`, `resource_register`, `civitai_source_info`,
`civitai_resource_status`, recipe import/variants, generate-like, worker, video,
training or Discord tools were called.

Runtime services touched: local FastAPI Backend, SQLite resource/job/artifact and
Gallery records, local ComfyUI REST execution/output retrieval, host Gallery
filesystem, Civitai version inspection/metadata via the existing provider adapter,
and accepted resource acquisition with durable download-job state and verified
existing-file adoption. The resource-ID path used resource projection, exact
locator resolution, resource defaults, workflow binding/compiler, queue and
recording. No new provider file body was downloaded.

Outside the measured flow: authorized host Backend relaunch and read-only
queue/OpenAPI/data-preservation checks; offline pytest, npm/Vite verification;
Git local commits and Paperclip evidence uploads/work products. No push or
outside-MCP data/model repair occurred. Private configuration and database backup
are excluded from evidence attachments.
