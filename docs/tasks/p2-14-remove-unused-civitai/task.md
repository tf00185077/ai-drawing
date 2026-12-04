# p2-14 · Remove unused Civitai code

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) Remove · execution rules apply.

## Task

Delete the Civitai code that the real runs of p2-10…p2-13 did not use, with its tests, so Phase 2 leaves the project smaller.

## Do

- Keep: every service and tool listed in the `used.md` files of p2-10…p2-13.
- Delete the rest, at least: recipe import, recipe variants, variation sets, generate-like (`civitai_recipe_*`, `civitai_easy`), the local identity ledger and source aliases replaced by the resource record (`civitai_local_identity_ledger`, `civitai_source_alias_*`), and the Phase 1 Civitai tools replaced by the new ones. Remove their API routes, MCP tools, tests and doc references.
- Database tables of deleted features stay in place (no migration in this task).

## Do not

- Delete models, datasets, outputs or Gallery records.
- Rewrite kept code; delete anything that is in a `used.md`.

## Done when

- [ ] A list of deleted files, routes and tools; Civitai service count below today's 23.
- [ ] Frontend build passes; no new test failures compared with `main` before the task (deleted tests do not count).
- [ ] One real rerun of sentence 1 through MCP with zero manual fixes.

## Limit

One working day.
