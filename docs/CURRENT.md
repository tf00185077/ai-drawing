# Current

2026-12-04 · `main` · **Phase 2 exit complete; CTY received all three images**
([latest direction](requests/2026-12-04-resume-normal-producer.md)); the
[Phase 2 completion mandate](requests/2026-12-04-fresh-phase-2-completion.md) has its
exit evidence satisfied; AID-264 records the overall mandate closeout from AID-283.

## State

- Phase 0 and Phase 1 are done. Phase 2 has an accepted real MCP baseline:
  [p2-10](tasks/p2-10-real-run-baseline/task.md), 19 calls, eight manual interventions,
  Gallery `4464`, artifact `3879`; independent checklist QA passed. The earlier
  hand-run First check needed 20 interventions. Neither is a Phase 2 exit run.
- CTY replanned the rest of Phase 2 on 2026-12-03 as p2-10…p2-15: real run first, fix
  only what it trips on, then any number of LoRAs, any base model, removals and the
  exit ([ROADMAP](roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26)).
- p2-09 (explicit local registration) is frozen, unreviewed WIP on `main` (`9460a62`);
  its `resource_register` tool is registered but not accepted.
- [AID-264](http://127.0.0.1:3100/AID/issues/AID-264) coordinates this round from
  test-cut `main` (`718b1c73`); unfinished previous-round cards are cancelled.
  CTY supplied all three [fixed sentences](requests/2026-12-03-phase-2-fixed-sentences.md);
  they are recorded verbatim in p2-15. p2-10 is accepted at `9d6293e8`, with
  QA at `2fb83801`; its image was retrieved through MCP and independently checked.
- p2-11a `96a81cea` fixed the blocked download redirect: first real MCP download,
  resource `84`, verified hash ([delivery](tasks/p2-11a-civitai-delivery-host/manifest.md)).
- p2-11b `127bc724` made the MCP launcher directly executable: a seven-call real MCP
  flow with zero fixes, Gallery `4465` ([delivery](tasks/p2-11b-mcp-entrypoint/manifest.md)).
- 2026-12-04 [test cut](requests/2026-12-04-test-cut.md): tests now cover only
  Phase 1–2 business logic and key functions; acceptance is "no new failures"
  compared with `main`. Known failures are in the [backlog](tasks/BACKLOG.md).
  The p2-11 gate proposal is superseded. Fresh [QA PASS](tasks/p2-11-fix-blockers/review.md)
  at `b2041ca7` and separate [Producer acceptance](tasks/p2-11-fix-blockers/acceptance.md)
  accept its recorded evidence without a rerun. No reduced-suite result is claimed.
- p2-12 is independently [QA PASS](tasks/p2-12-multi-lora/review.md) and separately
  [accepted](tasks/p2-12-multi-lora/acceptance.md): product `4fabe470`, checkpoint
  `83` + LoRAs `82`/`80`, both trigger sets, Gallery `4466` / artifact `3881`,
  eight real MCP calls and zero manual fixes. Current suites introduced no failures:
  Backend 671 passed; MCP 345 passed, 1 skipped, 3 reproduced baseline failures;
  frontend 27 passed and build passed. This is technical proof, not a p2-15 run
  or aesthetic acceptance.
- p2-13 is independently [QA PASS](tasks/p2-13-any-base-model/review.md) and
  separately [accepted](tasks/p2-13-any-base-model/acceptance.md): product
  `8562b4f3`, mapping-only Anima addition `cd8bca92`, QA `709ad7ee`.
  Anima base `86` + LoRA `88` reached Gallery `4467` / artifact `3882` in eight
  measured MCP calls with zero fixes; the PNG was retrieved and matched by QA
  and Producer. QA passed 135 affected tests; applicable full-suite evidence and
  targeted corrections show no new failures (three existing MCP failures remain).
  No full final-Backend rerun is claimed. Technical proof only; CTY aesthetics
  remain pending and this does not count toward p2-15.
- p2-14 is independently [QA PASS](tasks/p2-14-remove-unused-civitai/review.md) and
  separately [accepted](tasks/p2-14-remove-unused-civitai/acceptance.md): product
  `5f2d9efb`, QA `f572e0f7`; Civitai services **23 → 8**, 23 files and 28 HTTP
  operations deleted, registered tools **35 → 33**. No new test failures;
  frontend 27 passed/build passed. One sentence-1 MCP generation, ten calls,
  zero product/host fixes, Gallery **4469** / artifact **3884**; PNG retrieved
  and matched independently. Database declarations and existing data preserved.
  CTY subsequently received and accepted this image by direct conversation
  delivery ([owner direction](requests/2026-12-04-p2-14-delivery-and-p2-15-start.md)).
  This is removal proof, not a p2-15 run.

## Goals at a glance

| Goal | Built | Real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Yes | 3 Mac flows, zero fixes | Client call limit unverified |
| 2. One-sentence image flow | Components and removals accepted | Series 3: three fresh sessions, original PNGs retrieved, zero manual fixes; CTY saw all three | Phase 2 exit complete |
| 3. LAN Windows workers | Partly | No | Never installed; registry, auth, durable queue |
| 4. Image-to-video clip | Partly (frozen code) | No | One fixed tool on the NVIDIA worker |
| 5. LoRA training | Mostly | No | First real training run |
| 6. Prompt dashboard | Mostly | No | One recipe with template/models |

## Next work

1. [p2-11 through p2-14](PROGRESS.md) are independently reviewed and accepted;
   retain their completed evidence. Temporary report cards AID-271 and AID-278
   remain cancelled. [p2-14](tasks/p2-14-remove-unused-civitai/task.md) is accepted under CTY's
   [deletion-only size exception](requests/2026-12-04-p2-14-removal-size-exception.md):
   10,202 pure source deletions; 18 added glue lines (82 counting both sides),
   within one day. All three original Done-when items are accepted.
   [Producer closeout AID-277](http://127.0.0.1:3100/AID/issues/AID-277) records
   publication/readback at **`f0050322dd5b01e642898eac8305a908a318ca85`**.
   CTY has now received the existing result/PNG by the explicitly requested
   direct conversation route and accepted the image. That owner acknowledgement
   satisfies this delivery; no automated Discord API receipt is invented.
   [AID-277](/AID/issues/AID-277) is now done. The helper lookup was repaired,
   but `send_message` remains unavailable in the cancelled AID-278 smoke test;
   that historical transport failure is not a p2-15 product gate.
   Preserve the [retained tools/services](tasks/p2-14-remove-unused-civitai/used.md),
   including current acquisition. Anything else goes to the [backlog](tasks/BACKLOG.md).
2. [CTY authorized](requests/2026-12-04-p2-14-delivery-and-p2-15-start.md) the fresh
   [p2-15](tasks/p2-15-phase-exit/task.md) round after publication. Verified
   pre-series main `f64c820c` equals accepted p2-14 product/test inputs. Native
   sequence: [sentence 1 AID-279](/AID/issues/AID-279) →
   [sentence 2 AID-280](/AID/issues/AID-280) →
   [sentence 3 AID-281](/AID/issues/AID-281) →
   [independent QA AID-282](/AID/issues/AID-282) →
   [Producer disposition AID-283](/AID/issues/AID-283). Series 1 is now
   **D1 NOT MET / D2 PENDING**, independently [reviewed](tasks/p2-15-phase-exit/review.md)
   at `eda9087e` and separately [dispositioned](tasks/p2-15-phase-exit/disposition.md).
   Sentence 1 reached Gallery **4470** / artifact **3885**, with both new verified
   downloads and zero fixes. Sentence 2's client input failed before any
   `generate`; sentence 3 was NOT RUN. Product inputs remain accepted-p2-14-equal.
   Series 1 ended with one rejection/one abort; its original evidence and counts
   remain intact. No p2-15 final suites/build or owner receipt claimed.
   The bounded [client correction AID-284](/AID/issues/AID-284) `c330f915`
   now has [independent QA PASS](tasks/p2-15a-client-transport/review.md) `613ecb0f`
   and separate [Producer acceptance](tasks/p2-15a-client-transport/acceptance.md).
   Exact recovered client/file/pipe/wire bytes agree; one retained non-saving
   Unicode composition is verified, with no generation, suites or product edit.
   Client correction attempt 1 passed without adding a rejection.
   [Series 2](tasks/p2-15-phase-exit/series-2/task.md) used three new native sessions:
   [sentence 1 AID-286](/AID/issues/AID-286) →
   [sentence 2 AID-287](/AID/issues/AID-287) →
   [sentence 3 AID-288](/AID/issues/AID-288) →
   [independent QA AID-289](/AID/issues/AID-289) → this same Producer card.
   It is now independently [QA FAIL](tasks/p2-15-phase-exit/series-2/review.md)
   at `b0172cd9` and separately [dispositioned](tasks/p2-15-phase-exit/series-2/disposition.md):
   **zero successful runs**. Required checkpoint **92** failed
   `civitai_redirect_blocked` at **0 bytes**; LoRA **93** completed. No generation
   was submitted; sentences 2–3 correctly NOT RUN. That original wire did not
   retain the redirect Location; the later same-file reproduction is separate.
   The bounded [checkpoint correction AID-290](/AID/issues/AID-290) now has
   [independent QA PASS](tasks/p2-15b-checkpoint-redirect/review.md) `525bc44e`
   and separate [Producer acceptance](tasks/p2-15b-checkpoint-redirect/acceptance.md).
   Product/test/actual launch source **`bfc8c0c1`** adds only the observed exact
   `b2-large.civitai.com` hostname, with one regression and no relaxed protections.
   Same resource **92**, version/file **1716055/1617984**, fully acquired through
   MCP: **6,938,040,682 bytes**, verified/available. Retained final Mac results:
   Backend 660 passed; MCP 334 passed/1 skipped/3 reproduced baseline failures;
   frontend 27 passed/build passed. No generation or exit run in this correction.
   Latest totals: **2 task rejections, 2 aborted executions, 1 product fix attempt /
   0 failed blocker fixes**. Both client and redirect correction attempts 1 PASSED.
   Complete [series 3](tasks/p2-15-phase-exit/series-3/task.md) now has actual results:
   [sentence 1 AID-292](/AID/issues/AID-292) →
   [sentence 2 AID-293](/AID/issues/AID-293) →
   [sentence 3 AID-294](/AID/issues/AID-294) →
   [independent QA AID-295](/AID/issues/AID-295) → this same Producer card.
   [Independent QA PASS](tasks/p2-15-phase-exit/series-3/review.md) **`9d8d4f3d`**
   reviews exact combined **`afe74809`**; separate [Producer acceptance](tasks/p2-15-phase-exit/series-3/disposition.md)
   accepts **D1 MET / D2 MET** after the [owner receipt](tasks/p2-15-phase-exit/series-3/owner-receipt.md).
   Three consecutive new sessions, exact order,
   **39 counted calls / 3 generations / 2 new downloads / 0 manual fixes**.
   Checkpoint94 + LoRA95 were genuinely new; sentence2 wires LoRAs91/80 and all
   triggers; sentence3 uses Anima86/88. Original retrieved PNGs: Gallery
   **4471/4472/4473**, canonical artifacts **3886/3887/3888**. Original PNGs,
   embedded graphs, canonical bytes and provenance independently agree.
   Published start `ca638f3a`; every executable input equals accepted `bfc8c0c1`.
   Retained final Mac suites: Backend660 passed; MCP334 passed/1 skipped/3 exact
   baseline failures; frontend27 passed/build passed. No new failures or reruns
   for reporting. Disclosed same-ID timeout/HTTP404 and observer/package errors
   remain in QA; no resubmission or product/client/host repair.
   Counters stay **2 rejections / 2 aborts / 1 historical product fix / 0 failed fixes**;
   this successful series adds none. A future third rejection requires CTY's
   native decision before correction/restart. Preserve earlier series and counts.
   ALL THREE originals were handed through the authorized Hermes direct media
   route. Three returned media copies match the originals. CTY's human-only
   interaction answer at **15:33:05.566 UTC** states **“三張都看見了 而且可行”**.
   Both original boxes are ticked; the positive assessment is recorded verbatim,
   without an aesthetic score. The historical missing `send_message` API receipt
   remains explicit; actual owner acknowledgement establishes delivery.
   Next: AID-264 reads this completed AID-283 disposition and records overall
   mandate closure. Phase 2 exit is complete. Accepted phase order remains
   unchanged; this receipt starts no Phase 3 implementation, new generation,
   notification repair or additional approval flow.

## Working rules in force

- Work in the canonical `tim-paperclip/projects/ai-drawing` checkout on `main`
  ([request](requests/2026-12-03-git-main-round-continuation.md)).
- Phase 2 execution rules and Thresholds: [ROADMAP](roadmap/ROADMAP.md).
- Verification levels, evidence size and the no-new-failures rule: [decision](decisions/verification.md).
