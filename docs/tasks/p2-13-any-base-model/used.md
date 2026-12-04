# p2-13 services and tools actually used

2026-12-04 · Input to p2-14. Raw calls are attached to Coding
[AID-272](/AID/issues/AID-272); [manifest](manifest.md).

| Registered MCP tool | Calls | Actual use |
|---|---:|---|
| `resource_records` | 3 | List legacy Anima records by `base_model`; measured reads of exact resources 86/88. |
| `list_resources` | 2 | Inspect installed split components/templates; confirm encoder/VAE availability in the measured session. |
| `civitai_inspect` | 6 | Four legacy-version inspections returned `civitai_restricted`; two safe versions inspected successfully (2945208/2983243). |
| `civitai_search` | 2 | Safe Anima checkpoint and LoRA search; select accessible versions. |
| `civitai_resource_acquire` | 2 | Acquire official Anima package and verify/adopt existing Niji Sweet Spot LoRA. |
| `wait_for_job` | 3 | Two completed download jobs and the one completed generation; no wait timeout. |
| `generate` | 2 | One preparatory split-role rejection before queue admission; one successful final-candidate Anima generation. |
| `job_status` | 1 | Read completed job, persisted resource binding and separate image/artifact IDs. |
| `gallery_get` | 2 | Retrieve artifact PNG/graph/metadata and image-level Gallery record. |

**23 calls in 8 stdio SDK sessions**, each initialized/discovered through the
configured directly executable launcher with empty args. The measured successful
session is exactly **8 calls**, job `d6e62a95-1459-4345-9cf1-c359f476c353`,
Gallery image **4467**, canonical artifact **3882**, zero manual fixes.

Actual runtime services: local FastAPI Backend, SQLite resource/download/job/
artifact/Gallery records, host model/Gallery filesystem, local ComfyUI REST
execution/output retrieval, Civitai metadata/search/download transport and durable
acquisition jobs. Package resources 85/86/87 were downloaded and hash verified;
LoRA 88 adopted verified existing bytes. Generation used exact base 86 and LoRA
88, manifest selection, split-loader resolution, defaults, queue and recording.
It used the graph's installed Qwen encoder/VAE from their configured roots.
No training readiness is claimed.

No `resource_register`, `civitai_source_info`, `civitai_resource_status`, recipe,
variant, generate-like, worker, video, training, style-preset, prompt-library,
Discord or ComfyUI-admin tool was called.

Outside the measured session: two authorized host Backend relaunches to load the
initial and corrected candidates, with idle-queue checks, preserved private
environment/paths, SQLite backup/schema/row comparison, live OpenAPI checks and
unchanged-source verification. Offline pytest/npm/Vite, local Git commits,
read-only pre-task source archive, Paperclip artifact uploads/download verification
and native delivery coordination were used. No push, direct DB edit, manual model
repair or p2-09 local registration. Credentials, environment values and DB backups
are excluded from delivery.
