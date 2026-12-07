---
name: registered-mcp-validation-boundary
description: "Registered MCP schema rejection and Backend resource validation return different error codes."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

Registered MCP rejects invalid resource selectors before any HTTP request, with `request_validation_failed` and a fixed safe hint. Only selections that reach the Backend get `invalid_resource_selection`.

## Why

Expecting the Backend code at the MCP boundary misreads a working schema guard as a failed rule.

## How to apply

When specifying or extending selectors, name which boundary each error comes from; keep the pre-HTTP rejection and its fixed hint.

## Evidence

- [Registered validation](../../mcp-server/mcp_server/server.py) — `_validation_result`.
- [Backend validation](../../backend/app/services/resource_generation.py) — `ERRORS`.
