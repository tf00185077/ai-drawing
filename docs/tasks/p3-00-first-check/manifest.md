# Mac First check preparation manifest

2026-12-07 · [AID-300](/AID/issues/AID-300) · Coding delivery for independent
[AID-301](/AID/issues/AID-301), then separate Producer
[AID-302](/AID/issues/AID-302). **Bounded blocker outcome; no Windows acceptance.**

## Source and evidence

- Exact intake/executed source: `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`,
  canonical `main`, descendant of owner `be867a1b1adbdb571807a46492971c5dc6057e5d`.
  Only this manifest and the hand-run procedure change; no product edits.
- Run: `41405dcb-b0be-434d-b737-8ddbf71f009a`. Observation starts at
  **10:36:41 Taipei**. Machine: `TimdeMac-mini.home`, macOS 26.4, arm64/MPS.
- [Sanitized receipts and observer scripts](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content),
  8,861-byte ZIP, SHA-256
  `4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.
  Attachment `127bec13-2a29-476f-ab36-e8c0861ea75e`, work product
  `df3434a5-7fb4-49e1-b751-2992d2e8c46d`. Raw receipts stay outside Git/memory.
- `mac-preflight.json` SHA-256:
  `5c97e18bdedf4619c11dd6852843f2bd9eb62ce9ccd8f04aa1f979bc6358d65b`;
  `model-inventory.json` SHA-256:
  `ccb006d55328a9d8586bd42f53bcddda2354d6e861190bb87ec68c09481cf0f8`.
  Exact delivery commit is posted on the Coding card after committing these notes.

## Five observations

| Item | Check / level | Observation and boundary |
|---|---|---|
| D1 — source and readiness | manual / P1 | Workspace runtime inspection returned `currentExecutionWorkspace=null`. Real canonical Backend `127.0.0.1:8001/health` returned 200/healthy; PID 67063 remains the Dec 4 process. Real Mac ComfyUI `:8188` returned an empty queue and Darwin/MPS system stats, PID 99952. Local worker started from intake; no mocks. Windows status was **not** established. |
| D2 — one resource-ID worker flow and original | manual / P1 | **Blocked at admission:** one real HTTP request returned 422 `invalid_resource_selection`. No job, Comfy prompt, Gallery image, artifact or original image/hash exists. No resubmission, direct-Comfy substitute or fix. Details below. |
| D3 — model/resource/hash inventory | manual / P1 | Original receipts show all eight required Mac physical files with matching persisted hashes, including Anima encoder 29 and VAE 9/65/72/78. Their verification stamps do not validate current stats; LoRA 80 has no persisted verification stamp. Encoder/VAE workflow dependency bindings are absent. This proves no Windows inventory. Table below. |
| D4 — Windows hand-run preparation | manual / P1 | [Prepared procedure](windows-hand-run.md) uses today's PowerShell routes, a restricted Mac sender, remote SHA-256 verification, explicit worker/ID submission and original retrieval. **Unexecuted.** Availability, actual remote paths/CUDA/nodes/space and the admission conflict remain blockers. |
| D5 — preservation and handoff | manual / P1 | Private `.env`, runtime lock and retained stash unchanged; canonical model/data/output/Gallery files not modified by this run. Both temporary listeners stopped. Candidate remains local/unreviewed; no push. No suites run. |

The retained Backend launch source is `bfc8c0c14de09616d146ee158304573f22fb4e1d`
([accepted baseline](../../CURRENT.md)); the current Backend/MCP/frontend/worker
source trees have no diff against it. Live canonical OpenAPI SHA-256 remains
`9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`.
This is a health/contract observation, not a new canonical deployment claim.
Windows `192.168.1.108:8791` remains unavailable/unconfirmed per Producer's
10:27 four-second timeout; Coding did not repeat discovery or remote submission.

## The bounded attempt

The unchanged worker program ran on `127.0.0.1:18791` (PID 79222), proxying
actual Mac ComfyUI `127.0.0.1:8188`. `/v1/worker/status` returned
`protocol_version=2`, `worker_version=0.3.0`, `hostname=""` (Windows environment
variable absent on Mac); queue proxy returned 200/empty before and after.
No PowerShell subprocess creation was exercised and no hostname was spoofed.

An isolated unchanged Backend ran on `127.0.0.1:18001` (PID 79223), using a
SQLite backup in run scratch, existing model roots, scratch output/configuration
overrides, discovery off and local worker URL. **Uvicorn lifespan was disabled**:
this was an API admission check, with queue/history/training producers not
started. Its health response does not establish a fully started generation
service. The rejecting validator runs before job admission; no queue execution
or Backend-to-worker generation routing was proved.

Observer request label: `AID-300/41405dcb-b0be-434d-b737-8ddbf71f009a/attempt-1`
(not a returned server ID). Louise request selected checkpoint **94**, ordered
LoRA **95** at model/CLIP strength **0.8**, `execution_target=worker`, one
1024×1024 image, seed 300, 20 steps, CFG 5. Full prompt/body is in the receipt.
Request SHA-256 `9ea037943294725913dab4f508aa95bc68d20f813bf6e46f07e5a7f9829672f2`.

Actual response: **HTTP 422**, code **`invalid_resource_selection`**, message
“Resource selection requires closed selectors and local single-image template
mode.” Response SHA-256
`3a9aa94fc0e77b2fbfaf2ee3fb7f80d0527001d83e805b8fc64b50e11baeb123`.
[The source guard](../../../backend/app/services/resource_generation.py) explicitly
requires `execution_target == 'local'` whenever `resource_selection` is present.
Last safe step: capture rejection and stop; **0 manual fixes**. No generation or
artifact retrieval occurred. Original image SHA-256 is **not applicable**.

## Physical Mac inventory

Root: `/Volumes/AI-Drawing-16T/ai-drawing/models/`. Every SHA below was read in
the original preparation; file size/mtime/inode remained stable during hashing.
For IDs 86/88/91/94/95 the stored verification stamp also matched observed file
stat. ID 80's record hash matched the bytes, but its `metadata.verification` was
null. Existing encoder 29 and VAE 9/65/72/78 also have persisted hashes matching
those physical observations; their stamps do not validate current stats, as
recorded in [original QA R1](review.md#finding-r1--correct-existing-anima-coverage-p1-d3).
The original inventory's top-level null `id`/`sha256` fields for these two files
are observer placeholders: `files[*].resource_records` names the existing rows
and hashes. No record or stamp was changed; R1 reuses these receipts without
new physical reads or registrations.

| Resource ID | Root-relative physical path | Bytes | Observed SHA-256 / record coverage |
|---|---|---:|---|
| 80 | `loras/WatercolorMJ7Illustrious.safetensors` | 228,518,900 | `77d71396e29a26225a6dce2544930e58983fc12a754f8fb602df11ee383ee34b`; record matches |
| 86 | `diffusion_models/anima-base-v1.0.safetensors` | 4,182,218,328 | `bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e`; record matches |
| 88 | `loras/AnimaNEWNSS8.safetensors` | 183,614,840 | `ef99a5e78c673685a42567eee8832c5ad32e20aae90a28961b3068cbc9f38334`; record matches |
| 91 | `loras/suzumiya_haruhi_no_yuuutsu_-_Haruhi_Suzumiya_-_illustrious.safetensors` | 228,471,388 | `abbdda3c6ece10dc2bc6763a3f983f9c19b9bd57a67a878250e4457688018f2c`; record matches |
| 94 | `checkpoints/Illustrious-XL-v1.1.safetensors` | 6,938,040,728 | `536863e9f0c13b0ce834e2f8a19ada425ee4f722c0ad3d0051ec7e6adaa8156c`; record matches |
| 95 | `loras/DX888Louise.safetensors` | 114,436,052 | `57314ee510418e5e169ef06dd2e63a3db7688bcbb469a5be5a365b1f0317bf2b`; record matches |
| 29 | `text_encoders/qwen_3_06b_base.safetensors` | 1,192,135,096 | `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba`; existing row matches; verification stamp does not validate current stats |
| 9/65/72/78 | `vae/qwen_image_vae.safetensors` | 253,806,246 | `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f`; all four existing rows match; verification stamps do not validate current stats |

- **Louise:** checkpoint 94 + LoRA 95; `default_lora`. CLIP and VAE are in the
  checkpoint (`CheckpointLoaderSimple`); no additional encoder/VAE file.
- **Haruhi:** checkpoint 94 + ordered LoRAs 91/80, model/CLIP strengths 0.8/0.6;
  `default_lora`, both LoRA loaders and every selected trigger retained.
- **Honoka:** diffusion-model 86 + model-only LoRA 88 at 0.7;
  `gen_txt2img_anima_lora_model_only`, `UNETLoader`, `CLIPLoader` with
  `qwen_3_06b_base.safetensors`, `VAELoader` with `qwen_image_vae.safetensors`.
  The fixed encoder/VAE have existing resource-ID/SHA coverage as listed above.
  The resolver checks their fixed locators directly; the recorded resource
  binding includes checkpoint/LoRAs only, leaving these workflow dependencies
  unbound. That binding gap and their verification-stamp limits remain; neither
  means missing rows/hashes or requires duplicate registration. SDXL loaders
  cannot replace this split graph.

Selections/dependencies were cross-checked against current workflow graphs and
historical accepted artifact bindings 3886/3887/3888; those IDs are historical,
not new outputs. Worker model paths, hashes, nodes and free space remain unknown.

## Verification limits and next action

**Offline tests:** not run (run-only scope; no code changes). **Running services:**
canonical health, Mac ComfyUI stats/queue, local worker status/queue proxy, isolated
API rejection only. **Real generation:** none. **Original retrieval:** none.
No tests were added/changed and no existing failure baseline was remeasured.

At 10:40:11 Taipei, canonical/snapshot counts remained 95 resources / 4,474
Gallery images / 3,889 artifacts. `.env` SHA-256 stayed
`89e8f4cb1637259c94b56249c34a7f5245bbcac7710963f0f3b2822bddaaa3c0`;
`auto_draw.db.download-owner.lock` stayed present/zero bytes. Retained stash
`4d5b5f13c8d012d5e08d30b009920aac7fbff0c7` remains. No worktree, private target
edit, role/model/skill/pause change, model transfer, deletion or product fix.
Temporary DB/config/logs are run-owned scratch and are not deliverables.

**Producer's next action after independent QA:** resolve the First check's
resource-ID/worker admission conflict without treating this result as Windows
acceptance, and arrange actual Windows access. Then follow the hand-run procedure
for one sentence, sending models from Mac via PowerShell and retaining actual
job/prompt/Gallery/machine/original evidence. No implementation spec is authored
here; the real First check and every Phase 3 exit item remain outstanding.
