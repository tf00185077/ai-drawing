# LoRA training

The Backend prepares datasets, runs kohya sd-scripts, publishes the resulting LoRA
into ComfyUI's library, and can submit a smoke-test generation. [Phase 5](roadmap/ROADMAP.md#phase-5--lora-training-for-consistent-characters-and-styles)
targets the Windows Backend host and its same-host CUDA ComfyUI.

## Status

- Dataset inspection, curation, auto-captioning, preflight and the recipe compiler
  support the trainer. Each run has a folder with effective parameters. The
  Backend retains its direct smoke endpoint and the training UI.
- Phase 5 enables catalog admission for Anima. The Windows
  [first check](tasks/p5-00-windows-first-check/task.md) records the GPU run,
  matching base resource and ComfyUI load.

## Flow

1. Inspect the dataset with `lora_dataset_inspect` and use
   `lora_training_decision_preflight` with a readable `output_name`.
2. When the decision is `train`, pass `data.start_payload` unchanged to
   `lora_train_start`. Check status and logs with the returned job ID. Duplicate
   output names receive a serial number.
3. The trainer validates the final artifact and publishes it under
   `AI-Drawing/<run>/<name>.safetensors`. A completed Anima job returns its
   `lora_resource_id` after catalog admission. Use `resource_records` with the
   exact resolved `resource_name`, `provider="local_training"` and
   `resource_type="lora"`. Use the known job or resource ID to resolve duplicates.
4. Pass the verified resource ID and the matching base diffusion model ID to
   `generate(mode="template", resource_selection=…)`. Supply distinct prompts
   for multiple images. Wait for each job and retrieve its original PNG through
   `gallery_get`.

File publication and resource admission have separate status fields. If
admission fails, the existing artifact is preserved. Backend startup checks for
an owned publication with a matching hash and can recover its catalog entry
under the same job ID.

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
- Windows cancellation keeps the dataset locked while the trainer process tree
  exits. Once file publication starts, follow the same ID to its result.
- Check CUDA in the Python environment selected by `SD_SCRIPTS_PYTHON` on Windows.
  Confirm the dataset, checkpoint, run output and ComfyUI LoRA directories resolve
  on that host. Verify the trainer device and the generation target separately.
- The Windows Backend checks a configured `SD_SCRIPTS_PYTHON` when a
  training job starts. A missing executable or broken virtual environment
  returns `trainer_python_unavailable` before the job is created. Missing
  configured Anima Qwen3, VAE and T5 tokenizer values produce their specific
  dependency errors. The T5 setting can point to its existing tokenizer
  directory.
- Grant the Backend service SID read and execute access to the trainer
  runtime. The publication root must support hard links and appear in both
  Backend and ComfyUI LoRA roots. If publication returns
  `lora_publication_unavailable`, check write permission and hard-link
  support at `COMFYUI_LORA_DIR`. Preserve the verified run and check its
  existing job ID.
- The Backend checks the training output and publication paths for reparse
  points, including their ancestors. If a private ancestor blocks that metadata
  check, grant the Backend service SID non-inheriting `ReadAttributes` and
  `Synchronize` permissions on the affected directory. See the
  [Phase 5 production verification](tasks/p5-01-windows-production-exit/task.md#training-and-resource-admission).
- `setup`/`reconfigure` drop the `LORA_*`, `SD_SCRIPTS_*` and `WD_*` settings from
  `.env`; re-add them afterwards.

Code: `backend/app/services/lora_trainer.py`, `lora_training_recipe.py`,
`lora_training_decision.py`, `lora_dataset*.py`, `watcher.py`, `wd_tagger.py`;
settings in `backend/app/config.py`.
