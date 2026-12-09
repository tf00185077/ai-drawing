# Style presets

Migrated style presets live in the recipe collection. Their compose
settings retain the original IDs, profile order, prompt fragments and
overrides. Saved ComfyUI graphs remain exact replay inputs.

| Location | Purpose |
| --- | --- |
| `../prompt_library/recipes/preset-<id>.json` | Canonical migrated preset |
| `agent/workflows/<id>/<profile>.api.json` | Saved graph |
| `agent/preservation_manifests/*.json` | Recorded source and resource locks, when available |
| `agent/presets/<id>.json` and `agent/index.json` | Historical conversion source |
| `human/<id>.md` | Intent, profile differences and limitations |

## Compose and replay

In the [Prompt Workbench](../docs/prompt-dashboard.md), load a migrated
preset and choose a profile. Preset composition applies defaults, profile
parameters and explicit overrides in that order. The composed prompts can
be combined with explicit resource IDs and settings to create an image
recipe.

`POST /api/recipes/preset-<id>/compose` accepts `content_prompt` and
optional `profile` and `overrides`. `POST /api/recipes/preset-<id>/replay`
queues the saved graph locally without runtime overrides. An omitted profile
selects `__base__.api.json` when that graph exists.

The Discord bot uses `GET /api/style-presets/` and
`POST /api/style-presets/{preset_id}/compose`. These routes read the
canonical migrated recipe and return the original preset ID and the
generation-compatible compose payload.
