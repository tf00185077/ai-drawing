---
curated_on: 2026-12-03
metadata:
  captured_on: 2026-12-03
---

# Do two pytest selectors establish two distinct modules?

## Context

Backend and MCP feature tests can share a basename. Isolated runners may add both
source roots and alter import state. Even with the repository's importlib setting,
a combined invocation in that setup has collected the same Backend module for
both requested paths. Passing totals alone did not reveal the duplicated coverage.

## Why

A command can name both layers while executing one module twice. Adding its total
to a separate layer run overstates distinct coverage and can hide a missing check.

## How to apply

When selecting same-basename tests across layers, verify actual collected module
origins and node IDs under the real runner, or run the modules separately with the
appropriate layer setup. Preserve import/root isolation; do not assume an import
mode alone resolves every runner collision. Report repeated or overlapping checks
as such rather than adding them into a distinct-feature total.

## Evidence

- [Independent collection assessment](../tasks/p2-07-resource-workflow-selection/review-round-1.md),
  Actual commands and results; the separate full suites cover both actual modules.
- [Repository pytest configuration](../../pytest.ini), `--import-mode=importlib`.
- [Isolated test runner](../../tools/offline_pytest.py).
