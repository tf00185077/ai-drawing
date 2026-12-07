---
name: gallery-resource-provenance
description: "The legacy image `lora` field holds one value; read the artifact's resource binding for all selected LoRAs."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

With several LoRAs, the legacy Gallery image row's scalar `lora` shows only the last loader. The full ordered binding is stored in the canonical artifact's metadata.

## Why

Reading the scalar suggests earlier LoRAs were dropped; prompt triggers alone do not prove a loader ran.

## How to apply

Through `gallery_get` on the artifact ID, decode `workflow_metadata.metadata_json.resource_binding` and check each resource and strength against `workflow_json`'s loader chain.

## Evidence

- [Recording](../../backend/app/core/recording.py) — `save` stores binding and scalar separately.
- [Regression](../../backend/tests/test_resource_defaults.py) — `test_two_resource_loras_chain_in_selection_order_and_persist_full_application`.
