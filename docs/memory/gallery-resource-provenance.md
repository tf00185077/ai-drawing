---
name: gallery-resource-provenance
description: "Read the canonical artifact binding for all selected LoRAs; the legacy image field is a scalar."
metadata:
  type: project
  captured_on: "2026-12-04"
  curated_on: "2026-12-04"
---

## Context

Resource-ID generation stores the ordered resource binding and applied defaults
in the canonical artifact's metadata, together with the compiled workflow.
The legacy Gallery image row has only one `lora` field; a multi-LoRA graph can
leave that scalar showing the last loader while the complete binding is intact.

## Why

Treating the image scalar as the selected list loses provenance or falsely
suggests earlier LoRAs were omitted. A prompt containing both triggers alone
does not prove both loaders ran.

## How to apply

Follow the job's canonical artifact ID and inspect
`workflow_metadata.metadata_json.resource_binding` (decode the JSON string) and
`workflow_metadata.workflow_json` through `gallery_get`. Check every selected
resource, strength and applied trigger against the loader chain; use the image
row for its actual fields. Preserve the separate image and artifact identities.

## Evidence

- [Recording](../../backend/app/core/recording.py): `save` persists the resource binding in artifact metadata and the legacy scalar separately.
- [Gallery projection](../../backend/app/api/gallery.py): artifact details expose workflow/metadata JSON; image details expose the scalar.
- [Registered MCP regression](../../backend/tests/test_resource_defaults.py): `test_two_resource_loras_chain_in_selection_order_and_persist_full_application`.
