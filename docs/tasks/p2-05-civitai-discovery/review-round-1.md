# p2-05 Civitai discovery — independent delivery review

Verdict: FAIL
Review round: 1
Reviewed: 2026-12-03 · [QA AID-235](/AID/issues/AID-235)
Exact candidate: **`d50fc13ac686134916b1d56d8e0ad2e162bf0013`**
Coding: [AID-234](/AID/issues/AID-234) · Producer: [AID-217](/AID/issues/AID-217)

## Findings

**F1 / P1 — retained Mac SDK smoke qualification rejects authorized discovery.**
`scripts/mcp_smoke_mac.py:120` still requires `len(names)==31`. The actual
registered catalog correctly returns 33 after adding the two approved read intents.
The driver raises `Disqualified('unexpected MCP discovery')` before its first tool
call, so the accepted original/revision/Gallery qualification cannot run. The
single full MCP invocation has 20 failures in `test_smoke_driver.py` and
`test_smoke_interruption.py`; child summaries record that exact cause. No Backend
fixture generation request occurs. This is a reachable compatibility regression,
not an environment/import failure or an instruction to remove the two new tools.

Reproduce with the environment/function below:
`q smoke "$REPO/mcp-server/tests/test_smoke_driver.py::test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip"`.
The full invocation already ran this selector; no extra smoke/full-suite loop was
run. Coding must update the retained discovery expectation for the preserved
31 intents plus the authorized two, without weakening content/lineage/interruption
checks. Correction scope: F1, affected smoke/catalog/discovery regressions and
active REGISTRY guards under the settled bounded correction rule.

## D1–D4 evidence

Read the complete Coding delivery/native comment and manifest after its card was
done. Clean canonical main matched the full candidate before inspection; its
manifest is in that commit. Reviewed the actual task/CLEAR and settled verification
scope. Coordination/spec/authority files were preserved. No product repair made.

| Item | Independently verified boundary and result |
|---|---|
| D1 / P1 | Registered FastMCP → real HTTP adapter → actual Backend routes → shared provider transport. Synthetic provider requests preserve trimmed text/type/base selectors and opaque cursor; one page only. Safe/mature/unknown/blocked fixtures, parent aggregate versus version mask, null absent ratings, separate metric scope, finite collection bounds and explicit opt-in pass. |
| D2 / P1 | Exact requested version and parent identities; canonical source resolves that same version through retained acquisition resolution with no model body. Shared strict size/SHA, trigger, recommendation/license parsers and unsupported/unknown reporting pass. Example-image settings are not recommendations; file conflicts stay separate from version metadata. |
| D3 / P1 | Status/network/malformed/deep JSON, bounded slow stream, and shared 20-second enrichment accounting pass. Configured synthetic held key, key rotation, actually received signed URL/query and auth/cookie values stay out of public output/captured logs. Metadata redirects cannot open bodies; cross-origin auth/cookies are absent. Fixed recoverable errors/hints pass. |
| D4 / P2 | Registered 33-tool names/risks and all previous 31 catalog entries preserved. Independent and retained discovery checks deny acquisition/generation/job transactions and observe zero SQL statements, new files or body requests. Retained acquire/status/wait regressions pass. Full retained SDK qualification fails F1. |

Five independent scratch tests used different provider IDs/data and public HTTP
transport fixtures; no adapter/provider service function was mocked. The offline
runner denied network and non-scratch writes. Five disposable in-memory SQLite
fixture connections occurred before calls; per-call SQL counters stayed empty.
The only handled denied read was the optional macOS SystemVersion.plist probe.

## Commands and results

Python 3.11.15; QA-owned disposable venv matched Coding's versions:
FastAPI 0.133.1, Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0,
pytest 9.2.0, pytest-asyncio 1.5.0, pytest-timeout 2.4.0. Existing repo venvs lack
needed packages, so setup used `uv venv` and `uv pip install -r
backend/requirements.txt` with those pins in run scratch. No config/dependency edit.
All helpers/raw output remained in `PAPERCLIP_RUN_SCRATCH_DIR`.

Reproduction (`REPO` canonical repo; `S` a run scratch directory; `PY` QA venv):

```bash
export REPO S PY TMPDIR="$S" MCP_TEST_PYTHON="$PY" BACKEND_TEST_PYTHON="$PY"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
export PYTHONPATH="$REPO:$REPO/backend:$REPO/mcp-server"
mkdir -p "$S/empty-cwd"
# QA venv .pth adds absolute repository/backend/MCP/Discord source roots.
cd "$S/empty-cwd"
q() {
  label="$1"; shift
  mkdir -p "$S/$label-state"
  AI_DRAWING_TEST_ROOT="$S/$label-state" "$PY" -B -m pytest \
    -c "$REPO/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout --timeout=60 \
    -p no:cacheprovider --basetemp="$S/$label-state/pytest" \
    -o "log_file=$S/$label-state/pytest.log" \
    -o asyncio_default_fixture_loop_scope=function -q "$@"
}
q backend "$REPO/backend/tests"
q mcp "$REPO/mcp-server/tests"
```

Actual commands used `$PY -B "$S/q.py" <same selectors>`; this run-owned helper
added those source roots, called `test_support.activate()` before collection,
changed to empty scratch CWD and called `pytest.main` with the flags above.
Guarded discovery/sensitivity used `$PY -I -S -B tools/offline_pytest.py --script
"$S/q.py" <selectors>` with the same isolated roots. Fixture children retain the
unchanged offline runner. Empty CWD avoids SDK dotenv loading; no guard relaxed.

- Backend, one full invocation: **2440 passed / 124 skipped**, 72.88 s, exit 0.
- MCP, one full invocation: **658 passed / 4 skipped / 20 failed**, 86.39 s,
  exit 1. All 20 failures trace to F1; no setup failure/retry was hidden.
- Frontend: scratch TMPDIR/root, `BACKEND_TEST_PYTHON` and
  `AI_DRAWING_VITE_CACHE="$S/vite-cache" npm test`: **226 passed / 1 skipped**;
  `npm run build -- --outDir "$S/frontend-dist"`: exit 0. Dependency deprecation,
  serializer/React Router and stale Browserslist warnings were non-blocking.
- Independent guarded discovery: **5 passed**, 0.49 s, exit 0.
- Active REGISTRY, one invocation: **971 passed / 1 skipped / 20 failed**,
  109.70 s, exit 1. The same F1 smoke/interruption paths fail; no other failures.
  Exact invocation: `q registry <34 selected absolute paths>` / actual
  `$PY -B "$S/q.py" --registry --tb=short` using the selection below.

Active REGISTRY selection: read candidate `docs/tasks/REGISTRY.md` before the
superseded section; collect distinct existing backend/MCP/docs `.py` paths from
its guarding-test column whose AST contains `test_` functions; invoke the helper
once with all **34** absolute paths. Suite-directory meanings use the full runs
above. Historical fault injectors/artifact packagers were inspected, not executed.
Prior **56 active / 40 superseded** meanings remain. No coverage is certified or
superseded by this FAIL; registry generation is rerun without adding rows.

## Sensitivity and restoration

One smallest production change per item, with only its related feature selector:
D1 admitted a mature summary by default (`test_search_version_safety_and_explicit_opt_in[4-mature-0]`);
D2 changed canonical version identity (`test_inspect_exact_identity_shared_metadata_and_retained_acquire_resolution`);
D3 omitted held-key snapshot filtering (`test_operation_held_key_stays_private_after_key_file_rotation`);
D4 changed search risk to mutate (`test_registered_discovery_is_read_only_and_keeps_existing_intents`).
Each command returned **1 failed**, at the intended public assertion. All four
selectors are in `backend/tests/test_civitai_discovery.py`; the first three faults
changed the discovery service, the fourth only its catalog risk. Each touched
file was restored to `git show <candidate>:<path>` bytes before proceeding.
A scratch log matcher stopped after D3 because pytest rendered `E assert` without
literal `AssertionError`; inspected that intended key-absence failure and continued
only D4. No fault or full-suite run was repeated. Restored discovery/catalog checks:
**91 passed**, 2.02 s, exit 0 (77 discovery cases plus 14 catalog cases).
Final `git diff --exit-code d50fc13ac686134916b1d56d8e0ad2e162bf0013 --` passed
before writing this report. No extra fault catalog or full-suite-per-fault loop.

## Limits and handoff

Offline macOS qualification only; provider HTTP/streams and files are synthetic.
Running product service: not probed/deployed/restarted. Live provider API/model
retrieval: not run. Real generation: not run. Live Gallery artifact retrieval:
not run; retained synthetic retrieval qualification is blocked by F1. Windows:
not run. Owner key/data, live model bodies and production state were not used.
No acceptance, Phase 2 exit or artistic judgment. Memory reviewed; no new durable
operating fact. Publish only this report; local product candidate stays unpushed.
Producer owns the correction handoff and must read this verdict. This is p2-05's
**first rejected delivery**; counts carry across cards/runs. p2-04 remains 0,
p2-02a 1; historical p2-02/p2-03 9/2. The reserved third-rejection stop is unchanged.
