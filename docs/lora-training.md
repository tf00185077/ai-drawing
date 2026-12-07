# LoRA training

The Backend prepares datasets and trains LoRAs with kohya sd-scripts, then
registers the result and can run a smoke-test generation. Phase 5 builds on it.

## Status

- **Built:** dataset inspection, curation and auto-captioning; preflight; recipe
  compiler; sd-scripts runner for SD1.5, SDXL/Pony and Anima; one folder per run with
  its effective parameters; registration and smoke test; UI (`/lora-docs`,
  `/lora-train`) and MCP tools.
- **Verified for real:** only that the trainer's Python imports on the Backend host.
  No real training run has completed. Smoke-test tests were removed on 2026-11-24
  and are rewritten in Phase 5.
- **Gaps:** no real train → register → generate run; training cannot run on a worker.

## Flow

Dataset folder (watcher auto-captions with WD Tagger) → `lora_dataset_inspect` →
`lora_training_decision_preflight` → `lora_train_start` (readable `output_name`;
duplicates get a serial number) → status/logs/cancel → registered LoRA →
`lora_train_smoke_test`.

## Rules

- A dataset folder is locked while it is prepared, curated or trained, so captioning
  and training never touch it at once.
- Preparation and curation dry-run first, back up before applying and can be
  restored. Manually edited captions are kept.
- Nothing starts training except an explicit start.
- Preflight runs nothing; it suggests parameters and the caller decides.
- A recipe is versioned and fully resolved before queueing; the seed is drawn once
  and stored; a semantic hash matches approvals and detects changes.
- Text-encoder training is off unless requested.
- The base checkpoint must exist before a job is created.
- Anima needs a VAE although the schema marks it optional; before an Anima run,
  confirm the VAE, text encoder, tokenizer and diffusion model resolve on the trainer host.
- Training runs as a subprocess of the Backend's own environment, on the Backend host.
- `setup`/`reconfigure` drop the `LORA_*`, `SD_SCRIPTS_*` and `WD_*` settings from
  `.env`; re-add them afterwards.

Code: `backend/app/services/lora_trainer.py`, `lora_training_recipe.py`,
`lora_training_decision.py`, `lora_dataset*.py`, `watcher.py`, `wd_tagger.py`;
settings in `backend/app/config.py`.
