# p2-12 · Any number of LoRAs

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

## Task

Let resource-ID `generate` take any number of LoRAs. Today it accepts 0 or 1 and wires one `LoraLoader` into `default_lora` (`backend/app/services/resource_generation.py`). Prove it with two.

## Do

- Request, resource binding and record accept a list of LoRAs with no fixed upper limit.
- Workflow wiring chains one LoRA loader per selected LoRA, each with its own strengths.
- Trigger words of every selected LoRA are applied (existing p2-08 rules, in selection order); the job records every LoRA and what was applied.

## Do not

- Add LoRA weighting heuristics, conflict detection or automatic strength tuning.
- Change single-LoRA or no-LoRA behavior beyond what the list needs.

## Done when

- [ ] Real run: one checkpoint + two LoRAs through MCP; the image's Gallery record shows both LoRAs and both sets of trigger words; zero manual fixes.
- [ ] One offline test with two LoRAs checks the wired graph and the record.
- [ ] No constant or schema limit caps the LoRA count (code check in the review).
- [ ] No new test failures compared with `main` before the task.

## Limit

One working day, about 300 non-test lines.
