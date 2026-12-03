# p2-05 correction 1 handoff

2026-12-03 · [Producer AID-217](/AID/issues/AID-217).
The [approved task](task.md), D1–D4 and actual [kickoff CLEAR](kickoff-review.md)
are unchanged. This corrects the first delivery; no new kickoff or owner-start
approval is required for this in-boundary compatibility repair.

## Actual result and count

Read [Coding AID-234](/AID/issues/AID-234)'s complete delivery/manifest and
[QA AID-235](/AID/issues/AID-235)'s independent round-1 **FAIL**.
Rejected candidate: **`d50fc13ac686134916b1d56d8e0ad2e162bf0013`**, retained locally
and unpushed. Exact report: **`ec2101a31d1913abd3dec75900e5f582a6c3bee9`**;
[preserved first report](review-round-1.md), [current review](review.md).

This is **1 rejected delivery of p2-05**, across all cards/runs. Keep that count
after a correction PASS. p2-04 remains 0; p2-02a 1; historical p2-02/p2-03 9/2.
At three rejected deliveries of this task, stop and ask CTY before another
correction. After the second rejection, a further same-class finding returns to
Producer as AMBIGUITY for redesign. No task/card/run replacement resets history.

## F1 and bounded correction

F1 / P1: `scripts/mcp_smoke_mac.py:120` still requires `len(names)==31`.
The actual catalog has the authorized 33 entries, including `civitai_search`
and `civitai_inspect`. The retained SDK driver raises
`Disqualified('unexpected MCP discovery')` before its first tool call; 20 MCP
and the same 20 REGISTRY failures trace to this owner-visible compatibility
regression. Producer confirmed the 31 expectation against the 33 literal catalog
entries and retained smoke callers. This is not an environment/import failure.

Coding fixes the retained discovery expectation for the authorized extension,
preserving the two additions, every previous intent/risk and all existing
required-tool/content/envelope/eight-call/lineage/interruption checks. Do not
remove the discovery guard, accept arbitrary discovery, drop the new tools,
skip failing feature tests or change the task. Reuse the real smoke/interruption
feature tests; add a focused regression only if they leave a genuine coverage gap.
Keep the rest of the delivered discovery implementation and its typed metadata,
provider/safety/deadline and held-secret boundaries. No unrelated refactor,
new filtering framework, live model body or product deployment.

## Verification and delivery

Reuse the attributed first-candidate full qualification: Backend **2440 passed /
124 skipped**; MCP **658 / 4 / 20 failed**; frontend **226 / 1**, build exit 0.
Active REGISTRY **971 / 1 / 20 failed**, same F1; independent guarded discovery
**5 passed**; restored discovery/catalog **91 passed**. These are results for the
rejected SHA, not qualification of a correction or published main. REGISTRY stays
**56 active / 40 superseded** until actual correction PASS.

Correction verification is F1, affected smoke/interruption/catalog/discovery
regressions and active REGISTRY guards, with isolated roots and `--timeout=60`.
Do not repeat full Backend/MCP/frontend/build qualification or D1–D4 fault catalogs.
Independent QA demonstrates that restoring only the old discovery expectation
breaks the relevant retained smoke check, then restores the exact corrected bytes.
Record actual counts without adding overlapping subsets.

Coding updates the lean manifest and delivers the actual immutable full candidate
SHA on its own card. Independent QA obtains that actual SHA, reads the complete
delivery and produces review 2; a starting/base/report SHA is not the candidate.
On actual PASS, certify only genuinely reviewed coverage and regenerate REGISTRY.
Producer reads the actual verdict before acceptance and product publication.

Use canonical primary main under the [current source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Producer preserves the local rejected feature and publishes report/handoff/state
documents from current accepted remote main only, then reconciles those same
coordination documents into local main before releasing Coding. The release
comment records both published documentation SHA and actual local starting SHA.
No reset, linked worktree, retired checkout/session or failed-product push is needed.
Keep existing refs, WIP, data, paused specialists and all owner gates.

Actual evidence remains offline macOS/synthetic HTTP/files. Running product service:
not probed/deployed. Real generation: none. Live model/Gallery retrieval: none.
Windows/live provider: not run. No artistic acceptance or Phase 2 exit.
Memory capture: [MCP discovery runtime consumers](../../memory/mcp-discovery-runtime-consumers.md)
records the durable caller dependency and when to check it; counts and receipts
remain in task/native history, outside memory.
