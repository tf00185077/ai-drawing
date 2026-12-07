---
name: explicit-lora-list-semantics
description: "Too many LoRAs for a template fails only on the queued job, after submit was acknowledged."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

The omitted-vs-`[]` rule is in [MCP → Explicit LoRA list](../mcp.md#rules-agents-get-wrong). The loader-count check runs during queued compilation, not on submit, so an oversized list is acknowledged with a job ID.

## Why

A caller that stops at the submit response believes an oversized list was accepted.

## How to apply

Never truncate or reshape a caller's list. After submitting, follow the job ID to catch a capacity failure.

## Evidence

- [Workflow parameter application](../../backend/app/core/workflow.py) — loader-count validation.
- [Queued generation](../../backend/app/core/queue.py) — compiles parameters before ComfyUI submission.
