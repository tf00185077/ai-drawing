# Direct Backend checks outside MCP

2026-12-08 · Phase 4.5 Windows verification. The Windows Backend schema has 98
method-and-path pairs. The MCP catalog maps directly to 46 of them. The 52
operations below were each checked through FastAPI `TestClient` on native
Windows Python 3.11.7. The MCP surface is governed by user intent. See the
[owner direction](requests/2026-12-08-phase-4-5.md) and
[catalog history](mcp-windows-audit.md#catalog-history).

The checks used isolated SQLite and copied or synthetic data. Video submission
used the real HTTP handlers, staging and workflow assembly with a stubbed queue.
ComfyUI node reads used a synthetic node inventory, worker calls used a fake
client, and LoRA upload isolated the WD Tagger boundary. No real CUDA job,
remote command, deployment change or production write ran in these checks.

## Generation, Gallery, ComfyUI and operations

| Direct operation | Observed behavior on Windows |
|---|---|
| `GET /` | `200`, root responds. |
| `GET /api/analytics/summary` | `200` with correct filtered aggregates, `400` for an invalid date. |
| `GET /api/comfyui/node-categories` | `200`, category grouping from the fixture inventory. |
| `GET /api/comfyui/nodes` | `200`, pagination and refresh, `400` when the required filter is absent. |
| `GET /api/comfyui/nodes/{node_type}` | `200`, input options returned, `404` for an unknown node. |
| `GET /api/gallery/{image_id}/export` | JSON and CSV both `200` for a stored Gallery record, unknown image `404`. |
| `GET /api/generate/queue` | `200`, generation queue state returned. |
| `POST /api/generate/video/animegen-i2v` | `201`, bundled graph and staged PNG, invalid timing `422`. |
| `POST /api/generate/video/custom` | `201`, graph and input references passed to the stub queue, missing graph `422`. |
| `POST /api/generate/video/minimax-h3-i2v` | `201`, admission selects Argus, unsupported target `422`. Argus execution remains Mac-specific. |
| `POST /api/generate/video/wan-keyframes` | `201`, bundled graph with two staged PNGs and WAV, missing frame `400`. |
| `POST /api/generate/video/wan22-animate` | `201`, two staged input files, invalid driving file `422` and staging cleanup. |
| `GET /api/generate/workflow-templates` | `200`, bundled templates enumerated. |
| `GET /api/generate/workflow-templates/{name}` | `200` for the default workflow graph, `404` for an unknown name. |
| `POST /api/workers/powershell/commands` | `202` with the fake client, `503` when it is unavailable. |
| `GET /api/workers/powershell/commands/{command_id}` | `200` with the fake client, `503` when it is unavailable. |
| `POST /api/workers/powershell/commands/{command_id}/cancel` | `200` with the fake client, `503` when it is unavailable. |
| `GET /api/workflow-catalog/` | `200`, populated catalog. |
| `POST /api/workflow-catalog/backfill` | `200`, generated scratch graph files and deduplicated input. `404`, `409` and `422` guard paths also checked. |
| `POST /api/workflow-catalog/consolidate` | `200`, removed a deprecated scratch pair and preserved the active fixture. |
| `GET /api/workflow-catalog/match` | `200` with matches and `400` for invalid input. |
| `GET /api/workflow-catalog/validate` | `200`, checked 16 bundled manifests with zero flagged. |

These results include request handling and the indicated fixture behavior. Native
ComfyUI execution and networked worker administration have separate acceptance.

## Prompt Library, templates and presets

| Direct operation | Observed behavior on Windows |
|---|---|
| `POST /api/prompt-library/categories/{polarity}/{category_id}/entries/{entry_id}/move` | `200`, moved the entry and confirmed removal from the source and presence at the destination. |
| `GET /api/prompt-library/combinations` | `200`, enumerated bundled combinations. |
| `GET /api/prompt-library/combinations/{combination_id}` | `200`, returned the diagnostic and context token for an unresolved legacy reference. |
| `POST /api/prompt-library/combinations/{combination_id}/acknowledge-literal-conversion` | `200`, issued a token for the fixture's unresolved reference. |
| `GET /api/prompt-library/migration-status` | `200`, read the bundled migration status. |
| `GET /api/prompt-templates/` | `200`, listed a fixture template and its variable. |
| `POST /api/prompt-templates/apply` | `200`, substituted the variable and returned the expected prompt. |
| `POST /api/style-presets/reindex` | **Retired.** In this audit, `200` reindexed the isolated preset data. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| `GET /api/style-presets/validate` | **Retired.** In this audit, `200` reported expected missing models against the isolated inventory. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |
| `GET /api/style-presets/{preset_id}/workflow` | **Retired.** In this audit, `200` returned the stored fixture workflow. [Phase 6 conversion history](tasks/p6-09-windows-production-exit/evidence.md#workbench-and-migrated-preset-demonstration) |

## LoRA dataset and training support

| Direct operation | Observed behavior on Windows |
|---|---|
| `POST /api/lora-docs/batch-prefix` | `200`, prefixed the scratch captions. |
| `GET /api/lora-docs/caption/{image_path}` | `200`, read the nested caption by its image or caption locator and returned the forward-slash caption path. |
| `PUT /api/lora-docs/caption/{image_path}` | `200`, manual edit persisted in the scratch dataset. |
| `GET /api/lora-docs/download-zip` | `200`, ZIP bytes contained the images and captions. |
| `GET /api/lora-docs/files` | `200`, listed the nested image and caption with forward-slash relative paths. |
| `POST /api/lora-docs/upload` | `200`, PNG bytes saved with a stubbed WD Tagger boundary. |
| `POST /api/lora-train/clear` | `200`, cleared an empty isolated training queue. |
| `GET /api/lora-train/config` | `200`, read isolated configuration. |
| `POST /api/lora-train/datasets/caption-assessment` | `200`, returned the fixture caption assessment. |
| `POST /api/lora-train/datasets/curate` | `200`, dry run and apply verified in scratch. Rollback restored fixture state. |
| `POST /api/lora-train/datasets/prepare` | `200`, dry run and apply produced the expected fixture preparation. |
| `POST /api/lora-train/datasets/restore` | `200`, restored scratch data from its snapshot. |
| `POST /api/lora-train/datasets/validate` | `200`, returned the fixture validation result. |
| `GET /api/lora-train/datasets/{folder}` | `200`, inspected the scratch dataset. |
| `GET /api/lora-train/datasets/{folder}/metadata` | `200`, read scratch dataset metadata. |
| `PUT /api/lora-train/datasets/{folder}/metadata` | `200`, updated and verified scratch metadata. |
| `POST /api/lora-train/datasets/{folder}/metadata/validate` | `200`, verified the metadata validation behavior. |
| `GET /api/lora-train/folders` | `200`, enumerated configured fixture folders. |
| `GET /api/lora-train/status` | `200`, idle scratch queue. |
| `POST /api/lora-train/trigger-check` | `200`, found the fixture candidate while the isolated runner stayed idle. |

On unchanged Windows source the list and read returned
`portraits\session/frame.txt`. Both now return `portraits/session/frame.txt`.
Editing that locator persisted the expected UTF-8 bytes. The ZIP exported for
`portraits` contained `session/frame.png` and `session/frame.txt`, and the archived
caption matched the edited file. The native path guard checks both the resolved
image and its sidecar against the dataset root.
[Caption resolver and file list](../backend/app/api/lora_docs.py#L103)

## Other behavior found

The following issues were reproduced with isolated Windows fixtures. Their
code paths also apply outside Windows. They are recorded in the
[backlog](tasks/BACKLOG.md).

- Gallery CSV export turns a seed or CFG of `0` into an empty cell. The JSON
  export retains zero. [CSV row](../backend/app/api/gallery.py#L277)
- The frozen Wan keyframe path returns `400` for a missing second input after
  the first frame is staged. The first staged PNG remains despite the rejected
  submission. [Staging](../backend/app/core/wan_keyframes.py#L63) ·
  [Admission](../backend/app/api/generate.py#L489)
- Workflow backfill strips recognized KSampler prompts and seeds. The
  `SamplerCustomAdvanced` fixture retained its positive prompt and
  `RandomNoise.noise_seed` in the generated scratch template.
  [Backfill stripping](../backend/app/core/workflow_manifest.py#L214)

## Verification

The direct matrix ran on both unchanged source and the Phase 4.5 candidate.
Each run issued 76 in-process HTTP requests covering all 52 method-and-path
pairs above. Both runs passed the behavior checks, using their respective
expected caption locators. Each used a fresh SQLite database, model roots,
Gallery, copied Prompt Library, preset and workflow files, and synthetic
dataset files under the Windows temp directory.

The 10 existing targeted Backend tests passed on both versions. The new
nested-caption regression failed on the baseline's mixed separator and passed
on the candidate, bringing the focused Backend result to 11 passes. The test
also checked native path containment with injected sibling resolutions for
each file. The registered MCP restart test failed on the retired recovery
hint and passed with the `health` hint using a simulated Manager response.
[Backend regression](../backend/tests/test_lora_docs.py) ·
[Registered MCP wrapper test](../mcp-server/tests/test_intent_boundary.py)

The live Windows service, caption provider, CUDA generation and artifact
retrieval have separate acceptance checks in the
[Phase 4.5 plan](roadmap/PHASE-4.5.md).
