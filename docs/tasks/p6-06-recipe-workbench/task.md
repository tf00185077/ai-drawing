# p6-06 Workbench recipe editor and result

Follow [Phase 6](../../roadmap/PHASE-6.md#4-complete-the-workbench-and-the-mcp-intent).
Consume the [foundation](../p6-01-recipe-foundation/task.md) and
[recipe generation](../p6-03-recipe-generation/task.md) API contracts.

- [ ] Add the recipe API types in `frontend/src/types/api.ts` and the existing
  `promptLibraryApi.ts` boundary. Read the quoted ETag and send `If-Match`
  plus `expected_revision`. Keep safe recovery hints in error state. Preserve
  the latest editor on conflict and provide its existing reload action.
- [ ] Use the existing Workbench selector and fragment panels to load, update,
  archive, restore and append a recipe. Use the frozen snapshots for rendering
  and appending. Refresh an entry snapshot only when explicitly requested.
  Use existing duplicate handling and preserve the incoming order. Show
  missing settings on migrated drafts, and compose/replay on migrated presets.
  Remove the old combination toolbar and propagation feedback at cutover.
- [ ] Render recipe metadata in `GenerationPanel.tsx`. Page both installed
  and available resources, dedupe by exact ID, and filter by family, role and
  availability. Preserve the selected template when another input makes it
  incompatible, showing the required change. Display fixed components and
  live/fallback options, ordered allowed LoRA strengths and optional visible
  trigger insertion. Use fixed decimal seed strings and explicit empty LoRAs.
- [ ] On submit, capture a snapshot and keep the response job ID. Poll
  `/api/generate/job/{job_id}` one request at a time. Retry the same read on
  failure and guard stale responses on replacement and unmount. Stop polling
  on a terminal state and show safe message/code/hint. On completion locate
  the single canonical SaveImage PNG by `artifacts[].id`, read its Gallery
  detail and use `artifact_url` for the image and original link. Use
  `can_save_as_recipe` to enable save from the returned canonical ID. Explain
  missing or ineligible results.
- [ ] Add one focused test for same-job poll recovery and one for save using
  the canonical artifact with previews present after editor changes.
  Run `npm --prefix frontend test` and `npm --prefix frontend run build`.
  Use the actual Workbench with the local Windows service
  for the end-to-end checks prescribed by Phase 6.
