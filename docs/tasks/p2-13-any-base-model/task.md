# p2-13 · Any base model

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

Purpose: complete the family-selection part of the one-sentence flow after
[p2-12 acceptance](../p2-12-multi-lora/acceptance.md), retaining its uncapped LoRA list.

Delivery chain: [Coding AID-272](http://127.0.0.1:3100/AID/issues/AID-272)
→ [QA AID-273](http://127.0.0.1:3100/AID/issues/AID-273)
→ [Producer AID-274](http://127.0.0.1:3100/AID/issues/AID-274), with native prerequisites.

## Task

Stop hard-coding the SDXL family in resource-ID generation, so that supporting a new Civitai base model needs only a mapping row and a workflow template. Then add one non-SDXL family to prove it.

Today the mapping table is `WORKFLOW_FAMILIES` in `backend/app/services/resource_records.py` and `resource_generation.py` rejects any family other than `sdxl` and chooses only `default`/`default_lora`.

## Do

- Choose the template from the workflow manifests by the resources' `model_family`, txt2img capability and LoRA count (works with p2-12's list).
- Base model with no mapping or no template → "no matching workflow" listing the supported families.
- Add the first non-SDXL family: **Anima** (its txt2img/LoRA templates are already in `backend/workflows/`), unless CTY names another. Add it in a separate commit that changes only the mapping table and workflow files.

Inputs: [family loaders](../../memory/model-family-loader-compatibility.md),
[exact resource locators](../../memory/resource-id-loader-resolution.md),
[Gallery provenance](../../memory/gallery-resource-provenance.md),
[runtime source guidance](../../memory/runtime-source-contract-verification.md),
and [MCP](../../mcp.md). Existing Anima templates include `anima` and
`gen_txt2img_anima_lora_model_only`; use their actual split loaders and manifests.

## Do not

- Add templates or mappings for other families "while here"; each later family is its own small change.
- Rewrite the existing templates or the loader rules beyond what selection needs.

## Done when

- [x] Real run: a non-SDXL checkpoint + LoRA from Civitai through MCP to a Gallery image; zero manual fixes. [Anima proof: Gallery 4467 / artifact 3882](acceptance.md).
- [x] The commit that adds the family touches only the mapping table and workflow files. [Mapping-only `cd8bca92`](review.md#checklist).
- [x] Unsupported base model returns "no matching workflow" with the supported list (one test). [Test and mutation evidence](review.md#verification-and-boundaries).
- [x] SDXL generation still works (existing tests); no new test failures compared with `main` before the task. [Actual results and baseline limits](acceptance.md).

Delivery: exact candidate and separate family-addition SHAs, `manifest.md` with
the checklist and actual MCP/resource/workflow/trigger/parameter/job/image/Gallery
evidence, and `used.md` for p2-14. Upload the retrieved image and raw evidence to
the Coding card; keep committed evidence small. This proof does not count toward p2-15.

## Limit

One working day, about 300 non-test lines.
