# p2-05 Civitai discovery — Coding delivery

2026-12-03 · [Coding AID-234](/AID/issues/AID-234) →
[independent QA AID-235](/AID/issues/AID-235). Candidate for review, not acceptance.

## Source and changes

Base: `1a03d79e3afab84db7ca6a01d28574f536d7d906`, clean canonical local `main`.
Candidate identity is this manifest's containing commit, delivered as an immutable
full SHA on AID-234. Resolve it with
`git log -1 --format=%H -- docs/tasks/p2-05-civitai-discovery/manifest.md`.
The current source contract supersedes historical worktree instructions. Producer
linkage commits, old refs and WIP are preserved. Product changes are not pushed.

Adds two catalog-registered read tools and typed metadata routes, reusing the
existing provider deadline/auth transport and resource allowlist, family, size,
recommendation and license parsers. Discovery narrows redirects to public metadata
paths, verifies exact version/parent identity, keeps aggregate/version safety
separate, and never enters acquisition or persistence. Top-level recommendations
belong to the version; each file retains its own parsed recommendation provenance.
Exact fields, finite collection limits, safety and errors are in the
[resource topic](../../resource-records.md#civitai-discovery-metadata).

Changed paths:

- `backend/app/api/civitai_discovery.py`
- `backend/app/schemas/civitai_discovery.py`
- `backend/app/services/civitai_discovery.py`
- `backend/app/main.py`
- `backend/tests/test_civitai_discovery.py`
- `mcp-server/mcp_server/tool_catalog.py`
- `mcp-server/mcp_server/tools/civitai.py`
- `mcp-server/tests/test_tool_catalog.py`
- `mcp-server/tests/test_wait_for_job.py`
- `docs/mcp.md`
- `docs/resource-records.md`
- `docs/tasks/p2-05-civitai-discovery/manifest.md`

## Done-when matrix

| Item | Check / level | Tests | Layer and boundary |
|---|---|---|---|
| D1 | test / P1 | `backend/tests/test_civitai_discovery.py`: registered selectors/cursor/metrics, safe/mature/unknown masks, empty filtered page, bounds/trim/cursor preservation | Actual FastMCP registration → real HTTP adapter → Backend routes → shared provider transport; only external provider HTTP is synthetic. Request filters/cursors and nullable actual ratings asserted. Aggregate mature bits preserve safe versions. |
| D2 | test / P1 | Same module: exact identity/source through retained acquire resolver, public files, version/file recommendations, unknown metadata, unsupported family, moderation/default safety | Real routes and accepted parsers with synthetic metadata; canonical URL resolves the same exact version/model without opening a model body. Conflicting file recommendations do not override version metadata. |
| D3 | test / P1 | Same module: provider statuses, malformed/deep JSON, network/slow stream, shared enrichment deadline, held key/rotation/locators/auth logs, restricted/allowed redirects; retained provider/held-secret tests | Real provider HTTP clients with MockTransport/streams. Actual configured synthetic file key, received signed locators and auth/cookie values; captured logs and public responses. Slow streaming uses a shortened test deadline; two enrichment reads share the real operation's 20-second accounting with a synthetic clock. |
| D4 | test / P2 | Same module: registered read-only behavior and fixture SQL/body/file counters; `test_tool_catalog.py`, `test_civitai_tools.py`, `test_wait_for_job.py`, `test_download_wait.py`; retained Backend acquire/job tests | 33 registered intents, every prior name/risk retained. Discovery fixtures assert no SQL statements or output writes; generation/acquisition/job transaction entry points denied. Provider boundary rejects model-body GETs. Retained real Backend acquisition/status/wait integration remains covered. |

## Verification

Final focused invocation: **330 passed, 0 failed, 0 skipped**, **6.94 s**.
Includes 77 discovery cases and relevant retained provider, public metadata,
acquisition, durable job, deadline, registration and wait contracts. No full-suite
qualification or REGISTRY invocation is claimed; independent QA owns those on
the exact delivered candidate. Two inherited dependency deprecations concern
Starlette's portal alias and Pydantic class-based Settings configuration.

Python 3.11.15; disposable run venv: FastAPI 0.133.1, Starlette 1.0.1,
SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0. No dependency/config file changed.

Exact command (`REPO` is the canonical checkout, `S` is run scratch, `PY` its
prepared venv interpreter):

```bash
TMPDIR="$S" AI_DRAWING_TEST_ROOT="$S/final-focused-state" \
PYTHONDONTWRITEBYTECODE=1 PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 \
"$PY" -I -S -B tools/offline_pytest.py --script "$S/run_checks.py" \
  "$REPO"/backend/tests/test_{civitai_discovery,civitai_provider,resource_record_allowlist,resource_record_held_secrets,civitai_resource_resolution,durable_download_jobs,download_mcp_integration,civitai_admission_deadline}.py \
  "$REPO"/mcp-server/tests/test_{tool_catalog,civitai_tools,wait_for_job,download_wait}.py --tb=short
```

The run-owned `run_checks.py` changes CWD to empty scratch **before** pytest/MCP
collection, then calls pytest with the following arguments plus the test paths:

```python
['-c', str(REPO/'pytest.ini'), '-p', 'pytest_asyncio.plugin', '-p', 'pytest_timeout',
 '--timeout=60', '-o', 'log_file='+str(STATE/'pytest.log'),
 '-o', 'asyncio_default_fixture_loop_scope=function', '-p', 'no:cacheprovider',
 '--basetemp', str(STATE/'pytest'), '-q']
```

`STATE` is the dedicated `AI_DRAWING_TEST_ROOT`, below explicit `TMPDIR`.
The unchanged offline runner denies network and production-state/config access.
Initial helper setup failed because pytest's default log target was outside the
write boundary; setting only the helper's scratch log path resolved it. Empty CWD
also avoids the upstream SDK dotenv lookup. No guard was weakened.

The new feature tests were first red against missing tools/routes. Additional
red/green cases covered trimmed selectors, typed OpenAPI inputs, per-file
recommendations, held-key rotation, opaque cursors, redirect/body isolation,
truthful size diagnostics and deep malformed JSON. D1–D3 each had one deliberate
small production break: allow a mature summary by default, change the canonical
version selector, and omit the held credential snapshot after file rotation.
Each selected test failed; each original was restored before the final 330-pass
run. No extra fault catalog or raw output is committed.

## Deviations and limits

No task/Done-when/kickoff/ROADMAP/REGISTRY changes. Authorized total-31 assertions
now expect 33, adding only the two read names to the independent risk policy;
all other existing test expectations are unchanged. No broad baseline was run;
no retained failure was observed in focused checks. An initial first-file
top-level recommendation projection was discarded to avoid choosing an acquire
file during inspection. No parser/provider rewrite or new credential recognizer.

Collections: one provider page, at most 100 models, first 10 versions/model,
first 20 files/version, at most 32 triggers, seven recommendation keys, four
license keys/five distinct permission values and 64 fixed diagnostics. Filtering
can produce an empty page or omit versions beyond these limits. Missing provider
data remains unknown; file sizes are never rounded and thumbs never imply ratings.

Offline: synthetic metadata HTTP/streams and disposable SQLite/test roots only;
public provider documentation was read, but no live provider API was qualified.
Running product service: not probed/deployed/restarted. Real generation: not run.
Artifact retrieval: synthetic metadata only; no live model or Gallery retrieval.
Windows: not run. Owner key and production state: not used. Phase 2 exit and
artistic acceptance remain separate. p2-05 retains **0 rejected deliveries**.
