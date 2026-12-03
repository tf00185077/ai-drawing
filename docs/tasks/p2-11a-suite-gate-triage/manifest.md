# p2-11a suite-gate diagnosis

Diagnosis only; no repair, test change, skip, gate adjustment or publication.
[Task](task.md) · [Coding evidence](http://127.0.0.1:3100/AID/issues/AID-258#comment-4d6fee22-d0d1-487a-81dd-e148c5560510)
· [Producer resolution](http://127.0.0.1:3100/AID/issues/AID-259).

## Diagnostic checklist

- [x] **D1 — focused baseline/candidate comparison.** All nine failure nodes
  reproduce at pre-fix `c2c67eefee0056ed9a5375e066f84fe146fde475` and at candidate
  `96a81cea7fce6ccca6db349ab417db977c9ca7f7` plus evidence-only
  `3a51db88049e3343ff5a993d4bec77f7ef5f12a6`. Commands and results follow.
- [x] **D2 — classification and scoped disposition.** The four groups below
  contain feature assertions; none is classified as a test without a feature.
  No proposed repair has been implemented.
- [x] **D3 — deliver diagnosis for Producer.** This manifest and the Coding-card
  report hand off the unresolved gate to AID-259. Closing the diagnostic card
  releases its native prerequisite; the executor remains blocked on Producer,
  with existing AID-257 checklist QA downstream.

## Comparison and findings

The baseline was a private `git archive` source export under
`PAPERCLIP_RUN_SCRATCH_DIR`, with private Git metadata for the smoke driver's
tracked-file fingerprints. Its detached HEAD was the exact pre-fix SHA and its
tracked diff was empty. Existing canonical Python environments executed the
exported source. No linked worktree, canonical checkout/reset, runtime operation
or model acquisition was used. Separate isolated test roots and `--timeout=60`
were used throughout.

| Failure group | Baseline | Candidate | Classification and minimum proposed disposition |
|---|---|---|---|
| Migration table set (1) | Same three unexpected registration tables | Same failure at line 58 | Outdated assertion relative to the loaded p2-09 schema. Reconcile the exact additive table set while preserving legacy values, files, idempotence and no-network checks. Producer must resolve the frozen p2-09 boundary before authorizing it. |
| Registration graph, checkpoint/LoRA (2) | Both fail at line 88 with `resource_registration_failed`, with nested coroutine warnings | Same failures and warnings | Fixture execution mismatch. The async test invokes the queued synchronous worker inline; a candidate diagnostic captured `Runner.run() cannot be called from a running event loop`, including cleanup. Production scheduling starts a thread. Execute the fixture worker through its proper thread boundary; this does not certify or authorize completion of frozen registration functionality. |
| Registered MCP envelope (3) | No HTTP request reaches the fixture | Same failure at line 94 | Outdated fixture. Generic arguments use `resource_type='fixture'` and a relative `local_path`, so the strict guard rejects them. Supply valid registration arguments and contract-specific snapshot/error fixtures; preserve pre-HTTP validation. This is also tied to frozen p2-09. |
| Smoke interruption (3) | Call totals 11/14/13, expected 9/12/11 | Same totals and failure at line 129 | Observed product defect in the smoke CLI's interruption flow. A retained candidate health replay contains two post-SIGINT audit `gallery_get` calls in a new `persistence-audit` SDK session. The summary reports interrupted/zero streak and `persistence_audit=passed`. Later feature assertions forbid that traffic and session. Preserve those assertions; investigate cancellation across context unwind and ensure interruption stops audit as well as recovery. Raising expected totals would hide the defect. |

Baseline Backend: **3 failed**, 5 warnings, 1.62 s. Candidate Backend: **3 failed**,
5 warnings, 1.79 s. Baseline MCP: **6 failed**, 7.89 s. Candidate MCP: **6 failed,
102 passed**, 7.96 s; the extra passes are other entries in the same parametrized
envelope test. Baseline MCP selected only the three registration envelope nodes
and three signal nodes. All nine corresponding failures match without requiring
full-suite ordering. No per-test timeout occurred.

Candidate diagnostics additionally captured the nested Runner exception and the
health replay's eight first-attempt calls, interrupted ninth call, then two audit
calls. The precise cancellation-unwind mechanism is not yet established. No
blanket registration-correctness claim or passing baseline full suite is made.

## Commands

From canonical main, the candidate comparison used:

```bash
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/backend-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini --timeout=60 -q --tb=short backend/tests/test_resource_record_migration.py::test_startup_backfill_whole_old_schema_values_aliases_and_files_preserved backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/mcp-tests" mcp-server/.venv/bin/python -m pytest -c pytest.ini --timeout=60 -q --tb=short mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call
```

With `CANONICAL` set to the canonical repository and working directory set to the
private pre-fix export, the baseline comparison used:

```bash
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/baseline-backend-tests" MCP_TEST_PYTHON="$CANONICAL/mcp-server/.venv/bin/python" "$CANONICAL/backend/.venv/bin/python" -m pytest -c pytest.ini --timeout=60 --basetemp "$PAPERCLIP_RUN_SCRATCH_DIR/baseline-backend-pytest" -q --tb=short backend/tests/test_resource_record_migration.py::test_startup_backfill_whole_old_schema_values_aliases_and_files_preserved backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/baseline-mcp-tests" "$CANONICAL/mcp-server/.venv/bin/python" -m pytest -c pytest.ini --timeout=60 --basetemp "$PAPERCLIP_RUN_SCRATCH_DIR/baseline-mcp-pytest" -q --tb=short 'mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[None-resource_register]' 'mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[http-resource_register]' 'mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[connection-resource_register]' mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call
```

Canonical main advanced during diagnosis to Producer's documentation-only
`a95daf1b7085508eebcceae64de0393bbcc69869`. The candidate tests ran before that
advance. The later documentation changes do not change the tested source.

## Recommendation and limits

Producer should present one bounded gate-resolution package: necessary
registration fixture/schema reconciliation and the actual interruption-stop
repair, with feature assertions retained and independent review. Because this
crosses frozen p2-09 and the redirect task's unrelated-fix exclusion, obtain the
required owner boundary decision before implementation. An alternative explicit
gate adjustment also requires owner approval; this diagnosis grants neither.

The observed failures predate the redirect change, but D3 of the original
redirect task still requires passing final full suites or an explicit authorized
adjustment. The original manifest's real acquisition remains valid evidence;
do not repeat it. AID-259 is the authoritative Producer continuation. AID-260 was
created concurrently as a duplicate evidence courier and should be consolidated
by Producer; it adds no implementation authorization or gate.

Verification here is offline only. No full-suite rerun, running-service check,
real generation, acquisition or artifact retrieval was performed. No unrelated
tracked files, runtime locks, models, datasets, outputs or Gallery records were
changed. No fix was attempted or abandoned.
