# p2-15 · Phase 2 exit

Phase 2 · [roadmap exit](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

## Purpose and outcome

Prove the accepted Phase 2 flow reaches a retrieved image from one sentence,
without manual fixes. Deliver all three actual images to CTY for judgment.
[CTY authorized this fresh round after publication](../../requests/2026-12-04-p2-14-delivery-and-p2-15-start.md).
Start from published `f64c820c`; its product/test inputs equal accepted p2-14
`5f2d9efb`. The p2-14 image and earlier demonstrations do not count.

## The three sentences

Fixed by CTY before any run; agents do not change them.
Source: [CTY's exact message](../../requests/2026-12-03-phase-2-fixed-sentences.md).

| # | Sentence | Must cover |
|---|---|---|
| 1 | 畫零之使魔的路易斯。 | New checkpoint + new LoRA downloaded |
| 2 | 畫 涼宮春日的憂鬱的涼宮春日。 | Two LoRAs |
| 3 | 畫LOVELIVE的穗乃果。 | Non-SDXL family |

Sentence 1 is also used by p2-10 and p2-14.

## Do

- Run the three sentences in order, each from a new agent session, through MCP only, on the Mac with real Civitai/ComfyUI/Gallery.
- A manual fix in any run resets the count; the blocker goes back to a p2-11-style fix, then all three runs start again.
- Use three separate Coding cards and issue sessions in sequence, followed by
  independent checklist QA and separate Producer acceptance under
  [AID-264](/AID/issues/AID-264). Read each predecessor's actual result before
  proceeding; a completed card alone is not a successful run.
- Preserve source identity and session/run IDs. Capture actual calls and results,
  including new download jobs for sentence 1, both LoRA loaders for sentence 2,
  and the resource/template family for sentence 3. Retrieve each PNG through MCP.
- Run the current Backend/MCP/frontend suites once at the end; compare failures
  with pre-series main. No product change or new test is planned.

## Do not

- Change, reorder or substitute sentences.
- Change product code during a counted series.
- Add notification repair, frozen p2-09 work or later-phase work. Preserve all
  resources, runtime data and unrelated work. Existing task limits and stop
  counts apply; a new card/session does not reset a blocker or rejection count.

Read first: [MCP](../../mcp.md), [verification](../../decisions/verification.md),
[resource provenance](../../memory/gallery-resource-provenance.md),
[artifact identity](../../memory/gallery-artifact-identity-and-locators.md),
[family loaders](../../memory/model-family-loader-compatibility.md) and
[running source](../../memory/runtime-source-contract-verification.md).

## Done when

- [x] Three consecutive runs, zero manual fixes. Each run records: sentence, MCP call list, resource IDs, selected workflow, applied trigger words and parameters, job ID, image, Gallery ID.
- [x] CTY has seen the three images (aesthetic judgment is CTY's).

Current acceptance: [series-3 independent QA PASS](series-3/review.md) `9d8d4f3d`
on combined `afe74809`, separately [accepted by Producer](series-3/disposition.md).
**D1 MET / D2 MET** after [CTY's explicit receipt](series-3/owner-receipt.md),
**“三張都看見了 而且可行”**. The positive owner assessment is preserved without
an invented aesthetic score. Three fresh sessions,
39 counted calls, three original retrieved PNGs, zero manual fixes. Earlier
rejected series below remain historical findings, not current D1 status.

Series 1 [QA](review.md) and separate [Producer disposition](disposition.md):
**D1 NOT MET / D2 PENDING**. One valid image; sentence 2 aborted before any
generation request; sentence 3 NOT RUN. Carry one task rejection and one aborted
execution, with zero product fix attempts/failed blocker fixes. The bounded
[client correction](../p2-15a-client-transport/task.md) and independent review
precede a complete three-sentence restart; no prior result counts toward it.

## Delivery

Keep a small manifest and per-run evidence under this task (10 MB phase-exit
limit); upload the actual PNGs and raw evidence to the producing cards. Hand
Hermes the job/image/artifact/Gallery locators, attachment links and hashes in
the existing project conversation for CTY's requested direct media delivery.
Record actual owner receipt separately from technical PASS and transport errors.

Series 1: [sentence 1 AID-279](/AID/issues/AID-279) →
[sentence 2 AID-280](/AID/issues/AID-280) →
[sentence 3 AID-281](/AID/issues/AID-281) →
[QA AID-282](/AID/issues/AID-282) →
[Producer AID-283](/AID/issues/AID-283).

The separately [accepted client correction](../p2-15a-client-transport/acceptance.md)
now precedes the complete [series-2 restart](series-2/task.md):
[AID-286](/AID/issues/AID-286) → [AID-287](/AID/issues/AID-287) →
[AID-288](/AID/issues/AID-288) → [QA AID-289](/AID/issues/AID-289) →
this same [Producer AID-283](/AID/issues/AID-283). Dispatch does not tick either
original checklist item. Series-1 evidence and stop counts remain unchanged.

Series 2 [QA](series-2/review.md) and [Producer disposition](series-2/disposition.md):
**D1 NOT MET / D2 PENDING**, zero successful runs. Required checkpoint download
failed at zero bytes; no generation, sentences 2–3 NOT RUN. Totals at that rejection were
**2 rejections / 2 aborts / 0 product fix attempts / 0 failed blocker fixes**.

The bounded checkpoint correction is now independently [QA PASS](../p2-15b-checkpoint-redirect/review.md)
`525bc44e` and separately [accepted](../p2-15b-checkpoint-redirect/acceptance.md):
new product/test/launch baseline **`bfc8c0c1`**, same-file full acquisition verified.
Latest totals: **2 rejections / 2 aborts / 1 product fix attempt / 0 failed blocker fixes**;
client and redirect correction attempts 1 PASSED. Complete [series 3](series-3/task.md):
[AID-292](/AID/issues/AID-292) → [AID-293](/AID/issues/AID-293) →
[AID-294](/AID/issues/AID-294) → [QA AID-295](/AID/issues/AID-295) →
existing [Producer AID-283](/AID/issues/AID-283), released after verified publication.
All three fresh sessions restart; correction downloads are existing inventory.
Series 3 subsequently met D1 and CTY's actual acknowledgement met D2; both
original criteria are complete. The earlier adverse evidence remains unchanged.
A third rejection requires CTY's native decision
before more correction/restart; no new start vote otherwise.
