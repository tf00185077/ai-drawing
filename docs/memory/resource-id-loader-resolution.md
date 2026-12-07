---
name: resource-id-loader-resolution
description: "Resolve a resource ID from its stored path; availability names do not identify the selected file."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

Decision: exact-ID generation resolves the selected `DownloadedResource` row's stored path against the configured role roots and supported locator forms. The availability helpers (`list_checkpoints`, `lora_catalog`) deduplicate names and are not resolvers.

## Why

Looking up a displayed basename can pick a different same-name file; calling the full LoRA catalog to resolve one ID scans and hashes unrelated models.

## How to apply

Refuse missing, escaping or ambiguous bindings instead of substituting a namesake. Do not scan the whole library to answer one ID. This says nothing about files on a worker.

## Evidence

- [Availability helpers](../../backend/app/core/resources.py).
- [Exact-ID implementation](../../backend/app/services/resource_generation.py).
