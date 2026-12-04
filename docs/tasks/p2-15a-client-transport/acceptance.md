# p2-15a · Producer acceptance

2026-12-04 · [Producer AID-283](/AID/issues/AID-283)

**Accepted for the single client-ingestion criterion.**
Coding evidence **`c330f915b4376f4c236588e8298941c882b14f5f`**;
independent [QA PASS](review.md)
**`613ecb0f3de9e1d11822272080b6c169885bb49c`**. Product, tests, workflows
and dependency inputs remain equal to accepted p2-14 outside `docs/**`.

Producer independently downloaded and hash-checked all five Coding/QA attachments,
matched both reports to Git, and inspected the exact reusable client and original
file/pipe records. The original 1,535-byte intended request remained unsent.
The complete retained live wire has exactly one non-saving `prompt_compose`:
all **48,357** canonical argument bytes and the complete **290,919-byte** response
match input/SDK/call records. Returned literal snapshots/prompts agree,
`saved_combination=null`. No new live read, generation or suites were needed.

Use the reviewed [client ZIP](/api/attachments/bb614124-1d32-43e6-8c2b-aed7680ca884/content),
**9,398 bytes**, SHA-256
`2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`.
Exact `client.py` SHA-256:
`a617b4a9aac70e18c0f34eca35311ae76e0d54b4558b6a417e89af9f61dcfdc3`;
`wire_tap.py`:
`431b7fb61ed9cabd50f36066d58f9988c4d1648e88ce7f0cb391d1be6535da5b`.
Recover it into each new session's scratch from the durable attachment and verify
all hashes. Use complete request files or a noninteractive pipe; inspect full
`response.json` envelopes, since process exit alone does not establish tool success.

Limits remain those in QA: original PTY bytes/precise OS cause are unavailable;
the interrupted earlier correction run's lost raw scratch is not proof. No product
defect, loaded-Backend identity, job-wait execution, image, owner receipt or aesthetic
acceptance is certified. Producer ran no project MCP calls, generation, downloads,
service changes, suites/build or new tests.

Correction attempt **1 passes**, adding no rejection or failed blocker fix.
Carry **1 p2-15 task rejection, 1 aborted execution, 0 product fix attempts /
0 failed blocker fixes**. Series 1 stays rejected; original p2-15 D1 NOT MET /
D2 PENDING. Continue with [all three fresh sessions](../p2-15-phase-exit/series-2/task.md),
in order, after publication/readback. This preflight and the old image do not count.
Publication and Producer audit work products are retained on this card.
