# Phase 5 — Windows-local LoRA training

**Role.** Core. Let an agent train a named LoRA from a small owner dataset and
reuse it by name to generate images of the same character across prompts.

**Depends on.** The recorded [Phase 4.5 exit](PHASE-4.5.md#exit-and-demo), the
Phase 2 resource record and workflow selection, and accepted Windows-local
[image generation and Gallery retrieval](../windows-local-migration.md#accept-the-windows-image-flow).

**Status.** The [production verification](../tasks/p5-01-windows-production-exit/task.md)
completed the technical series. Owner assessment of character fidelity is
pending. The [Windows first check](../tasks/p5-00-windows-first-check/task.md)
records the selected Anima profile and demonstrated blockers.

## Scope and unknowns

- Use one small owner dataset and one base model, SDXL or Anima. Keep Codex,
  MCP, the Backend trainer and CUDA ComfyUI on the Windows RTX 4070 Ti host
  with `NVIDIA_WORKER_URL` empty. Phase 3 and 3.5 remain paused. Phase 6 owns
  the prompt recipe and dashboard work.
- Reuse dataset inspection, preflight, the recipe compiler, the native
  `sd-scripts` runner, validated file publication and the resource-ID generation
  path. The Backend owns training state, resource identity and Gallery
  provenance. This phase includes the live Windows cancellation check for a
  running trainer deferred by Phase 4.5.
- Resolve the unknowns in order: can the configured trainer actually complete
  the chosen CUDA recipe, can the same-host ComfyUI load the resulting file,
  and does the same character remain recognizable across prompts? The
  [training guide](../lora-training.md#status) records the current boundary
  between file publication and admission to the resource record.

## 1. First check on the accepted Windows deployment

1. Read the Phase 4.5 readiness evidence. Verify that the owner dataset has
   usable images and captions and that the selected checkpoint, run directory
   and all required components resolve. Prefer a ready SDXL checkpoint because
   generation uses a single checkpoint. Choose Anima if it is the ready option
   and the installed diffusion model, text encoder and VAE match the selected
   generation workflow. Confirm the trainer can resolve its tokenizer with the
   current offline settings. Use the installed or available base resource row
   from the Phase 2 catalog. Record its ID and canonical base label, and match
   the physical file and SHA-256 to the trainer's resolved recipe component
   identity. For Anima, also match the fixed generation text encoder and VAE
   to the training bindings. Record the dataset bindings, source revision and
   choice before submitting. If neither profile is ready, record the missing
   prerequisite and correct the existing deployment or bindings before submitting.
2. Check the configured `SD_SCRIPTS_PYTHON` and `SD_SCRIPTS_PATH`, the chosen
   training script, installed `torch` and `accelerate`, CUDA and the GPU name.
   For example, with `$trainerPython` set to the effective interpreter, run
   `& $trainerPython -c 'import accelerate, torch; assert torch.cuda.is_available(); print(torch.cuda.get_device_name(0))'`.
   Check free space and write access for `LORA_TRAIN_DIR`, `LORA_TRAIN_LOGS_DIR`
   and `COMFYUI_LORA_DIR`. The publication root must support the hard link from
   staging to the target on that volume. Confirm it also belongs to the
   Backend's `COMFYUI_LORAS_DIR` and ComfyUI's effective LoRA search roots.
3. Use `lora_dataset_inspect(folder)` and `lora_training_decision_preflight`
   with a readable output name, the dataset trigger and the selected recipe.
   On a `train` decision, pass `data.start_payload` unchanged to
   `lora_train_start`. Save the training job ID,
   follow it with `lora_train_job_status` and use bounded `lora_train_logs` for
   diagnosis. On a timeout, reconcile the known job before any new submission.
   Capture the live trainer's CUDA device with process or training evidence;
   the interpreter probe establishes only capability.
4. Record the run directory, manifest, effective parameters and published
   `AI-Drawing/<run>/<name>.safetensors` locator. Compare the SHA-256 of the
   final and published files against the recorded hash. Use the current
   `lora_train_smoke_test` with `execution_target="local"`, then follow the
   returned generation ID with `wait_for_job` and retrieve the original through
   `gallery_get`. Record the trainer, publication, actual loader and retrieval
   results, elapsed time, errors and every manual intervention. If the smoke
   path fails, record the failing step. The first check requires a real load on
   the same-host ComfyUI before the implementation task specs are written.

The first check is the manual baseline described in the
[Roadmap rules](ROADMAP.md#phase-rules). Use its evidence to size the work below.
The file publication, smoke operation and training status can be traced in
`lora_trainer._register_output_lora`, `lora_delivery.publish_final` and
`lora_trainer.smoke_test_job` under `backend/app/services/`.

## 2. Make the trained output a registered resource

1. After the first check, fix only demonstrated trainer, publication and
   loader blockers on the chosen profile. Keep the existing validated final
   file, SHA-256, name allocation and no-clobber publication in
   `backend/app/services/lora_trainer.py` and `lora_delivery.py`. Preserve the
   nested, root-relative loader name across publication and generation. Use
   the selected base resource row's canonical base label after matching that
   row to the resolved recipe component by file and hash. Validate the label
   and recipe family against `WORKFLOW_FAMILIES`. The mapped labels include
   `SDXL 1.0`, supported SDXL derivatives and `Anima`.
2. Add Backend-owned admission of the published artifact in the training
   completion path. Use `DownloadedResource`, `ResourceMetadata`,
   `publish_metadata` and `measured_evidence` in `backend/app/db/models.py`,
   `backend/app/schemas/resources.py` and `backend/app/services/resource_records.py`.
   Use `local_training` for the provider and add it to the closed
   `ResourceMetadata.origin` and `ResourceRecord.metadata_origin` types. Store
   the resolved display name, base label and trigger. Set `resource_type=lora`
   and `status=installed`. Store the exact published absolute target path in
   `local_path` and measure verification evidence on that path. Put the
   canonical training job ID in nullable `ResourceMetadata.training_job_id`
   and project it as nullable `ResourceRecord.training_job_id`. Use a stable
   `local-training:<job_id>` internal source string for the non-null column.
   For this provider, `project_resource` leaves public Civitai identity and
   URL unset and omits Civitai-only missing-identity diagnostics. Update the
   `resource_records` tool description so the Civitai acquisition hint applies
   to Civitai rows. The selected-file path in `resource_registration.py`
   continues to handle Civitai lookup. Trainer admission takes its paths from
   the owned job and manifest.
3. Add nullable `lora_resource_id` and `resource_admission_status` fields to
   `LoraTrainingJob` using the additive SQLite column mechanism in
   `backend/app/db/database.py`. Keep `registration_status` for the existing
   file publication result. After the trainer has exited successfully and
   the final file has been validated, record `resource_admission_status=pending`
   with `stage=registering` before publication. Once publication succeeds,
   insert or reuse the resource and persist its link, admission status
   `registered` and the job's `status=completed` in one short SQLite write
   transaction. Use the `BEGIN IMMEDIATE` precedent in `download_jobs.py` and
   the shared `resource_admission` lock used by existing writers. Keep byte
   validation outside the database lock and recheck file identity at admission.
   A repeat for the same owner, path and hash returns the same ID. A conflict
   preserves the existing files and rows. On a catalog write failure the
   owned published file remains available for recovery. Persist `status=failed`,
   `stage=resource_admission_failed`, `resource_admission_status=failed`,
   `error_code=lora_resource_admission_failed` and a safe hint when the database
   is writable again. The prior file publication failure path retains its
   `registration_failed` stage.
4. Add a bounded recovery pass inside the native trainer worker at startup,
   after SQLite initialization in `backend/app/main.py` and before it consumes
   the queue. Consider only jobs with a non-null admission status, a null
   resource link and either `running/registering` with admission `pending` or
   `failed/resource_admission_failed` with admission `failed`. Require the
   exact owned final and published files, manifest or durable job identity,
   target ownership marker and matching SHA-256 before calling the same
   idempotent admission operation. Try each eligible job once per startup.
   If the proof is missing, use the same terminal `failed` state, stage and
   error code as an admission failure, with a hint to inspect the recorded
   publication. This releases the stale job's dataset admission block and
   preserves artifacts. A queued or running job before verified finalization
   stays outside this recovery pass. Cancellation is for a queued or active
   trainer. Once the process exits and registration starts, follow the same
   job ID to its result. Historical jobs retain null Phase 5 fields.
5. Expose the link and admission status through the existing training status
   and the MCP envelope. Update `lora_trainer._serialize_job`,
   `LoraTrainJobStatusResponse` in `backend/app/schemas/lora_train.py`,
   `_STATUS_SUCCESS_FIELDS` in `mcp-server/mcp_server/tools/lora_train.py` and
   the LoRA error allowlists in the Backend and MCP `lora_public.py` modules.
   The existing `wait_for_job.py`
   training branch shares that projection. Verify that the first terminal
   success for a Phase 5 job carries the ID and that a failed admission reports
   its code with the same job ID. Keep existing reads and legacy terminal
   statuses. When managed bytes are missing or have changed, return an
   actionable failure and preserve the record for diagnosis.

## 3. Select by name and generate through MCP

1. Extend the existing `resource_records` list filter with exact resource name
   in `backend/app/api/resources.py` and
   `mcp-server/mcp_server/tools/resource_records.py`. Filter by local-training
   provider and LoRA type before paging, using the resolved output name and
   the known training job or returned resource ID to disambiguate any
   conflicting matches. Require a unique match if the name is the only
   selection input. `base_model` can further narrow either family with the
   existing filter.
   Keep the exact-ID detail path and its existing filter rules intact. The
   agent finds the name, then uses the returned `resource_id` with the
   compatible checkpoint ID in `generate(mode="template", resource_selection=…)`.
   Use the existing `resolve_selection` in
   `backend/app/services/resource_generation.py` and the registered MCP
   `generate` in `mcp-server/mcp_server/tools/intents.py`. Require verified
   published file identity for the new locally trained provider, preserving
   legacy resource selection behavior.
2. Verify the generation checkpoint ID selects the exact base file used by
   the trainer, including the fixed template text encoder and VAE for Anima.
   Use the ordinary ID binding and trigger defaults. Follow the generation ID
   with the existing `wait_for_job` and retrieve the original PNG with
   `gallery_get(artifact_id=…, include_content=true)`. Check the actual LoRA
   loader input and applied trigger in the Gallery workflow and metadata.
   Match the Gallery binding's resource ID, verified hash, loader locator
   and strength to the resource and training run. Use changed prompts in
   separate generation jobs so they produce separate originals.
3. Keep the MCP catalog centered on dataset inspection, training preflight,
   start, status, logs, cancel, resource selection and generation. Keep
   `mcp-server/mcp_server/tool_catalog.py`, its registration in
   `mcp-server/mcp_server/server.py` and `docs/mcp.md` aligned. Update
   `docs/lora-training.md` to document the phase's delivered behavior.

## 4. Verify Windows cancellation and regressions

- On a dedicated real run, wait until the trainer has launched. Capture the
  parent and any descendants and call `lora_train_cancel` for the same ID
  before finalization. Read the canonical terminal state. Verify `cancelled`,
  exit of the job's process tree, GPU release, reusable dataset lock and
  absence of final publication or an admitted resource. Preserve its run
  folder. `lora_trainer.cancel_job` currently calls `terminate()` on the
  `Popen` process. The chosen Windows launch path must own and terminate
  that job's descendants before releasing the dataset lock or letting the
  next job run. If the live case exposes a leak or early queue advancement,
  fix the job-scoped process cleanup in the existing runner and rerun.
- Add one focused business test per fixed behavior or new rule, using the
  Windows-first [verification rules](../decisions/verification.md). Candidate
  cases cover same-job recovery of an owned publication, a pending job with
  missing publication proof ending in a failure that allows a later job for
  the dataset, refusal to adopt conflicting output, first terminal success
  with a link, exact name lookup before paging, and generation with the newly
  admitted resource's trigger and Gallery provenance. Cover rejection of a
  local training resource with missing or stale verification. Use the
  existing legacy and Civitai selection cases for compatibility checks. The
  neighboring tests are
  `backend/tests/test_resource_records.py`, `test_resource_generation.py`,
  `test_resource_defaults.py` and `mcp-server/tests/test_resource_generation.py`.
  Add a cancellation regression test if its behavior changes. Run the relevant
  focused tests on Windows, then the applicable final suites from
  [AGENTS.md](../../AGENTS.md#verification), comparing failures with unchanged
  `main` on Windows. Run a fresh fixed Phase 4 video and linked-still retrieval
  if video or shared recording/retrieval behavior changes.

## Remove

Inventory current `lora_train_smoke_test` callers after the first check.
Retire the legacy MCP wrapper and its wrapper-specific tests once the
ordinary MCP `generate` flow covers its agent-facing use. Keep the direct
smoke API and UI callers and persisted smoke results. If a distinct
agent-facing intent still uses the wrapper, record it before removing tooling.
Freeze trainer paths for the families outside the chosen profile. Preserve
datasets, models, outputs, Gallery and historical training records.

## Reviewer decisions

- F2. A Phase 5 training job reports success to the agent when the LoRA is
  ready for the next MCP call. Failed catalog admission uses the existing
  failure envelope pattern and a separate durable admission status. The
  existing publication failure precedent is in
  `backend/app/services/lora_trainer.py` under `_worker_loop`.
- F3. Recovery is limited to an owned output after the durable finalization
  milestone in section 2. The normal lifespan starts the trainer worker in
  `backend/app/main.py`. Mid-training process recovery and automatic release
  of an unproven orphan are deferred. These decisions apply to Phase 5's
  registration design and its successful-run acceptance criteria.

## Exit and demo

- Before counting the series, record one dataset, one base model, three
  distinct planned output names and a fixed set of prompts that vary context
  or pose while depicting the selected character. Confirm the launch source
  revision, active Windows services and MCP tool catalog.
- Complete **three consecutive full runs** on the Windows RTX 4070 Ti, each
  with a new training job, a newly registered named LoRA, name resolution
  via MCP and generation with retrieval of the original Gallery PNG. At
  least one run uses its same registered LoRA to retrieve several originals
  from different prompts. Use no human action, workaround, retry of a failed
  operation or direct API call between an acceptance request and its result.
  Expected same-ID status polling is part of the request path. A manual fix
  restarts the consecutive count. Keep the cancelled run outside this series.
- Show the training job and run folder, effective parameters, named resource
  and ID, distinct Gallery originals and their provenance. CTY judges visual
  character consistency. Record training, service checks, offline tests,
  actual generation and artifact retrieval with their own evidence in the
  phase closeout.
