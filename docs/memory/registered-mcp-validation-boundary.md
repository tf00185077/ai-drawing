---
curated_on: 2026-12-03
metadata:
  captured_on: 2026-12-03
---

# Which layer owns a resource-selection validation error?

## Context

Registered MCP validates its closed generate/resource selector schema before it
constructs an HTTP request. That layer returns the existing common-envelope
`request_validation_failed` with a fixed safe hint. A selection that reaches
Backend validation uses the domain code `invalid_resource_selection`.

## Why

Both boundaries reject malformed input safely, but their accepted error codes
are different. Requiring a single domain code for every layer can contradict an
unchanged MCP guard without improving the product or default-application behavior.

## How to apply

When specifying or extending resource selectors, preserve the strict shape and
no-effect/private-error guarantees in both schemas. State the registered MCP
schema-error exception explicitly alongside Backend domain errors. Check the
registered path before requiring an exact code, and preserve pre-HTTP validation
and safe hints; do not weaken the guard or change an unrelated contract implicitly.

## Evidence

- [Registered validation](../../mcp-server/mcp_server/server.py),
  `call_tool` resource-selection branches and `_validation_result`.
- [Executable registered guard](../../mcp-server/tests/test_resource_generation.py),
  `test_registered_selection_schema_is_strict_and_never_echoes_bad_values`.
- [Accepted resource-binding task](../tasks/p2-07-resource-workflow-selection/task.md),
  fixed Backend/MCP errors and the registered schema exception.
