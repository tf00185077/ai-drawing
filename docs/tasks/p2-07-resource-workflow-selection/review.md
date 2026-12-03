# p2-07 resource-bound workflow selection — independent delivery

Verdict: FAIL
Review round: 1
Reviewed: 2026-12-03 · [QA AID-243](/AID/issues/AID-243)
Exact full candidate: **`c7c5175808816e5f214aa6aa834e77c72a9b18b8`**
Coding: [AID-242](/AID/issues/AID-242) · Producer: [AID-217](/AID/issues/AID-217)

## Findings

The required all-suites/no-new-failures delivery gate is unmet: **3 Backend
failures**, independently reproduced together under the unchanged offline guard.
D4 remains P2; these are demonstrated retained-contract regressions, not a new
security requirement. No source repair, existing-test edit or quarantine by QA.

1. **F1 / D4 / P2 — multipart validation becomes an internal error.**
   `backend/app/api/generate.py:60–76` installs `ResourceGenerationRoute` on every
   generation route. On a form validation failure it calls `request.json()` after
   FastAPI consumed the multipart stream; `RuntimeError("Stream consumed")` escapes
   its ValueError handler. An animegen multipart request missing width/height now
   crashes instead of returning the retained 422. Both existing fixed-video guards
   below fail at line 67. Restrict new-mode error handling without changing legacy
   form validation; Coding must deliver a new candidate.
2. **F2 / D4 / P2 — legacy cancellation response shape changes.**
   `backend/app/core/queue.py:744–745` unconditionally adds `resource_binding: None`
   when reading retained cancellation entries. The existing Argus cancellation
   guard expects its accepted four-field response and fails on the extra key.
   Cancellation still removes staged files, enqueues no replacement and rejects
   repeated cancellation. This is a response-contract/qualification failure, not
   evidence that cancellation or file cleanup stopped working. Preserve that
   contract or explicitly resolve a test deviation through Producer; do not silently
   weaken the guard. The manifest declares no existing-test deviation.

Minimal reproduction, with the isolated runner described below (three failures):

```bash
python3 "$S/run-check.py" guard-regressions \
 backend/tests/test_argus_mlx_queue.py::test_argus_queue_cancel_removes_staged_upload \
 backend/tests/test_fixed_video_api.py::test_wan_multipart_stages_reference_and_driver_and_rejects_spoofed_content \
 backend/tests/test_fixed_video_api.py::test_fixed_video_multipart_rejects_invalid_4n_plus_1_before_staging
```

These unchanged feature guards are the correction checks. No P0/P1 defect in the
new resource path was demonstrated; that does not turn failing qualification green.

## D1–D4 assessment and source

Read the completed native Coding prerequisite, actual delivery and its manifest;
clean canonical main matched the full candidate including that manifest. Reviewed
all 17 changed paths against released parent `6895db948633ab055ddfd12dec84365945435273`.
Actual kickoff CLEAR `327c25bac523f87650d50af851db12728b553934` clears the spec only.
Task, ROADMAP, prior REGISTRY, owner requests and accepted projection are unchanged.

| Item | Independent evidence and limits |
|---|---|
| D1 / P1 | Registered MCP in a guarded child → serialized HTTP → real FastAPI/SQLite → actual queue/compiler. Captured real default/default_lora graphs contain exact selected checkpoint/managed LoRA locators and strengths; explicit empty selection has no hidden LoRA. Only transport/ComfyUI execution/output bytes are synthetic. |
| D2 / P1 | Strict closed selectors, IDs/strengths/nonfinite/coercion checks, falsey mixed selectors, mode/local/single/shared restrictions, exact row roles/status/path/family, multi-root ambiguity/escaping links, manifest and model+CLIP wiring refusals pass. Fixed code/hint and real SQL/admission/provider/download/acquire/model-read/inventory/ComfyUI counters establish no effects. Queue-full/revision-parent handling passes. |
| D3 / P1 | Backend derives the closed snapshot. Row/response/admitted selector/graph mutations cannot change compiled loaders or binding. Actual queue/status/failure, recording, canonical artifact, fresh SQLite Session and Gallery detail preserve it; legacy null metadata reads pass. Synthetic configured held-key/locator/internal-note checks and retained encoded-key guards pass. Verification remains nullable stat-bound evidence, not a fresh byte check. |
| D4 / P2 | Independent 34-name/risk discovery and separate full MCP SDK/content/lineage/recovery/interruption checks pass, along with ordinary template/custom/LoRA/seed/revision/wait/read/reuse checks. Resource metadata does not change prompt/sampling. F1/F2 leave the required full Backend gate failing. Automatic defaults and remaining Phase 2 work stay open. |

## Actual commands and results

`R` is canonical checkout; `S` is `PAPERCLIP_RUN_SCRATCH_DIR`. QA-created disposable
Python **3.11.15** venv: `uv venv --python 3.11 "$S/venv"`, then Backend/MCP
requirements with `mcp==1.30.0` and pytest-timeout. Actual FastAPI 0.133.1,
Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0, Pydantic 2.14.4, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0; no canonical dependency changes.

Private `run-check.py` uses an allowlisted environment, explicit TMPDIR/test root,
disabled plugin autoload/bytecode, scratch MCP/BACKEND interpreter bindings and
`REVISION_HTTP_EXPORT=$S/revision-http.json`. Private `check.py` adds repo source
roots, calls unchanged `test_support.activate()` before imports, changes to empty
scratch CWD and runs absolute selectors with `-c "$R/pytest.ini"
-p pytest_asyncio.plugin -p pytest_timeout --timeout=60 -p no:cacheprovider
--basetemp "$AI_DRAWING_TEST_ROOT/pytest" -o log_file=<scratch>
-o asyncio_default_fixture_loop_scope=function -q --tb=short`.
Native full/REGISTRY runs permit retained loopback/subprocess tests; scratch venv
source-root `.pth` supports their children. `guard-*` instead invokes unchanged
`tools/offline_pytest.py` with `-I -S -B --script`. Guards denied only Python's
macOS system-version plist fallback read; no owner key/production state was used.

```bash
python3 "$S/run-check.py" backend backend/tests
python3 "$S/run-check.py" mcp mcp-server/tests
python3 "$S/run-check.py" registry --registry
python3 "$S/run-check.py" registry-omitted \
 docs/tasks/p1-05-mcp-e2e-smoke-mac/review-evidence/test_independent_content.py \
 docs/tasks/p2-01-civitai-key-file/review-round-2-evidence/test_independent_boundary.py \
 docs/tasks/p2-03-bounded-download/review-2-evidence/independent_checks.py \
 docs/tasks/p2-03-bounded-download/review-3-evidence/deadline_checks.py \
 docs/tasks/p2-03-bounded-download/review-evidence/independent_checks.py
python3 "$S/run-check.py" guard-feature backend/tests/test_resource_generation.py mcp-server/tests/test_resource_generation.py
python3 "$S/run-check.py" guard-mcp-feature mcp-server/tests/test_resource_generation.py
cd frontend
npm test
npm test -- src/pages/LoraTrain.http.test.tsx
npm run build -- --outDir "$S/frontend-dist"
```

- One full Backend invocation: **2576 passed / 124 skipped / 3 failed**, 113.35 s.
- One full MCP invocation: **691 passed / 3 skipped / 0 failed**, 61.63 s, exit 0.
  Backend's actual HTTP export ran before MCP, so its export-dependent guard ran.
- Frontend full invocation: **225 passed / 1 skipped / 1 failed** (3.10 s): QA
  omitted AI_DRAWING_TEST_ROOT from its environment. Only that unchanged HTTP
  fixture was rerun with explicit test root/Backend interpreter: **1 passed**,
  1.61 s. Combined coverage: 226 passing tests, 1 inherited skip; no full rerun.
  Build exit **0**, 0.63 s; cache and build output stayed in scratch.
- Selected REGISTRY invocation: **1200 passed / 1 skipped**, 134.68 s, 34 files.
  QA's initial selector omitted five historical test files under docs/tasks;
  one omitted-only supplement passed **93 / 0** (3.54 s), with no repeated guards.
  Non-test historical mutation/packaging scripts were not executed. All prior
  **64 active / 40 superseded** meanings remain; directory/full-suite rows still
  fail via F1/F2. No supersession or new certification on this FAIL.
- Combined guarded feature run: **154 passed** (47.85 s), but collection inspection
  shows the same Backend module collected twice (77 cases) for the two identical
  basenames. This is overlapping execution, not 154 distinct features. Standalone
  guarded MCP feature module: **9 passed** (0.22 s). Separate full suites above
  cover both actual modules. Future combined runs must account for this collision.
- Focused guarded original regressions: **3 failed**, 0.23 s. Existing warning and
  skip policies remain; no failing feature was hidden or newly skipped.

## Bounded sensitivity and handoff

One smallest production violation per item, affected selectors only: D1 wrong
checkpoint locator → registered graph/recording `[True]`; D2 omit ambiguity check
→ resolution `[ambiguous-resource_unavailable-409]`; D3 save null binding →
registered graph/recording `[False]`; D4 omit empty LoRA forwarding → retained
intent `[loras1-template]`. **Each produced 1 failed test.** Exact candidate bytes
were restored in finally after each; `git diff --exit-code <candidate> --` exited 0.
The same four selectors then passed together (**4 / 0**, 3.28 s). No full suite
per fault/repeated unaffected full suite. Helpers/raw logs remain private scratch.

Offline macOS tests only. Running product service: not probed/deployed/restarted.
Real generation: none. Retrieval: synthetic PNG/SDK round trips and real isolated
recording/SQLite/Gallery metadata only; no live provider/model/owner Gallery read.
Windows, phase exit, restart durability and artistic acceptance: not established.
Only this report/generated REGISTRY are QA-owned; product remains local/unaccepted.
Producer reads this actual FAIL and dispatches correction/new exact-candidate review
of F1/F2, affected regressions and active guards; do not repeat full qualification.
Rejections: p2-07 **1**; p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**,
historical p2-02/p2-03 **9/2**. Counts persist across cards/runs. Third rejection
stops for CTY before another correction; after rejection two, further same-class
findings return AMBIGUITY to Producer. ROADMAP/owner-library skills are unchanged.
