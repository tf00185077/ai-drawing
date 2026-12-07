---
name: compute-target-and-resource-scope
description: "The Backend resource list describes the Backend host only; a smoke image does not show where training ran."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

`GET /api/generate/available-resources` takes no target and lists the Backend host's files. Post-training smoke generation picks its own target, independent of where training ran.

## Why

Agents have read worker readiness from the Backend list, and assumed a worker smoke image meant training ran on the worker.

## How to apply

Do not infer worker models from the Backend list. Check where training ran from the training job. Keep managed LoRA relative paths (`AI-Drawing/<run>/…`) instead of shortening them to basenames.

## Evidence

- [Generation API](../../backend/app/api/generate.py) — available-resources.
- [Resource scanners](../../backend/app/core/resources.py).
