# Sentence 1 tools and services used

2026-12-03 · [AID-254](http://127.0.0.1:3100/AID/issues/AID-254) · Mac, canonical `main`
at `6a5c70cea73e599780e400fb41e5dff654d8a7e8` (product source throughout).
Input: **畫零之使魔的路易斯。** Completed with eight
[manual interventions](manual-fixes.md); this is a diagnostic baseline, not p2-15
exit evidence.

## Retrieved result

- Job: `05743dcf-ef29-467d-b037-838fa2ee5157`, completed 09:52:33 UTC.
- Gallery image **4464**, canonical artifact **3879** (separate ID namespaces),
  [retrieved PNG on the issue](http://127.0.0.1:3100/api/attachments/20e6ad89-34fe-4451-a6b9-d5d88476feba/content).
- Gallery path `2026-12-03/ComfyUI_00269_05743dcf_0.png` under the configured root;
  PNG 768 × 768, 784,511 bytes, SHA-256
  `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.
- `gallery_get(artifact_id=3879, include_content=true)` returned the bytes through
  MCP at 09:52:56 UTC. They were decoded, hash checked and visually inspected.
  `gallery_get(image_id=4464)` independently returned the same path, prompt,
  checkpoint, LoRA and revision context. No image was fetched outside MCP.
- Paperclip attachment `20e6ad89-34fe-4451-a6b9-d5d88476feba`, artifact work product
  `57d6742d-ef06-4e3c-b80a-f06ef4d1c1c7`. CTY's aesthetic judgment remains open.

## Actual MCP calls

The Python MCP SDK used `bash scripts/run-mcp-server.sh`, initialized the real
stdio server and discovered its tools. Explicit environment: Backend
`http://127.0.0.1:8001`, Gallery `/Volumes/AI-Drawing-16T/ai-drawing/gallery`.
This list records calls made, including failures; it is not the tool catalog.

| Order | Tool and selection | Observed result |
|---|---|---|
| 1 | `health()` | Old Backend reachable; ComfyUI connected; worker not observed (Backend read timed out). |
| 2 | `civitai_search("Louise", lora, limit=5)` | Old Backend HTTP 404; controlled source relaunch required. |
| 3 | `civitai_search("Louise", lora, limit=10)` | Current Backend returned the character's compatible Illustrious LoRAs. |
| 4–6 | `civitai_search("Illustrious", checkpoint, base_model="Illustrious", limit=5)`; `civitai_inspect(1877270)`; `civitai_inspect(889818)` | Safe character LoRA and compatible new checkpoint selected; sizes, hashes, triggers and licenses returned. Search and LoRA inspection overlapped. |
| 7–8 | `civitai_resource_acquire` for versions `1877270`, `889818`, each with its own explicit key | Created LoRA resource `82` and checkpoint resource `83`, with separate durable download jobs. |
| 9–10 | `wait_for_job` for those download IDs, 45-second bounds | LoRA completed `download_verified`; checkpoint failed `civitai_redirect_blocked` at zero bytes. |
| 11 | `resource_records(resource_id=82)` | Installed LoRA, verified hash, family `sdxl`, triggers and license. |
| 12–13 | Explicit checkpoint `civitai_resource_acquire` retry after manual download; `wait_for_job`, 45-second bound | New job completed `adopted_existing`; same resource `83`, verified full size/hash. |
| 14 | `resource_records(resource_id=83)` | Installed checkpoint, verified hash, family `sdxl`, license. |
| 15 | `generate(mode="template", resource_selection={checkpoint_id:83, loras:[{resource_id:82, strength_model:0.8, strength_clip:0.8}]})` | Queued job `05743dcf-ef29-467d-b037-838fa2ee5157`; selected `default_lora`; Backend recorded both LoRA trigger strings. |
| 16–17 | `wait_for_job` on that same generation ID, each bounded to 45 seconds | First read timed out with status `running`; next read returned `completed`, image `4464`, artifact `3879`. Continued the documented bounded-wait read; no generation retry/resubmission. |
| 18–19 | `gallery_get(artifact_id=3879, include_content=true)`; `gallery_get(image_id=4464)` | Retrieved and decoded the PNG bytes; verified the image record and recorded graph. |

Total: 19 tool calls, eight distinct tool names. The SDK initialization and
`tools/list` discovery are protocol operations, not extra product tool calls.

## Resources and generation

Both selected files are new to this run; neither was substituted after the failure.
Acquisition itself registered them in the existing Backend resource authority.
The frozen `resource_register` tool was not called.

| Resource | Provider version / file | Bytes | SHA-256 |
|---|---|---|---|
| Checkpoint `83`: `Illustrious-XL-v0.1.safetensors` | `889818` / `798303` | 6,938,040,760 | `3e15ba00387db678ab4a099f75771c4f5ac67fda9e7100a01d263eaf30145aa9` |
| LoRA `82`: `Zero_no_Tsukaima_-_louise_-_illustrious.safetensors` | `1877270` / `1776884` | 114,439,596 | `d28e607bac76e6c152b21c9101c9e481a929e18b9a39478b847cf5e94a190fa9` |

Download jobs: LoRA `dl_d932def507594c2ba9cccc9747bef7e1`; failed checkpoint
`dl_496db3802a8f41b98c9cc66d49f6259c`; successful checkpoint adoption
`dl_a9d7cc90da8a472eb1c9b49d39e7ffd7`. Manual checkpoint download took 63 seconds;
the Backend subsequently confirmed its size/hash independently.

One local image requested: 768 × 768, 20 steps, CFG 7, Euler / normal, seed
`2541203`, LoRA model/CLIP strengths `0.8`. No provider recommendations were
present, so the application snapshot's parameter list is empty. Trigger defaults
were enabled and applied: `louise` and
`black cape, white shirt, black skirt, black_thighhighs, pentacle`.

The agent's positive prompt preserved the exact sentence, then added ordinary
visual tags (this is prompt composition, not a replacement owner input):

> 畫零之使魔的路易斯。 1girl, solo, pink hair, long hair, brown eyes, school uniform, fully clothed, standing in a magical academy courtyard, anime illustration, safe for work

Negative prompt: `nsfw, nude, underwear, lowres, bad anatomy, extra fingers, text, watermark`.
Request reference `AID-254-sentence-1`, brief revision equal to the source SHA above.

## Backend and external services actually exercised

| Calls / operation | Executed service path |
|---|---|
| Health | Backend health/system/worker routes; ComfyUI dependency observation. No worker generation. |
| Search, inspect | `api/civitai_discovery.py` → `services/civitai_discovery.py` → `civitai_provider.py` → real Civitai public API. |
| Acquire, verify, register | `api/civitai_easy.py` acquisition route → `civitai_resource_acquire.py`; locator parsing/redaction in `civitai_acquisition.py`, family normalization in `civitai_resource_legacy.py`, `civitai_provider.py`, `civitai_download_policy.py`, `civitai_safe_download.py`, `download_jobs.py`, `resource_records.py`; SQLite resource and durable job records, external model directories. |
| Resource reads | `api/resources.py` → `resource_records.py`; installed identity, metadata and measured proof. |
| Generate | `api/generate.py` → `resource_generation.py`, `resource_defaults.py`, workflow manifest and unchanged `default_lora` graph → local queue/workflow compiler → `core/comfyui.py`, real ComfyUI `8188`. |
| Generation wait and Gallery retrieval | Generation status and `api/gallery.py`; `core/artifacts.py` / `core/recording.py` persisted image/artifact records and Gallery bytes; MCP `wait_for_job`, locator resolution and `gallery_content.py` returned the canonical PNG. The stored graph confirms the selected checkpoint, connected LoRA loader, 0.8 strengths and applied prompt. |
| Manual checkpoint workaround | Private host `httpx` downloader → canonical Civitai → the R2 delivery host, with verified bytes published to the configured checkpoint root. Outside MCP and explicitly counted. |
| Source switch / data preservation | Host process control, direct read-only HTTP checks, SQLite backup/comparison and current Backend normal startup. Outside MCP and explicitly counted. |

Verification levels: no offline suites run (no product/test/workflow changes);
running current Backend and real Civitai/ComfyUI exercised; one real local
generation completed; canonical PNG bytes retrieved through MCP and decoded.
Only the three requested Done-when items are submitted for independent QA.
