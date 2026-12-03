# p2-05 Civitai discovery — independent correction review

Verdict: PASS
Review round: 2
Reviewed: 2026-12-03 · [QA AID-237](/AID/issues/AID-237)
Exact candidate: **`3156d87bc8a0b7c14765d4c25ecff4bc0b217d4d`**
Coding: [AID-236](/AID/issues/AID-236) · Producer: [AID-217](/AID/issues/AID-217)

## Findings and source

F1 / P1: corrected. No remaining demonstrated finding or requirement ambiguity.
Read the completed native prerequisite's full delivery, manifest, unchanged task,
CLEAR, correction handoff and complete first FAIL. Candidate contains the manifest;
`ce186aa1e2a7087fb0d884a6362c7776996ef746` is its corrected product/topic parent,
not the final candidate. Clean canonical main matched the actual candidate.

Compared with released starting source `c5707014f645dfbe1bbd4dc7cec43ed21092869c`:
only the driver expectation 31 → 33, matching MCP topic and manifest changed.
Compared with rejected `d50fc13ac686134916b1d56d8e0ad2e162bf0013`, the entire
Backend/MCP/scripts product diff is that one driver expression. No test edits,
new skips, removed discovery guard or weakened required-tool/content/envelope/
eight-call/lineage/recovery/interruption assertions. All original 31 literal
names/risks and exactly `civitai_search=read`, `civitai_inspect=read` remain.

## Independent F1 sensitivity and restored checks

Restored only `len(names)==31` in the real retained driver, then ran:
`q red "$REPO/mcp-server/tests/test_smoke_driver.py::test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip"`.
Actual result: **1 failed**, 2.81 s, exit 1. SDK wire discovery returned 33;
child summary records `Disqualified('unexpected MCP discovery')`, zero sent tool
calls and zero attempts. The outer test fails on missing `calls.jsonl` because
initialization stops before any call. This is the intended F1 boundary, not setup.

Restored exact `git show <candidate>:scripts/mcp_smoke_mac.py` bytes in `finally`;
`git diff --exit-code <candidate> --` exited 0 before restored qualification.
No product repair by QA. The corrected run passes that same retained selector:
three original/revision pairs, exact eight-call attempts, 30 total sent calls
including the new-session audit, and six verified PNG payloads. All three real
POSIX SIGINT boundaries (health, admitted wait, uncertain submit) pass with
retained interruption/call/once-only finalization and no duplicate resubmission.
HTTP/storage/PNG fixtures are synthetic, not a running product qualification.

## Commands and actual results

QA-owned disposable Python 3.11.15 venv in `PAPERCLIP_RUN_SCRATCH_DIR` (`S`).
`uv venv --python 3.11 "$S/venv"`; `uv pip install` used Backend/MCP requirements
plus first-QA pins: SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0; requirements pin FastAPI 0.133.1 and
Starlette 1.0.1. No canonical dependency/config/venv edit or setup retry.

Reproduction (`REPO` canonical checkout, `PY="$S/venv/bin/python"`):

```bash
export REPO S PY TMPDIR="$S" MCP_TEST_PYTHON="$PY" BACKEND_TEST_PYTHON="$PY"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
q() { label="$1"; shift; AI_DRAWING_TEST_ROOT="$S/$label-state" "$PY" -B "$S/q.py" "$@"; }
q affected "$REPO/mcp-server/tests/test_smoke_driver.py" \
  "$REPO/mcp-server/tests/test_smoke_interruption.py" \
  "$REPO/mcp-server/tests/test_tool_catalog.py" "$REPO/backend/tests/test_civitai_discovery.py"
q registry --registry
```

Actual wrapper: `python3 "$S/run_q.py" <label> <same selectors>`, with an explicit
minimal child environment. `q.py` adds absolute repo/Backend/MCP/Discord roots,
changes to empty scratch CWD, calls `test_support.activate()` before imports,
then `pytest.main`: `-c "$REPO/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout
--timeout=60 -p no:cacheprovider --basetemp "$AI_DRAWING_TEST_ROOT/pytest"
-o "log_file=$AI_DRAWING_TEST_ROOT/pytest.log"
-o asyncio_default_fixture_loop_scope=function -q --tb=short` plus selectors.
Venv `.pth` supplies those roots for fixture children. Empty CWD avoids SDK dotenv
loading; production-state/config guards and the offline child runner are unchanged.

- Affected invocation: **111 passed / 0 skipped / 0 failed**, 57.12 s, exit 0:
  17 smoke, 3 interruption, 14 catalog and 77 discovery cases.
- Active REGISTRY, one invocation: **991 passed / 1 skipped / 0 failed**, 84.87 s, exit 0.
  34 distinct existing executable `.py` paths from the candidate active guarding-test
  column, selected by AST `test_` functions. No fault injector/packager executed.
- Counts overlap; do not add them. The registry skip is inherited. Deprecation
  warnings concern Starlette portal/Pydantic Settings/retained HTTP 422 constants.

D1–D3 use registered FastMCP → real HTTP adapter → actual Backend routes → shared
provider transport with synthetic metadata/streams and held key. All 77 unchanged
discovery cases pass: selectors/cursor/truthful metrics/safety, exact-version
identity/source/acquire resolution, strict files/recommendations/license/unknowns,
shared deadline/errors, held-key rotation/received locators/auth privacy and no
SQL/body/file/generation/acquisition side effects. Active guards retain acquire,
status/wait, content retrieval and prior contracts. No new feature was added by QA.

## Prior qualification, registry and limits

Reuse first QA on **rejected `d50fc13ac686134916b1d56d8e0ad2e162bf0013`** honestly:
Backend **2440 passed / 124 skipped**; MCP **658 passed / 4 skipped / 20 failed**;
frontend **226 passed / 1 skipped**, build exit 0; REGISTRY **971 passed / 1 skipped /
20 failed** (same F1). Independent guarded discovery **5 passed**; restored
catalog/discovery **91 passed**. These are overlapping first-candidate results,
not corrected full-suite or published-main qualification. Review 1's D1–D4
sensitivity remains attributed there; no repeat full qualification/fault catalog.
[review-round-1.md](review-round-1.md) is preserved byte-for-byte.

On this correction PASS, certify the four reviewed items below and regenerate
REGISTRY: **60 active / 40 superseded**, preserving every prior meaning. No old
intent is superseded by the approved count extension. Command: `python3
<reviewspec-review>/scripts/build_registry.py` from repository root, exit 0 with
no structural warnings. The existing MCP discovery runtime consumers memory topic
already records the durable dependency; no new entry needed.

Offline macOS only. Running product service: not probed/deployed/restarted.
Real generation: none. Artifact retrieval: retained synthetic Gallery PNG roundtrip
passes; no live model/Gallery retrieval. Live provider/Windows: not run. No owner
key, production state or model bodies used. Discovery does not establish
file downloadability, installed state, workflow readiness, artistic acceptance or Phase 2 exit.
Report/registry only are committed; product remains unpushed pending Producer.
Producer reads this actual verdict before acceptance/publication. p2-05 retains
**1 rejected delivery**; p2-04 0, p2-02a 1, historical p2-02/p2-03 9/2. Third rejection
still stops for CTY; after rejection 2, further same-class findings are AMBIGUITY.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|
| D1 | P1 | backend/tests/test_civitai_discovery.py | active |
| D2 | P1 | backend/tests/test_civitai_discovery.py | active |
| D3 | P1 | backend/tests/test_civitai_discovery.py | active |
| D4 | P2 | backend/tests/test_civitai_discovery.py; mcp-server/tests/test_tool_catalog.py; mcp-server/tests/test_smoke_driver.py; mcp-server/tests/test_smoke_interruption.py; mcp-server/tests/test_wait_for_job.py; mcp-server/tests/test_download_wait.py | active |
