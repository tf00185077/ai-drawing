# p2-15a · Complete client requests without terminal truncation

Phase 2 · bounded correction of [p2-15 series 1](../p2-15-phase-exit/review.md).

## Purpose and outcome

An agent can pass a complete Unicode tool request to the Python stdio MCP SDK
without entering a long JSON line into an interactive terminal. Sentence 2 of
series 1 stopped before `generate` was sent. The precise OS cause is unproved;
this correction does not presume a product defect or count as an exit run.

## Scope

- Inspect the original [client/wire/failure archive](/api/attachments/57601e13-ec5e-4af9-ad41-e6a028a757a0/content),
  SHA-256 `6b2087a3004f439c56c22bf188f9399208a70e21aa443419e8f90f76eb1f81a4`.
- Replace only scratch-client command ingestion with a noninteractive file or
  pipe path. Keep the official SDK, current discovery, complete request/response
  records and bounded same-job waits. Retain observed failures and the limits
  of any root-cause claim.
- Manually verify the original unsubmitted request's complete UTF-8 bytes through
  the corrected ingestion path **without sending it**. Then exercise the same
  path with a long Unicode request to a discovered, non-saving read-only MCP
  tool, comparing complete arguments and response. Do not add harness tests.
- Upload the exact reusable client source, hash, verification output and launch
  instructions. Future fresh sessions must be able to recover it from its
  durable attachment after run-owned scratch is removed. Commit compact
  manifest evidence here; Coding/QA do not push.

Excluded: generation, downloads, sentence/resource selection, product/test edits,
Backend/ComfyUI restart or configuration changes, notification repair, previous
task revalidation and later phases. Do not change models, Gallery or the runtime
lock. No full suites/build: executable product inputs remain unchanged.

Read first: [agent guide](../../../AGENTS.md), [current state](../../CURRENT.md),
[MCP rules](../../mcp.md), [verification](../../decisions/verification.md),
[original review](../p2-15-phase-exit/review.md) and
[runtime identity](../../memory/runtime-source-contract-verification.md).
Canonical checkout only, `main`; no worktrees. Accepted product
`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`; preserve all inputs outside docs.

## Done when

- [x] A complete long Unicode request crosses the corrected client ingestion
  path unchanged, and a real read-only registered-MCP call returns its complete
  response without terminal-input repair. Check: manual byte/hash comparison
  plus real MCP read (P1); the original intended generation remains unsent.
  Evidence: exact client attachment/hash, input/wire/output records and concise
  manifest with limits; independent QA checks this item only.

Accepted: Coding `c330f915`, independent [QA PASS](review.md) `613ecb0f`,
and separate [Producer acceptance](acceptance.md). This does not satisfy the
original p2-15 exit checklist or establish a new image/owner receipt.

## Delivery and continuation

[Coding AID-284](/AID/issues/AID-284) →
[independent QA AID-285](/AID/issues/AID-285) →
the existing [Producer AID-283](/AID/issues/AID-283), using native blockers,
own correction, verdict and acceptance/restart. Complete each bounded deliverable with its actual result,
including adverse findings; done is not PASS. Producer releases all three fixed
sentences again, in order and in new sessions, only after reviewed correction.
Sentence 1 must again download a genuinely new checkpoint and LoRA; series-1
results never count toward the restart.

Carry **1 p2-15 task rejection, 1 aborted execution, 0 product fix attempts and
0 failed blocker fixes** into correction attempt 1. Two unsuccessful fixes of
this blocker or three total task rejections require CTY options/recommendation
before another correction. New cards do not reset counts. No kickoff/start vote.
