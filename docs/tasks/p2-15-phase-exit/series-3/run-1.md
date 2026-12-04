# Series 3 · Sentence 1

2026-12-04 · [Coding AID-292](/AID/issues/AID-292) · **VALID sentence-1 contribution**, pending independent review and Producer acceptance. Exact input: **畫零之使魔的路易斯。**

One local image reached its original PNG through registered MCP with **two genuinely new full downloads and zero interventions**. Original D1 is **1/3**, D2 remains pending actual CTY receipt and aesthetic judgment. This card's completion is not a series PASS.

## Identity and boundaries

- Published start / counted start / counted end: **`ca638f3ad1c426669248f0935190d434537611ee`**.
- Accepted product/test/actual Backend launch: **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. All executable, workflow, test and dependency inputs equal this source outside docs at both boundaries. Canonical `main`, no worktree, lock and unrelated state preserved.
- Native issue `35e3ada0-e320-4fb2-9cde-8cd30744b9dc`, run **`3c5fdf18-251f-4cfa-bd15-0c35a6d9f171`**, provider session **`01a24110-c64b-7321-952f-d91d76ee0589`**. New native execution began **2026-12-04T12:39:07.934Z**.
- Actual counted boundary: **2026-12-04T12:42:23.604698+00:00 → 2026-12-04T12:49:06.136732+00:00**. Read-only preflight preceded counting; evidence packaging followed it.
- Recovered exact accepted client ZIP (9,398 bytes, `2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`), all five `SHA256SUMS` members, unchanged client/wire observer at end. Existing `mcp-server/.venv/bin/python` spelling, official SDK **1.26.0**, registered launcher, 75-second SDK bound, waits ≤50 seconds. Historical fixture unsent.

## Preflight and newness

Verified both retained correction ZIP hashes and all **285 Coding / 95 QA** indexed members. Correct retained `coding/runtime-deployment.json` identifies product `bfc8c0c1`, PID **67063**, ready **12:05:58 UTC**; actual PID/start/cwd/listener still agree. Live read-only OpenAPI before counting equals retained contract SHA256 `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`. MCP read back completed correction job `dl_26d7971b2afc4900982f0a38a8202d62` and prior artifact `3885`. Health alone was not used as source proof. Its dependency probes returned `not_observed` / Backend-status connection errors; retained without retry or repair.

Start inventory: **93 resource rows**, complete `list_resources` and **790 physical files** under the model root. All old downloads, including resources 92/93, are existing. Neither selected file had a matching record/hash/name, or even an equal-size physical file, in this inventory. No deletion, forced download or reuse manufactured newness. Safe-default search/inspect; personal non-commercial use, licenses retained. Inspected but declined LoRA version1397483 (no declared triggers); no acquisition of that candidate. No later-sentence resource selection.

| Selected resource | Civitai model / version / file | Full new acquisition |
|---|---|---|
| Checkpoint **94**, `Illustrious-XL-v1.1.safetensors` | **1252206 / 1411690 / 1313664** | `dl_88b06e55965f4e26a9843cca0079e8a3`, **6,938,040,728 bytes**, completed **12:46:09.249073 UTC** |
| LoRA **95**, `DX888Louise.safetensors` | **1186829 / 1335916 / 1239733** | `dl_40db7956600542deb81b268e9ba54843`, **114,436,052 bytes**, completed **2026-12-04T12:43:53.650322Z** |

Both report `download_verified`, `resume_used=false`, installed/available/hash verified. Civitai, Backend and independently streamed physical file hashes agree:

- Checkpoint SHA256 **`536863e9f0c13b0ce834e2f8a19ada425ee4f722c0ad3d0051ec7e6adaa8156c`**.
- LoRA SHA256 **`57314ee510418e5e169ef06dd2e63a3db7688bcbb469a5be5a365b1f0317bf2b`**.

## Generation and provenance

Exactly one `generate`, local job **`90ecdd19-6141-435f-8246-cf67565d8e16`**, ComfyUI prompt **`38dec16b-9a9a-4899-a73d-66056f09922a`**. Resource-ID selection automatically chose **`default_lora` / `sdxl`**. The generated English prompt is separate from the exact original sentence in [run-1.json](run-1.json); no historical fixture or second generation was sent.

Canonical artifact binding and compiled workflow agree: checkpoint94 via `CheckpointLoaderSimple` node4 → LoRA95 via `LoraLoader` node10 at **model/CLIP 1.0/1.0** → sampler node3 and text encoders6/7. All four declared trigger entries are actually present in compiled positive text:

1. `louise francoise le blanc de la valliere, pink eyes, pink hair, very long hair, wavy hair`
2. `white shirt, long sleeves, pentacle brooch, cape, skirt, thighhighs, mary janes`
3. `maid, maid headdress, white dress, elbow gloves`
4. `nightgown, bare shoulders`

Both recommendation maps are empty; applied parameter list and skipped list are empty. Effective graph: **1024×1024, batch1, seed292001, 20 steps, CFG7, dpmpp_2m / normal, denoise1**. Explicit seed/batch/negative prompt retained; other values come from the selected workflow. Mixed outfit trigger entries were preserved as supplied metadata, with no repair or aesthetic acceptance.

Image/Gallery **4471** and canonical artifact **3886** are separate identities. The wait's legacy image entry reports `artifact_id=null`; the canonical artifact list and exact common job/path establish the result. Provenance follows artifact binding/workflow, not the scalar image LoRA.

- Actual path: `/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/ComfyUI_00273_90ecdd19_0.png`.
- Returned URL: `http://127.0.0.1:8001/gallery/2026-12-04/ComfyUI_00273_90ecdd19_0.png`.
- `gallery_get(artifact_id=3886, include_content=true)` returned original PNG bytes: **1,386,516 bytes**, **1024×1024**, SHA256 **`1be763dd4a86578289c9e4b1420eea3339480e35ed9ab2e4c11b7c60e23284ba`**. Decoded, opened, and byte-equal to the canonical Gallery file; no direct media fetch substituted for MCP retrieval.

## Complete MCP call list

**5 preflight + 18 counted calls**, unchanged discovery of 33 tools. Complete UTF8 inputs, parsed commands, SDK responses and correlated sent/received wire match. Two checkpoint and one generation timeout continued the **same acknowledged job IDs**; no resubmission.

| Boundary / raw directory | Registered tool | Actual envelope |
|---|---|---|
| preflight · `pre-01-health` | `health` | OK |
| preflight · `pre-02-files` | `list_resources` | OK |
| preflight · `pre-03-records` | `resource_records` | OK |
| preflight · `pre-04-persisted-download` | `wait_for_job` | OK |
| preflight · `pre-05-persisted-artifact` | `gallery_get` | OK |
| counted · `run-01-louise-search` | `civitai_search` | OK |
| counted · `run-02-checkpoint-search` | `civitai_search` | OK |
| counted · `run-03-lora-inspect` | `civitai_inspect` | OK |
| counted · `run-04-checkpoint-inspect` | `civitai_inspect` | OK |
| counted · `run-05-lora-inspect` | `civitai_inspect` | OK |
| counted · `run-06-checkpoint-acquire` | `civitai_resource_acquire` | OK |
| counted · `run-07-lora-acquire` | `civitai_resource_acquire` | OK |
| counted · `run-08-checkpoint-wait` | `wait_for_job` | timeout |
| counted · `run-09-lora-wait` | `wait_for_job` | OK |
| counted · `run-10-lora-record` | `resource_records` | OK |
| counted · `run-11-checkpoint-wait` | `wait_for_job` | timeout |
| counted · `run-12-checkpoint-wait` | `wait_for_job` | OK |
| counted · `run-13-checkpoint-record` | `resource_records` | OK |
| counted · `run-14-generate` | `generate` | OK |
| counted · `run-15-generation-wait` | `wait_for_job` | timeout |
| counted · `run-16-generation-wait` | `wait_for_job` | OK |
| counted · `run-17-artifact-png` | `gallery_get` | OK |
| counted · `run-18-gallery-image` | `gallery_get` | OK |

## Durable evidence and limits

- [Original MCP PNG](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content), work product `01773d52-a589-4fca-ba5e-d59c52b63030`.
- [Final complete raw proof](/api/attachments/7d0cecec-81a3-4ff5-8d53-7cd1fd2beb18/content), **6,367,296 bytes**, SHA256 **`5685bbcd8a39f4899e33a253fe1cc0a8ddfff66a954af2fba8f4232541b4709c`**, work product `2c827926-65e3-42d4-b0b6-4731f5716578`. Lossless ZIP LZMA, **414 indexed members all read-back verified**; full raw outside Git. Both uploaded contents were independently downloaded and hash-checked.
- Exact requests, metadata, full download results, separate prompts, workflow, bindings, paths and all call boundaries are in [run-1.json](run-1.json). No held secret values or actual signed query URLs found; original public metadata retained.

Post-count evidence packaging observations: the secret scan first flagged retained regression fixture `SIGNED_SENTINEL`, then allowed only that verified dummy. Initial DEFLATE archive exceeded Paperclip's 10MB limit (HTTP422); LZMA preserved all raw records. The [first uploaded LZMA package](/api/attachments/3ca79789-2d06-4a95-a794-c2accada2dee/content) has an index self-entry mismatch only; all actual evidence members match. It remains retained and is superseded by the final verified archive above. The final archive's `raw-package.json` is the prior package-attempt descriptor; the authoritative final archive hash/size are this report, `run-1.json` and the attachment readback. These are reporting corrections after **12:49:06 UTC**, with no product/client/runtime change or additional generation.

**Offline tests/build: NOT RUN** in sentence1. Valid sentence3 alone owns final suites. Verified here: live accepted runtime connection, two full genuine new acquisitions, one real generation and actual original PNG retrieval. No CTY receipt/aesthetic acceptance claimed.

Carry **2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed blocker fixes**, both corrections attempt1 PASS. Current counted flow has **0 interventions**. [Sentence2 AID-293](/AID/issues/AID-293) must read this actual result and use its own new native session. [QA AID-295](/AID/issues/AID-295) and [Producer AID-283](/AID/issues/AID-283) retain independent review/acceptance; no push here.
