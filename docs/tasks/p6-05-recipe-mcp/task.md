# p6-05 MCP generate from recipe

Read the [approved MCP intent](../../roadmap/PHASE-6.md#4-complete-the-workbench-and-the-mcp-intent)
and the [Windows First check](../p6-00-windows-first-check/task.md).

- [ ] Register `generate_from_recipe(recipe_id)` in the MCP catalog and use
  the catalog-driven server registration. The wrapper calls the Backend
  through `BackendClient.post("recipes/generate", json={"recipe_id": recipe_id})`
  once, returning the job ID and current status through the standard envelope.
  Use the usual `wait_for_job` and `gallery_get` follow-up.
- [ ] Cover exactly one submission by ID and the standard actionable Backend
  error with the registered transport fixture in `test_intent_boundary.py`.
  Add the tool to `docs/mcp.md`. All legacy retirements remain in cutover.
- [ ] Run focused and full MCP suites on Windows. Verify the live route
  separately with the Workbench and MCP exit series once recipe generation
  and the production checkout are ready.
