# p2-15 · Producer disposition, series 1

2026-12-04 · [Producer AID-283](/AID/issues/AID-283)

**Rejected: D1 NOT MET / D2 PENDING. Phase 2 remains active.**
Producer concurs with [independent QA](review.md). Completion of the three
execution cards did not establish three successful results. This records an
adverse disposition and bounded correction path, not Phase 2 acceptance.

| Original Done when | Actual result |
|---|---|
| D1 — three consecutive runs, zero manual fixes | **NOT MET.** Sentence 1 reached one zero-fix image with both new verified downloads. Sentence 2 sent no `generate`; sentence 3 was correctly NOT RUN. Two-LoRA and non-SDXL image evidence is absent. |
| D2 — CTY has seen the three images | **PENDING.** Only one image exists. No owner receipt for this series is retained; aesthetics remain CTY's judgment. |

## Evidence accepted as an accurate adverse record

QA **`eda9087ebb0d6ba86321d9e36cf95c60202ccad9`** reviews combined evidence
**`a7212f33d4fe88879ebe7fd1abf95c02dd663641`**. Producer independently checked
the following; the original run evidence and review remain unchanged.

- Uploaded QA review exactly matches committed bytes. Original sentence-2 SDK
  archive: **142,944 bytes**, SHA-256
  `6b2087a3004f439c56c22bf188f9399208a70e21aa443419e8f90f76eb1f81a4`.
  Its sent wire has 14 tool calls and **zero `generate` requests**. The observed
  long terminal-input failure is retained; its precise OS cause is unproved.
  No product defect or successful two-LoRA application is inferred.
- Original [sentence-1 PNG](/api/attachments/858050c5-b27d-4383-9fa5-6304c430e0c4/content):
  **972,149 bytes**, **768 × 1024**, SHA-256
  `19a4b86bc416058c133b857bfa2cf0d87b96234f4df5c134e54b7637e4fbb3f1`.
  Attachment bytes/hash, signature and all PNG chunk CRCs agree. Job
  **`9495fee6-bf29-4968-93bd-d240df3f0062`**, image **4470**, canonical
  artifact **3885**. Retained binding selects `default_lora` / `sdxl`, checkpoint
  **89**, LoRA **90**, applied `sysdeep_louise`; QA independently checked the
  canonical/embedded graph, full new downloads and loader edges.
- All inputs outside `docs/**` equal accepted product
  **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`** at pre-series, execution,
  evidence and QA refs listed in [review](review.md). Distinct sessions, order
  and boundaries remain in the JSONs. Only sentence 1 has a successful result.

Actual Gallery URL:
`http://127.0.0.1:8001/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png`;
host path `/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png`.
Sentences 2/3 have no generation job, image, artifact or PNG. No substitute exists.

Producer ran no project MCP calls, generation, downloads, service intervention,
full suites/build or new tests. Checks were retained-wire/attachment/source
inspection. Applicable no-new-failures evidence and runtime-launch limits remain
as recorded by QA; no p2-15 final-suite run or fresh loaded-service claim is made.

## Bounded correction and live continuation

Carry **1 task rejection, 1 aborted execution, 0 product fix attempts and
0 failed blocker fixes**. Correction attempt 1 targets scratch-client request
ingestion only; it is not a product repair or another exit run.

[Coding AID-284](/AID/issues/AID-284) →
[independent QA AID-285](/AID/issues/AID-285) →
this existing [Producer AID-283](/AID/issues/AID-283), using native blockers.
The [correction spec](../p2-15a-client-transport/task.md) requires complete
Unicode argument transport and a real non-saving read-only MCP call, with
durable exact client source/hash. No generation, downloads, resource selection,
product/test edits, service restart or notification repair is authorized there.
Coding is released after publication/readback; Producer resumes on QA's actual
verdict, with no polling or new start vote.

After reviewed correction, Producer dispatches **all three fixed sentences
again**, in order, each on a new native Coding issue/session. Use a separate
series-2 evidence directory; keep these original files unchanged. Sentence 1
must download another genuinely new checkpoint and LoRA, without deleting or
forcing replacement of existing models. Sentence 2 must prove both LoRA loaders
and complete triggers; sentence 3 must prove a non-SDXL family. Independent QA
follows the series; this Producer card retains disposition/media ownership.
After a failed correction, retain findings/counts and correct only this blocker.
Two unsuccessful fixes of this blocker or three total task rejections stop for
CTY options/recommendation before another correction.

## Delivery and publication boundary

Only the one existing PNG and actual adverse result can be handed to Hermes
now. Prior mapped-conversation handoffs report missing `send_message`, with no
Discord message ID or CTY acknowledgement. The current report/transport result
is retained on this card. A handoff is not owner receipt; missing automated
transport does not prove the authorized direct media route failed or create a
notification-repair gate. D2 and aesthetics remain pending.

Publish exact reviewed evidence and this disposition/spec/state documentation
only; product inputs remain accepted-p2-14-equal. Publication SHA, remote file-byte
readback, uploaded disposition/audit and commit work products are recorded on
this card. Preserve unrelated WIP and the runtime lock. Both original checklist
boxes stay open; Phase 3 is not started. No new memory entry is warranted before
the client correction is verified; existing provenance/source rules still apply.
