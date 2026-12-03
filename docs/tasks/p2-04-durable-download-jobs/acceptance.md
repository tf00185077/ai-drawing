# p2-04 acceptance

2026-12-03 · Producer accepts **`d558acfb888ebab29714218cf36d311602d7a79f`**
from [Coding AID-224](/AID/issues/AID-224) after reading the complete independent
[QA AID-225](/AID/issues/AID-225) round-1 **PASS**. Report and generated REGISTRY:
**`db0b01a25aa4f5946f0b91957aea29ce4cc4ffbc`**. Exact source/report integrated and
published on main at **`da135d9aa61c8be472ef211119dd6d262f0f1009`**.
Coordination: [Producer AID-217](/AID/issues/AID-217).

## Accepted behavior

The complete revised task, including the retained partial implementation, is now
accepted against D1–D5. Acquire commits a durable `dl_` job before background work,
returns resource IDs, replays matching keyed/active selections and refuses conflicts
without a second body. Async acquire and synchronous install share ownership and
persist progress, verified outcomes and partial-package failure results.

A new Backend process marks previous queued/running jobs failed with
`download_interrupted`, exactly once, retaining files and completed history without
replay. Status reads use the database only. Registered MCP `wait_for_job` follows
download IDs within its retained 50-second budget, with resource/size/hash results
and no image locator. Additive startup preserves previous rows/notes and exposes
null job IDs for old resources. Existing download limits and held-secret filtering
remain; both immediate-expiry install guards are fixed/re-enabled with their
original assertions and deadlines. See [manifest](manifest.md), [review](review.md),
[download topic](../../civitai-downloads.md) and [MCP topic](../../mcp.md).

## Verification

- `git diff --exit-code d558acfb888ebab29714218cf36d311602d7a79f da135d9aa61c8be472ef211119dd6d262f0f1009 -- <paths changed by the candidate from 58a00b05548d4508415b33dfe6d5696b67983313>`: **exit 0**.
- QA `review.md` and `docs/tasks/REGISTRY.md` comparison between
  `db0b01a25aa4f5946f0b91957aea29ce4cc4ffbc` and integrated main: **exit 0**.
- Fresh fetch, local HEAD, origin/main and advertised remote main agree at that
  integration SHA. Checkout was clean. Revised task, kickoff and entire ROADMAP
  were unchanged by the product/report integration. Later coordination annotations
  in topic/state documents do not change the reviewed product source.
- Independent final-candidate Backend full invocation: **2359 passed / 124 skipped /
  4 environment import failures**. Those four unchanged integrated-baseline cases
  then **all passed** after fixing only the isolated QA venv import path. There was
  one full Backend invocation; this is not a claim of an initially clean full run.
- MCP **672 passed / 4 skipped**; frontend **226 passed / 1 skipped**; production
  build exit 0. Initial collection/frontend environment attempts are recorded in
  the review. No product repair or dependency-file change was needed.
- Active REGISTRY: **938 passed / 1 skipped**, one invocation; **56 active /
  40 superseded** items after adding the five reviewed behaviors. One smallest
  deliberate break per D1–D5 failed its relevant check and was restored.
  Restored feature/deadline/process check: **75 passed / 0 skipped**.
- Coding's focused **592 passed / 0 skipped** and QA's overlapping runs are
  separately attributed; they are not additive totals. Producer ran source,
  merge, documents, native handoff and publication checks, without repeating suites.

Offline macOS evidence includes actual disposable Backend lifespan kill/restart,
registered MCP through real Backend status routes and synthetic files. Running
product service: not probed/deployed/restarted. Real generation: none. Live
model/Gallery artifact retrieval: none. Windows: not run. No actual owner key or
production data was used. This accepts software source, not Phase 2 exit or art.

## Continuation and retained limits

p2-04 retains **0 rejected deliveries**; p2-02a retains **1** and historical
p2-02/p2-03 retain **9/2**. PASS, new cards and fresh runs reset no history.
ROADMAP Thresholds remain verbatim: at three rejected deliveries of the same task,
pause and ask CTY before another correction. Further same-class findings after a
second rejection return to Producer as AMBIGUITY under the settled decision.

Adopted ordinary recommendation: proceed to
[p2-05 search/version inspection](../p2-05-civitai-discovery/task.md) with fresh
independent kickoff, following the owner-directed agent-facing priority in
[verification scope](../../decisions/verification-scope.md#follow-up-work).
One Backend process remains the supported boundary; no aggregate disk budget,
cancel or automatic resume is accepted. Aggregate budget/reservations remain
required before Phase 2 qualification, alongside MCP record/reuse and local hash
identification, workflow/defaults, removals and three different real zero-fix flows.
No owner-library skill edit or scope/order/exit change is made.

Memory review: reviewed; no new topic. Durable lifecycle behavior is documented in
the download topic/decision and permanent process test; transient receipts and
isolated QA setup do not belong in project memory.
