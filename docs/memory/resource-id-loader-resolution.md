---
name: resource-id-loader-resolution
description: "Availability names do not identify the exact file selected by a resource ID."
metadata:
  type: project
  curated_on: "2026-12-04"
---

## Context

The Backend's checkpoint availability listing deduplicates filenames across
configured roots. `lora_catalog` scans its supported root/managed-run forms and
may hash duplicate locators to decide which names to expose. These are existing
availability helpers, not resolvers for a selected `DownloadedResource` row.

## Why

Looking up a resource by a displayed basename can select a different same-name
file. Calling the whole LoRA catalog to resolve one ID can also scan/hash unrelated
models. A name being available does not establish which registered path it means.

## How to apply

Keep availability callers on their existing helpers. For exact-ID generation,
resolve the selected row's stored path against the configured role roots and
supported loader locator forms, checking every candidate for that same locator.
Refuse missing, escaping or ambiguous bindings rather than substituting a namesake;
do not scan/hash the full library to answer one ID request. This says nothing about
live files on a worker or artistic compatibility.

## Evidence

- [Availability helpers](../../backend/app/core/resources.py):
  `list_model_files_in_dirs`, `list_checkpoints`, `lora_catalog`.
- [Exact-ID implementation](../../backend/app/services/resource_generation.py).
