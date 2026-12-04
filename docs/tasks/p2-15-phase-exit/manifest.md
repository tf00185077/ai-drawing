# p2-15 · Series 1 combined Coding handoff

**D1 NOT MET: series invalid. D2 PENDING.** Sentence 1 produced one zero-fix
result; sentence 2 aborted before submission; sentence 3 was not run. Coding's
bounded evidence deliverables are complete with adverse findings. No Phase 2
PASS or aesthetic acceptance is claimed.

Source before this docs-only closeout: canonical `main`,
**`1540ccf97ed5666b6e18558796906d7471dbc932`**. All tracked inputs outside
`docs/**`, including product/tests/workflows and dependency inputs, equal
pre-series **`f64c820c39fc6644d0fbaa0e2b43f117378e6d93`**, accepted p2-14
`5f2d9efb` and both producing sources. Comparison:
`git diff --exit-code <ref> -- . ':(exclude)docs/**'` (all exit 0).
The exact local evidence commit is recorded in [AID-281](/AID/issues/AID-281)'s
final comment. No push or worktree; unrelated WIP/runtime lock preserved.
Sentence-1/2 evidence files remain unchanged.

| Producing card / exact sentence | Actual outcome | Source / counted UTC boundary (2026-12-04) | Evidence |
|---|---|---|---|
| [AID-279](/AID/issues/AID-279) · 畫零之使魔的路易斯。 | Technical sentence PASS, zero fixes. New checkpoint 89 + LoRA 90, full verified downloads; one generation/PNG. | `23df4090`; 09:43:08.620714 → 09:46:35.709741 | 16 counted calls; [report](run-1.md) / [JSON](run-1.json). |
| [AID-280](/AID/issues/AID-280) · 畫 涼宮春日的憂鬱的涼宮春日。 | NOT RUN / invalid series. Resources 89/91/80 prepared; terminal input failed; zero generation requests. | `f29c7b49`; 09:54:09.944933 → 09:56:53.333516 | 11 counted calls; [report](run-2.md) / [JSON](run-2.json). |
| [AID-281](/AID/issues/AID-281) · 畫LOVELIVE的穗乃果。 | NOT RUN: predecessor invalid. No selection, submission or non-SDXL proof. | `1540ccf9`; counted boundary null. Evidence audit 10:04:32.897655 → 10:07:16.787445 | Zero project MCP calls; [report](run-3.md) / [JSON](run-3.json). |

Each sentence has its own native session; full issue/run/session IDs and timings
are in its JSON. Actual raw attachments:
[sentence 1 SDK/download/graph](http://127.0.0.1:3100/api/attachments/523f7bbf-eeeb-4605-8bb2-bba5ac6f802c/content),
[sentence 2 SDK/acquisition/client failure](http://127.0.0.1:3100/api/attachments/57601e13-ec5e-4af9-ad41-e6a028a757a0/content),
[sentence 3 predecessor/source audit](http://127.0.0.1:3100/api/attachments/1a44a082-77b6-4617-a567-272b90a6b8a4/content).
Current checks matched all five inspected attachment lengths/hashes, JSON bytes,
actual sent requests, sentence-1 download results, binding/graph and PNG bytes.

| Done when | Check / level | Actual result / real boundary |
|---|---|---|
| D1 — three consecutive runs, zero manual fixes | manual / P1 | **Not met.** Real MCP/Civitai/ComfyUI/Gallery evidence for sentence 1; resource preparation only for sentence 2; retained-evidence audit only for sentence 3. No mocks. |
| D2 — CTY has seen three images | owner-demo / P1 | **Pending.** Only one image exists; no owner receipt. Hermes preparation/transport evidence is separate from CTY delivery and judgement. |

## Actual media for Producer

Only sentence 1 has a PNG: job **`9495fee6-bf29-4968-93bd-d240df3f0062`**,
Gallery **image 4470**, canonical **artifact 3885**. Selected `default_lora` /
`sdxl`, trigger `sysdeep_louise`; full resource/download/parameter evidence is in
run-1.json. [Uploaded actual PNG](http://127.0.0.1:3100/api/attachments/858050c5-b27d-4383-9fa5-6304c430e0c4/content),
work product `838c5c2d-ed42-4027-8c22-d52e19092c29`.

[Actual Gallery URL](http://127.0.0.1:8001/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png);
relative path `2026-12-04/ComfyUI_00272_9495fee6_0.png`; host path
`/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png`.
**972,149 bytes**, **768 × 1024**, SHA-256
`19a4b86bc416058c133b857bfa2cf0d87b96234f4df5c134e54b7637e4fbb3f1`.
The uploaded bytes equal the retained registered-MCP bytes and embedded graph.
**Sentences 2/3 have no job, image, artifact or PNG locators.** Three actual PNGs
cannot be handed off from this invalid series; no historical substitute is used.

The [combined Hermes handoff](http://127.0.0.1:3100/api/attachments/ff3afc5a-d7d0-4a24-81d3-ddd056680156/content)
via `paperclip-hermes-notify` resumed mapped session `20261204_163800_cd2d0ffe`.
Hermes retained these actual results/locators, but reports
`not_found: ["send_message"]`; no Discord message ID or CTY receipt. D2 remains
pending. No notification repair or replacement generation was attempted.

## Verification and next ownership

No Backend/MCP/frontend suite or frontend build ran for this predecessor-invalid
closeout, as explicitly directed. Existing baseline failures were not reassessed
or repaired. No new tests or behavior changes. Current checks cover retained
evidence, uploaded PNG identity and source equality; no new service/generation
result is claimed. All prior raw evidence remains available on its producing card.

Deviation: client input failure prevented sentence 2; the series was invalidated
without correction and sentence 3 withheld. Counts remain **0 product fixes,
0 task rejections, 1 aborted execution**. No count reset, product edit, transport
repair or extra generation. [QA AID-282](/AID/issues/AID-282) owns the verdict;
[Producer AID-283](/AID/issues/AID-283) owns disposition, direct media delivery and
any separate client-preflight correction/full three-sentence restart under
[AID-264](/AID/issues/AID-264).
