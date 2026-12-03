# p2-05 Civitai discovery — Coding correction 1

2026-12-03 · [Coding AID-236](/AID/issues/AID-236) →
[independent QA AID-237](/AID/issues/AID-237). Candidate for review, not acceptance.
The approved task/D1–D4 and kickoff CLEAR are unchanged. **1 rejected delivery**
remains across all cards/runs; this correction does not reset that history.

## Source and changes

Starting canonical local `main`: `c5707014f645dfbe1bbd4dc7cec43ed21092869c`.
It retains rejected feature candidate `d50fc13ac686134916b1d56d8e0ad2e162bf0013`
and the reconciled documents published at `c9e0f940bfe6f47dcc17ec3ab8335314a651397b`.
Corrected product/topic source commit: **`ce186aa1e2a7087fb0d884a6362c7776996ef746`**.
The final candidate is this manifest's containing commit; its immutable full SHA
is delivered on AID-236. Resolve with
`git log -1 --format=%H -- docs/tasks/p2-05-civitai-discovery/manifest.md`.
The subsequent manifest commit changes no product bytes.

Correction paths relative to the released starting SHA:

- `scripts/mcp_smoke_mac.py`: independently expected discovery count 31 → 33.
- `docs/mcp.md`: document the retained SDK initialization contract.
- `docs/tasks/p2-05-civitai-discovery/manifest.md`: this bounded delivery record.

All 33 intents and their risks, required names, Gallery discovery/content checks,
envelopes, exact eight-call flow, lineage, recovery and interruption checks remain.
No tests were changed or newly skipped. Existing retained feature tests cover F1
without an additional duplicate regression. The discovery implementation is unchanged.
Canonical `main` remains local/unaccepted and unpushed; refs/WIP are preserved.
No worktree, reset, deployment or management/shared/role/skill/config edit.

## Done-when matrix

| Item | Check / level | Tests | Layer and boundary |
|---|---|---|---|
| D1 | test / P1 | `backend/tests/test_civitai_discovery.py`: selectors/cursor/metrics, safety/opt-in, bounds and missing ratings | Actual registered MCP → real HTTP adapter → Backend routes → shared provider transport; synthetic external metadata HTTP. |
| D2 | test / P1 | Same module: exact identity/source through retained acquire resolver, files, recommendations/license and unsupported/unknown data | Real routes/shared parsers; synthetic metadata, no model body. |
| D3 | test / P1 | Same module: failures/deadline, held-key rotation, received locators/auth and redirects | Real transport with synthetic HTTP/streams, configured synthetic key and clock; public responses/captured logs checked. |
| D4 | test / P2 | Same module; `test_tool_catalog.py`, retained smoke/interruption; active acquire/status/wait guards | 33 names/risks retained; no discovery SQL/body/file mutation. Real CLI/SDK/stdio smoke uses disposable HTTP/storage fixtures and PNG content, including new-session retrieval. |

## Correction verification

Python 3.11.15; disposable run venv matches first QA: FastAPI 0.133.1,
Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0,
pytest 9.2.0, pytest-asyncio 1.5.0, pytest-timeout 2.4.0.
No dependency/config files or canonical venvs changed.

`REPO` is the canonical checkout; `S` is `PAPERCLIP_RUN_SCRATCH_DIR`; `PY` is
`$S/venv/bin/python`. All test state/raw output/helpers are below explicit TMPDIR.
The run-owned `q.py` adds repository/backend/MCP/Discord source roots, calls
`test_support.activate()` before collection, changes to empty scratch CWD and
passes these flags to pytest plus the selectors:

```text
-c "$REPO/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout --timeout=60
-p no:cacheprovider --basetemp "$AI_DRAWING_TEST_ROOT/pytest"
-o "log_file=$AI_DRAWING_TEST_ROOT/pytest.log"
-o asyncio_default_fixture_loop_scope=function -q --tb=short
```

Commands below use this shell function; the scratch venv `.pth` also adds those
four absolute source roots for fixture children. Existing offline child runner
and production-state/config guards are unchanged. Local synthetic fixture HTTP
servers run under the same direct pytest setup used in first QA, not a deployed
product service.

```bash
export REPO S PY TMPDIR="$S" MCP_TEST_PYTHON="$PY" BACKEND_TEST_PYTHON="$PY"
export PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 PYTHONDONTWRITEBYTECODE=1
q() { label="$1"; shift; AI_DRAWING_TEST_ROOT="$S/$label-state" "$PY" -B "$S/q.py" "$@"; }
q red "$REPO/mcp-server/tests/test_smoke_driver.py::test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip"
q affected "$REPO/mcp-server/tests/test_smoke_driver.py" "$REPO/mcp-server/tests/test_smoke_interruption.py" "$REPO/mcp-server/tests/test_tool_catalog.py" "$REPO/backend/tests/test_civitai_discovery.py"
q registry --registry
```

- Before correction: **1 failed**, 2.87 s, exit 1. The selector encounters missing
  `calls.jsonl` because initialization fails before its first call; child summary
  explicitly records `Disqualified('unexpected MCP discovery')`.
- Corrected affected checks: **111 passed / 0 skipped / 0 failed**, 57.42 s, exit 0
  (17 smoke + 3 interruption + 14 catalog + 77 discovery cases).
- Active REGISTRY: **991 passed / 1 skipped / 0 failed**, 84.77 s, exit 0.
  One invocation over **34** distinct existing executable `.py` paths from the
  active guarding-test column, identified by AST `test_` functions. Historical
  fault injectors/packagers are not run; directory-wide meanings reuse the
  attributed first qualification below. REGISTRY remains 56 active / 40 superseded;
  Coding does not regenerate or certify it.

Counts overlap and are not added. The REGISTRY skip is inherited. Dependency
warnings concern the Starlette portal alias, Pydantic class-based Settings and
the deprecated HTTP 422 constant in retained ledger fixtures. No new fault catalog
or full Backend/MCP/frontend/build loop. QA owns independent F1 sensitivity/review 2.

## Attributed prior qualification and limits

First QA on **rejected `d50fc13ac686134916b1d56d8e0ad2e162bf0013`**:
Backend **2440 passed / 124 skipped**; MCP **658 passed / 4 skipped / 20 failed**;
frontend **226 passed / 1 skipped**, build exit 0; active REGISTRY **971 passed /
1 skipped / 20 failed** (same F1); independent guarded discovery **5 passed**;
restored discovery/catalog **91 passed**. These overlap and are not correction
PASS or published-main qualification. Original Coding focused result was 330
passed on that rejected source. See the complete [first FAIL](review-round-1.md)
and [correction handoff](implementation-handoff.md).

Correction deviations/abandoned approaches: none. Only the authorized stale
runtime discovery expectation changed; no unrelated feature/refactor or weakening.
Memory reviewed; the existing discovery-runtime-consumer topic already records
this durable dependency, so no new memory entry is needed.

Offline macOS/synthetic metadata, HTTP/storage, PNG and disposable SQLite only.
Running product service: not probed/deployed/restarted. Real generation: none.
Artifact retrieval: retained synthetic Gallery content roundtrip verified; no live
model/Gallery retrieval. Live provider and Windows: not run. Owner key and
production state: not used. No Phase 2 exit or artistic acceptance.
