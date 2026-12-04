# p2-15 · Execution handoff through sentence 2

Scope: Coding [AID-280](/AID/issues/AID-280), series 1 sentence 2. **NOT RUN /
invalid series:** resource preparation succeeded, but client input failed before
any `generate` request. The bounded execution deliverable is complete with an
adverse result. This is not Phase 2 acceptance.

Source: canonical `main` at `f29c7b49a7eca9991a5e3b7868702cc7de0c0c41`;
product/test paths equal accepted `5f2d9efb`, published `f64c820c` and sentence-1
source before/after. Changes in this handoff are English evidence documents only;
the local evidence commit is recorded on AID-280. Coding did not push.

| Done when | Check / level | Actual result and evidence | Real boundary / mocks |
|---|---|---|---|
| D1 — three consecutive runs, zero manual fixes | manual / P1 | **Not met.** [Sentence 1](run-1.md) actually passed with both new downloads; [sentence 2](run-2.md) stopped with zero generation submissions. [Structured evidence](run-2.json). | Real registered MCP discovery/resource preparation and source checks; no mocks. No sentence-2 compiled graph, applied triggers, PNG or Gallery result exists. |
| D2 — CTY has seen three images | owner-demo / P1 | **Pending.** No sentence-2 image or owner receipt. Actual Hermes handoff outcome is in run-2. | Producer owns direct image delivery and owner acknowledgement; no inferred receipt. |

Verification: 14 total SDK tool calls, including 3 preflight reads and 11 counted
calls; all completed envelopes successful. Protocol audit proves zero `generate`
requests. Haruhi resource 91 downloaded fully/hash-verified; watercolor resource
80 verified existing bytes; checkpoint 89 reused. Source and runtime lock checks
passed. No offline suites on this card, as directed; no suite result claimed.

Deviation: sentence 2 produced no generation result because the scratch PTY did
not accept its long command. Exact input, intended unsubmitted prompt/settings,
call list, session/source/timing and failure evidence are retained. No transport
repair or generation retry was attempted. Only the scratch client was stopped;
no product/host-service fix occurred. Existing baseline test failures were not
reassessed or repaired here. No new tests or product changes were made.

The series cannot continue. AID-281 must record predecessor-invalid NOT RUN;
AID-282 reviews the actual findings; Producer AID-283 owns any separate client
preflight correction and complete three-sentence restart. Product fix attempts
and task rejections remain zero; one aborted execution is retained without
resetting history. No alternative generation or later-sentence selection occurred.
