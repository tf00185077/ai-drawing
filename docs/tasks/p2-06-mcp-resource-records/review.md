# p2-06 registered resource reads/reuse — independent delivery review

Verdict: PASS
Review round: 1
Reviewed: 2026-12-03 · [QA AID-240](/AID/issues/AID-240)
Exact final candidate: **`57a17555c50286eb34a26536c6c7c29c0b654991`**
Coding: [AID-239](/AID/issues/AID-239) · Producer: [AID-217](/AID/issues/AID-217)

## Findings and source

No demonstrated blocking defect or requirement ambiguity. Read Coding's completed
native prerequisite, actual delivery and manifest; clean canonical main matched
this full SHA. It contains the manifest, unlike product parent
`f22dafcb1fbdde44dceec18c16f189851d2b4cc7`. Starting source is released
`6640f76ec0a5988c3eecb13290a19ddf1ecb246d`, including actual kickoff CLEAR
`6e4ec56014a06da8cd117bd5021aeed3feff06e8`. CLEAR alone is not product qualification.

Reviewed all ten changed paths. Product is one thin validated GET adapter and
catalog registration; Backend product/API/schema/projection are unchanged. The
independent 33-name/risk contract gains only `resource_records=read`. Count changes
in retained tests and SDK driver preserve every other assertion. Task/CLEAR,
verification decision, ROADMAP and prior REGISTRY compare unchanged to starting
source. Parent-to-final product/topic diff exits 0. No repair or scope change by QA.

## D1–D4 evidence

| Item | Independently checked behavior and boundary |
|---|---|
| D1 / P1 | Registered FastMCP → real HTTP adapter → actual Backend GET routes → isolated SQLite/public projection. Exact list/detail parity, IDs/order, count before paging, combined exact filters/case, trimmed bounds, SHA, defaults, empty/out-of-range pages. Installed, stale, missing-file, malformed, unsupported and legacy rows retain truthful typed fields/nulls, triggers/recommendations/license and canonical source. No client reconstruction. |
| D2 / P1 | Registered read finds the valid installed fixture; its returned source feeds registered acquire, then registered wait reads the real persisted download job. Real helpers/local bytes/SQLite retain the resource ID, verified SHA/size, one completed job and unchanged row count. Only provider metadata HTTP and thread scheduling are synthetic; no provider body opens or worker launches. Changed same-size local bytes are refused before job admission. |
| D3 / P1 | Reads issue only resource GETs. SQL write guard, denied model-body opens/scans/acquisition, request counters and before/after DB/file checks pass. Actual synthetic configured key/encoded key, received signed locator, internal notes/auth/cookie fixtures stay absent from results/errors/captured logs under the existing projection. Strict/mixed/unknown selectors fail before HTTP; real missing-ID 404 and injected fixed 422/503/500/connection errors retain useful stable envelopes. No credential-text recognizer added. |
| D4 / P2 | Actual discovery is exactly 34 with all old 33 names/risks preserved independently. No-argument generation availability and retained Civitai search/inspect/acquire/status/wait pass. Real SDK/CLI/stdio fixture sessions retain content/envelope/eight-call/lineage/recovery and POSIX interruption guards, including new-session synthetic PNG retrieval. |

Existing stale resource fingerprints are not refreshed by installed acquire; its
job verifies actual bytes. The task requires valid-installed reuse, and stale
reads remain truthful unknowns. No generation binding, loader readiness or new
acquire/status behavior is implied. Runtime-consumer memory was read and applied;
no new durable fact needs another memory topic.

## Commands and results

QA-owned disposable Python **3.11.15** venv in `PAPERCLIP_RUN_SCRATCH_DIR` (`S`),
with FastAPI 0.133.1, Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0,
MCP 1.30.0, pytest 9.2.0, pytest-asyncio 1.5.0 and pytest-timeout 2.4.0.
`uv venv --python 3.11 "$S/venv"`; installed Backend/MCP requirements and
pytest-timeout, then pinned scratch MCP to 1.30.0 before any collection (the
unbounded initial resolution selected 2.3.0). Canonical dependencies were untouched.

`REPO` is canonical checkout; `PY="$S/venv/bin/python"`. Private `run-check.py`
launches an allowlisted child environment: PATH, `TMPDIR=$S`, separate
`AI_DRAWING_TEST_ROOT=$S/<label>-state`, disabled plugin autoload/bytecode,
`MCP_TEST_PYTHON=$PY`, `BACKEND_TEST_PYTHON=$PY`. Private `check.py` adds absolute
repo/Backend/MCP/Discord roots, calls unchanged `test_support.activate()` before
imports, changes to empty scratch CWD, and calls pytest with absolute selectors:
`-c "$REPO/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout --timeout=60
-p no:cacheprovider --basetemp "$AI_DRAWING_TEST_ROOT/pytest"
-o "log_file=$AI_DRAWING_TEST_ROOT/pytest.log"
-o asyncio_default_fixture_loop_scope=function -q --tb=short`.

Full suites/REGISTRY use `$PY -B "$S/check.py" "$REPO" ...`: retained loopback/
subprocess tests need real sockets/processes. Scratch venv `.pth` supplies source
roots for their children; Backend fixture children retain `tools/offline_pytest.py`.
Labels beginning `guard-` instead use `$PY -I -S -B "$REPO/tools/offline_pytest.py"
--script "$S/check.py" "$REPO" ...`, with its unchanged filesystem/network guard.
No owner key, production state or guard changes were used.

Actual invocations from `REPO`:

```bash
python3 "$S/run-check.py" backend backend/tests
python3 "$S/run-check.py" mcp mcp-server/tests
python3 "$S/run-check.py" registry --registry
python3 "$S/run-check.py" guard-feature backend/tests/test_mcp_resource_records.py
python3 "$S/run-check.py" guard-restored backend/tests/test_mcp_resource_records.py mcp-server/tests/test_tool_catalog.py
python3 "$S/run-check.py" sdk-restored mcp-server/tests/test_smoke_driver.py::test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip
# Frontend helper used the same scratch/allowlisted environment plus AI_DRAWING_VITE_CACHE=$S/vite-cache:
cd frontend
npm test
npm run build -- --outDir "$S/frontend-dist"
```

- One full Backend invocation: **2502 passed / 124 skipped / 0 failed**, 77.41 s, exit 0.
- One full MCP invocation: **681 passed / 4 skipped / 0 failed**, 63.56 s, exit 0.
- Frontend: **226 passed / 1 skipped / 0 failed**, 3.13 s; build exit 0, 0.59 s.
- One active REGISTRY invocation: **1133 passed / 1 skipped / 0 failed**, 90.17 s.
  Select distinct existing `.py` paths in the candidate's active guarding-test
  column whose AST has `test_` functions: 35 files, plus this task's feature file.
  Directory/full-suite meanings use the full runs above; historical non-test
  mutation/packaging scripts were inspected, not executed. All **60 active / 40
  superseded** prior meanings remain; this PASS adds D1–D4 only (**64 / 40**).
- Strict guarded new-feature run: **62 passed / 0 skipped**, 1.54 s. Guard receipt
  confirms actual app/config imports; it denied only Python's macOS system-version
  plist fallback read. Tests passed without relaxing that boundary.
- After sensitivity/restoration: guarded feature/catalog **76 passed / 0 skipped**,
  1.52 s; retained SDK selector **1 passed / 0 skipped**, 2.82 s. Counts overlap.

No collection/setup test failure or new skip. Existing deprecation/serialization,
React Router and Browserslist warnings remain. No unaffected full suite was repeated.

## Sensitivity and exact restoration

One smallest violating production change per test item; only affected selectors:

- D1: detail GET uses `resource_id + 1` → projection/parity selector **1 failed**.
- D2: `verified_existing` substitutes declared SHA for the local digest → registered
  reuse/changed-byte selectors **1 passed / 1 failed**; changed bytes were wrongly accepted.
- D3: omit mixed-selector rejection → invalid-selector `[arguments38]` **1 failed**
  for `resource_id=1, limit=25`, instead of rejecting before HTTP.
- D4: retained SDK expectation 34 → 33 → three-pair/eight-call/content selector
  **1 failed**. Child summary records `Disqualified('unexpected MCP discovery')`,
  zero attempts/jobs and no call file; outer FileNotFoundError follows that refusal.

Each file was restored in `finally` to `git show <candidate>:<path>` bytes before
continuing. The private driver stopped twice at its own uniqueness/output checks;
those checks were corrected privately and remaining items resumed without repeating
completed item runs. No candidate test was edited or weakened. After restoration,
`git diff --exit-code <candidate> --` exited 0, then the 76+1 affected checks above
passed. Helpers/raw logs remain in disposable run scratch, outside Git.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|
| D1 | P1 | backend/tests/test_mcp_resource_records.py::test_registered_list_detail_projection_and_page_parity; backend/tests/test_mcp_resource_records.py::test_registered_exact_filters_count_before_paging; backend/tests/test_mcp_resource_records.py::test_registered_hash_and_maximum_text_forwarding | active |
| D2 | P1 | backend/tests/test_mcp_resource_records.py::test_registered_read_acquire_wait_reuses_same_verified_resource; backend/tests/test_mcp_resource_records.py::test_explicit_acquire_refuses_changed_bytes_after_read | active |
| D3 | P1 | backend/tests/test_mcp_resource_records.py::test_reads_do_not_write_hash_scan_acquire_or_leak_held_values; backend/tests/test_mcp_resource_records.py::test_registered_invalid_selectors_fail_before_http; backend/tests/test_mcp_resource_records.py::test_missing_id_and_backend_failures_are_errors | active |
| D4 | P2 | mcp-server/tests/test_tool_catalog.py; mcp-server/tests/test_intent_boundary.py; mcp-server/tests/test_wait_for_job.py; mcp-server/tests/test_download_wait.py; mcp-server/tests/test_civitai_tools.py; backend/tests/test_civitai_discovery.py; mcp-server/tests/test_smoke_driver.py; mcp-server/tests/test_smoke_interruption.py | active |

## Limits and handoff

Offline macOS qualification only, including disposable Backend lifecycle/SQLite,
SDK loopback and synthetic model/PNG fixture retrieval. Running product service:
not deployed/probed/restarted. Real generation: none. Live provider/model/Gallery
retrieval: none. Windows: not run. No Phase 2 exit or artistic acceptance.
Only this report/generated REGISTRY are committed; product stays local until
Producer reads this verdict and accepts publication. Rejections remain p2-06 **0**,
p2-05 **1**, p2-04 **0**, p2-02a **1**, historical p2-02/p2-03 **9/2**. Counts
survive cards/runs. Third rejection stops for CTY before another correction;
further same-class findings after rejection two return AMBIGUITY to Producer.
ROADMAP Thresholds and owner-library skills are unchanged.
