# p2-13 Producer acceptance

2026-12-04 · [Producer AID-274](/AID/issues/AID-274).

**Accepted** against the four [Done-when items](task.md), following independent
[QA PASS](review.md) at `709ad7eed9f63f3c07ed13f68007fb1829e5565e` on
[AID-273](/AID/issues/AID-273). Exact accepted product:
`8562b4f3bfe95ed3fe06c1c57e17b6e1180851f6`; Coding delivery:
`1f683df37405bd9542d335062afdffff4e895570`.

- [x] **Real non-SDXL MCP proof:** Anima base resource `86` + Niji Sweet Spot
  LoRA `88`, both Civitai identities/hash-verified; automatic
  `gen_txt2img_anima_lora_model_only`, trigger `@sw33t`, model strength `0.7`.
  Job `d6e62a95-1459-4345-9cf1-c359f476c353`, Gallery image `4467`, canonical
  artifact `3882`; eight measured calls, one submission, zero manual fixes.
  [Compact proof](evidence.json), [manifest](manifest.md),
  [retrieved PNG](/api/attachments/bae02f12-8dfc-4aba-8e8b-4aedd043cf31/content).
- [x] **Separate family addition:** `cd8bca9246ebba3a4f31500fab3145397763cbf8`
  changes only the Anima row in `WORKFLOW_FAMILIES`; existing workflow files
  suffice. Generic selection retains the ordered uncapped LoRA list.
  [QA inspection](review.md#checklist).
- [x] **Unsupported family:** one business test checks missing mapping and
  absent template, `no_matching_workflow`, the supported-family list and no
  admission/writes. QA passed it; a scratch-only mutation removing the list
  failed its intended assertion. [Test and verification](review.md#verification-and-boundaries).
- [x] **SDXL / no new failures:** QA passed **135 affected tests**, including
  existing SDXL cases and all 15 mapping cases. Reused full results: Backend
  **671 passed plus the superseded Anima-unsupported expectation**, whose
  explicit task-required correction passes; final role correction passed
  120 generation/default regressions. MCP **345 passed, 1 skipped, the same
  3 baseline failures**; frontend **27 passed** and build passed. No full
  final-Backend rerun or all-green MCP result is claimed.
  [Commands, baseline and limits](manifest.md#verification), [independent review](review.md).

Producer read the actual Coding and QA deliveries, all eight measured calls and
six QA read-only calls, the suite logs, source comparison and single-row addition.
The retrieved PNG fully decodes at 512×512; its 376,250 bytes match both raw MCP
responses and the uploaded image, SHA-256
`f4c7ff3a10fea6adecec5d3899ca2e232cc1d08ee5a8abe37bae75da5da6d5de`.
[Coding raw evidence](/api/attachments/5c6b6608-6f70-416e-976f-0be77477e389/content),
[QA raw evidence](/api/attachments/b9dcad57-167d-46e4-9742-737dbcc61ae1/content).

The base is a split-package `diffusion_model` selected through `checkpoint_id`;
UNET, Qwen encoder and VAE bindings match the stored graph. Model-only loading
leaves CLIP unchanged: requested CLIP strength `0.2` is provenance, not an applied
strength. Preparation (restricted-version reads, initial pre-admission role
rejection, acquisition and two Backend relaunches) precedes the successful
measured session. Loaded-source/runtime evidence belongs to the manifest and QA
persisted readback; the checkout SHA alone is not runtime proof.

No executable change follows the reviewed product. Producer reused applicable
verification and made no new generation or runtime mutation. Failed blocker fixes:
**0**; task rejections: **0**. Existing memory already covers the loader,
exact-locator, provenance and runtime lessons; no duplicate entry was added.

Publication/readback, the pushed commit work product and the mapped Discord
delivery receipt are recorded on [AID-274](/AID/issues/AID-274). Its completion
releases [AID-264](/AID/issues/AID-264) to dispatch
[p2-14](../p2-14-remove-unused-civitai/task.md), using [used.md](used.md), then
p2-15. CTY's aesthetic judgment remains pending. This proof is not a p2-15 run;
Phase 2 remains active.
