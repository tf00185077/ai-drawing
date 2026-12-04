---
name: registered-mcp-validation-boundary
description: "Registered MCP schema rejection and Backend resource validation return different error codes."
metadata:
  type: project
  curated_on: "2026-12-04"
---

## Context

Registered MCP validates its closed generate/resource selector schema before it
constructs an HTTP request. That layer returns the existing common-envelope
`request_validation_failed` with a fixed safe hint. A selection that reaches
Backend validation uses the domain code `invalid_resource_selection`.

## Why

An input rejected before HTTP cannot produce the Backend's domain error.
Expecting that code at both boundaries misidentifies a working MCP schema guard
as a failed resource-selection rule.

## How to apply

When specifying or extending resource selectors, distinguish MCP schema errors
from Backend domain errors. Check the registered MCP path before requiring an
exact code; preserve its pre-HTTP rejection and fixed safe hint.

## Evidence

- [Registered validation](../../mcp-server/mcp_server/server.py),
  `call_tool` resource-selection branches and `_validation_result`.
- [Executable registered guard](../../mcp-server/tests/test_resource_generation.py),
  `test_registered_selection_schema_is_strict_and_never_echoes_bad_values`.
- [Backend resource validation](../../backend/app/services/resource_generation.py),
  `validate_resource_mode` and `ERRORS`.
