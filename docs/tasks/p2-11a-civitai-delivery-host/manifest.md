# p2-11a delivery

Candidate: **`96a81cea7fce6ccca6db349ab417db977c9ca7f7`**, canonical `main`,
based on `c2c67eefee0056ed9a5375e066f84fe146fde475`. Local, unaccepted candidate;
not pushed. One correction attempt, successful real acquisition. The provider
adds only the exact observed delivery hostname; credential, HTTPS, port, redirect,
file, size, free-space, hash and no-overwrite rules stay in force. Matching topic:
[Civitai downloads](../../civitai.md#downloads).

## Done-when checklist

- [x] **D1 — real MCP initial acquisition.** Job
  `dl_985ec1ff66ce41eab6d70dd8a0e3aa30` completed `download_verified`, registered
  resource **84**, **11,860,808 bytes**, verified SHA-256
  `d375ae7e68e1377305c168b0550a0fda33925421f570f87870fb19278786e9ac`.
  Uninstalled, provider-inspected safe LoRA version 132247. One acquire, one wait;
  no retry, manual download or adoption. [Actual calls and preservation](used.md).
- [x] **D2 — focused offline regression.**
  [test_observed_delivery_redirect_streams_without_cross_origin_credentials](../../../backend/tests/test_civitai_provider.py#L120)
  exercises the real provider and HTTPX request preparation, replacing external
  HTTP only. Exact delivery redirect returns streamed bytes; Authorization is
  absent on the delivery and return hops; cookies/proxy credentials stay absent.
  It failed with `civitai_redirect_blocked` before the fix, then passed (1 passed).
- [ ] **D3 — full Backend/MCP suites pass.** Both final suites ran with
  `--timeout=60`; nine failures in unchanged registration/migration and smoke
  tests prevent this gate. No timeout failures. See below and
  [AID-258](http://127.0.0.1:3100/AID/issues/AID-258).

## Offline verification

Commands from the repository root:

```bash
AI_DRAWING_TEST_ROOT="$TMPDIR/ai-drawing-backend-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60
AI_DRAWING_TEST_ROOT="$TMPDIR/ai-drawing-mcp-tests" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60
```

| Final suite | Result | Duration |
|---|---|---|
| Backend | 2640 passed, 3 failed, 124 skipped | 108.26 s |
| MCP | 713 passed, 6 failed, 4 skipped | 58.15 s |

Failure nodes (unchanged files):

- Backend `test_resource_record_migration.py::test_startup_backfill_whole_old_schema_values_aliases_and_files_preserved`:
  three registration tables beyond the expected download tables.
- Backend `test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph[checkpoint]`
  and `[lora]`: `resource_registration_failed`, with nested async/coroutine warnings.
- MCP `test_intent_boundary.py::test_catalog_registered_success_failure_envelope[None-resource_register]`,
  `[http-resource_register]`, `[connection-resource_register]`: generated invalid
  registration arguments never reach the HTTP boundary.
- MCP `test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[health-health-1-2]`,
  `[admitted-wait-wait_for_job-4-3]`, `[uncertain-submit-generate-3-3]`:
  call-count assertions differ after additional smoke-driver calls.

Environment setup installed `pytest-timeout==2.4.0` in both existing venvs and
the declared MCP dependency in the Backend venv. The initial Backend invocation
stopped during collection because `mcp` was missing; the completed Backend suite
above followed that setup. No full suite was rerun to hide a failing result.

## Limits and next action

No passing before-change full-suite result was established in this run; unchanged
failure files establish scope, not a certified baseline comparison. No failing
test was skipped, removed or repaired here. Existing deprecation/collection
warnings and the registration coroutine warnings remain. No frontend, generation
or artifact retrieval claim is made.

The full-suite gate remains blocked on unassigned triage card
[AID-258](http://127.0.0.1:3100/AID/issues/AID-258). Producer must assign a bounded
follow-up or obtain an owner-approved gate adjustment. Assigning that child back
to Producer was rejected as a delegation cycle; the unassigned card follows the
control plane's allowed route. Existing independent checklist QA is
[AID-257](http://127.0.0.1:3100/AID/issues/AID-257). No kickoff, refactor, local
registration change or p2-11b entrypoint change was made. No alternative fix was
attempted or abandoned.
