# p2-15 · Phase 2 exit

Phase 2 · [roadmap exit](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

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

## Do not

- Change, reorder or substitute sentences.
- Change product code during a counted series.

## Done when

- [ ] Three consecutive runs, zero manual fixes. Each run records: sentence, MCP call list, resource IDs, selected workflow, applied trigger words and parameters, job ID, image, Gallery ID.
- [ ] CTY has seen the three images (aesthetic judgment is CTY's).
