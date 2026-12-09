# Phase 7 Windows service startup implementation plan

> For implementation, use superpowers:subagent-driven-development or
> superpowers:executing-plans. Use one Windows regression per changed rule.

**Goal.** Make Windows service startup independent of optional models and
tools. Give each operation a repair hint for the demonstrated dependency
failure.

**Architecture.** The installed supervisor keeps its storage and readiness
checks. Its protected binding selects the core entries. FastAPI owns the
operation checks. MCP continues to use the existing public tool contracts.

**Stack.** Windows NTFS, WinSW and the installed Python supervisor, FastAPI
and SQLite, local CUDA ComfyUI, Codex stdio MCP.

**Spec.** [Approved Phase 7 plan](../docs/roadmap/PHASE-7.md) and
[Windows First check](../docs/tasks/p7-00-windows-first-check/evidence.md).

## Global constraints

Keep the existing Windows service identities, loopback ports and CUDA target.
Use legacy direct deployment while the installed supervisor uses the legacy
binding. Preserve existing service paths, SQLite, Gallery, models, downloads,
recipes, provenance, credential protections and no-overwrite guarantees.
Phase 3 and 3.5, Frontend and Discord are outside this work. Apply the
repository's test scope with no changes to `AGENTS.md`.

## Remove

Remove the five optional Backend file gates, two video work directory canaries
and eight publication hard-link canaries from the active manifest. The active
ComfyUI manifest already omits its historical model gates. The First check
identified no redundant operation preflight or existing test to remove.

## Review focus

- Core storage loss still prevents the owning child from starting. Perform the
  scratch supervisor check in P7-01.
- A missing typed model choice carries an actionable hint on the same accepted
  job. A sampler selection error keeps its existing diagnostics. Cover this
  boundary in P7-02.
- A new Civitai transfer checks the exact destination after acquiring the
  durable claim. Replay and existing-file adoption retain their read-only
  behavior. P7-03 checks the transfer and reruns the existing replay and
  adoption cases.
- Trainer loss leaves the queue and unrelated service startup usable.
  Existing claims, outputs and unattended recovery continue through their
  current paths. Cover the explicit interpreter and Anima components in P7-04.
- Optional staging can fail after startup. The owner of each directory reports
  it and removes only files created by the affected operation. Cover the
  upload and host FILM paths in P7-05.

## P7-01 — Windows startup binding and deployment procedure

Prepare the storage policy independently. Rehearse and review the exact
candidate and restore steps after P7-02 through P7-05.

- [ ] Record the effective role arrays from the First check in
  `docs/setup.md`. Prepare the redacted candidate manifest diff and stage a
  legacy rehearsal configuration with the three arrays for both roles.
  ComfyUI's active E: binding already matches the target. For Backend retain
  the two core files and eight core write paths, rebase the checkout-dependent
  entries to the exact candidate checkout and clear `hardlink_dirs`. Preserve
  all other manifest properties, including the unused C: ComfyUI section.
- [ ] Hand-run the installed supervisor on separate loopback ports and paths
  with empty roots and no `ffprobe`. A scratch Backend binding with the
  application file missing must fail before child launch. The corrected
  candidate and the intact incumbent binding must both reach readiness.
  Compare role arrays and paths, observe the probes and prove scratch rollback.
  Use the existing Windows verification procedure for these deployment
  configuration checks.
- [ ] Export the five observed live Workbench recipe files, verify their bytes
  and include them in the candidate Git tree. Check for new recipe or workflow
  edits again before presenting it and once more at cutover. Report any newer
  revision for a fresh approval before changing the live binding.
- [ ] Prepare a candidate-specific elevated PowerShell 7 procedure using the
  [Phase 6 sequence](../docs/tasks/p6-09-windows-production-exit/evidence.md).
  Pin the expected incumbent and candidate commit and tree. Stage a clean
  detached checkout beside the incumbent. Preserve the installed runtime,
  service XML and identities. Grant the Backend service SID read and execute
  on the candidate and Modify on its workflow and recipe roots. Preserve
  exact protected manifest bytes and ACL, back up and verify SQLite under
  the existing idle checks, stage the validated replacement beside the
  active manifest, compare the active hash, then atomically replace.
  Re-read ACL/hash and readiness after restart. On failure restore the
  old binding and demonstrate incumbent readiness. Bind the fresh Codex MCP
  process to the candidate because P7-04 changes its training error
  vocabulary. Back up and restore the MCP registration path and release
  marker as part of recovery if either has changed.
- [ ] Present the exact incumbent and candidate commits and trees, redacted
  role arrays, approved script hash and final and temporary binding diffs
  for CTY's approval before any production switch. Include the affected
  manifest and WinSW XML hashes and ACLs, current and proposed release marker
  and MCP path, and restore values. Recheck these and live recipe hashes
  immediately before activation. Keep approvals and private backup files
  outside the repository.

## P7-02 — Generation model failure

- [ ] Add a running-queue regression in `backend/tests/test_queue_failure.py`
  for a template-mode `anima` submission whose `UNETLoader.unet_name` is rejected by
  ComfyUI as `value_not_in_list`. Assert the same job reaches
  `submission_failed`, preserves the node error naming
  `anima_baseV10.safetensors` and gives an install-or-select hint.
- [ ] At the existing `ComfyUIError` handler in
  `backend/app/core/queue.py`, use typed validation details and the known
  model-loader class and input to choose a fixed recovery hint. Keep the
  existing failure code and node diagnostics. When needed use the class of
  the effective graph in `workflow_json`, and tolerate malformed optional
  error entries. Keep the generic fallback for non-model errors.
  `wait_for_job` already surfaces the Backend `failure_hint`.
- [ ] Run the focused queue test red and green, then replay the fixed
  missing Anima request against the candidate on the Windows scratch stack.
  Document the model repair hint in `docs/mcp.md`.

## P7-03 — Operation-owned publication

- [ ] Add one durable worker regression in
  `backend/tests/test_durable_download_jobs.py`. Simulate a writable
  destination whose actual hard-link attempt fails. Assert no provider body
  GET or iterator read, stable `civitai_download_failed` with an actionable
  destination hint and no final or installed resource. Test against the
  owning worker and real scratch SQLite. Reuse existing adoption, replay,
  partial, quota, collision and hash coverage.
- [ ] Add a trained LoRA publication regression in
  `backend/tests/test_lora_delivery.py`. Reject the actual final hard link
  and assert `lora_publication_unavailable` and no final, with the stage
  cleaned and the source and owned marker retained.
  Verify same-job
  retry and existing-final reuse under the same test.
- [ ] In `civitai_safe_download.safe_download`, create and check a private
  hard-link probe in the actual destination after existing read-only preflight
  and within the fenced transfer path, before contacting the body transport.
  Use uniquely owned names with a non-model suffix, close the descriptor
  before linking on Windows and clean up only successfully created names.
  A crash can leave only non-model probe files. Keep commit-time linking
  and verification. For mkdir or probe failure, construct
  `CivitaiProviderError` with the existing `civitai_download_failed` code,
  a fixed destination message and a hint to check write permission and
  same-volume hard-link support. Keep adoption and replay intact.
- [ ] In `lora_delivery.publish_final`, classify failures preparing the
  actual destination or creating the actual link as
  `lora_publication_unavailable`. Preserve existing collision codes,
  ownership, verification, same-job recovery and copy cleanup. Route the
  new code to the fixed LoRA repair hints in P7-04, including the configured
  LoRA directory, write permission and hard-link support. Update
  `docs/civitai.md` and `docs/lora-training.md`.

## P7-04 — Training prerequisites

- [ ] Add focused public training admission cases under the existing
  training API/recipe coverage. With a valid dataset and recipe, remove one
  configured prerequisite at a time. Assert no new job and an actionable
  failure code for configured interpreter, Qwen, VAE and tokenizer.
- [ ] In `backend/app/services/lora_trainer.py`, validate an explicitly
  configured Windows `SD_SCRIPTS_PYTHON` before accepting a new job. Use the
  expanded and resolved configured path used by `select_accelerate_launcher`.
  A bounded `--version` check before precision compilation distinguishes
  a missing or unusable interpreter (including a surviving venv with
  missing base Python) from an unsupported precision or an inconclusive
  Torch capability probe. A working interpreter reaches the existing
  capability policy. Keep the unconfigured launcher fallback, sd-scripts family
  validation and persisted queue recovery. Use `trainer_python_unavailable`
  for the runtime failure. Retain the existing resolver for missing Anima
  components and preserve both accepted tokenizer path forms. Production
  config points to the `configs/t5_old` directory.
- [ ] Extend the closed vocabulary in `backend/app/services/lora_public.py`.
  Classify `trainer_python_unavailable`, `anima_qwen3_missing`,
  `anima_vae_missing` and `anima_t5_tokenizer_path_missing` as preparation
  failures and `lora_publication_unavailable` as a registration failure.
  Give these codes fixed hint overrides.
  In `mcp-server/mcp_server/lora_public.py`, allow those codes and use fixed
  hints for failed job status. Use the same owned MCP hints in the direct
  admission error adapter `tools/lora_train._backend_error`. This includes
  both the new hint for the configured dependency and safe fallbacks for
  older or unknown Backend replies. Preserve redaction of free-form paths
  and messages. Exercise one failed training admission and one failed
  publication job read over scratch MCP alongside the Backend probes.
  Update `docs/lora-training.md`.

## P7-05 — Optional video work directories

- [ ] Add one regression per failed operation observed in the First check.
  The AnimeGen multipart upload reaches the staging failure before job
  submission and returns a structured error identifying
  `VIDEO_STAGING_DIR`. A local postprocessing job whose `FILM_WORK_DIR`
  cannot be opened remains failed at `film_interpolation`, has a recovery
  hint on the same job ID and leaves no partial Gallery artifact.
- [ ] In `backend/app/core/fixed_video_workflows.py`, use a dedicated
  exception distinct from `ValueError` for staging mkdir or exclusive
  destination open failure. Map it to HTTP 503 `video_staging_unavailable`
  in the AnimeGen, MiniMax and Wan2.2 Animate multipart handlers in
  `backend/app/api/generate.py`. Keep their cleanup and validation.
  In `film_postprocess.interpolate_video_exact`,
  map only work-root preparation errors and let `queue.py` surface their
  fixed repair hint without changing the `recording_failed` contract or
  cleanup. Update the Windows setup guidance. The accepted Phase 4 route
  already handles its own staging and `ffprobe`.

## Windows candidate verification and exit

- [ ] Run affected Windows Backend, MCP and Windows release suites per
  `AGENTS.md`. Compare failure IDs to unchanged `c4ef4f5` on this host.
  Report offline, service, CUDA generation and original retrieval separately.
- [ ] Before authorization, rehearse the final candidate and restore on scratch
  bindings. After exact-revision approval, activate and verify the candidate
  on the actual registered services and service accounts before counting runs.
  For the empty-inventory and hot-add demo only, use one temporary fixture
  binding per role in the approved maintenance window. Use separate
  readable NTFS model roots and scratch
  SQLite, Gallery, output and other mutable state. Replace ComfyUI's default,
  extra YAML and output-derived loader paths and Backend model roots with
  fixture paths for the test, and verify no implicit loader root brings in
  production models. Keep the model library, SQLite records and release
  marker protected throughout. Restore and verify the final reviewed
  production binding after the demo. Use those final bindings and the
  real SQLite and Gallery for all three counted runs.
- [ ] Prepare the [fixed fixture](../docs/roadmap/PHASE-7.md#fixed-windows-acceptance-fixture)
  before each counted request. Check fresh supervised child PIDs, loopback
  readiness and fresh stdio MCP. Confirm the main model is absent in every
  loader root, the encoder and VAE are present, and the official SDXL
  control has a confirmed NTFS path, exact registered ID and the recorded
  SHA-256. For fixture registration, verify the published SDXL Civitai
  version and measured hash before explicitly including the mixed rating
  version. Complete and record preparation before the counted calls.
- [ ] On the approved, registered-service candidate, run the fixed Anima negative and SDXL control
  requests through MCP using the spec's local template selectors. Follow
  each accepted ID with `wait_for_job`. Retrieve the SDXL SaveImage PNG
  via `gallery_get(include_content=true)` and verify its bytes and hash.
  Run three consecutive Windows runs with zero manual fixes and reset on a
  failed run. Count only the runs after exact-revision approval on the
  registered service paths and accounts.
- [ ] For the empty inventory and hot-add demo use fresh service processes,
  known empty readable fixture roots and the same PIDs for the model addition
  and successful result. Confirm loader choice, catalog ID and canonical PNG.
  After the reviewed production binding is restored, verify a fresh Civitai
  transfer into its actual NTFS publication directory, exact-resource lookup
  and controlled reboot. Record cutover and exit in CURRENT and PROGRESS.
