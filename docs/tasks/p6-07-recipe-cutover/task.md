# p6-07 legacy recipe conversion and retirement

Use the [approved cutover sequence](../../roadmap/PHASE-6.md#2-define-the-recipe-and-migrate-the-legacy-data),
[retirement inventory](../../roadmap/PHASE-6.md#remove),
and [Windows source inventory](../p6-00-windows-first-check/task.md).

- [ ] Add the pre-cutover converter in `backend/scripts/migrate_prompt_recipes.py`.
  Read validated contained files from the inventoried external library and
  deployed preset root. Refuse a non-finalized source, invalid paths, duplicate
  IDs, or existing destination JSON. Validate every resulting document before
  creating files in the checkout. Keep exact raw preset data, fragment
  snapshots, stored renders, revisions, archive state and graph selection.
- [ ] Verify the converter on copies before touching the actual sources.
  Compare all 18 recipe IDs with the inventory. Preserve blank preset
  comma slots and profile order, both stored and composed Niji renders,
  graph sidecar bytes, and human notes. Record unresolved editable bindings.
- [ ] In recipe compose use frozen snapshots, or preserve profile and explicit
  override precedence with the existing pure preset logic. Replay selects
  the migrated original ID and named profile or base sidecar, and uses the
  current local saved workflow queue without overrides.
- [ ] Prepare the retirement changes named in the phase spec. Replace the
  two Discord handlers over the migrated presets, retire duplicate readers,
  writers, old front-end combination operations and MCP tools with their
  affected tests. Keep the entry/category write guard, supplied-fragment
  compose and source files. Update notes to their canonical recipe path
  and refresh matching topic documentation.
- [ ] For cutover, stop the Backend and legacy writers and drain their queues.
  Run the converter from the last pre-cutover revision against the verified
  source roots. Apply the reviewed retirement and remove the converter in the
  same final diff. Stage source coverage, unresolved entries, notes and
  sidecar verification for human review before committing or restarting.
  Use the approved Git revert procedure for rollback.
- [ ] Verify the two Discord-compatible API responses (whitespace content
  with omitted profile, named profile with explicit overrides). Verify one
  migrated named replay and the base-only preset, comparing the recorded
  graph with the selected sidecar and checking both sidecar hashes.
