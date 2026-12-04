# Series 3 · Combined Coding manifest

2026-12-04 · **Three VALID Coding contributions demonstrated; independent series review and Producer acceptance pending.** D1 has 3/3 technical contributions with zero counted product/client/runtime interventions. D2 actual CTY receipt/aesthetics remains **PENDING**. Completed cards and attached images are not a series PASS or owner receipt.

Published release **`ca638f3ad1c426669248f0935190d434537611ee`**; accepted product/test/actual Backend launch **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**, PID 67063 ready 12:05:58 UTC. Each session verifies executable/workflow/test/dependency equality to that source at both counted boundaries. Canonical `main`, no worktree, no push; lock/unrelated state preserved. This final candidate changes only `series-3/run-3.md`, `run-3.json`, `manifest.md`; sentence1/2 evidence bytes remain unchanged. Exact combined candidate SHA is in [AID-294's delivery](/AID/issues/AID-294) and its attachment-backed CANDIDATE.json work product; QA must review that commit.

| Done when | Coding result / check / level | Evidence, layer and real boundary |
|---|---|---|
| D1 — three consecutive fixed sentences, zero manual fixes, required records | **3/3 demonstrated, independent verdict pending** / manual / P1 | [run1](run-1.md)/[JSON](run-1.json): full genuinely new checkpoint94 + LoRA95 downloads. [run2](run-2.md)/[JSON](run-2.json): LoRAs91/80 actually chained to model/CLIP with all triggers. [run3](run-3.md)/[JSON](run-3.json): supported non-SDXL Anima base86 + LoRA88, compiled split-loader graph. All have actual MCP-retrieved originals and canonical provenance. Real unchanged accepted client → official SDK → registered MCP → Backend → Civitai/ComfyUI/Gallery, no mocks. One generation per fresh session; no intervention/resubmission. All adverse errors remain disclosed for QA. |
| D2 — CTY has seen all three images | **PENDING** / owner-demo / P1 | Producer owns all-three-image Hermes handoff, actual CTY receipt and aesthetic judgment; attachment/handoff alone is insufficient. |

## Consecutive fresh sessions and inputs

| Sentence / producing issue | Native run / provider session | Actual counted UTC boundary | Source at both boundaries / calls |
|---|---|---|---|
| 畫零之使魔的路易斯。 · [AID-292](/AID/issues/AID-292) | `3c5fdf18-251f-4cfa-bd15-0c35a6d9f171` / `01a24110-c64b-7321-952f-d91d76ee0589` | 12:42:23.604698 →12:49:06.136732 | `ca638f3ad1c426669248f0935190d434537611ee`;5 preflight + 18 counted |
| 畫 涼宮春日的憂鬱的涼宮春日。 · [AID-293](/AID/issues/AID-293) | `a48d17c9-eeb5-4c19-b109-45d23e7f0229` / `01a24121-28e2-7510-afdb-7e8c5f677184` | 12:59:49.592041 →13:03:40.533443 | `f99b123d894329206bf2cf6f7a70ee85b7646c1b`;2 preflight + 9 counted |
| 畫LOVELIVE的穗乃果。 · [AID-294](/AID/issues/AID-294) | `04accf69-6afc-4871-ae45-06f897360617` / `01a2412d-31bf-7761-b57d-e03f786edb52` | 13:13:38.512669 →13:19:43.474948 | `4a434ea843b12465f546c6ecc226c5de05dac4b9`;3 preflight + 12 counted |

All dates are 2026-12-04. Three distinct native executions, in order without counted overlap. Fresh exact client recovery/discovery each time, all original input sentences separate from generated prompts. **39 counted calls,3 generation submissions,2 acquisitions,0 counted manual fixes/product-client-runtime interventions**. Preflight includes one rejected read-only input in run3. Bound waits preserve the same acknowledged IDs; complete envelopes, not process exits, establish results.

Run1 downloaded checkpoint94 **1252206/1411690/1313664**,6,938,040,728bytes, SHA256 `536863e9f0c13b0ce834e2f8a19ada425ee4f722c0ad3d0051ec7e6adaa8156c`, and LoRA95 **1186829/1335916/1239733**,114,436,052bytes, `57314ee510418e5e169ef06dd2e63a3db7688bcbb469a5be5a365b1f0317bf2b`; both fully verified/non-resumed and absent from series-start inventory. Run2 reused94 with91/model&CLIP0.8 and80/model&CLIP0.6, both compiled loaders10→11 and all triggers. Run3 reused currently inspected86/88 through `gen_txt2img_anima_lora_model_only`, with `@sw33t`, UNET1→LoRA10/model0.7→sampler7, independent Qwen CLIP2/VAE3. Its bound CLIP0.7 has no effect in the model-only loader. Exact metadata/licenses, trigger/default application and effective parameters are in each JSON.

## Original media and handoff to Producer

| Run | Job / Gallery image / canonical artifact | Actual original PNG attachment | Bytes / SHA256 |
|---|---|---|---|
|1| `90ecdd19-6141-435f-8246-cf67565d8e16` /4471 /3886 | [Original1](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content) |1,386,516 / `1be763dd4a86578289c9e4b1420eea3339480e35ed9ab2e4c11b7c60e23284ba` |
|2| `bc9526cf-cb43-49f5-859c-8dece7fbd559` /4472 /3887 | [Original2](/api/attachments/242dc657-0045-4681-bc40-1288fde2bada/content) |1,539,063 / `05159a18b26c8b201b5c52487d99a263f51e6c0331c5cd6211b7f99d9a23d179` |
|3| `4e6c1ee9-5b2f-452a-93ab-b87a66ef1a16` /4473 /3888 | [Original3](/api/attachments/64528a2a-b740-41c1-b3b2-35f648084fe8/content) |1,260,139 / `4bacebc20a320233d7fb5c5134c2387ecf85476755c3d9ae49a80d5fc60e3637` |

All 1024×1024. Actual Gallery paths, under Backend `http://127.0.0.1:8001/gallery/` and host root `/Volumes/AI-Drawing-16T/ai-drawing/gallery/`:

1. `2026-12-04/ComfyUI_00273_90ecdd19_0.png`
2. `2026-12-04/ComfyUI_00274_bc9526cf_0.png`
3. `2026-12-04/anima_lora_test_00158_4e6c1ee9_0.png`

Run1/2 full actual returned locators remain authoritative in their untouched JSONs. Each original was retrieved through registered MCP and opened; byte count/hash and canonical Gallery bytes agree. Canonical artifact binding/workflow, not legacy scalar LoRA or image ID, proves resource use. Run3 also has PreviewImage artifact3889 from the same generation; primary delivered result is SaveImage3888. Producer hands **all three original links/hashes/locators** to Hermes through mapped `discord:1562710701280202813` and retains actual CTY receipt. Coding has not sent media or claimed receipt/aesthetic approval.

Raw durable proof: [run1 final raw](/api/attachments/7d0cecec-81a3-4ff5-8d53-7cd1fd2beb18/content),6,367,296bytes / `5685bbcd8a39f4899e33a253fe1cc0a8ddfff66a954af2fba8f4232541b4709c`; [run2 raw](/api/attachments/0cc41fb7-1d4a-480a-a71f-37f51cf08564/content),6,626,745bytes / `ab12ce404cda5e9168bafdc44973e620171135e331c0b7eed9e2b26c25baab4f`; [run3 raw](/api/attachments/e37bc696-d7e1-48b7-a163-2010bc093d64/content),3,645,555bytes / `b2ed1c2e0da38ddb94d3c071695ca9053d9afabf6d3fb02a523925f68b53e0c7`; [run3 complete PNG SDK/wire](/api/attachments/67caadca-7186-4b39-a484-64fccf851df0/content),7,663,072bytes / `353bb309137a9886fd497dceefb729c9d4c9f935e208b5f6b21061cd314fc226`. Current executor verified both predecessor uploads and all 414/218 indexed members; run3 upload readbacks match all 273+12 indexed members. Original client/recovery hashes are retained per session. All have attachment-backed work products, binaries/raw outside Git.

## Final checks and limits

Only valid sentence3 executed current Mac suites/build, **once each**. Original full output, exact command/roots/times/exits and retained baseline comparison: [final-checks archive](/api/attachments/713a7356-2162-4036-a2f7-a842d551ac9b/content),12,579bytes / SHA256 `a4f1723af6b02860e46a49db6b100f5453fd7b248bcda0dcac5107aac4256f32`, all 19 indexed members/readback verified. Checks ran13:19:43.509835→13:20:37.504524 UTC, source4a434ea8, separate isolated TMPDIR roots and pytest `--timeout=60`:

- Backend: **660 passed**, exit 0.
- MCP: **334 passed / 1 skipped / 3 failed**, exit 1. Exact baseline `test_catalog_registered_success_failure_envelope[None-resource_register]`, `[http-resource_register]`, `[connection-resource_register]` failures retained.
- Frontend: **27 passed**; build passed, both exit 0.

No new failures versus the accepted source, whose executable inputs equal pre-series main. No test/product/workflow/dependency changes or new tests. Offline tests, running source/contract correlation, real generation and artifact retrieval are separately recorded; suites do not imply aesthetics.

Adverse observations remain explicit: run1 health observation, normal timeouts and post-count packaging issues; run2 read-only evidence/path/field errors, style80 verification-null and nullable legacy image/artifact projection; run3 preflight unsupported job_type/read-only reader errors, three same-ID timeouts and one HTTP404. Its next same-ID status read returned completed and MCP retrieved its actual PNG, without intervention/resubmission; root cause remains undiagnosed. Run3 raw was split at a local size guard before upload, preserving every record. These are disclosed for QA to judge, not erased or counted as a repaired product flow.

Deviation: task-specific canonical-main/evidence-only instructions override generic worktree/test guidance. No implementation was changed or replaced; no repair approach attempted. Earlier series/correction evidence, model/dataset/output/Gallery data and runtime lock preserved; committed phase-exit evidence remains below 10 MB and each file below 1 MB.

Carry **2 task rejections / 2 aborted executions / 1 historical product fix attempt / 0 failed blocker fixes**, client/redirect correction attempts 1 PASSED. No new QA verdict or counter reset. Next owner is [independent QA AID-295](/AID/issues/AID-295), then [Producer AID-283](/AID/issues/AID-283) for acceptance/publication/media/receipt; [AID-264](/AID/issues/AID-264) remains downstream. Any next rejection reaches three: Producer must obtain CTY's native options/recommendation decision using wake_assignee and Hermes before correction/restart. D2 remains pending, no Phase3 or new generation for reporting.
