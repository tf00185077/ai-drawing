# Series 3 · Sentence 3

2026-12-04 · [Coding AID-294](/AID/issues/AID-294) · **VALID Coding contribution; independent series QA pending**. Exact original input: **畫LOVELIVE的穗乃果。**

One registered MCP generation yielded its retrieved original PNG through the supported **Anima, non-SDXL** resource/template family, with zero product/client/runtime interventions. All three Coding contributions are now demonstrated; this is not an independent PASS or Producer acceptance. D2 actual CTY receipt/aesthetics remains pending.

## Identity and source

- Published release: **`ca638f3ad1c426669248f0935190d434537611ee`**, pinned from [Producer release](/AID/issues/AID-292#comment-e006aa34-b14d-4e5f-9fba-1c716dc7f7af).
- Accepted product/test/actual Backend launch: **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Counted start/end source both **`4a434ea843b12465f546c6ecc226c5de05dac4b9`**; executable/workflow/dependency/test inputs equal accepted source at both boundaries, canonical `main`, no worktree. Lock and unrelated state preserved.
- Native issue `2363fed9-f1a5-4c44-993c-8a486c5bdf03`, run **`04accf69-6afc-4871-ae45-06f897360617`**, provider session **`01a2412d-31bf-7761-b57d-e03f786edb52`**. Fresh native execution began **2026-12-04T13:10:09.884Z**.
- Actual counted boundary: **2026-12-04T13:13:38.512669+00:00 → 2026-12-04T13:19:43.474948+00:00**. Preflight preceded counting; suites and packaging followed it.
- Exact accepted client ZIP recovered into this run's scratch: 9,398 bytes, SHA256 `2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`. All five SHA256SUMS members match, unchanged at end. Existing `mcp-server/.venv/bin/python` spelling, official SDK 1.26.0, registered launcher, 75-second SDK bound; waits 50 seconds. Historical fixture UNSENT.

## Predecessors and preflight

Read both producing cards' actual PNG/candidate/raw attachments. Hashes, all **414 sentence1 / 218 sentence2** indexed members, exact committed candidates, complete request/envelope/wire correlations, full PNGs and graph bindings match. Sentence1 checkpoint94/LoRA95 are absent from the retained93-record/790-file start inventory and completed full, verified, non-resumed downloads. Sentence2 loaders91→80 and every trigger feed the actual sampler/CLIP chain. Both are valid Coding contributions pending independent QA; earlier evidence files are untouched.

Verified correction archives and all 285 Coding/95 QA indexed members. Retained launch source/contract identifies PID 67063, ready 12:05:58 UTC. Actual same PID/start/cwd/listener, current executable source equality, completed persisted correction job/resource92 and predecessor canonical artifact3887 agree through registered MCP. **No direct Backend/ComfyUI/Civitai request or new live-OpenAPI claim** in this session; retained contract and predecessor live-contract proof are distinguished from current persisted readbacks.

Adverse preflight: first read-only wait included unsupported `job_type` and returned `request_validation_failed` before Backend transport; a new read with advertised arguments succeeded before count. Local preflight audit initially read nonexistent top-level `result` instead of `components[0].result`; it stopped before another call. Missing guessed doc/source paths were read from the actual layout. The accepted client and product remained unchanged. These errors remain explicit for QA.

## Current resource selection and actual graph

Reused currently inspected, installed **base86** + **LoRA88**, selected only for this sentence. Both Civitai inspections report safe/supported Anima, with complete licenses retained for personal non-commercial use. No acquisition or registration. Full physical files match current provider hashes:

| Role | Resource / model-version-file | Bytes / SHA256 |
|---|---|---|
| Anima diffusion base | **86**, **2458426 / 2945208 / 2824391**, `anima-base-v1.0.safetensors` | 4,182,218,328 / `bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e` |
| Niji Sweet Spot style LoRA | **88**, **2554999 / 2983243 / 2862708**, `AnimaNEWNSS8.safetensors` | 183,614,840 / `ef99a5e78c673685a42567eee8832c5ad32e20aae90a28961b3068cbc9f38334` |
| Fixed Qwen encoder | `text_encoders/qwen_3_06b_base.safetensors`, current provider file2824387; inventory29 | 1,192,135,096 / `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba` |
| Fixed Qwen VAE | `vae/qwen_image_vae.safetensors`, current provider file2004692; inventory aliases9/65/72/78 | 253,806,246 / `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f` |

The fixed encoder/VAE are template paths, not extra ID selectors; legacy inventory verification-null fields are preserved. Their physical hashes match current provider files. Backend automatically chose **`gen_txt2img_anima_lora_model_only` / `anima`**. Canonical binding and PNG-embedded workflow agree:

`UNETLoader1(base86)` → `LoraLoaderModelOnly10(LoRA88, model0.7)` → `KSampler7`; separate `CLIPLoader2(type=qwen_image)` feeds text nodes5/6; `VAELoader3` feeds decode8, SaveImage9 and PreviewImage13. The binding retains `strength_clip0.7`; this loader applies model strength only and does not patch CLIP. All selected triggers: **`@sw33t`**, automatically prepended. Effective settings: **1024×1024, batch1, seed294003, 24steps, CFG3.5, dpmpp_2m/simple, denoise1**. No provider recommended parameters were present; explicit settings were used.

Original input and generated prompt remain separate. Generated prompt before automatic trigger:

> 1girl, solo, Honoka Kosaka from Love Live! School Idol Project, orange hair, side ponytail, blue eyes, cheerful open smile, Otonokizaka school uniform, blue blazer, white shirt, red bow, plaid skirt, fully clothed, standing on a sunlit school rooftop, bright blue sky, lively anime illustration, detailed face, best quality

Negative: `lowres, bad anatomy, bad hands, text, watermark, nude, nsfw`. Exact request, effective prompt, application/binding/settings/graph and current resource/license metadata are in [run-3.json](run-3.json).

## MCP, job and original artifact

**3 preflight + 12 counted calls**, plus fresh discovery; all request/envelope/wire records correlate. Counted sequence: resource_records → list_resources → civitai_inspect(base) → civitai_inspect(style) → generate → wait×4 → same-job job_status → gallery_get(original artifact/PNG) → gallery_get(image). Exactly **one generation, zero acquisitions, zero manual fixes/interventions**.

Job **`4e6c1ee9-5b2f-452a-93ab-b87a66ef1a16`**, ComfyUI prompt **`5bc332aa-a06e-4ef7-99cc-763274e4c369`**. Three 50-second waits returned normal timeout/running envelopes. Fourth wait returned `backend_http_error`, HTTP404 after running observations. The first subsequent **same-ID** `job_status` returned completed; no resubmission, repair or relaunch. Root cause is not diagnosed. Complete adverse wire/logs remain available.

Primary Gallery image **4473**, canonical **SaveImage artifact3888**. The same generation also produced **PreviewImage artifact3889**, 1,412,466 bytes at `2026-12-04/ComfyUI_temp_kjcvc_00001_4e6c1ee9_1.png`; it is retained as an additional output, not an alternate generation/result.

- Primary path: `/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/anima_lora_test_00158_4e6c1ee9_0.png`.
- Returned artifact/image URL: `/gallery/2026-12-04/anima_lora_test_00158_4e6c1ee9_0.png` under configured Backend `http://127.0.0.1:8001`; actual image and artifact namespaces remain distinct.
- [Original MCP-retrieved PNG](/api/attachments/64528a2a-b740-41c1-b3b2-35f648084fe8/content): **1,260,139 bytes**,1024×1024, SHA256 **`4bacebc20a320233d7fb5c5134c2387ecf85476755c3d9ae49a80d5fc60e3637`**. Base64 decoded, opened; every PNG CRC valid, embedded graph equals artifact graph, bytes equal physical canonical Gallery file. Uploaded content readback matches. Aesthetic judgment remains CTY's.

## Final verification and durable evidence

Only after the valid technical result, current Mac commands ran **once each**, **13:19:43.509835 → 13:20:37.504524 UTC**, on source4a434ea8 with accepted executable inputs. `TMPDIR` was set to `$PAPERCLIP_RUN_SCRATCH_DIR/final-test-tmp/`; separate Backend/MCP test roots were below it, with pytest `--timeout=60`. Exact absolute commands/roots/times/exits and full original output are retained.

```sh
AI_DRAWING_TEST_ROOT="$TMPDIR/backend" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short
AI_DRAWING_TEST_ROOT="$TMPDIR/mcp" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short
(cd frontend && npm test)
(cd frontend && npm run build)
```

Backend **660 passed**; MCP **334 passed / 1 skipped / 3 failed**, same `test_catalog_registered_success_failure_envelope` resource_register cases `None`, `http`, `connection`; frontend **27 passed**, build passed. Exact failure identities equal the retained accepted/pre-series executable-equal baseline. **No new failures**, no tests added or repaired, no suite/build rerun.

| Uploaded work product | Bytes / SHA256 | Index verification |
|---|---|---|
| [Raw proof](/api/attachments/e37bc696-d7e1-48b7-a163-2010bc093d64/content) | 3,645,555 / `b2ed1c2e0da38ddb94d3c071695ca9053d9afabf6d3fb02a523925f68b53e0c7` | all 273 members |
| [Complete PNG SDK/wire companion](/api/attachments/67caadca-7186-4b39-a484-64fccf851df0/content) | 7,663,072 / `353bb309137a9886fd497dceefb729c9d4c9f935e208b5f6b21061cd314fc226` | all 12 members |
| [Final checks and baseline output](/api/attachments/713a7356-2162-4036-a2f7-a842d551ac9b/content) | 12,579 / `a4f1723af6b02860e46a49db6b100f5453fd7b248bcda0dcac5107aac4256f32` | all 19 members |

All upload bodies read back byte-for-byte; each index excludes itself. First combined raw package exceeded the local 8 MiB guard before upload; it was split without omitting any request/response/wire record. No failed upload or repeated MCP operation resulted. Raw/binaries stay outside Git; committed phase evidence remains below 10 MB, every file below 1 MB. Only run-3.md/json and combined manifest change; earlier evidence unchanged. Exact final combined candidate SHA is recorded on this producing card and in its uploaded CANDIDATE.json work product. Coding does not push.

Carry **2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed blocker fixes**; client/redirect correction attempts 1 PASSED. No independent verdict/count reset. [QA AID-295](/AID/issues/AID-295) owns independent series review next; [Producer AID-283](/AID/issues/AID-283) owns acceptance/publication, all-three-image Hermes handoff and actual CTY receipt. Any further rejection reaches three and requires Producer's native CTY options/recommendation interaction with wake_assignee and Hermes before correction/restart. No repair or later-phase work.
