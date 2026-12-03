# p2-06 registered resource reads/reuse — Coding delivery

2026-12-03 · [Coding AID-239](/AID/issues/AID-239) →
[independent QA AID-240](/AID/issues/AID-240). Delivered for review, not accepted.
Task, D1–D4, kickoff CLEAR, ROADMAP and REGISTRY are unchanged.

## Source and changed paths

Starting clean canonical `main`: **`6640f76ec0a5988c3eecb13290a19ddf1ecb246d`**,
containing cleared source/report `6e4ec56014a06da8cd117bd5021aeed3feff06e8`.
Product/tests/topic commit: **`f22dafcb1fbdde44dceec18c16f189851d2b4cc7`**.
Final full candidate is this manifest's containing commit, reported in full on
[AID-239](/AID/issues/AID-239). Resolve it locally with
`git log -1 --format=%H -- docs/tasks/p2-06-mcp-resource-records/manifest.md`.
The containing commit adds only this manifest; product bytes are unchanged.

- `mcp-server/mcp_server/tools/resource_records.py`: thin validated list/detail GET adapter.
- `mcp-server/mcp_server/tool_catalog.py`: exactly one new read intent.
- `backend/tests/test_mcp_resource_records.py`: registered route/SQLite projection, isolation, errors and explicit reuse proof.
- `backend/tests/test_civitai_discovery.py`, `mcp-server/tests/test_tool_catalog.py`,
  `mcp-server/tests/test_wait_for_job.py`: authorized independent 34-tool expectations;
  every old name/risk and all other assertions retained.
- `scripts/mcp_smoke_mac.py`: only independent count 33 → 34; required names,
  content/envelope/eight-call/lineage/recovery/interruption guards retained.
- `docs/mcp.md`, `docs/resource-records.md`: catalog versus availability, selectors,
  truthful retained evidence and explicit acquire/wait reuse.
- `docs/tasks/p2-06-mcp-resource-records/manifest.md`: this delivery record.

No Backend product/API/schema/projection change, new registry, generation binding,
linked worktree, configuration, management or owner-library change. Local commits
only; no product push or acceptance claim.

## Done-when matrix

All abbreviated test names below are in `backend/tests/test_mcp_resource_records.py`.

| Item | Check / level | Tests | Layer and real/mocked boundaries |
|---|---|---|---|
| D1 | test / P1 | `test_registered_list_detail_projection_and_page_parity`, `test_registered_exact_filters_count_before_paging`, `test_registered_hash_and_maximum_text_forwarding` | Registered MCP → real HTTP adapter → real Backend GET routes → isolated SQLite and public projection. Exact IDs/order/count/page/filter forwarding; installed/stale/missing/malformed/unsupported/legacy rows. HTTP runs in-process. |
| D2 | test / P1 | `test_registered_read_acquire_wait_reuses_same_verified_resource`, `test_explicit_acquire_refuses_changed_bytes_after_read` | Registered read → registered acquire with returned source → registered DB-backed wait; real resolver/helpers, SQLite and local bytes. Same ID, verified job SHA/size, no duplicate row or provider body. Only external metadata HTTP/thread scheduling substituted; changed bytes are refused. |
| D3 | test / P1 | `test_reads_do_not_write_hash_scan_acquire_or_leak_held_values`, `test_registered_invalid_selectors_fail_before_http`, `test_missing_id_and_backend_failures_are_errors` | Real route/SQL/file/transport boundaries; SQL writes, model-body opens, scans and acquisition denied. State/files unchanged. Actual synthetic configured key/encoded key, signed locator, internal notes/auth/cookie fixture fields absent from outputs/errors/logs. Fixed HTTP/connection failures injected at transport. |
| D4 | test / P2 | Catalog, wait/download-wait, retained Civitai discovery/tools and SDK smoke/interruption tests below | Actual 34-tool registration, independent names/risks, real CLI/SDK/stdio clients and synthetic loopback Backend/Gallery PNG fixtures. Old no-argument availability and all retained SDK guards exercised. |

## Verification

Disposable run venv: Python 3.11.15, MCP 1.30.0, HTTPX 0.29.0,
SQLAlchemy 2.1.9, FastAPI 0.133.1, Starlette 1.0.1, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0. Canonical venvs/dependencies unchanged.

`S=PAPERCLIP_RUN_SCRATCH_DIR`, `REPO` is the canonical checkout. Actual private
`$S/run-check.py` launches an allowlisted child environment with `TMPDIR=$S`, a
separate `AI_DRAWING_TEST_ROOT=$S/<label>-state`, disabled plugin autoload and
bytecode, and `MCP_TEST_PYTHON`/`BACKEND_TEST_PYTHON` pointing to the scratch venv.
The default launch is:

```text
$S/venv/bin/python -I -S -B $REPO/tools/offline_pytest.py --script $S/check.py $REPO <absolute selectors>
```

`check.py` calls unchanged `test_support.activate()` before collection, switches
to empty scratch CWD and calls pytest with explicit repo `pytest.ini`,
`-p pytest_asyncio.plugin -p pytest_timeout --timeout=60 -p no:cacheprovider`,
scratch basetemp/log, `asyncio_default_fixture_loop_scope=function`, `-q --tb=short`.
SDK labels instead use direct `$S/venv/bin/python -B $S/check.py` with the same
allowlisted environment and activation: retained subprocess tests require real
loopback sockets/processes. A scratch-venv `.pth` supplies repo/backend/MCP/Discord
source roots for those fixture children. No offline guard file was changed.

Actual final invocations from `REPO`:

```bash
python3 "$S/run-check.py" delivery-focused \
  backend/tests/test_mcp_resource_records.py \
  backend/tests/test_resource_record_reads.py \
  backend/tests/test_resource_record_allowlist.py \
  backend/tests/test_resource_record_held_secrets.py \
  backend/tests/test_civitai_discovery.py \
  backend/tests/test_durable_download_jobs.py \
  mcp-server/tests/test_tool_catalog.py \
  mcp-server/tests/test_wait_for_job.py \
  mcp-server/tests/test_download_wait.py \
  mcp-server/tests/test_civitai_tools.py
python3 "$S/run-check.py" sdk-affected \
  mcp-server/tests/test_smoke_driver.py mcp-server/tests/test_smoke_interruption.py
```

- Final focused: **316 passed / 0 skipped / 0 failed**, 6.43 s, exit 0.
- Retained SDK smoke/interruption: **20 passed / 0 skipped / 0 failed**,
  56.45 s, exit 0; actual synthetic PNG bytes/new-session retrieval and POSIX interrupts.
- Restored new-feature subset: **62 passed / 0 skipped**, 1.37 s; overlaps focused.
- Red checks: new tool absent → 61 failures; independent catalog 33/34 mismatch
  → 1 failure; unchanged SDK expectation → 1 failure before calls, with
  `Disqualified('unexpected MCP discovery')`. All resolved without weaker guards.
- Required P1 sensitivity: omit forwarded filters → 9 failures; bypass existing
  byte digest → changed-byte refusal fails; bypass mixed-selector rejection →
  mixed detail/paging fails. Each smallest change was restored byte-for-byte;
  final focused invocation above passed after restoration. Private helpers/logs
  stay in run scratch; no committed fault catalog.
- `git diff --check`: exit 0. Backend product, task/CLEAR, ROADMAP and REGISTRY
  compare unchanged against starting main. Existing deprecation warnings only
  (Starlette portal alias/Pydantic Settings). Offline guard denied Python's
  system-version plist fallback read; tests passed and no boundary was relaxed.

## Limits and handoff

No full suites, frontend build or REGISTRY invocation: independent delivery QA
owns final-candidate qualification. No pre-existing affected-test failure remains;
no new skips. No material task deviation or abandoned implementation approach.
One exploratory assertion about refreshing stale resource fingerprints was
outside the required valid-installed reuse proof: retained acquire verifies local
bytes/job results but does not refresh that fingerprint. This behavior is unchanged
and documented; stale reads remain null, never fabricated verification.

Running product service: not deployed/probed. Real generation: none. Retrieval:
local synthetic fixture/PNG bytes only, no live model/provider/Gallery retrieval.
Windows: not run. No owner credential or production state used. Reads do not
establish downloadability, compatibility or readiness; reuse requires explicit acquire.

p2-06 retains **0 rejected deliveries**; p2-05 **1**, p2-04 **0**, p2-02a **1**,
historical p2-02/p2-03 **9/2**. Counts and the third-rejection CTY stop persist;
further same-class findings after rejection two return AMBIGUITY to Producer.
No Phase 2 exit or artistic acceptance is claimed.
