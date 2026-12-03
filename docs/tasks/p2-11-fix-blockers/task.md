# p2-11 · Fix blockers

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

## Task

Remove each manual fix recorded in [p2-10](../p2-10-real-run-baseline/task.md) `manual-fixes.md` with the smallest product change that lets that step run through MCP alone.

## Do

- One fix per row of `manual-fixes.md`. Split into p2-11a, p2-11b… if there are several.
- If a row is "a model already on disk cannot be used", fix only that case (reuse when the file's hash matches); do not revive p2-09's general registration design.
- Add one test per fixed behavior.

## Do not

- Fix anything not in `manual-fixes.md`. Put other findings in the [backlog](../BACKLOG.md).
- Refactor, rename or add tests to code the run did not trip on.

## Done when

- [ ] For each row: a real rerun of that step through MCP with zero manual fixes (job/Gallery ID or tool output as evidence).
- [ ] One test per fix; full Backend and MCP suites pass once.

## Limit

One working day and about 300 non-test lines per fix. The same blocker failing after two fix attempts stops for a CTY decision.
