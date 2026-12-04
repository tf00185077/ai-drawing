# p2-13 delivery review

Verdict: PASS
Review round: 1

2026-12-04 · Independent QA [AID-273](/AID/issues/AID-273).
Reviewed product: `8562b4f3bfe95ed3fe06c1c57e17b6e1180851f6`.
Separate family addition: `cd8bca9246ebba3a4f31500fab3145397763cbf8`.
Pre-task main: `5a2fb95b4b8960cd6d1e42f81c6165f4cfccb640`.
Coding delivery: `1f683df37405bd9542d335062afdffff4e895570`.
Delivery HEAD and tested working files equal the product under `backend`,
`mcp-server`, `frontend`, `scripts`, `pytest.ini` and `tools`. Reviewed committed
bytes and the four Done-when items only; no kickoff or p2-12 repeat.

## Checklist

| Item | Verdict | Independent evidence |
|---|---|---|
| D1: real non-SDXL checkpoint + LoRA through MCP to Gallery; zero fixes | MET | Read the eight raw measured MCP calls and driver, Civitai acquisition/resource records and deployment evidence. Six independent read-only registered MCP calls confirmed the same completed job, canonical binding, split-loader graph, triggers, parameters, image record and actual PNG bytes. |
| D2: family-addition commit changes only mapping/workflows | MET | Exact `git show cd8bca92` adds only `'anima':'anima'` in `WORKFLOW_FAMILIES`; no other file or engine code changes. Existing Anima graph/meta files already supply the family. Generic selection uses mapped manifest family, text-only txt2img capability and actual loader capacity, retaining ordered uncapped LoRAs. |
| D3: unsupported base returns no_matching_workflow with supported list | MET | Delivered business test passes through registered MCP, Backend routes and SQLite. It checks unmapped Flux and mapped SD 1.5 with no template, `supported_families=['sdxl']`, and no admission/writes/external effects. A process-local production mutation omitting that list fails this test at its supported-family assertion. |
| D4: SDXL still works; no new failures vs pre-task main | MET | QA ran **135 affected tests, all passed**, including existing SDXL zero/single/multiple-LoRA generation, D3 and the corrected mapping cases. Read applicable full Backend/MCP/frontend/build logs and exact baseline comparison; corrections and evidence boundaries are detailed below. |

Evidence: [Coding manifest](manifest.md), [compact real-run evidence](evidence.json),
[Coding raw calls, drivers and suite logs](/api/attachments/5c6b6608-6f70-416e-976f-0be77477e389/content),
[independent QA calls, checks and results](/api/attachments/b9dcad57-167d-46e4-9742-737dbcc61ae1/content).

## Findings

No rejected Done-when items or introduced defects found in scope.
Inherited unsuccessful blocker fixes: **0**; task rejections: **0**, unchanged.

## Verification and boundaries

**Real generation evidence:** Coding's completed final-candidate proof submitted
job `d6e62a95-1459-4345-9cf1-c359f476c353` once through the directly executable
registered stdio MCP launcher: eight calls, no timeout/resubmission, zero manual
fixes and no intervening repair. Official Anima base resource **86** identifies
Civitai model/version/file **2458426/2945208/2824391**; compatible Niji Sweet Spot
LoRA **88** identifies **2554999/2983243/2862708**. Both expose installed,
available, SHA-256-verified bytes. The base is a split-package `diffusion_model`
record admitted as the selected base, not a monolithic checkpoint-loader file.

Preparation is distinct: raw evidence records four restricted legacy inspections,
one initial split-role rejection before queue admission, acquisition/reuse and
authorized Backend relaunches before the completed proof. These were not hidden
as successful calls in the measured eight-call session. This review does not
count the proof toward p2-15 or accept aesthetics.

**Running service and artifact retrieval:** QA launched the registered executable
with empty arguments from scratch and read resources 86/88, available components,
the same job, artifact **3882** and Gallery image **4467**. No new generation,
restart, download or resource write. Live OpenAPI exposes the generic family
contract; deployment evidence pins Backend PID 24058 to product `8562b4f3`, and
the persisted readback confirms its behavior. Health alone was not source proof.

The stored `gen_txt2img_anima_lora_model_only` graph loads the selected base
through UNET node `1`, Qwen encoder `qwen_3_06b_base.safetensors` with type
`qwen_image` through node `2`, and `qwen_image_vae.safetensors` through node `3`.
Node `10` applies LoRA 88 at model strength **0.7** and feeds sampler `7`.
Both text encoders retain direct CLIP input from `2`; model-only loading applies
no CLIP strength. Requested **0.2** remains provenance. Binding and prompt include
trigger `@sw33t`; recommended parameter application is enabled with empty source
recommendations. Seed **2026120413**, 12 steps, CFG 4, Euler/simple and 512×512
match the compiled graph and persisted record.

QA retrieved, base64-decoded, verified and fully decoded the canonical PNG:
**376,250 bytes**, **512×512**, SHA-256
`f4c7ff3a10fea6adecec5d3899ca2e232cc1d08ee5a8abe37bae75da5da6d5de`.
Bytes match Coding's raw MCP response and its
[uploaded image](/api/attachments/bae02f12-8dfc-4aba-8e8b-4aedd043cf31/content).
Canonical artifact binding and graph exactly match Coding and the job readback.

**Offline checks run by QA:** on macOS, isolated scratch root, 60-second test timeout:

```sh
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/qa-affected" \
  backend/.venv/bin/python -m pytest -c pytest.ini \
  backend/tests/test_resource_generation.py \
  backend/tests/test_resource_defaults.py \
  backend/tests/test_resource_records.py::test_exact_phase2_mapping_orm \
  -q --timeout=60
# 135 passed, 1 existing Pydantic warning; 39.08s
```

These tests exercise registered MCP, real Backend routes, SQLite, queue/compiler
and recording. HTTP transport, model files and ComfyUI execution/output are
synthetic. The scratch-only mutation plugin removes error `details` in
`ResourceSelectionError.__init__`; D3 then fails at
`test_resource_generation.py:329` with missing `supported_families` (0.46s).
The process exits without repository edits. Additional scratch graph inspection
compiled 0/1/2/12 selected LoRAs for both SDXL and Anima, confirming ordered
model chains, SDXL CLIP chains and unchanged Anima CLIP. Its first direct import
was refused by the test bootstrap guard; the recorded successful inspection
uses the existing isolated bootstrap. No new repository tests were added.

**Reused full-suite evidence:** initial executable candidate `cd8bca92` ran
Backend **671 passed, 1 failed**: the old `anima-None` expectation. Exact pinned
pre-task comparison confirms that node previously passed. The task explicitly
adds Anima, so `e81931a0` changes its expectation to `anima` and retains all 15
mapping cases; QA independently passed them. This supersedes that old unsupported
expectation under the task's explicit requirement, not an unexplained baseline
failure. Final product correction `8562b4f3` changes only generic base-role
admission (allow diffusion-model records for split graphs; retain checkpoint-only
admission for checkpoint graphs); Coding's 120 generation/default cases and QA's
135 affected cases pass afterward. No full final-Backend rerun is claimed.

MCP full results are **345 passed, 1 skipped, 3 baseline failures**, all
`test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
with `[None-resource_register]`, `[http-resource_register]`, and
`[connection-resource_register]`, at the same existing `assert requests`.
Frontend **27 passed** and build passed. QA read actual logs and independently
confirmed product/test/config equality from accepted p2-12 `4fabe470` to pre-task
`5a2fb95b`, preserving its established three-node baseline. MCP/frontend inputs
did not change after their full runs. No historical failure was converted into
PASS; acceptance here means no new failures. Full suites were reused, not rerun.

## Notes

Selection validates the supported existing checkpoint and split-loader patterns;
this does not certify arbitrary future loader architectures. Exact selected
paths, fixed encoder/VAE roots, unavailable/ambiguous file rejection, pre-admission
errors and persisted bindings were inspected within this task's boundary.
No cancellation, later-phase work, runtime repair, p2-09 acceptance or unrelated
baseline repair was required. CTY retains aesthetic judgment.

No repository registry exists. Rebuilt the review skill's registry from copied
reviews in scratch, preserving the instruction to commit only this review:
three active entries; exit 1 solely because the earlier p2-10 manual review has
no coverage table. This is a documentation warning outside the four items;
no old review or deleted suite was changed.

Only this review is committed. Unrelated work and the download-owner lock remain
preserved; no product edits or push. Separate Producer acceptance/publication is
[AID-274](/AID/issues/AID-274); this review delivery completes [AID-273](/AID/issues/AID-273).

## Coverage

| item | level | guarding_test | status |
|---|---|---|---|
| D3 | P1 | backend/tests/test_resource_generation.py::test_unsupported_family_returns_supported_workflows_before_admission | active |
| D4 | P1 | backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding | active |
