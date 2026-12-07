---
name: gallery-artifact-identity-and-locators
description: "Completed images may lack a canonical artifact or a usable path/URL; never manufacture either."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

The two ID namespaces are in [MCP rules](../mcp.md#rules-agents-get-wrong). Beyond that: completed legacy images (including training-smoke references) can have no canonical artifact, and artifact URLs/local paths may be null. A stored path outside the Backend Gallery root has no Gallery URL.

## Why

The current writer creates both rows, but supported reads still return legacy shapes. Re-rooting a basename or building a static URL can point to another file or promise a retrieval that cannot happen.

## How to apply

Keep nullable identities and locators null. Build paths/URLs only through the supported Gallery mappings. A completed job does not prove the file is retrievable.

## Evidence

- [Gallery mappings](../../backend/app/api/gallery.py) — `_to_image_url`, `_artifact_local_path`.
- [Training smoke references](../../backend/app/services/lora_smoke.py).
