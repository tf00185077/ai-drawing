---
curated_on: 2026-12-03
---

# Which callers need updating when MCP discovery changes?

## Context

When adding, replacing or removing an MCP intent, inspect the retained SDK smoke
driver as well as `tool_catalog.py`, server registration and catalog tests.
`scripts/mcp_smoke_mac.py` independently checks the discovered tool count and
required names before yielding its initialized client. It also checks the Gallery
content contract from discovery.

## Why

The smoke driver is an actual MCP client used for original/revision/Gallery
qualification. A valid catalog extension can still prevent that client from
making its first call if the driver's explicit discovery expectation is stale.
Passing only catalog and new-feature tests does not establish client compatibility.

## How to apply

Update the driver's expectation for the authorized catalog change and preserve
its required-tool, content, envelope, lineage and interruption checks. Keep an
independent expected contract; do not derive the expected count from the response
being checked or remove discovery validation. Include the retained smoke-driver
and interruption feature regressions in affected checks. Follow the settled
verification scope for full qualification and correction rounds.

## Evidence

- [SDK session discovery](../../scripts/mcp_smoke_mac.py) before `yield client`.
- [Retained driver checks](../../mcp-server/tests/test_smoke_driver.py), especially
  `test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip`.
- [Interruption checks](../../mcp-server/tests/test_smoke_interruption.py).
- [Catalog contract](../../mcp-server/tests/test_tool_catalog.py) and
  [verification scope](../decisions/verification-scope.md).
