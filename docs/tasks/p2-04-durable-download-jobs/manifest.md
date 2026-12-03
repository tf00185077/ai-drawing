# p2-04 durable download jobs — Coding delivery

2026-12-03 · [Coding AID-224](/AID/issues/AID-224) →
[independent QA AID-225](/AID/issues/AID-225). Candidate for review, not acceptance.

## Source

Base: `58a00b05548d4508415b33dfe6d5696b67983313`, canonical local `main`.
Candidate identity is this manifest's containing commit, delivered as a full SHA
on AID-224; resolve with `git log -1 --format=%H -- docs/tasks/p2-04-durable-download-jobs/manifest.md`.
No product push. The preserved `coding/aid224-p204-durable-download` ref stays at
`53cd0cef8447eb77e4c9f46e3bb29222a9e99115`; no historical checkout was restored.
The current native execution contract supersedes the task's old worktree/publication
mechanics. Fresh AID-223 kickoff CLEAR and D1–D5 are unchanged.

## Done-when matrix

| Item | Check / level | Tests | Layer and boundary |
|---|---|---|---|
| D1 | test / P1 | `backend/tests/test_durable_download_jobs.py`: registered admission, replay/conflict, concurrent independent connections, commit refusal; `backend/tests/test_download_mcp_integration.py`: registered acquire | Actual API/MCP registration, Backend HTTP clients, SQLite commits/claims; fake provider HTTP and deterministic download scheduling. Concurrent keyed/unkeyed calls launch one body. |
| D2 | test / P1 | `test_durable_download_jobs.py`: admitted measurements (both callers, success/size/space/hash), partial package, active install refusal, verified legacy size and replacement; retained download caller/correction tests | Real safe downloader, ORM, synthetic HTTP streams, real isolated files; space failure is injected after admission. Successful components survive package failure; install keeps its single-descriptor API. |
| D3 | test / P1 | `backend/tests/test_download_process_lifecycle.py::test_backend_lifespan_restart_interrupts_queued_and_running_once_and_keeps_completed`; helper `download_backend_process.py` | Actual `app.main.app` lifespan and registered routes in a killed disposable subprocess, then two fresh Backend starts against the same isolated SQLite DB. Other-domain watchers/training/generation are disabled; provider HTTP and scheduling are fake. |
| D4 | test / P1 | `backend/tests/test_download_mcp_integration.py` wait cases; `mcp-server/tests/test_download_wait.py`, `test_wait_for_job.py`, `test_tool_catalog.py` | Registered MCP through actual HTTP clients/ASGI Backend DB-only status route; no mocked status payload. Completed/failed/interrupted/timeout, size/hash, last status and empty media lists. Existing generation/training/budget/catalog regressions retained. |
| D5 | test / P2 | `backend/tests/test_resource_record_migration.py` | Previous-schema SQL fixture, actual startup twice, complete old-column values/notes and schema delta compared separately. Old resources expose null job IDs; no invented jobs. Network/model-body access denied. |

## Changes and reuse

- Acquire adds explicit top-level `resource_ids` beside all retained consumer fields.
- Verified installed legacy files use the verified selected size for new job results,
  including missing/stale old sizes. Admission rechecks the verified file identity
  so a replacement cannot become a completed job. Startup itself never rewrites old data.
- Install captures the known row before the ownership deadline check, preserving
  `diagnostic.resource_id` on immediate expiry without extending the deadline.
- Removed both task-linked skips from `test_civitai_admission_deadline.py` and the
  retained `p2-03-bounded-download/review-3-evidence/deadline_checks.py` only; assertions
  and every other parameter remain intact.
- Reused the checkpoint's committed job/component/claim admission, lifecycle,
  persisted progress, DB-only status, startup reconciliation and MCP routing.
  No replacement implementation or new filtering/lease/queue framework was needed.
- Added real Backend process proof and registered MCP/Backend integration coverage;
  extended existing concurrency, lifecycle, migration and safety tests.
- Updated `docs/civitai-downloads.md` and `docs/mcp.md` for the candidate behavior.

Changed paths are these two product services, the two topic docs, this manifest,
`backend/tests/{test_durable_download_jobs,test_download_process_lifecycle,
test_download_mcp_integration,test_resource_record_migration,
test_civitai_admission_deadline,download_backend_process}.py` and the retained
p2-03 `deadline_checks.py`. No task/kickoff/roadmap/REGISTRY/role/config edits.

## Verification

Python 3.11.15, isolated run-owned venv and test roots below `TMPDIR`.
Versions: FastAPI 0.133.1, Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0,
MCP 1.30.0, pytest 9.2.0, pytest-asyncio 1.5.0, pytest-timeout 2.4.0.

Run from an empty run scratch CWD with `REPO` set to the canonical checkout,
`PYTHON` the run venv interpreter, `TMPDIR` the run scratch root,
`AI_DRAWING_TEST_ROOT="$TMPDIR/final-candidate-tests"`,
`MCP_TEST_PYTHON="$PYTHON"`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and
`PYTHONDONTWRITEBYTECODE=1`:

```bash
"$PYTHON" -m pytest -c "$REPO/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout \
  --timeout=60 --basetemp="$TMPDIR/candidate-pytest" \
  "$REPO"/backend/tests/test_{durable_download_jobs,download_mcp_integration,download_process_lifecycle,resource_record_migration,civitai_admission_deadline,civitai_download_bounds,civitai_safe_download,civitai_download_callers,civitai_download_correction,resource_record_writers,resource_record_allowlist,resource_record_acquisition_notes,resource_record_ledger_projection,civitai_provider,civitai_acquisition,civitai_easy,civitai_resource_install_api}.py \
  "$REPO/docs/tasks/p2-03-bounded-download/review-3-evidence/deadline_checks.py" \
  "$REPO"/mcp-server/tests/test_{download_wait,wait_for_job,civitai_tools,tool_catalog}.py -q
```

Final focused result: **592 passed, 0 failed, 0 skipped** (20.28 s).
No full-suite qualification is claimed.
Both formerly skipped immediate-expiry install cases run in that invocation.
Existing dependency deprecation warnings are unrelated to the changed behavior.

D1–D4 sensitivity: one small production break each (omit resource IDs, certify
failed components completed, omit lifespan reconciliation, misroute download wait)
made its selected feature test fail; each original body was restored. The missing
install diagnostic, legacy missing-size failure and installed-file replacement
were also reproduced red before their fixes. No extra fault catalog is committed.

Initial all-in-one guarded collection refused the upstream SDK's CWD `.env`
default. Final parent pytest runs from empty run scratch instead; Backend child
processes still use `tools/offline_pytest.py`. No guard was relaxed. Raw output,
helpers and synthetic databases stay in run scratch, outside committed evidence.

## Limits and handoff

Single Backend process; retained lifetime lock refuses competing owners. No aggregate
disk budget, cancel API, automatic resume/retry, deployment or live model download.
An unavailable DB can still prevent terminal persistence; startup truthfully fails
unfinished operations after a later restart. Existing p2-03 file/space/hash/deadline
protections and p2-02a projection remain in force.

Offline tests only, including disposable subprocess Backend lifespans. No running
product service was probed/restarted, no real generation or live artifact retrieval.
Windows was not run. Full Backend/MCP/Frontend tests/build and active REGISTRY belong
to the one independent final-candidate qualification on AID-225.

No pre-task broad baseline suite was rerun; inherited WIP had no delivery acceptance.
No scope/design deviation or abandoned replacement. Rejection history remains:
p2-04 none recorded; p2-02a 1; historical p2-02/p2-03 9/2. The owner stop gate remains.
