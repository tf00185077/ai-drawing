# p2-10 · Real-run baseline

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply (no kickoff review, checklist-only QA).

## Task

Give an agent sentence 1 from [p2-15](../p2-15-phase-exit/task.md) and let it go from the sentence to a retrieved image using only today's MCP tools: Civitai search → download → register → generate → retrieve. Record every manual fix.

## Do

- Run on the Mac with the accepted main and the real Civitai API, ComfyUI and Gallery.
- When the flow stops, make the smallest manual fix that lets it continue and log it: step, what failed, what the human did. A manual fix is any human action, retry, workaround or call outside MCP.
- Log which Backend services and MCP tools the run actually used.

## Do not

- Change any product code, test or workflow.
- Retry silently, or pick an easier sentence.

## Done when

- [ ] One image and its Gallery ID, from sentence 1.
- [ ] `manual-fixes.md`: one row per manual fix (step, failure, fix). Zero rows is a valid result.
- [ ] `used.md`: the services and tools the run touched.

## Limit

Half a day. If the flow cannot reach an image at all, stop, record where and report.
