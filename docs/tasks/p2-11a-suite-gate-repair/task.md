# p2-11a · Deferred suite issues

**Rejected and deferred; no repair assignment.** CTY rejected the whole package
in [AID-260](http://127.0.0.1:3100/AID/issues/AID-260#interaction-63911eee-324d-4f16-bc3f-e055c4bfa4a4).
The [owner request](../../requests/2026-12-03-defer-unplanned-repairs.md) supersedes
the repair proposal in commit `c4b92934`; that proposal is not an active checklist.

## Disposition

Record the four failure groups (nine exact nodes in the
[triage manifest](../p2-11a-suite-gate-triage/manifest.md)) in the [backlog](../BACKLOG.md):
migration table-set assertion (1), registration worker fixtures (2), registered
MCP input/envelope fixtures (3), and post-SIGINT smoke audit traffic (3).
The smoke finding is a product defect; increasing call counts would conceal it.

The [impact assessment](impact.md) finds no demonstrated whole-workflow blocker
among these nine on current evidence. It does not certify registration correctness
or current live service health. The existing initial MCP acquisition of resource
84 remains valid evidence and must not be repeated.

## Conditional exception

Before scheduling an unplanned repair, identify the exact agreed workflow step
that cannot proceed, show concrete evidence, and define only the smallest necessary
scope. Do not infer approval of all nine from failed suites or this deferral record.
Preserve feature assertions, historical jobs and data; p2-09 stays frozen and
unaccepted. No new skips, weakened validation, repair Coding/QA cards or code
changes are authorized here.

## Acceptance boundary

The p2-11a full-suite gate remains unmet: Backend 3 failed, MCP 6 failed. Keep
[AID-256](http://127.0.0.1:3100/AID/issues/AID-256) and existing delivery QA
[AID-257](http://127.0.0.1:3100/AID/issues/AID-257) blocked through gate coordinator
[AID-259](http://127.0.0.1:3100/AID/issues/AID-259). The revised
[plan revision 2](http://127.0.0.1:3100/AID/issues/AID-260#document-plan) was
[accepted](../../requests/2026-12-04-p2-11b-sequencing.md): already-planned p2-11b
implementation and real MCP verification may proceed while p2-11a acceptance
and publication stay held.
[AID-259](http://127.0.0.1:3100/AID/issues/AID-259) owns that planned handoff. This does not
approve any repair in the rejected package or satisfy D3.
