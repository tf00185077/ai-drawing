# p2-12 · Any number of LoRAs

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

Purpose: remove the remaining LoRA-count restriction in the one-sentence flow,
after [p2-11 acceptance](../p2-11-fix-blockers/acceptance.md).

Delivery chain: [Coding AID-267](http://127.0.0.1:3100/AID/issues/AID-267)
→ [QA AID-269](http://127.0.0.1:3100/AID/issues/AID-269)
→ [Producer AID-270](http://127.0.0.1:3100/AID/issues/AID-270), with native prerequisites.

## Task

Let resource-ID `generate` take any number of LoRAs. Today it accepts 0 or 1 and wires one `LoraLoader` into `default_lora` (`backend/app/services/resource_generation.py`). Prove it with two.

## Do

- Request, resource binding and record accept a list of LoRAs with no fixed upper limit.
- Workflow wiring chains one LoRA loader per selected LoRA, each with its own strengths.
- Trigger words of every selected LoRA are applied (existing p2-08 rules, in selection order); the job records every LoRA and what was applied.

Inputs: [MCP](../../mcp.md), [explicit-list semantics](../../memory/explicit-lora-list-semantics.md),
[resource locators](../../memory/resource-id-loader-resolution.md),
[validation boundary](../../memory/registered-mcp-validation-boundary.md),
and [runtime source guidance](../../memory/runtime-source-contract-verification.md).
Choose two compatible LoRAs with recorded trigger words through MCP; do not infer
compatibility from names. Keep family expansion for p2-13.

## Do not

- Add LoRA weighting heuristics, conflict detection or automatic strength tuning.
- Change single-LoRA or no-LoRA behavior beyond what the list needs.

## Done when

- [x] Real run: one checkpoint + two LoRAs through MCP; the image's Gallery record shows both LoRAs and both sets of trigger words; zero manual fixes. [Evidence](evidence.json), [QA D1](review.md#checklist).
- [x] One offline test with two LoRAs checks the wired graph and the record. [Test and QA run](review.md#verification-and-boundaries).
- [x] No constant or schema limit caps the LoRA count (code check in the review). [QA D3](review.md#checklist).
- [x] No new test failures compared with `main` before the task. [Current comparison](manifest.md#verification-commands-and-results), [QA D4](review.md#checklist).

Separate [Producer acceptance](acceptance.md): accepted product `4fabe470`.

Delivery: exact candidate SHA, `manifest.md` with the checklist and real
job/resource/workflow/trigger/parameter/image/Gallery evidence, and `used.md`
listing the services/tools actually used (input to p2-14). Upload the retrieved
image and raw evidence to the Coding card; keep committed evidence small.

## Limit

One working day, about 300 non-test lines.
