# p2-07 resource-bound workflow selection — independent correction review

Verdict: PASS
Review round: 2
Reviewed: 2026-12-03 · [QA AID-245](/AID/issues/AID-245)
Exact full candidate: **`b2b277279e869806aa36ea565107cda468b09894`**, including manifest.
Coding: [AID-244](/AID/issues/AID-244) · Producer: [AID-217](/AID/issues/AID-217)

## Findings and source

F1/F2 are resolved in this bounded correction. No new defect demonstrated.
Read the completed native Coding card, its actual delivery and complete manifest;
clean canonical primary main matched the delivered full SHA. Compared the candidate
with released local start `11dcc049607f7180038220666f080764a515466f`: only two
production sites and manifest changed. Published docs `000b271c27407b00859f72e55d4ef877a7946345`
are separate source history, not a substitute candidate. No source repair by QA.

- **F1 / D4 / P2:** `ResourceGenerationRoute` now reads FastAPI's captured
  `RequestValidationError.body`. Form failures re-raise the original validation
  exception without rereading the consumed stream. Both unchanged multipart
  reproductions return 422. Resource JSON keeps fixed code/hint, held-value
  exclusion and zero admission/resource/provider/ComfyUI effects.
- **F2 / D4 / P2:** failed-status reads detach a present resource binding without
  adding an absent field. The unchanged Argus guard proves the exact four-field
  cancellation response, staged-file removal, no replacement and repeat refusal.
  Registered resource failure/status mutation checks prove real bindings remain
  visible and detached. This was a response-contract defect, not failed cleanup.

All three original reproductions ran exactly once within the affected Backend run:

```text
backend/tests/test_argus_mlx_queue.py::test_argus_queue_cancel_removes_staged_upload
backend/tests/test_fixed_video_api.py::test_wan_multipart_stages_reference_and_driver_and_rejects_spoofed_content
backend/tests/test_fixed_video_api.py::test_fixed_video_multipart_rejects_invalid_4n_plus_1_before_staging
```

Existing tests, task, kickoff CLEAR, ROADMAP, first FAIL and prior REGISTRY compare
unchanged between start/candidate (`git diff --exit-code ... -- <those paths>`, 0).
Before report edits, `git diff --exit-code <candidate> -- .` and `git diff --check`
exited 0. No skipped/weakened feature assertion or declared deviation was added.

## Independent commands and results

`R` is canonical checkout; `S` is this run's `PAPERCLIP_RUN_SCRATCH_DIR`.
Scratch-only Python **3.11.15** environment: `uv venv --python 3.11 "$S/venv"`,
then `uv pip install --python "$S/venv/bin/python" -r backend/requirements.txt
-r mcp-server/requirements.txt 'mcp==1.30.0' pytest-timeout`.
Actual FastAPI 0.133.1, Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0,
Pydantic 2.14.4, pytest 9.2.0, pytest-asyncio 1.5.0, pytest-timeout 2.4.0.
No canonical dependency changes.

Private `run-check.py` supplies an allowlisted environment, explicit TMPDIR/test
root and scratch Backend/MCP interpreter bindings; disables bytecode/plugin
autoload. Private `check.py` calls unchanged `test_support.activate()` before app
imports, uses empty scratch CWD, absolute selectors, `-c "$R/pytest.ini"
-p pytest_asyncio.plugin -p pytest_timeout --timeout=60 -p no:cacheprovider
--basetemp <scratch> -o log_file=<scratch>
-o asyncio_default_fixture_loop_scope=function -q --tb=short`.
A collection hook verifies every actual module file equals its requested path.
`guard` invokes unchanged `tools/offline_pytest.py` with `-I -S -B --script`;
`native` allows retained scratch subprocess/loopback SDK guards. Scratch source-root
`.pth` supports their children. Guards denied only Python's macOS system-version
plist fallback read; no owner key/production state was used. Helpers/logs stay private.

```bash
python3 "$S/run-check.py" guard backend-affected \
 backend/tests/test_argus_mlx_queue.py backend/tests/test_fixed_video_api.py \
 backend/tests/test_generate_api.py \
 backend/tests/test_queue.py::test_get_job_status_returns_none_for_unknown \
 backend/tests/test_queue.py::test_get_job_status_returns_pending_job \
 backend/tests/test_resource_generation.py
python3 "$S/run-check.py" guard mcp-affected mcp-server/tests/test_resource_generation.py
python3 "$S/run-check.py" native registry --registry
```

- Affected Backend: **118 passed / 0 skipped / 0 failed**, 36.49 s, exit 0;
  5 actual modules, including all **77** Backend resource-generation cases.
- Separate MCP feature: **9 / 0 / 0**, 0.43 s, exit 0; actual MCP module verified.
  These are distinct layer runs; the old duplicated 154 count is not reused.
- Exactly **one** active-REGISTRY invocation: **1139 passed / 1 skipped / 0 failed**,
  90.51 s, exit 0; **37** actual guard modules. All **56** explicit selectors
  matched collected tests. All five historical files from round 1 were included
  in this invocation (93 cases); both `independent_checks.py` origins verified.
  Selection covers existing active rows' executable test files; four historical
  non-test mutation/packaging scripts were excluded. Directory/full-suite entries
  retain their attributed historical evidence; no full suite was repeated or
  newly claimed for this candidate. Counts overlap other checks and are not summed.
- The inherited skip is `test_real_backend_http_export_survives_independent_client`
  in `test_lora_admission_identity.py`: no `LORA_LIFECYCLE_HTTP_FIXTURE` supplied.
  Its synthetic uncertain-admission guards pass; that export boundary is not
  recertified. Existing Pydantic/Starlette/AnyIO deprecations remain.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|
| D1 | P1 | backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding; backend/tests/test_resource_generation.py::test_strength_defaults_retained_verification_and_explicit_overrides | active |
| D2 | P1 | backend/tests/test_resource_generation.py; mcp-server/tests/test_resource_generation.py | active |
| D3 | P1 | backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding; backend/tests/test_resource_generation.py::test_registered_status_keeps_binding_on_failure; backend/tests/test_resource_generation.py::test_queue_admission_detaches_selection_binding_and_graph; backend/tests/test_resource_generation.py::test_legacy_validation_and_artifact_metadata_remain_readable | active |
| D4 | P2 | backend/tests/test_argus_mlx_queue.py; backend/tests/test_fixed_video_api.py; backend/tests/test_generate_api.py; mcp-server/tests/test_tool_catalog.py; mcp-server/tests/test_intent_boundary.py; mcp-server/tests/test_wait_for_job.py; mcp-server/tests/test_smoke_driver.py; mcp-server/tests/test_smoke_interruption.py | active |

D1–D3 checks reach real registered MCP/HTTP serialization/FastAPI/SQLite, actual
queue/compiler/recording, fresh-session canonical artifact and Gallery metadata.
Exact loaders, strengths, fixed errors/effect counters, nullable verification and
row/response/graph mutation isolation pass; ComfyUI/model/PNG transport is synthetic.
D4 includes independent 34-name/risk discovery, legacy LoRA forwarding, SDK content,
lineage/recovery/interruption and the corrected contracts. Prior full qualification
and smallest D1–D4 sensitivity remain attributed to the rejected SHA in the
[first FAIL](review-round-1.md); no repeat fault catalog or new correction guard
required. REGISTRY is regenerated with four actually checked D1–D4 rows:
**68 active / 40 superseded**, preserving all prior meanings and first FAIL.

## Limits and handoff

Offline macOS only. Running product service: not probed/deployed/restarted.
Real generation: none. Retrieval: synthetic PNG/SDK transport and real isolated
recording/SQLite/Gallery metadata only; no live provider/model/owner Gallery read.
Windows, fresh full Backend/MCP/frontend/build qualification, lifecycle export,
restart durability, phase exit and artistic acceptance: not established here.
Only this report/generated REGISTRY are QA changes; no push or management/library
mutation. Producer reads this actual PASS before acceptance/publication.

p2-07 retains **1 rejection** across cards/runs, including after this PASS.
p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**, historical p2-02/p2-03 **9/2**
persist. Third rejection stops for CTY before another correction; after rejection
two a further same-class finding is AMBIGUITY for Producer. Original task/CLEAR,
first FAIL and ROADMAP Thresholds are unchanged. Remaining Phase 2 work stays open.
