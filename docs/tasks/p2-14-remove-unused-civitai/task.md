# p2-14 · Remove unused Civitai code

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) Remove · execution rules apply.

Purpose: remove the unused Civitai feature paths after
[p2-13 acceptance](../p2-13-any-base-model/acceptance.md), preserving the proven flow.

## Task

Delete the Civitai code that the real runs of p2-10…p2-13 did not use, with its tests, so Phase 2 leaves the project smaller.

## Do

- Keep: every service and tool listed in the `used.md` files of p2-10…p2-13.
- Delete the rest, at least: recipe import, recipe variants, variation sets, generate-like (`civitai_recipe_*`, `civitai_easy`), the local identity ledger and source aliases replaced by the resource record (`civitai_local_identity_ledger`, `civitai_source_alias_*`), and the Phase 1 Civitai tools replaced by the new ones. Remove their API routes, MCP tools, tests and doc references.
- Database tables of deleted features stay in place (no migration in this task).

Inputs: p2-10, p2-11a, p2-12 and p2-13 `used.md`, p2-11b's manifest, and
[MCP discovery consumers](../../memory/mcp-discovery-runtime-consumers.md).
Keep the currently used `civitai_resource_acquire` intent and its acquisition
route in `api/civitai_easy.py`; the unused generate-like service has the same basename.

## Do not

- Delete models, datasets, outputs or Gallery records.
- Rewrite kept code; delete anything that is in a `used.md`.

## Done when

- [ ] A list of deleted files, routes and tools; Civitai service count below today's 23.
- [ ] Frontend build passes; no new test failures compared with `main` before the task (deleted tests do not count).
- [ ] One real rerun of sentence 1 through MCP with zero manual fixes.

## Limit

One working day.

The general roadmap line cap needs a removal-size decision before implementation:
[concrete inventory and pending CTY choice](http://127.0.0.1:3100/AID/issues/AID-264#document-p2-14-size-decision).
No bulk-deletion exception is assumed.
