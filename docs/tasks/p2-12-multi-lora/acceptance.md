# p2-12 Producer acceptance

2026-12-04 · [Producer AID-270](http://127.0.0.1:3100/AID/issues/AID-270).

**Accepted** against the four [Done-when items](task.md), following independent
[QA PASS](review.md) at `7779c7ab76679496712c48524eaba8ed30c71b33` on
[AID-269](http://127.0.0.1:3100/AID/issues/AID-269).
Exact accepted product: `4fabe4703c15a4396494dcf5e04da8a81e1e4864`.
Coding evidence: `eb7aab671e10847bd3f9bc4b911decd4cfe5c14e`.

- [x] **Real MCP proof:** checkpoint `83` + compatible recorded LoRAs `82`, `80`;
  job `b4d35d3d-197d-4cf0-9a0a-dee178c61a9e`, Gallery image `4466`, canonical
  artifact `3881`. Both trigger sets and independent strengths are in the stored
  graph/binding. Eight calls, one submission, zero manual fixes.
  [Compact proof](evidence.json), [manifest](manifest.md),
  [retrieved PNG](http://127.0.0.1:3100/api/attachments/df7a2b31-8b15-4f1a-a1b7-db2590a10cb7/content).
- [x] **Offline graph and record test:** the delivered two-LoRA business test
  checks the full chain, applied triggers and persisted job/Gallery binding.
  QA ran it and four existing zero/single-LoRA cases: **5 passed**; bypassing the
  second loader in a scratch-only mutation failed the intended assertion.
  [Review and command](review.md#verification-and-boundaries).
- [x] **No fixed count cap:** Backend/MCP selectors, binding and aggregate
  provenance lists are uncapped; resource-ID wiring adds one loader per selected
  LoRA. [Independent inspection](review.md#checklist).
- [x] **No new test failures:** applicable macOS logs show Backend **671 passed**;
  MCP **345 passed, 1 skipped, 3 baseline failures**; frontend **27 passed** and
  build passed. The same three MCP nodes fail identically at pre-task
  `39748c045229b1b45dacfe60ef8f6df9f4a29a36`.
  [Commands and comparison](manifest.md#verification-commands-and-results).

Producer read the actual Coding delivery and QA verdict, checked the source diff
and test, and verified the raw MCP graph/record and PNG bytes against Coding and
QA attachments. PNG: 439,066 bytes, 512×512, SHA-256
`66b63b0ae474c10010920e183eb06a44406483ff7fa143f16a663b2982205c10`.
[Coding raw evidence](http://127.0.0.1:3100/api/attachments/2d7a2adf-2531-4822-8602-76a5c1f75c15/content),
[QA raw evidence](http://127.0.0.1:3100/api/attachments/02fd6243-6612-4cc6-8fa7-4c4419de46e3/content).

Full-suite evidence remains applicable: the final candidate changed only the MCP
description after the executable implementation; the affected regression passed
afterward. Producer ran no duplicate suites, new generation or runtime mutation.
Loaded Backend evidence belongs to the manifest and QA readback, not the checkout
hash alone. Unsuccessful blocker fixes: **0**; task rejections: **0**.

The complete LoRA list is in the canonical artifact, while the legacy image
scalar retains the last loader. Resource `80` still has a null public verification
flag. The four-step image is visibly distorted; this accepts technical behavior,
not image quality or CTY's aesthetics. This is not a p2-15 exit run.

CTY [ended the temporary test round and resumed normal Producer work](../../requests/2026-12-04-resume-normal-producer.md).
The temporary report/skill-test card
[AID-271](http://127.0.0.1:3100/AID/issues/AID-271) is already cancelled.
Publication/report closeout remains on
[AID-270](http://127.0.0.1:3100/AID/issues/AID-270), whose completion releases
[AID-264](http://127.0.0.1:3100/AID/issues/AID-264) to p2-13, p2-14 and p2-15.
Acceptance commit `c6188a37899db98fd8a8b6a9b6249c85869cb396` is present
on fetched `origin/main`. The separate memory-curation commit
`70f676f3482bb95306f464b951051607e810240d` is preserved in that ancestry.
Only documentation changed after the reviewed product candidate. Phase 2 remains active.
