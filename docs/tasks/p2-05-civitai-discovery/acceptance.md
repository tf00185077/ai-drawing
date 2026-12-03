# p2-05 acceptance

2026-12-03 · Producer accepts corrected candidate
**`3156d87bc8a0b7c14765d4c25ecff4bc0b217d4d`** from
[Coding AID-236](/AID/issues/AID-236) after reading independent
[QA AID-237](/AID/issues/AID-237) review 2 **PASS**.
Exact report/REGISTRY and integrated published main:
**`b45b2d6b0bd3628a1a0554beb2137e04ade6be29`**.
Coordination: [Producer AID-217](/AID/issues/AID-217).

## Accepted behavior

Registered `civitai_search` and `civitai_inspect` use typed Backend metadata routes
and the accepted provider transport/parsers. Agents search one bounded cursor page
by text/type/base model, inspect an exact version and obtain a canonical acquire
source. Missing ratings, strict sizes, recommendations and unsupported families
remain truthful unknowns. Selected-version safety is separate from model aggregate
flags; default safety, explicit opt-in and provider moderation are preserved.

One metadata deadline covers enrichment. Actual held keys/received locators/auth
transport stay private; discovery opens no model body and writes no model/job state.
All 31 previous intents/risks plus exactly two read additions remain. The retained
SDK driver now expects 33, preserving required tools, content/envelope/eight-call/
lineage/recovery/interruption checks. See [manifest](manifest.md), [review](review.md)
and [resource topic](../../resource-records.md#civitai-discovery-metadata).

## Exact source and verification

Candidate-to-integration `git diff --name-status` shows only current `review.md`
and generated `docs/tasks/REGISTRY.md`. Candidate product/topic/spec/manifest and
preserved first-report paths compare with `git diff --exit-code` at the integrated
SHA: **exit 0**. All three correction paths from starting
`c5707014f645dfbe1bbd4dc7cec43ed21092869c` compare unchanged. QA report/REGISTRY
match their exact report SHA. Fresh local HEAD, origin/main and advertised remote
main matched that publication. Checkout was clean before publication.

Independent bounded correction review:

- F1 sensitivity: restore only the old 31 expectation; the real retained SDK
  selector fails before any tool call. Exact corrected bytes are restored, then
  that selector and the affected invocation pass.
- Affected smoke/interruption/catalog/discovery: **111 passed / 0 skipped**.
- One active REGISTRY invocation: **991 passed / 1 inherited skip**. Counts overlap.
- REGISTRY after actual PASS: **60 active / 40 superseded**. Every prior 56 active
  and 40 superseded meaning remains; only four genuinely reviewed items were added.
- No test edits, new skips, product repair by QA, repeated full suites or repeated
  D1–D4 fault catalog. Producer checked source/merge/publication/docs/native state,
  without repeating product tests.

Earlier full results belong only to **rejected `d50fc13ac686134916b1d56d8e0ad2e162bf0013`**:
Backend **2440 passed / 124 skipped**; MCP **658 / 4 / 20 failed**; frontend
**226 / 1**, build exit 0; REGISTRY **971 / 1 / 20 failed**, same F1. Independent
discovery 5 passed and restored discovery/catalog 91 passed also belong there.
These are not corrected full-suite or published-main qualification. The settled
bounded correction rule reuses their attribution and verifies the actual regression.

Offline macOS/synthetic HTTP/storage/PNG/SQLite only. Retained new-session Gallery
PNG retrieval and three POSIX interruption boundaries pass with fixtures. Running
product service: not probed/deployed. Real generation: none. Live provider/model/
Gallery retrieval: none. Windows: not run. No owner key or production state used.
Discovery does not prove downloadability, installed state or workflow readiness.

## History and continuation

Retain **1 rejected p2-05 delivery** across all cards/runs. The
[first FAIL](review-round-1.md), original task/CLEAR and rejected snapshot remain
in history. Corrected publication now includes that current source history; the
rejected product was never published before independent correction PASS.
p2-04 retains 0; p2-02a 1; historical p2-02/p2-03 9/2. At third rejection of one
task, pause and ask CTY before another correction; cards/runs reset no counts.
ROADMAP Thresholds remain verbatim, and further same-class findings after rejection
2 return AMBIGUITY for redesign. Owner-library skill edit remains a proposal.

Adopt ordinary recommendation: proceed to fresh independent kickoff of
[p2-06 registered resource reads/reuse](../p2-06-mcp-resource-records/task.md).
Unknown-local hash identification, workflow/defaults, aggregate budget, coherent
removals and three different real zero-fix flows remain Phase 2 work. No phase
exit or artistic judgment is inferred. Memory reviewed; no new topic: the existing
[SDK discovery consumer topic](../../memory/mcp-discovery-runtime-consumers.md)
already records the durable dependency and applies to the next tool extension.
