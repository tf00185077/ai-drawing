# p2-11a · Diagnose the suite gate

Coding [AID-258](http://127.0.0.1:3100/AID/issues/AID-258) →
Producer [AID-259](http://127.0.0.1:3100/AID/issues/AID-259).
No kickoff; diagnosis only, at most half a working day.

## Purpose and outcome

Determine the smallest permitted resolution of the nine full-suite failures
blocking [p2-11a](../p2-11a-civitai-delivery-host/task.md). Its first real MCP
download passed; the suite gate remains unmet and unchanged.

## Inputs

- Pre-fix source: `c2c67eefee0056ed9a5375e066f84fe146fde475`.
- Product candidate: `96a81cea7fce6ccca6db349ab417db977c9ca7f7`;
  evidence: `3a51db88049e3343ff5a993d4bec77f7ef5f12a6`.
- [Delivery checklist and exact failing nodes](../p2-11a-civitai-delivery-host/manifest.md):
  Backend 2640 passed / 3 failed / 124 skipped; MCP 713 passed / 6 failed / 4 skipped.
- [Verification decision](../../decisions/verification.md),
  [Phase 2 rules](../../roadmap/ROADMAP.md) and [AGENTS](../../../AGENTS.md).

## Scope

Compare only the failing migration, registration, MCP intent-boundary and smoke
interruption nodes with pre-fix source. Use private source exports in the run-owned
scratch directory, existing Python environments, isolated test roots and
`--timeout=60`. Preserve canonical main and all WIP/data; no worktrees or reset.
Use the smallest focused reproduction; report order-dependent or unreproduced
failures explicitly. Unchanged files do not prove inherited failures.

Exclude repairs, test skips/deletions, full-suite retry loops, p2-09 completion,
runtime operations, another acquisition, gate adjustments and publishing.

## Done when

- [ ] Each failure group has a baseline/candidate comparison, or an explicit
  unresolved limit, with exact SHAs, commands and observed results.
- [ ] Each group is classified as a product defect, outdated fixture/assertion,
  test without a feature, or unresolved, with a minimal proposed disposition and
  its relationship to the approved scope. No repair or waiver is implemented.
- [ ] A concise report is delivered on the Coding card and it is marked done.
  Producer's native dependency then wakes it to resolve the gate on its own card;
  the executor stays blocked and existing delivery QA stays downstream.

Evidence is the ticked checklist with links, without raw logs or source inventories.
Changing approved scope or the suite gate requires CTY's decision; diagnosis does
not authorize that change.
