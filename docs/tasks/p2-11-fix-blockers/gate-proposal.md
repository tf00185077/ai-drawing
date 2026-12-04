# Proposed p2-11 acceptance exception

2026-12-04 · **Superseded** by the [no-new-failures rule](../../requests/2026-12-04-test-cut.md); kept as the record of the nine failures.
Producer [AID-259](http://127.0.0.1:3100/AID/issues/AID-259) owned this historical
proposal and is now cancelled. Current checklist confirmation and Producer
disposition belong to [AID-264](http://127.0.0.1:3100/AID/issues/AID-264)
under the [fresh-round request](../../requests/2026-12-04-fresh-phase-2-completion.md).
CTY separately [authorized a WIP main snapshot](../../requests/2026-12-04-publish-current-main-snapshot.md).
Hermes owns that push/readback; it grants no acceptance or gate change.

## Observed result

p2-11a's initial MCP download and focused regression passed. Its product candidate
is `96a81cea7fce6ccca6db349ab417db977c9ca7f7` ([manifest](../p2-11a-civitai-delivery-host/manifest.md)).
p2-11b's candidate `127bc724b8048d7afd60d689563e4ae2593d76e3` starts directly and
completed a configured MCP generation/retrieval with zero host/product fixes.
Independent [QA](../p2-11b-mcp-entrypoint/review.md), committed at
`c97115dded56b81725e7ff87d64e02cc16a068b6`, confirms D1/D2 MET and returns
**FAIL: D3 NOT MET**. Job `4af6c8af-c322-43bc-96f9-f74cc111269e` produced Gallery
`4465` / artifact `3880`; fixed-input PNG bytes match the earlier baseline, so no
claim is made that every ComfyUI node recomputed. This is not Phase 2 exit evidence.

Both candidates' final full suites fail at the same nine nodes. Bounded
[pre-fix comparison](../p2-11a-suite-gate-triage/manifest.md) reproduces all nine;
no passing full-suite baseline is certified. For p2-11b: Backend **2640 passed,
3 failed, 124 skipped**; MCP **714 passed, 6 failed, 4 skipped**. Both exit 1;
isolated roots and `--timeout=60`, no timeout. QA inspected these exact logs and
independently passed the direct-start regression and same-job MCP readback.

CTY's [repair deferral](../../requests/2026-12-03-defer-unplanned-repairs.md)
remains applied. The real flows establish no whole-workflow blocker requiring
that rejected package. The SIGINT audit traffic is a real deferred defect, not
a stale-count-only finding. The [sequencing acceptance](../../requests/2026-12-04-p2-11b-sequencing.md)
allowed b to run; it did not adjust either suite gate.

## Decision requested

**Recommended: approve an acceptance exception for only these two exact p2-11
candidates and the nine named nodes below.** Replace their full-suite-pass
requirement with: the focused regression and real behavior pass; final full
Backend/MCP suites were executed and retain only the enumerated inherited
failures, with no additional failure or timeout; independent checklist QA
applies this explicit exception. Tests remain unchanged and the suite results
remain failed. This is a gate adjustment, not a claim that the suites passed.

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

Reason: preserve CTY's decision to defer unplanned repairs while allowing the
already-demonstrated fixes to complete independent acceptance. Risk accepted by
this choice: the full suites remain red and the known interruption defect stays
unfixed. This exception covers no later product change, task or phase-exit gate.

**Alternative: reject this exception and keep p2-11 product acceptance held.**
The nine repairs remain deferred. Give the desired alternative gate disposition;
rejection does not authorize repairs or p2-12. No duplicate repair vote is sought.
The separately authorized WIP snapshot does not depend on this answer.

## Execution after the decision

- Until acceptance, retain original task checklists and QA's FAIL; start no repair,
  review reassignment, product acceptance or p2-12. AID-256 stays blocked on AID-259;
  original redirect QA AID-257 remains downstream.
- On acceptance, record CTY's exact native decision and its revision, apply only
  this explicit gate adjustment to p2-11a/b, and preserve the failed suite results
  and historical QA verdict. The frozen p2-09 feature remains unaccepted.
- Keep the original redirect chain AID-256 → AID-257. Arrange a separate narrow
  checklist rereview of b's unchanged exact SHA under the approved exception;
  no implementation repair is needed. Neither candidate is accepted merely by
  this confirmation. Both require their own passing independent checklist verdict.
- Record the authorized gate resolution and reviewer paths before closing AID-259.
  AID-253 may continue to p2-12 only after p2-11's required reviews and acceptance.
  Product acceptance follows those reviews. WIP snapshot publication is separately
  authorized and owned by Hermes; it implies neither acceptance nor deployment.
- On rejection or changed direction, revise the plan from CTY's response and
  retain the hold; do not reopen the rejected nine-repair package automatically.

No new skip, weaker assertion, resource-84 acquisition, data deletion, runtime
management or unrelated repair is included. Documentation-only commits after
the candidates do not expand this exception's product scope.
