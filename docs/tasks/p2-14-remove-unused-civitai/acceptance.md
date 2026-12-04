# p2-14 Producer acceptance

2026-12-04 · [Producer AID-277](/AID/issues/AID-277).

**Accepted** against the three original [Done-when items](task.md), following
independent [QA PASS](review.md) at
`f572e0f7d78e181e60b8ded648861c7fc8f00961` on [AID-276](/AID/issues/AID-276).
Exact accepted product: **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`**;
Coding evidence commit: `9a2747e08848638683b8e1a670dab9b9bd2de603`.
Pre-task comparison: `53086e12e8dd503663af677db4743967174374f7`.

- [x] **Deleted files, routes and tools; fewer than 23 Civitai services.**
  Producer independently matched the pinned Git inventory: **23 deleted files,
  28 HTTP operations, services 23 → 8**. Registered tools drop 35 → 33:
  `civitai_source_info` and `civitai_resource_status` retire; current
  `civitai_resource_acquire` and its acquisition route remain. Source changes:
  **+18 / −10,266**, including **10,202 pure deletions** and **82 lines counting
  both sides of rewritten/inserted glue**, within the owner-approved exception.
  Provider/download/security, resource records, workflows and frontend inputs
  remain unchanged. [Inventory and retained consumers](manifest.md#removal-and-size),
  [actual used flow](used.md).
- [x] **Frontend build passes; no new failures against pre-task main.**
  Inspected original full results: Backend **658 passed / 1 stale-count failure**;
  MCP **333 passed / 4 failures / 1 skipped**; frontend **27 passed / build passed**.
  Both existing discovery-count assertions were corrected and passed separately.
  QA then passed **298 Backend tests** and **276 MCP tests**, with only the same
  three frozen `resource_register` failures independently reproduced at exact
  pre-task source. No full final-candidate rerun or all-green MCP result is claimed.
  [Commands, corrections and baseline](manifest.md#offline-verification-and-comparison),
  [independent checks](review.md#d2--actual-checks-and-baseline).
- [x] **One real sentence-1 rerun through MCP, zero manual fixes.**
  Producer independently matched all **ten calls** to their SDK wire responses:
  one submission, three waits on the same job, **123.11s**, zero product/host fixes.
  Checkpoint **83** + LoRA **82**, `default_lora` / `sdxl`, both stored triggers,
  768×768, 20 steps, CFG 7, Euler/normal, seed **2541203**, strengths **0.8/0.8**.
  Job `443ea4e9-2522-4a9b-9f6c-f4662833c4e7`, Gallery **4469**, artifact **3884**.
  [Retrieved PNG](/api/attachments/d08486a6-7214-49bb-9a68-bf2ce8b5b00e/content)
  decodes and matches Coding's MCP bytes and QA's independent MCP retrieval:
  **784,511 bytes**, SHA-256
  `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.
  Submission/status/artifact/image retain the accepted SHA in revision context.
  [Original flow](manifest.md#real-generation-and-retrieval),
  [QA retrieval](review.md#d3--original-flow-and-independent-retrieval).

Producer read the actual role deliveries, raw suite/correction/base logs, runtime
admission and preservation evidence. Recorded candidate deployment is Backend PID
3225; live contract and persisted generation establish more than reachability.
The recorded comparison covers all **22 tables**, schemas and preexisting rows,
with only one image and artifact added. Producer inspected that comparison but
did not repeat the historical DB comparison or relaunch. DB declarations and
preserved source paths are unchanged; the download-owner lock remains untouched.

The original driver failed an observer assertion after PNG retrieval; its saved
response verifier corrected the expected lineage-field location without another
product call, generation or host fix. The earlier route-observer correction is
also disclosed. Fixed-seed bytes match the earlier baseline; no claim that every
ComfyUI node recomputed. [Coding raw evidence](/api/attachments/e2d98416-6dbd-4ac9-826b-bda2b6db7e83/content),
[QA raw evidence](/api/attachments/49e2d609-4ed5-42c6-a144-b2196bc4459f/content).

Product/test equality to the reviewed SHA passed. Producer adds only acceptance
and state documents, reuses applicable verification and makes no new generation
or runtime mutation. **Task rejections: 0; failed product blocker fixes: 0.**
Existing memory already covers source admission, MCP discovery and artifact
identity; this round needs no duplicate memory entry.

Exact acceptance/publication SHAs, remote readback, inspectable work products and
the mapped-channel delivery outcome are recorded on [AID-277](/AID/issues/AID-277).
That card completes only after acceptance, publication and reporting; its native
completion releases [AID-264](/AID/issues/AID-264) for
[p2-15](../p2-15-phase-exit/task.md). This is technical removal proof, **not a
p2-15 run**. Phase 2 remains active.

## Owner delivery and image acceptance

CTY requested direct delivery in the project conversation. Hermes attached the
existing accepted PNG (Gallery 4469 / artifact 3884), with the SHA-256 above
verified against the retained Paperclip attachment. CTY saw it and replied:

> 這可以，p2-15驗收範圍方法是什麼?

This confirms receipt and acceptance of this p2-14 image through the
owner-authorized direct route. It does not claim that the automated
`send_message` route was repaired or that a p2-15 run occurred. CTY subsequently
authorized publishing local changes and starting a fresh p2-15 round; see the
[owner direction](../../requests/2026-12-04-p2-14-delivery-and-p2-15-start.md).
