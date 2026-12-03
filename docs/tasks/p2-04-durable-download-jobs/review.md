# p2-04 durable download jobs — independent delivery review

Verdict: PASS
Review round: 1
Reviewed: 2026-12-03 · [QA AID-225](/AID/issues/AID-225)
Exact candidate: **`d558acfb888ebab29714218cf36d311602d7a79f`**
Coding: [AID-224](/AID/issues/AID-224) · Producer: [AID-217](/AID/issues/AID-217)

## Findings

No demonstrated blocking product defect. Reviewed Coding's actual delivered SHA,
manifest and retained WIP implementation, after native prerequisite completion.
Canonical main was clean and matched the candidate before inspection/tests.
The revised task, fresh AID-223 CLEAR and settled verification scope apply;
the current Git-main contract supersedes historical worktree/session mechanics.
No product repair, task/ROADMAP change or new acceptance criterion was made.

## Product evidence

| Item | Independently checked boundary |
|---|---|
| D1 / P1 | Registered API and MCP return persisted job/resource IDs. Key replay/conflict, active unkeyed replay, simultaneous independent SQLite connections and one model-body counter pass. Commit refusal prevents launch. Legacy `generate_like` fields remain. |
| D2 / P1 | Both callers reach the real safe downloader with synthetic HTTP. Success and admitted size/space/hash failures persist terminal state, bytes/time and component outcomes; partial-package success survives failure. Install refuses the existing acquire owner with the same job/resource ID and no competing body. |
| D3 / P1 | Actual `app.main.app` lifespan in a disposable Backend subprocess is killed after committed partial progress. Fresh Backend starts interrupt queued/running jobs once, preserve completed history and final/partial bytes, and perform no provider replay. Disabling lifespan reconciliation breaks this test. |
| D4 / P1 | Registered MCP uses real HTTP clients/ASGI Backend status route and SQLite for completed/failed/interrupted/timeout. Reads deny model stat/body access, return verified size/hash and empty media lists. Legacy generation/training waits, total 50-second budget and 31 names/risks pass retained tests. |
| D5 / P2 | Previous-schema fixture starts twice: schema additions are audited separately, every old value/note is preserved, new job tables stay empty and legacy resources expose null job IDs. No network or model-body reads. |

Both immediate-expiry install guards are re-enabled and pass, without deadline or
assertion changes: Backend `test_registered_contender_times_out_before_original_owner_releases[-0.01-install]`
and retained p2-03 `test_real_callers_return_before_held_owner_releases[-0.01-install]`.
Retained 8 GiB/file, observed 20 GiB floor, safetensors/hash/no-overwrite,
associated partials, absolute deadlines and held-secret projection guards pass.
Malformed/unknown job IDs retain 422/404; failed/interrupted/timeout reads advise
same-job inspection or explicit acquisition. Cancel/resume APIs are excluded.

## Commands and results

Python **3.11.15**; QA-owned venv: FastAPI 0.133.1, Starlette 1.0.1,
SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0. All logs/helpers/databases are
disposable run scratch. Parent pytest uses an empty scratch CWD; Backend fixture
children retain `tools/offline_pytest.py`. No guard was relaxed.

Reproduction setup (`REPO` is the canonical repository, `S` is run scratch,
`PY` is its prepared venv interpreter; each label has a distinct root):

```bash
export REPO S PY
export TMPDIR="$S" MCP_TEST_PYTHON="$PY" BACKEND_TEST_PYTHON="$PY"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$REPO:$REPO/backend:$REPO/mcp-server"
mkdir -p "$S/empty-cwd"
# Add the absolute MCP source path to the QA venv's site-packages .pth file
# so the retained integrated-baseline child can import it from this empty CWD.
cd "$S/empty-cwd"
q() {
  label="$1"; shift
  AI_DRAWING_TEST_ROOT="$S/$label-state" "$PY" -B -m pytest -c "$REPO/pytest.ini" \
    -p pytest_asyncio.plugin -p pytest_timeout --timeout=60 \
    --basetemp="$S/$label-state/pytest" -o "cache_dir=$S/$label-state/cache" -q "$@"
}
q backend "$REPO/backend/tests"
q mcp "$REPO/mcp-server/tests"
q cwd-recheck "$REPO/backend/tests/test_integrated_baseline.py"
q restored "$REPO"/backend/tests/test_{durable_download_jobs,download_mcp_integration,download_process_lifecycle,resource_record_migration,civitai_admission_deadline}.py "$REPO/docs/tasks/p2-03-bounded-download/review-3-evidence/deadline_checks.py" "$REPO/mcp-server/tests/test_download_wait.py"
```

REGISTRY selection/invocation, from the same empty CWD/environment:

```python
import ast, os, re, subprocess
from pathlib import Path
r, s = Path(os.environ['REPO']), Path(os.environ['S'])
text = subprocess.check_output(['git', 'show', 'd558acfb888ebab29714218cf36d311602d7a79f:docs/tasks/REGISTRY.md'], cwd=r, text=True)
files = set()
for row in text.split('## Superseded items')[0].splitlines():
    if not row.startswith('| p'): continue
    for name in re.findall(r'(?:backend|mcp-server|docs)/[\w./-]+\.py', row.split('|')[3]):
        if (r/name).is_file() and any(isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith('test_') for n in ast.walk(ast.parse((r/name).read_text()))): files.add(str(r/name))
env = {**os.environ, 'AI_DRAWING_TEST_ROOT': str(s/'registry-state')}
subprocess.run([os.environ['PY'], '-B', '-m', 'pytest', '-c', str(r/'pytest.ini'), '-p', 'pytest_asyncio.plugin', '-p', 'pytest_timeout', '--timeout=60', '--basetemp='+str(s/'registry-state/pytest'), '-o', 'cache_dir='+str(s/'registry-state/cache'), '-q', *sorted(files)], cwd=s/'empty-cwd', env=env, check=True)
```

- Backend full invocation: **2359 passed / 124 skipped / 4 failed**, 70.84 s.
  All four failures were QA empty-CWD child imports (`ModuleNotFoundError:
  mcp_server` in unchanged integrated-baseline tests). Adding the MCP source path
  only to the isolated venv, then rerunning those four: **4 passed**, 0.56 s.
  Thus all 2363 executed Backend cases passed across qualification/recheck;
  this is not a claim of a second full-suite invocation.
- MCP full invocation: **672 passed / 4 skipped**, 63.82 s, exit 0.
- Frontend: with the same scratch TMPDIR/root and `BACKEND_TEST_PYTHON`,
  `AI_DRAWING_VITE_CACHE="$S/vite-cache" npm test`: **226 passed / 1 skipped**;
  `npm run build -- --outDir "$S/frontend-dist"`: exit 0.
- Active REGISTRY: **938 passed / 1 skipped**, 77.56 s, one pytest invocation.
  Select distinct existing `.py` paths from active rows whose AST contains a
  `test_` function; invoke `q registry` with those 30 absolute file paths.
  Suite-directory meanings use the full runs above. Historical non-test fault/
  artifact packagers were inspected, not executed. All **51 active / 40 superseded**
  meanings remain; PASS adds only D1–D5 (56 active / 40 superseded).
- After sensitivity and exact restoration: `q restored` **75 passed / 0 skipped**,
  10.66 s, exit 0, including both named deadline cases and real process restart.

Initial Python collection stopped before tests because unbounded requirements
selected MCP 2.x and empty CWD omitted the repository's worker import root.
Matching Coding's recorded versions and supplying the source import roots fixed
setup. Initial frontend **225 passed / 1 skipped / 1 failed** lacked the scratch
root for its guarded Python child; the configured run above passed. These are
QA setup attempts, not product defects or hidden full-suite repair loops.
Skips remain platform/optional inherited cases; neither deadline guard is skipped.

## Sensitivity and restoration

One smallest production change per item; only related selectors ran:
D1 omitted top-level resource IDs (**2 failed**, public assertions raised KeyError);
D2 certified failed components completed (**7 failed / 2 passed**, both callers
and partial package); D3 omitted lifespan reconciliation (**1 failed**);
D4 misrouted download wait (**4 failed**); D5 invented a legacy job ID (**1 failed**).
Each failure reached the intended contract. Each touched file was restored to
`git show <candidate>:<path>` bytes before proceeding; final
`git diff --exit-code d558acfb888ebab29714218cf36d311602d7a79f --` passed before
writing this report. The 75-case restored run supplies final feature evidence.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|
| D1 | P1 | backend/tests/test_durable_download_jobs.py; backend/tests/test_download_mcp_integration.py | active |
| D2 | P1 | backend/tests/test_durable_download_jobs.py | active |
| D3 | P1 | backend/tests/test_download_process_lifecycle.py::test_backend_lifespan_restart_interrupts_queued_and_running_once_and_keeps_completed | active |
| D4 | P1 | backend/tests/test_download_mcp_integration.py; mcp-server/tests/test_download_wait.py; mcp-server/tests/test_wait_for_job.py | active |
| D5 | P2 | backend/tests/test_resource_record_migration.py | active |

## Limits and handoff

Offline macOS qualification only, including disposable Backend lifespans and
synthetic artifact/file retrieval. Running product service: not probed/deployed.
Real generation: not run. Live model/Gallery artifact retrieval: not run.
Windows: not run. Single Backend process; no aggregate budget/cancel/automatic retry.
No actual owner key, production database, models, outputs or Gallery were used.
Memory reviewed; no new durable operational fact requires a memory entry.
Publish only this review/REGISTRY; Producer reads this verdict before acceptance
and product publication. PASS adds no rejection: p2-04 retains 0; p2-02a 1;
historical p2-02/p2-03 9/2. The reserved third-rejection stop and owner gates remain.
