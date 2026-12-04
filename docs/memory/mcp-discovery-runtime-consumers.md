---
name: mcp-discovery-runtime-consumers
description: "The SDK smoke driver has its own MCP discovery expectations alongside the tool catalog."
metadata:
  type: project
  curated_on: "2026-12-04"
---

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

Update the driver's expected count and required names alongside the catalog.
Keep these expectations independent of the discovery response and retain the
Gallery content check. Follow the task's real-run requirements to verify the
changed client path.

## Evidence

- [SDK session discovery](../../scripts/mcp_smoke_mac.py) before `yield client`.
- [Tool catalog](../../mcp-server/mcp_server/tool_catalog.py) and the catalog block
  in [mcp.md](../mcp.md).
