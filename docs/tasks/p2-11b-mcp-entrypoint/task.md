# p2-11b · Start MCP directly and verify the configured flow

Phase 2 · [p2-11](../p2-11-fix-blockers/task.md) · no kickoff; checklist-only independent QA.
Coding: [AID-262](http://127.0.0.1:3100/AID/issues/AID-262).
QA: [AID-263](http://127.0.0.1:3100/AID/issues/AID-263), natively after Coding.
Coordinator: [AID-259](http://127.0.0.1:3100/AID/issues/AID-259), natively after QA.

## Task and purpose

Remove the direct-start workaround in p2-10 [manual-fix row 2](../p2-10-real-run-baseline/manual-fixes.md)
and confirm that the existing deployment needs none of rows 1, 3–5 during a fresh
configured MCP flow. CTY's [accepted sequencing decision](../../requests/2026-12-04-p2-11b-sequencing.md)
permits this work while p2-11a acceptance remains held.

## Outcome and scope

An agent starts the configured stdio command directly, uses installed resources,
generates an image and retrieves its bytes through MCP without host repairs.

- Make the smallest change to direct execution of `scripts/run-mcp-server.sh`
  (currently tracked as `100644`); update the matching MCP setup instructions.
- Use the existing Backend/Gallery configuration and installed checkpoint `83`
  and LoRA `82`, confirmed through `resource_records`. Reuse p2-10's fixed sentence
  and bounded generation settings from [used.md](../p2-10-real-run-baseline/used.md).
  Keep the same job ID through bounded waits; check it before any resubmission.
- Work only in the canonical checkout on `main`; preserve unrelated edits and
  all historic records, model files, outputs and Gallery entries.
- Excluded: new downloads (including resource 84), runtime-management features,
  deployment repair, frozen p2-09, the nine deferred suite repairs, weaker tests,
  new skips, refactoring, p2-12 and publication of the unreviewed commits.
- Read first: [runtime source](../../memory/runtime-source-contract-verification.md),
  [media identities](../../memory/gallery-artifact-identity-and-locators.md),
  [MCP](../../mcp.md), [verification](../../decisions/verification.md) and the
  [deferred findings](../p2-11a-suite-gate-triage/manifest.md).

## Done when

- [ ] **D1 — direct startup.** A fresh MCP SDK session executes the configured
  script as the command, initializes, discovers tools and completes `health`.
  No client-side `bash` wrapper, chmod workaround or host repair is needed.
  Check: real stdio session; evidence: command, non-secret configuration and outputs.
- [ ] **D2 — deployed flow.** In that fresh configured session, installed resource
  reads, generation, bounded waits and `gallery_get` return a new image and its
  decoded bytes. No path investigation, service restart, data migration operation,
  outside-MCP product request or workaround occurs between input and retrieval.
  Check: real MCP flow; evidence: actual calls, manual-fix count, resource/job/Gallery
  and separate artifact IDs, byte count/hash, and retrieved image attachment.
- [ ] **D3 — regression and suites.** One focused regression exercises direct
  execution; full Backend and MCP suites pass once on the final candidate, with
  isolated test roots and per-test `--timeout=60`. Check: offline tests; evidence:
  commands, totals and any exact failure nodes. Existing failures remain failures.

## Delivery and limits

Deliver the exact product SHA and `manifest.md` with this checklist and compact
evidence links. Raw logs stay outside Git; committed evidence stays below 2 MB.
Separate offline tests, running-service observations, real generation and retrieval.
This rerun is not p2-15 exit evidence or p2-11a acceptance.

If inherited suites fail, deliver the unaccepted candidate with D3 **NOT MET** for
QA's actual verdict; do not repair the deferred findings or claim a passing gate.
If the agreed real flow cannot proceed, report its exact step/error and smallest
needed scope to Producer. One working day, about 300 non-test lines; stop after
two unsuccessful fixes of the same blocker. Other findings go to the backlog.
