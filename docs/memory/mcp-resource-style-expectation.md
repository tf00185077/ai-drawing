---
name: mcp-resource-style-expectation
description: "Tell the owner when resource acquisition, generation, or saving a shared style requires agent judgment or manual work."
metadata:
  type: project
  curated_on: "2026-12-10"
---

## Context

The owner expects resource acquisition, generation from selected resources, and
saving a reusable style to use registered MCP tools where available. A saved
style should be selectable from both Discord's `/draw` and Prompt Workbench.

## Why

The owner relies on these actions having known entry points and observable
results. A saved graph can be reusable through custom generation while a
selectable style requires a record shared by the intended clients.

## How to apply

Tell the owner up front when the requested action requires agent judgment or
manual work beyond the MCP contract. Name the step and reason, such as resolving
an image's resource IDs, acquiring a file outside the downloader, assembling an
unsupported model's graph, or writing a workflow file. Report which action
completed and where the result is available.

## Evidence

- Owner direction in Codex on 2026-12-10.
- [Registered MCP tools](../mcp.md#tools) and [Workbench recipe operations](../prompt-dashboard.md#recipe-documents).
- [Discord preset composition](../../style_presets/README.md#compose-and-replay).
