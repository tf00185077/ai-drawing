# p2-14 retained flow actually used

2026-12-04 · [Coding AID-275](/AID/issues/AID-275) · candidate
`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`.
Input: **畫零之使魔的路易斯。** This is removal proof, not p2-15.

The real SDK used the updated `scripts/mcp_smoke_mac.py` session: directly
executable `scripts/run-mcp-server.sh`, empty args, Backend `127.0.0.1:8001`,
Gallery `/Volumes/AI-Drawing-16T/ai-drawing/gallery`. Initialization discovered
**33** tools and passed the client's independent required-name and Gallery-content
checks. Product calls below are the complete recorded sequence, not a catalog.

| Order | Registered MCP call | Actual result |
|---|---|---|
| 1 | `health({})` | Backend reachable; local ComfyUI connected. Worker not observed. |
| 2 | `resource_records(resource_id=83)` | Installed, verified, available Illustrious checkpoint. |
| 3 | `resource_records(resource_id=82)` | Installed, verified, available Louise LoRA; two trigger strings. |
| 4 | `generate(mode="template", resource_selection={checkpoint_id:83, loras:[{resource_id:82, strength_model:0.8, strength_clip:0.8}]}, …)` | One queued job `443ea4e9-2522-4a9b-9f6c-f4662833c4e7`; `default_lora`, `sdxl`, both triggers applied. |
| 5–6 | `wait_for_job(job_id=<same>, timeout_seconds=50)` | Normal bounded timeouts; retained job/status; no resubmission. |
| 7 | `wait_for_job(job_id=<same>, timeout_seconds=50)` | Completed with Gallery image `4469`, artifact `3884`. |
| 8 | `job_status(job_id=<same>)` | Completed; same resource binding, image/artifact and revision context. |
| 9 | `gallery_get(artifact_id=3884, include_content=true)` | Canonical PNG bytes, graph and metadata returned through MCP. |
| 10 | `gallery_get(image_id=4469)` | Matching image record, prompt, parameters and top-level revision context. |

**10 calls / 123.11s / one generation / zero product or host fixes**.
The run made no search, inspection, acquisition, registration, worker, video,
training, Discord, prompt-library or style-preset call. Existing resource reuse
is allowed for this proof. Required new downloads belong to p2-15 sentence 1.

## Resources, triggers and parameters

| Role | Resource / provider version / file | SHA-256 |
|---|---|---|
| Checkpoint | `83` / `889818` / `798303`; `Illustrious-XL-v0.1.safetensors` | `3e15ba00387db678ab4a099f75771c4f5ac67fda9e7100a01d263eaf30145aa9` |
| LoRA | `82` / `1877270` / `1776884`; `Zero_no_Tsukaima_-_louise_-_illustrious.safetensors` | `d28e607bac76e6c152b21c9101c9e481a929e18b9a39478b847cf5e94a190fa9` |

Stored verification was read; this driver did not rehash or reacquire model files.
Both LoRA triggers applied: `louise` and
`black cape, white shirt, black skirt, black_thighhighs, pentacle`.
No recommendations existed; applied recommendation list is empty.

Workflow `default_lora`, family `sdxl`; one local 768×768 image, 20 steps,
CFG 7, Euler/normal, fixed seed `2541203`, model/CLIP strengths `0.8/0.8`.
The recorded graph connects the selected checkpoint and LoRA to the sampler and
text encoders with those settings. Positive prompt, exactly as recorded:

> louise, black cape, white shirt, black skirt, black_thighhighs, pentacle, 畫零之使魔的路易斯。 1girl, solo, pink hair, long hair, brown eyes, school uniform, fully clothed, standing in a magical academy courtyard, anime illustration, safe for work

Negative: `nsfw, nude, underwear, lowres, bad anatomy, extra fingers, text, watermark`.
Request `AID-275-sentence-1`; brief revision is the candidate SHA, verified at
submission/status/artifact/image boundaries.

## Actual services and retrieved result

Resource reads: `api/resources.py` → `resource_records.py` → existing SQLite rows.
Generation: `api/generate.py` → `resource_generation.py`, `resource_defaults.py`,
shared `civitai_sampling.py`, manifest/loader resolution, workflow compiler and
local queue → `core/comfyui.py` → real ComfyUI. Recording and Gallery:
`core/recording.py`, `core/artifacts.py`, `api/gallery.py`, MCP wait/status,
locator resolution and `gallery_content.py` → canonical bytes. No deleted recipe
service was imported by these paths. Download/provider/acquisition services were
retained from p2-10…p2-13's used lists and verified offline; they were not exercised
by this reused-resource generation.

- Job `443ea4e9-2522-4a9b-9f6c-f4662833c4e7`, Gallery **4469**, artifact **3884**.
- Gallery path `2026-12-04/ComfyUI_00271_443ea4e9_0.png`.
- [Retrieved PNG](http://127.0.0.1:3100/api/attachments/d08486a6-7214-49bb-9a68-bf2ce8b5b00e/content):
  768×768, 784,511 bytes, SHA-256
  `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.
- [Full raw calls/SDK/evidence](http://127.0.0.1:3100/api/attachments/e2d98416-6dbd-4ac9-826b-bda2b6db7e83/content).

Outside the product flow: offline suites, Git, one authorized idle-queue Backend
relaunch, read-only OpenAPI/schema/row checks, PNG decoding/hash/visual inspection
and Paperclip uploads. A post-relaunch route observer and a post-retrieval lineage
observer were corrected without changing product source or making another
product call. The latter's original failure and read-only saved-response verifier
are retained in raw evidence; see [manifest](manifest.md). No extra generation,
manual product/host repair, direct model download, data migration or push occurred.
CTY alone judges aesthetics.
