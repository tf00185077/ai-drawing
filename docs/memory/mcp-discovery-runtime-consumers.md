---
curated_on: "2026-12-04"
---

# Which callers need updating when MCP discovery changes?

## Context

When adding, replacing or removing an MCP intent, inspect the SDK smoke driver as
well as `tool_catalog.py`, server registration and the catalog block in `docs/mcp.md`.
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
being checked or remove discovery validation. Check the change with one real
driver run.

## Evidence

- [SDK session discovery](../../scripts/mcp_smoke_mac.py) before `yield client`.
- [Tool catalog](../../mcp-server/mcp_server/tool_catalog.py) and the catalog block
  in [mcp.md](../mcp.md).
