---
curated_on: 2026-12-03
metadata:
  captured_on: 2026-12-03
---

# Can an availability name identify an exact resource ID?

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
do not scan/hash the full library to answer one ID request. This is the specified
p2-07 boundary, now source-accepted after independent delivery review. Acceptance
does not establish deployment, live files on a worker or model compatibility in art.

## Evidence

- [Availability helpers](../../backend/app/core/resources.py):
  `list_model_files_in_dirs`, `list_checkpoints`, `lora_catalog`.
- [Resource-bound generation task](../tasks/p2-07-resource-workflow-selection/task.md).
- [Independent interface assessment](../tasks/p2-07-resource-workflow-selection/kickoff-review.md).

- [Accepted exact-ID implementation](../tasks/p2-07-resource-workflow-selection/acceptance.md).
