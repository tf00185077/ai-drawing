# p2-11a · Repair the inherited suite gate

**Proposed; CTY approval required before implementation.** Decision:
[AID-260](http://127.0.0.1:3100/AID/issues/AID-260#document-plan).
Gate coordination remains [AID-259](http://127.0.0.1:3100/AID/issues/AID-259).

## Purpose and outcome

Restore the unchanged full Backend/MCP gate needed to judge the p2-11a redirect
candidate. Repair only the nine failures reproduced by
[triage](../p2-11a-suite-gate-triage/manifest.md); p2-09 remains frozen and unaccepted.

## Scope and inputs

- Reconcile the migration's exact table set with the three existing registration
  tables; preserve legacy values, aliases, files, idempotence and no-network checks.
- Run registration test workers across the production thread boundary. Supply
  valid registered-MCP enum/absolute-path arguments and strict snapshot/error
  fixtures; preserve pre-HTTP validation. No registration product-design work.
- Diagnose and fix smoke CLI cancellation across context unwind: after SIGINT,
  preserve the sent call and interrupted/zero-streak evidence, and stop audit and
  recovery traffic. Update the matching smoke documentation if behavior changes.
- Inputs: pre-fix `c2c67eefee0056ed9a5375e066f84fe146fde475`, redirect candidate
  `96a81cea7fce6ccca6db349ab417db977c9ca7f7`, triage `321d920c`. Work on canonical
  `main`, preserve concurrent edits and runtime-owned files; no worktrees.
- Exclude gate waiver, test skips/deletions, weaker assertions, raising smoke call
  totals to hide audit traffic, schema/product expansion, p2-09 acceptance,
  unrelated fixes, runtime operations, data/history changes and another download.
  The existing [verified acquisition](../p2-11a-civitai-delivery-host/manifest.md)
  remains the real-run evidence; this repair is an offline package.
- Open decision: CTY must authorize this bounded exception to the frozen-fixture
  and redirect-card scope. Approval does not resume p2-09 or accept either package.
  Read [Phase 2 rules](../../roadmap/ROADMAP.md), [verification](../../decisions/verification.md),
  [validation boundary](../../memory/registered-mcp-validation-boundary.md) and
  [startup schema](../../memory/backend-startup-additive-schema.md).

## Done when

- [ ] The migration and both registration graph nodes below pass with all their
  feature assertions retained. Check: focused offline tests. Evidence: manifest.
- [ ] All three registered-MCP envelope nodes pass using valid registration
  fixtures and the existing strict success/error contract. Check: focused offline
  tests; invalid inputs still fail before HTTP. Evidence: manifest and diff.
- [ ] All three interruption nodes pass, including the existing assertions that
  forbid post-SIGINT audit sessions, audit calls and recovery. Check: subprocess
  SIGINT tests; retain sent-call, admission and interrupted-summary assertions.
  Evidence: root-cause explanation and focused results; no count-only correction.
- [ ] Full Backend and MCP suites pass once on the final exact candidate, in
  separate isolated roots below `TMPDIR`, with `--timeout=60`. Evidence: SHA,
  commands, counts and limits in `manifest.md`; independent checklist-only QA at
  that SHA in `review.md`. No new full-suite failure is waived.

## Exact failure nodes

```text
backend/tests/test_resource_record_migration.py::test_startup_backfill_whole_old_schema_values_aliases_and_files_preserved
backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph[checkpoint]
backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph[lora]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[None-resource_register]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[http-resource_register]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[connection-resource_register]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[health-health-1-2]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[admitted-wait-wait_for_job-4-3]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[uncertain-submit-generate-3-3]
```

## Delivery and limits

One working day, about 300 changed non-test lines; no kickoff, Done-when-only QA.
One test per changed behavior, reusing these feature tests where sufficient.
Stop for CTY after two unsuccessful fixes of the same blocker; carry counts
across cards. Coding delivers its exact SHA and small `manifest.md`; QA owns a
separate card blocked by Coding and delivers `review.md`. Producer records their
native IDs for the original executor and retains its existing redirect QA card.
Do not publish the unaccepted redirect or repair candidate. Report offline tests
separately from running service, generation and artifact retrieval.
