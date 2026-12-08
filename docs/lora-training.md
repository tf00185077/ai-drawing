# LoRA training

The Backend prepares datasets, runs kohya sd-scripts, publishes the resulting LoRA
into ComfyUI's library, and can submit a smoke-test generation. [Phase 5](roadmap/ROADMAP.md#phase-5--lora-training-for-consistent-characters-and-styles)
targets the Windows Backend host and its same-host CUDA ComfyUI.

## Status

- **Built:** dataset inspection, curation and auto-captioning; preflight; recipe
  compiler; sd-scripts runner for SD1.5, SDXL/Pony and Anima; one folder per run with
  its effective parameters; LoRA file publication and smoke test; UI (`/lora-docs`,
  `/lora-train`) and MCP tools.
- **Verified for real:** historical trainer imports on the former Backend host.
  Windows CUDA training, the completed LoRA file and its smoke image still need
  a real run. Phase 4's CUDA ComfyUI result establishes the generation host.
- **Gaps:** link the training job and its published LoRA to a local resource ID,
  then prove the train → register → generate flow through MCP.

## Flow

Dataset folder (watcher auto-captions with WD Tagger) → `lora_dataset_inspect` →
`lora_training_decision_preflight` → `lora_train_start` (readable `output_name`;
duplicates get a serial number) → status/logs/cancel → registered LoRA →
`lora_train_smoke_test`. Here publication means that ComfyUI can discover the
file. Resource-record admission for a locally trained model is Phase 5 work.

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
- Check CUDA in the Python environment selected by `SD_SCRIPTS_PYTHON` on Windows.
  Confirm the dataset, checkpoint, run output and ComfyUI LoRA directories resolve
  on that host. Verify the trainer device and the generation target separately.
- `setup`/`reconfigure` drop the `LORA_*`, `SD_SCRIPTS_*` and `WD_*` settings from
  `.env`; re-add them afterwards.

Code: `backend/app/services/lora_trainer.py`, `lora_training_recipe.py`,
`lora_training_decision.py`, `lora_dataset*.py`, `watcher.py`, `wd_tagger.py`;
settings in `backend/app/config.py`.
