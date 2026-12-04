# p2-15 · Series 3 independent delivery review

Verdict: PASS
Review round: 3 (series 3; first review of this candidate)

2026-12-04 · [QA AID-295](/AID/issues/AID-295). **Technical D1 MET, 3/3 consecutive valid runs, zero manual fixes. D2 NOT MET / PENDING actual CTY receipt; aesthetics PENDING.** This is not Producer acceptance or Phase 2 closure.

Reviewed exact combined candidate **`afe7480962bd1034e4d2802a648b8b6941097ab2`**, parent `4a434ea843b12465f546c6ecc226c5de05dac4b9`, from the actual [AID-294 delivery](/AID/issues/AID-294#comment-0b129015-d358-47a5-a830-a854c98f0834) and [combined candidate attachment](/api/attachments/0895f73d-c775-4d22-ae90-4460af84abb4/content). Its seven committed evidence files equal Git bytes. Both predecessor candidate bundles also equal their exact commits; run-1/2 evidence remains unchanged. No moving-directory substitution.

## Findings against the original checklist

| Item | Level / check | Independent result and evidence |
|---|---|---|
| D1: three consecutive runs, zero manual fixes, required records | P1 / manual | **MET.** All three original sentences, separate generated prompts, full call lists, resources, workflow/binding, applied triggers/settings, job/image/artifact/Gallery locators and original PNGs are recorded and corroborated below. Native runs are fresh and ordered. **39 counted calls, 3 generation submissions, 2 acquisitions, 0 manual fixes/interventions.** No prerequisite is NOT RUN. |
| D2: CTY has seen the three images | P1 / owner-demo | **NOT MET / PENDING.** No explicit all-three-image CTY receipt exists in the producing cards or inspected Producer history. PNG attachment, work product and proposed Hermes handoff are not receipt. Producer owns delivery/receipt; CTY owns aesthetics. This pending item is not a technical rejection or a transport-repair gate. |

No demonstrated D1 blocker. Original series-1 and series-2 rejections and correction findings remain unchanged; no old or correction-generated image counts here.

## Exact source, native sessions and counted boundary

The actual [Producer release](/AID/issues/AID-292#comment-e006aa34-b14d-4e5f-9fba-1c716dc7f7af) pins published **`ca638f3ad1c426669248f0935190d434537611ee`**. Accepted product/test/workflow/dependency and Backend launch source is **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Independent Git comparisons show no non-documentation difference at release, either predecessor, combined candidate or current index/worktree. No installation, product/client edit or host repair appears in the reviewed native execution records. Canonical `main`, no worktree; runtime lock preserved.

| Exact original sentence / producing card | Native run / provider session | Counted UTC, 2026-12-04 | Source at both boundaries / calls |
|---|---|---|---|
| 畫零之使魔的路易斯。 · [AID-292](/AID/issues/AID-292) | `3c5fdf18-251f-4cfa-bd15-0c35a6d9f171` / `01a24110-c64b-7321-952f-d91d76ee0589` | 12:42:23.604698 → 12:49:06.136732 | `ca638f3ad1c426669248f0935190d434537611ee`; 5 preflight + 18 counted |
| 畫 涼宮春日的憂鬱的涼宮春日。 · [AID-293](/AID/issues/AID-293) | `a48d17c9-eeb5-4c19-b109-45d23e7f0229` / `01a24121-28e2-7510-afdb-7e8c5f677184` | 12:59:49.592041 → 13:03:40.533443 | `f99b123d894329206bf2cf6f7a70ee85b7646c1b`; 2 preflight + 9 counted |
| 畫LOVELIVE的穗乃果。 · [AID-294](/AID/issues/AID-294) | `04accf69-6afc-4871-ae45-06f897360617` / `01a2412d-31bf-7761-b57d-e03f786edb52` | 13:13:38.512669 → 13:19:43.474948 | `4a434ea843b12465f546c6ecc226c5de05dac4b9`; 3 preflight + 12 counted |

Paperclip's independently fetched native records have `sessionIdBefore=null` for all three and the distinct provider sessions above. Actual native starts/finishes are respectively **12:39:07.315–12:57:00.929**, **12:57:01.099–13:10:09.697**, **13:10:09.873–13:29:49.375 UTC**. Scratch creation timestamps in Coding reports are distinct from these native starts. No resumed preceding sentence or counted overlap. Resource decisions occur only in the current sentence.

Both original correction archives match their prescribed hashes and **285/95 indexed members**. Retained deployment names source `bfc8c0c1`, PID **67063**, ready **12:05:58.264582 UTC**. Series preflight and QA's fresh process/start/cwd/listener reads agree with this same process. Accepted contract and run-1/2 preflight contract files all hash to `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`; run 3 uses retained contract evidence, not a new live OpenAPI claim. Persisted correction download and canonical artifact readbacks connect source evidence to actual flow. Health alone is not used as source proof. QA did not relaunch or fetch a new live OpenAPI document.

Each recovered client matches the accepted 9,398-byte ZIP, its five SHA256SUMS entries and exact client/wire observer hashes. Native invocation records preserve `mcp-server/.venv/bin/python` spelling. All **49 original calls** independently correlate complete UTF8 input, parsed request, SDK envelope and sent/received registered-MCP wire; discovery has 33 tools, SDK 1.26.0/read bound75, waits ≤50. The historical intended fixture was not submitted. Actual `ok=false` results remain failures in the audit despite process exit0/SDK `isError=false`.

## Resources and compiled provenance

**Sentence 1:** complete start inventory has **93 records / 790 physical files**. Neither selected resource matches an existing record/hash/name or even a physical file of equal size. Both acquisitions occurred inside this series, fully completed, `download_verified`, `resume_used=false`, installed/path-available/hash-verified. Correction resources92/93 and every earlier download remain existing inventory.

| New resource | Civitai model / version / file | Download job | Full bytes / SHA256 |
|---|---|---|---|
| Checkpoint94, `Illustrious-XL-v1.1.safetensors` | 1252206 / 1411690 / 1313664 | `dl_88b06e55965f4e26a9843cca0079e8a3` | 6,938,040,728 / `536863e9f0c13b0ce834e2f8a19ada425ee4f722c0ad3d0051ec7e6adaa8156c` |
| LoRA95, `DX888Louise.safetensors` | 1186829 / 1335916 / 1239733 | `dl_40db7956600542deb81b268e9ba54843` | 114,436,052 / `57314ee510418e5e169ef06dd2e63a3db7688bcbb469a5be5a365b1f0317bf2b` |

Provider hashes, terminal download results, original physical proofs and QA's independent full physical reads agree. Safe-default inspections and complete licenses are retained; personal/non-commercial policy applied. `default_lora`/sdxl actually compiles checkpoint94 node4 → LoRA95 node10, model/CLIP1.0 → sampler3/text encoders6/7. All **four complete declared trigger entries**, including the mixed outfit entries, appear in the compiled positive prompt. No aesthetic judgment or prompt repair is inferred.

**Sentence 2:** checkpoint94 → Haruhi LoRA91 (**676890/1867631/1767384**, model/CLIP0.8) node10 → watercolor LoRA80 (**551903/1843039/1743033**, model/CLIP0.6) node11 → sampler3 model11:0 and both encoders CLIP11:1. Every declared trigger, **`Haruhi Suzumiya`** and **`ArsMJStyle, Watercolor`**, appears in the effective prompt. `default_lora`/sdxl was automatically selected. QA fully reread resources91/80: hashes `abbdda3c6ece10dc2bc6763a3f983f9c19b9bd57a67a878250e4457688018f2c` / `77d71396e29a26225a6dce2544930e58983fc12a754f8fb602df11ee383ee34b` agree with retained provider metadata. Style80's stored `sha256_verified=null` remains unchanged and disclosed.

**Sentence 3:** supported **Anima**, automatically selected `gen_txt2img_anima_lora_model_only`. Base86 (**2458426/2945208/2824391**) UNETLoader1 → LoRA88 (**2554999/2983243/2862708**) LoraLoaderModelOnly10/model0.7 → sampler7; separate Qwen CLIPLoader2/type `qwen_image` and VAELoader3. Trigger **`@sw33t`** is applied. Bound CLIP0.7 is preserved but has no effect in this model-only loader. QA fully reread base86/LoRA88: hashes `bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e` / `ef99a5e78c673685a42567eee8832c5ad32e20aae90a28961b3068cbc9f38334` match. Retained original encoder/VAE provider/physical checks are attributed, not claimed as new QA full reads.

All selected LoRA trigger lists equal canonical binding application lists. Recommendation maps and applied/skipped parameter lists are empty. Effective settings: runs1/2 **1024², batch1, seeds292001/293002, 20steps, CFG7, dpmpp_2m/normal, denoise1**; run3 **1024², batch1, seed294003, 24steps, CFG3.5, dpmpp_2m/simple, denoise1**. Full exact requests, negative/effective prompts and defaults remain in the untouched JSONs/raw records. Provenance follows the canonical artifact binding and compiled workflow, not the legacy scalar LoRA or a borrowed image ID.

## Actual original images

| Run / job | Gallery image / canonical artifact | Original attachment | Bytes / SHA256 |
|---|---|---|---|
| 1 / `90ecdd19-6141-435f-8246-cf67565d8e16` | 4471 / 3886 | [Original1](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content) | 1,386,516 / `1be763dd4a86578289c9e4b1420eea3339480e35ed9ab2e4c11b7c60e23284ba` |
| 2 / `bc9526cf-cb43-49f5-859c-8dece7fbd559` | 4472 / 3887 | [Original2](/api/attachments/242dc657-0045-4681-bc40-1288fde2bada/content) | 1,539,063 / `05159a18b26c8b201b5c52487d99a263f51e6c0331c5cd6211b7f99d9a23d179` |
| 3 / `4e6c1ee9-5b2f-452a-93ab-b87a66ef1a16` | 4473 / SaveImage3888 | [Original3](/api/attachments/64528a2a-b740-41c1-b3b2-35f648084fe8/content) | 1,260,139 / `4bacebc20a320233d7fb5c5134c2387ecf85476755c3d9ae49a80d5fc60e3637` |

Actual Gallery paths under `/Volumes/AI-Drawing-16T/ai-drawing/gallery/`, with returned `/gallery/` URLs served by configured Backend `http://127.0.0.1:8001`:

1. `2026-12-04/ComfyUI_00273_90ecdd19_0.png`
2. `2026-12-04/ComfyUI_00274_bc9526cf_0.png`
3. `2026-12-04/anima_lora_test_00158_4e6c1ee9_0.png`

QA downloaded/opened all three original attachments, independently decoded each counted MCP response's PNG, validated every PNG chunk CRC and embedded workflow, and compared attachment/MCP/canonical on-disk bytes. All are 1024×1024 and all graphs equal their artifact graphs. Fresh QA registered-MCP metadata reads of artifacts3886/3887/3888 match the counted records. No historical/correction image or direct media HTTP fetch substitutes for counted MCP retrieval. Additional PreviewImage3889 belongs to the same run-3 generation; primary delivered result remains SaveImage3888. Nullable legacy artifact references and absent image `job_id` are retained; actual common paths, terminal job and canonical artifact establish identity.

## Adverse results retained and assessed

- Run1: incomplete preflight dependency-health observation; **3 timeout envelopes** (2 checkpoint, 1 generation), all continued the same acknowledged IDs. Post-count packaging retained a dummy regression-fixture scan hit, HTTP422 oversized archive refusal, and superseded archive index self-entry mismatch. Final raw archive verifies **414 indexed members**; the earlier archive's sole self-index mismatch is independently reproduced. No product/client/runtime change or second generation.
- Run2: **1 same-job timeout**; unchanged style80 null verification flag and legacy scalar/nullable projection. Local readers guessed absent evidence/template paths and image `id`/`job_id` fields. These exceptions occurred in local observation, with the image-ID exception before any retrieval call. Actual first MCP retrievals succeeded. No repaired or repeated submission, loader change or host action.
- Run3: preflight unsupported `job_type` returned `request_validation_failed`; advertised-argument read succeeded before counting. Local path/reader and later auditor assumptions are preserved. **3 same-job timeout envelopes**, then `backend_http_error`/HTTP404 with running details. First subsequent registered **same-ID `job_status`** returned completed, followed by the original artifact/image reads. Error root cause remains undiagnosed. This is supported observation of an acknowledged job through MCP, with no resubmission, alternate result, manual/product/client/host repair or intervention; the original D1 does not require zero read errors. Post-count local package-size split preserved every SDK/wire record, with no repeated product operation.

These observations are not erased or converted to successful calls. None demonstrates a manual fix to the counted flow. No unrelated finding is imposed as an exit gate.

## Commands, offline results and limits

QA ran `verify_evidence.py` and `verify_readbacks_and_files.py` from this run's scratch: original attachment hashes/indexes, Git comparisons, 49 input/envelope/wire correlations, PNG CRC/graph/identity checks, six complete physical resource hashes, exact baseline-failure comparison, source/runtime correlation and six fresh read-only MCP calls all passed. The fresh calls were correction-job `wait_for_job` (20s), `resource_records`94/95 and `gallery_get`3886/3887/3888 without content. Complete commands/results are in the independent raw audit. An initial QA assertion expected resource status `available`; actual status is `installed` with true installed/path-available flags. That local auditor assumption was corrected and its failed output retained; no product/client change.

Reused the original [final Mac checks](/api/attachments/713a7356-2162-4036-a2f7-a842d551ac9b/content), **12,579 bytes**, SHA256 `a4f1723af6b02860e46a49db6b100f5453fd7b248bcda0dcac5107aac4256f32`, all **19 indexed members** verified. Commands ran once after the valid run3, **13:19:43.509835–13:20:37.504524 UTC**, source `4a434ea8`, equal executable inputs. Full output/exits and isolated TMPDIR Backend/MCP roots with `--timeout=60` are retained:

- `backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short`: **660 passed**, exit0.
- `mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short`: **334 passed / 1 skipped / 3 failed**, exit1. Exact pre-series accepted-baseline failures remain `test_intent_boundary.py::test_catalog_registered_success_failure_envelope[None-resource_register]`, `[http-resource_register]`, `[connection-resource_register]`, all `must execute a real wrapper dependency` assertions.
- Frontend `npm test`: **27 passed**, exit0; `npm run build`: passed, exit0.

**No new failures; not an all-green MCP suite.** QA did not rerun suites/build or mutate production to test evidence. No new generation, acquisition, installation, service restart, direct Backend/ComfyUI/Civitai request, DB patch or product/client change. Running-service metadata/retained deployment correlation, the three original real generations, counted PNG retrieval and reused offline suites are separate verification levels. Historical unrecorded process internals and HTTP404 root cause are not reconstructed; CTY receipt/aesthetics are not verified. Only this review is committed; no push.

## Durable audit and disposition

[Independent raw QA audit](/api/attachments/7f05beb3-287b-4d9b-8a09-8c2a01ccd380/content): **750,530 bytes**, SHA256 **`9008ab48d0af9ecc0aa2b197c7c449d621d84c06c18baee9b224e358e1b80a5c`**, **176 indexed members**, attachment-backed work product `81edc349-6005-45cf-90c5-5fcc4065ee26` on this QA card. Original full producing archives remain hash-bound there: run1 final **414**, run2 **218**, run3 raw **273** plus PNG SDK **12** indexed members, all independently verified. Candidate/raw binaries remain outside Git; committed phase evidence stays below10MB and each file below1MB. Scan hits were verified dummy `SIGNED_SENTINEL`/`REDACTED` regression fixtures, with no actual credentials/signed URLs found.

Carry **2 task rejections / 2 aborted executions / 1 historical product fix attempt / 0 failed blocker fixes**. Client correction attempt1 and redirect correction attempt1 remain PASSED. **This series adds 0 rejections, 0 aborts, 0 fixes; 3/3 valid technical runs.** Prior findings/counts are not reset. Any future third task rejection still requires Producer's CTY options/recommendation interaction with `wake_assignee` and Hermes before correction/restart.

QA's assigned deliverable is complete. Existing [Producer AID-283](/AID/issues/AID-283) owns separate acceptance, exact publication and all-three-original-PNG Hermes handoff via `discord:1562710701280202813`, actual CTY receipt and aesthetic disposition; [AID-264](/AID/issues/AID-264) remains downstream. D2 stays PENDING until explicit receipt. No parent comment, correction card, new start vote or further generation is required from QA.
