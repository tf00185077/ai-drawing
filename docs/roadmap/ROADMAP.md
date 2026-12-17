# Roadmap

## Destination

**Core.** A user says one sentence to an agent ("draw character X in style Y", "make a short clip of it"). The agent searches Civitai through this project's MCP tools, downloads the checkpoint and LoRAs it needs, and registers them. This project keeps the record of every resource, picks the workflow that matches those resources, runs it on ComfyUI and returns an image or a short image-to-video clip with frame interpolation. Characters and styles stay consistent across images because the team trains LoRAs from the owner's datasets and the agent uses them by name. No human help is needed between the sentence and the result.

**Deployment.** The Windows RTX 4070 Ti is the permanent host for Codex, MCP,
the Backend and CUDA ComfyUI, and for real acceptance runs. The Backend uses its
same-host ComfyUI with `NVIDIA_WORKER_URL` empty. Phase 3 and 3.5 LAN-worker work
is paused. See the [owner decision](../requests/2026-12-08-windows-primary.md).

Division of work: the agent decides *what* to look for; this project provides the tools to search, download, register and generate, and owns the records. Only the ComfyUI features the owner actually uses are exposed.

Constraints: keep the FastAPI Backend, React/Vite UI, Python MCP server and host ComfyUI; the Backend owns job, artifact, resource and provenance records; Civitai is used through its free public API (an API key only where a file requires it); [operating policy](../OPERATING-POLICY.md) applies; CTY judges aesthetics. Current state: [CURRENT](../CURRENT.md).

Order: Phase 2's resource and image flow and Phase 4's Windows-local video flow
are accepted. Phase 4.5 finishes the Windows migration and direct Backend
verification before Phase 5 LoRA training. Phase 6 follows Phase 5. Phase 6.5
follows Phase 6 acceptance and covers switching approved Windows releases.
The owner initialized E: and moved the ComfyUI service before Phase 7
implementation. Phase 7 used the existing Windows service deployment path
while Phase 6.5 installation and verification remained pending.

## Phase rules

- **Fields.** Every phase states Role, Depends on, Scope, Remove, Unknowns, First check, Exit and Demo. *Remove* names the code, tools or docs the phase deletes or freezes, so each phase leaves the project smaller outside its own scope. *First check* is a hand run of the riskiest part before any task spec is written.
- **Exit counts.** An exit is met only after **3 consecutive real runs with zero manual fixes**. A manual fix is any human action, retry, workaround or call outside MCP between the request and the result. The first run of a phase records its baseline count of manual fixes.
- **Phase 6.6 only.** Record [planned stage confirmations](PHASE-6.6.md#verification-and-exit) without counting them as manual fixes. All other interventions count, including a new session needed to recover a failed check.
- **Windows verification.** Use MCP for acceptance of agent flows. Test Backend operations outside that surface through their direct API or UI. Those planned calls belong to their own acceptance paths. MCP tools are added for a defined user intent. See [direct Backend verification](../backend-windows-audit.md).
- **Phase close.** Producer records actual exit evidence and reviews order, scope and the next phase against this accepted roadmap. When its requirements are met without changing the project boundary, adopt the recommended continuation, record roadmap-level changes in [decisions](../decisions/roadmap.md) and proceed; report choices with results. Ask CTY before changing approved order, scope, architecture or constraints. CTY's artistic judgment remains separate ([current delegation](../requests/2026-11-26-phase-2-start-and-key-file.md)).

## Milestones

### Phase 0 — Clean foundation (done 2026-11-24)

Role: foundation.
Scope: integrated `main`; documentation rebuilt in English; history removed; a progress table based on the current code; a known, documented test result for every suite.
Unknowns, riskiest first: whether the full Backend suite passes on Windows after the outdated tests were removed.
Exit: a new agent understands the system, its state and its rules from README → AGENTS → INDEX; every failing test is fixed or explicitly quarantined with a reason.
Demo: CTY reads README, CURRENT and ROADMAP and finds them accurate; one command per suite runs with the documented result.

### Phase 1 — MCP that agents use smoothly (done 2026-11-26)

Role: core. Depends on: Phase 0.
Scope: a friction run on today's tools that records every manual fix; one response envelope for every tool (`{ok, data}` / `{ok: false, error: {code, message, hint}}`); generation, job, Gallery, prompt, style-preset and ComfyUI tools consolidated to one per intent with one risk label each (Civitai and LoRA tools keep their names until Phase 2 and Phase 5; video and Civitai generate-like leave MCP); `wait_for_job` returning artifact paths/URLs within the client's call limit; `health` and `list_workers`; a real end-to-end smoke script on the Mac ComfyUI.
Result: exit met on 2026-11-26 (`411544f`): three consecutive real Mac flows, eight MCP calls each, zero manual fixes, each an original image plus one traceable revision retrieved through MCP; demo accepted by CTY. Limits carried forward: the MCP client's real call limit is unverified, so `wait_for_job` keeps the 50-second fallback.

Remove: Wan keyframe video, custom video and Civitai generate-like tools from MCP (Backend code frozen); every old tool name replaced by the consolidation.
Unknowns, riskiest first: which manual fixes a run needs today and whether they are MCP problems or Backend/ComfyUI problems; the MCP client's tool-call time limit; how many tools can be merged without losing needed control.
First check: p1-00 — run the flow on the Mac with today's tools and log every manual fix; the count is the baseline.
Exit: an agent goes from nothing to a retrieved image and one traceable revision, in 3 consecutive real runs with zero manual fixes.
Demo: run the smoke script against the Mac ComfyUI; show the image, its revision and their Gallery records.

<a id="phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26"></a>

### Phase 2 — One-sentence flow: resources → workflow → image (complete 2026-12-04)

Role: core. Depends on: Phase 1 (envelope, `wait_for_job`).
Scope:
- Civitai tools for agents: search models by text, type (checkpoint, LoRA, …) and base model, returning what an agent needs to choose (base model, download count, rating, file size, NSFW level, license); safe content by default, NSFW only when asked; inspect a version (files, trigger words, recommended parameters).
- Download as a Backend job the agent follows with `wait_for_job` or a status call, since checkpoints (about 6.5 GB for SDXL) cannot finish inside one MCP call; `.safetensors` only, hash verified after download; a per-file size limit and a free-space floor, refusing with a clear error rather than filling the disk (a total disk budget is deferred to the [backlog](../tasks/BACKLOG.md)). Files the free key cannot download (for example Early Access) fail with a clear error.
- Civitai API key: use the owner-provided file `/Users/tf00185088/Desktop/civitai.txt`, outside the repo. The Phase 2 Backend reads it through private `CIVITAI_API_KEY_FILE` configuration; see [Civitai credentials](../civitai.md#credentials). The key is never committed, logged or returned through MCP; without it, only files that need no login download, and login-required files fail with a clear error.
- Resource record: one Backend-owned record for every downloaded or already-present model, with source, type, base model, mapped model family, file hash, trigger words, recommended parameters and license. Unknown local files are identified by hash lookup only to the extent a real run needs it (p2-09's general registration design is frozen). Agents list and filter the record, and reuse a registered resource instead of downloading it again. It replaces the overlapping local identity ledger and source aliases rather than adding a second record. Public fields follow a fixed-shape allowlist ([decision](../decisions/civitai.md)); the secrets to protect are the values the system holds (the API key, signed download URLs, auth headers), not credential-looking text inside public Civitai metadata.
- Base-model mapping: one data table from Civitai base models to manifest `model_family`. No base model is excluded in advance: supporting a new family means adding a mapping row and a workflow template, with no code change. The SDXL group (`SDXL 1.0`, `Illustrious`, `Pony`, `NoobAI` → `sdxl`) is mapped today; a base model with no mapping or no template returns "no matching workflow" naming the supported families.
- Workflow selection: given the chosen resources, pick the matching template from the existing workflow manifests by family and LoRA count, or return a clear "no matching workflow" error.
- LoRAs: any number of LoRAs per generation, with no fixed upper limit in the request, the record or the workflow wiring. Phase 2 proves it with two.
- Trigger words and recommended parameters: `generate` applies them from the resource record by default (trigger words of every selected LoRA added to the prompt; recommended sampler/steps/CFG/size when the agent gives none); the agent can override; the job records what was applied.
- Licenses: personal, non-commercial use only, so models are not filtered by commercial-use permission; the license is still stored in the record.
Remove: Civitai services and tools this flow does not use. The First check lists the services the hand run actually touches; recipe import, recipe variants and variation sets, generate-like and any service outside that list are deleted, with their tests. The Phase 1 Civitai tools (`civitai_source_info`, `civitai_resource_acquire`, `civitai_resource_status`) are replaced by the new ones.
Unknowns, riskiest first: whether login-required files download with the free API key, and whether rate limits allow normal use; whether checkpoint + LoRA through `default_lora` produces a correct image on the Mac (p1-05 ran only `default` without a LoRA, and the template's own meta says its output needs re-verification); how the Civitai base-model labels map to the installed loaders; how much of the existing Civitai code (about 20 services) fits this flow.
First check: one manual search → download (with the key) → register → `default_lora` generate run with the real Civitai API before writing task specs; record every failure and the list of services the run used.
Done so far (2026-11-26 → 12-03): a hand-run First check (one real search → download → register → `default_lora` image, 20 manual interventions); private key file; resource record with typed allowlist; bounded `.safetensors` downloads; durable download jobs; Civitai search/inspect; registered resource reads and reuse; generation from resource IDs (checkpoint + 0/1 LoRA); automatic trigger words and recommended parameters. Those component deliveries were verified offline. p2-10 then completed one real MCP baseline to Gallery `4464`, with 19 calls and eight manual interventions; independent checklist QA passed. This is not an exit run. Per-task results: [PROGRESS](../PROGRESS.md).

Phase 2 tasks (replanned 2026-12-03, completed in this order with bounded real-run corrections):

| Task | Does | Done when |
|---|---|---|
| [p2-10](../tasks/p2-10-real-run-baseline/task.md) Real-run baseline — done | One real one-sentence run with today's tools, no code change | Accepted: Gallery `4464`, manual-fix list, used services/tools; QA passed |
| [p2-11](../tasks/p2-11-fix-blockers/task.md) Fix blockers | Smallest fix for each manual fix p2-10 recorded, nothing else | Each fixed step reruns for real with zero manual fixes |
| [p2-12](../tasks/p2-12-multi-lora/task.md) Any number of LoRAs | No fixed LoRA limit; prove with two | Real run with two LoRAs, both triggers applied |
| [p2-13](../tasks/p2-13-any-base-model/task.md) Any base model | Family/template chosen from data; add one non-SDXL family | Real run on a non-SDXL family; new family needs no code change |
| [p2-14](../tasks/p2-14-remove-unused-civitai/task.md) Remove — accepted | Delete Civitai code the real runs do not use | Accepted: services 23 → 8, removal inventory, no new failures, one real MCP rerun zero fixes; [closeout](../tasks/p2-14-remove-unused-civitai/acceptance.md) |
| [p2-15](../tasks/p2-15-phase-exit/task.md) Phase exit — complete | Three fixed sentences, three consecutive real runs | [Series 3 accepted](../tasks/p2-15-phase-exit/series-3/disposition.md): **D1 MET / D2 MET**; 3 fresh sessions,39 counted calls,3 original PNGs,0 manual fixes. [CTY acknowledged all three](../tasks/p2-15-phase-exit/series-3/owner-receipt.md): **“三張都看見了 而且可行”**. Product bfc8c0c1; earlier rejections/counts retained. Phase 2 exit complete |

Execution rules for these tasks (owner-confirmed 2026-12-03):
- **Only what the task card lists.** Any other need found during a task becomes one line in the [backlog](../tasks/BACKLOG.md) and is not implemented.
- **Size limit.** At most one working day and about 300 changed lines of non-test code per task; larger work is split and reported to CTY before continuing. **p2-14 only:** CTY [exempts pure deletions](../requests/2026-12-04-p2-14-removal-size-exception.md), counted separately; added/rewritten non-test glue stays about 300 lines and the one-day limit stays.
- **Tests: no new failures** ([request](../requests/2026-12-04-test-cut.md)). Phase 2 ran its final Backend, MCP and frontend suites on macOS. Its known failures are recorded in the [backlog](../tasks/BACKLOG.md). For current work, see the [Windows acceptance and regression rules](../decisions/verification.md).
- **Tests cover only business logic and key functions** of Phase 1–2. One test per fixed behavior or new business rule; no speculative edge cases; no tests for schemas, docs, cross-layer parity or test harnesses; delete tests together with the code they check. Later phases get tests when they are redefined ([AGENTS](../../AGENTS.md#what-tests-to-keep)).
- **Light review.** No kickoff review. QA checks the task's Done-when list only; findings outside it go to the backlog and cannot reject the delivery. A rejection fixes only the rejected item.
- **Light documents.** `task.md` fits on one page; acceptance is the ticked Done-when list with evidence links; no running logs.
- **Real runs first.** When a changed step can be rerun for real, the real rerun is the acceptance; offline tests support it.
- **Stop rule.** The same blocker fixed twice without success stops the task for a CTY decision.

Not in Phase 2: download cancellation, automatic resume and multi-process concurrency; total disk budget accounting; p2-09's general local registration design; Windows (Phase 3); performance tuning; perfect safe-search, Early Access or rate-limit handling beyond a clear error; refactoring or adding tests to code that already works; tests for Phases 3–6.

Exit: from one sentence, an agent finds a checkpoint and LoRAs on Civitai, registers them and gets back an image that used every selected LoRA's trigger words, in 3 consecutive real runs with zero manual fixes. The three runs use three different sentences fixed in [p2-15](../tasks/p2-15-phase-exit/task.md) before the first run: at least one downloads both a new checkpoint and a new LoRA, at least one uses two LoRAs, and at least one uses a non-SDXL family; the others may reuse resources the agent finds in the resource record. Any manual fix resets the count.
Demo: give an agent one sentence; show the Civitai search, the download job, the resource records, the selected workflow, the applied trigger words and parameters, the image and its Gallery record. CTY judges the image.

Result (2026-12-04): both original exit items are satisfied by series 3 and the
explicit owner receipt above. Technical acceptance/publication `8d303bac` and
the separate owner assessment retain their evidence and limits. AID-264 records
the overall mandate closeout after AID-283; this receipt does not start Phase 3.

### Phase 3 and 3.5 — LAN worker and maintenance (paused)

The [former LAN-worker plan](../requests/2026-12-07-phase-3-scope.md) used a Mac
Backend to dispatch image jobs and model transfers to Windows in Phase 3, then
maintain that remote environment in Phase 3.5. CTY paused both parts on
2026-12-07 and [confirmed Windows-local operation as permanent](../requests/2026-12-08-windows-primary.md).
The worker preparation and hold are recorded in [PROGRESS](../PROGRESS.md#phase-3--remote-worker-started-and-paused-2026-12-07).
The [worker service guide](../windows-worker.md) describes the retained optional
service. Same-host Windows operation is the prerequisite for the active phases.

### Phase 4 — One-sentence flow: image → short clip

Role: core. Depends on: Phase 2 (resource record, workflow selection) and real
[Windows-local image and Gallery acceptance](../windows-local-migration.md#accept-the-windows-image-flow).

Scope: one fixed image-to-video workflow with frame interpolation on same-host
ComfyUI, one MCP intent, registered model resources and one playable Gallery MP4
linked to its source image. The [Phase 4 roadmap](PHASE-4.md) defines the stages,
contracts, tests and exclusions. CTY accepted the exploratory Windows run and
approved internal Backend admission for the verified profile.

Remove: freeze the legacy Wan keyframe, Argus MLX and Discord video paths for
existing callers and historical records. See the phase roadmap for the boundary.

Unknowns, riskiest first: model and interpolation node behavior, clip quality,
elapsed time and VRAM on the Windows RTX 4070 Ti.

First check: one hand run in local Windows ComfyUI before writing task specs.

Exit: three consecutive real Codex runs, each from one sentence to a fresh image
and its retrievable, playable interpolated MP4, with zero manual fixes. CTY
accepted the functionality on 2026-12-08 and deferred visual assessment.

Demo: show the image, clip and linked Gallery records from the Windows RTX 4070 Ti.

### Phase 4.5 — Finish the Windows-local migration (exit verified 2026-12-08)

See the [Windows production acceptance](../windows-local-migration.md#phase-45-production-acceptance).

Role: deployment support. Depends on: Phase 4 Windows acceptance.
Scope: address demonstrated Windows migration issues in startup, media paths,
model storage and regression checks. Qualify the existing resource registration
tool and run Discord natively. Verify unmapped Backend operations directly and
confirm Windows dataset and trainer readiness for Phase 5.
See the [scope and verification plan](PHASE-4.5.md).
Remove: the Bash/tmux service helper and historical Mac MCP smoke driver.
Keep frozen video and paused worker boundaries in place.
Unknowns: deployed file bindings, Windows model publication capabilities and
the readiness of the owner dataset and trainer.
First check: inventory and run the isolated Backend checks, then record the
bindings and existing artifacts from the deployed Windows stack.
Exit: two consecutive native Windows runs exercising MCP image generation,
original retrieval and direct Backend verification, with zero manual fixes.
Retest the linked MP4 and original still whenever relevant video or shared
retrieval functionality changes. Confirm Phase 5 prerequisites before opening
training work.
Demo: show working Windows startup, a direct Backend result, a Gallery image,
the applicable linked MP4 evidence, and the Phase 5 preflight.

### Phase 5 — LoRA training for consistent characters and styles

Role: core. Depends on: the Phase 4.5 Windows migration exit, Phase 2 (resource record) and the accepted
[Windows-local image and Gallery path](../windows-local-migration.md#accept-the-windows-image-flow).
Scope: train from a small owner dataset with one base model (SDXL or Anima) in a
trainer process on the Windows Backend host. Register the result in the resource
record and generate a smoke image by name through MCP with same-host ComfyUI.
Redesign the LoRA MCP tools around that chain as needed.
See the [Phase 5 plan](PHASE-5.md) for the Windows first check, resource
admission and acceptance evidence.
Remove: the Phase 1 LoRA tools replaced by the redesign; trainer paths for base models not chosen here are frozen.
Unknowns, riskiest first: whether the configured Windows `sd-scripts` Python
environment trains the chosen model on the RTX 4070 Ti, whether local ComfyUI
loads the result, and whether the character stays recognizable across prompts.
First check: train one small LoRA on Windows with the chosen base model and load
it in same-host ComfyUI. Record trainer device, actual dataset and model bindings,
the output and any manual steps before writing task specs.
Exit: one real training yields a clearly named LoRA that an agent uses by name through MCP to produce several images of the same character; the train → register → generate chain runs 3 consecutive times with zero manual fixes.
Demo: show the Windows run folder, effective parameters, the local resource record
and images from different prompts. CTY judges consistency.

### Phase 6 — Prompt-combination dashboard (technical exit met 2026-12-09)

See the [Phase 6 implementation plan](PHASE-6.md) for the First check,
recipe migration, Workbench and MCP delivery, and Windows acceptance.
The [production exit evidence](../tasks/p6-09-windows-production-exit/evidence.md)
records three consecutive runs with zero manual fixes on `fd06cc7`.

Role: add-on. Depends on: Phase 2 (resource record, workflow selection), Phase 5 (LoRAs to combine).
Scope: a recipe = prompt combination + workflow template + models/LoRAs + sampler parameters, unified with style presets; template parameters rendered from `.meta.json`; progress, errors and thumbnails on the Workbench; save a result as a recipe; MCP `generate_from_recipe`.
Remove: the separate combination and style-preset data paths and UI once recipes replace them (saved presets migrated, not deleted).
Unknowns, riskiest first: whether combinations and style presets can share one data model without breaking saved presets; whether `.meta.json` describes enough to build forms for every template.
First check: turn one saved style preset and one prompt combination into a recipe by hand and generate from it, before writing task specs.
Exit: a recipe built in the UI, including a trained LoRA, is used by an agent through MCP to generate an image, in 3 consecutive real runs with zero manual fixes.
Demo: CTY builds a recipe in the Workbench, then an agent generates from it by ID.

### Phase 6.5 — Approved Windows release deployment

See the [creation intent](../requests/2026-12-09-phase-6-5-approved-windows-releases.md#intent)
and the [Phase 6.5 plan](PHASE-6.5.md).

- **Result.** CTY confirmed that the 2026-12-09 Windows acceptance checks
  passed. See the [owner acceptance record](../PROGRESS.md#phase-65-owner-acceptance).
- **Role.** Deployment foundation. Carry a version from CTY's approval to the
  same registered Windows Backend service and retain it across reboot.
- **Depends on.** Phase 4.5 Windows service operation and the managed Phase 6
  cutover and exit. The production Phase 6 technical exit met its gate on
  2026-12-09.
- **Scope.** One-time privileged installation, exact owner-approved releases,
  automatic switch and recovery on the Windows host, and continuity of
  persisted job, artifact and recipe data.
- **Remove.** Retire one-off privileged Backend switch procedures from normal
  operation once the versioned release path has passed acceptance.
- **Unknowns.** Actual runtime and deployment permissions, approval proof
  available on this host, and safe startup admission and recovery boundaries.
- **First check.** Use the observed direct Windows switch and rollback to
  qualify the existing service for adoption. Record remaining evidence for
  staging and activation before writing implementation task specs.
- **Exit.** Three consecutive real owner-approved Windows release switches
  with zero manual fixes, each retaining the same registered service and
  verified through MCP generation and original PNG retrieval. The direct
  deployment path is one chat approval and one Codex submission. MCP
  verification starts once that switch completes. Count all additional
  interventions, retries, or out-of-path calls as manual fixes.
- **Demo.** CTY approves one exact revision and observes the running revision
  and its deployment result. The Backend starts from the accepted revision
  after a Windows reboot.

### Phase 6.6 — Unified Windows deployment and version management (design draft)

The [Phase 6.6 proposal](PHASE-6.6.md) extends the accepted Phase 6.5
release path. It would report independent checks for each entry point,
let CTY open a verified subset and retain a compatible predecessor for recovery.
The phase number groups deployment work. The proposal leaves the active
phase, delivery order and existing acceptance records unchanged.

### Phase 7 — Windows service startup and job resources (technical exit met 2026-12-09)

See the [Phase 7 plan](PHASE-7.md) and the
[owner direction](../requests/2026-12-09-phase-7-service-startup.md).

- **Role.** Deployment reliability for Windows-local ComfyUI, Backend and MCP.
- **Depends on.** The existing Windows-local stack, accepted resource and
  Gallery behavior, and CTY's E: storage and ComfyUI migration before
  implementation. CTY approved using the installed Windows service path before
  the separate Phase 6.5 installation and verification were complete.
- **Scope.** Start the three services with usable core paths, healthy
  processes and an empty model inventory. Check workflow and feature
  resources when the operation uses them and report actionable errors.
- **Remove.** Remove named model weights and feature tools from global boot
  prerequisites. Retire optional work-directory and publication canaries at
  boot while keeping operation-time storage and publication guarantees.
- **Unknowns.** Actual post-move service bindings, which optional checks are
  already owned by the operation, and inventory refresh after resource changes.
- **First check.** On Windows, hand-run isolated legacy and resource-independent
  startup checks, report a missing dependency through the affected operation
  and record the manual-fix baseline before writing task specs.
- **Exit.** Three consecutive real Windows runs with zero manual fixes. Each
  observes service readiness, reports the missing Anima main model through
  MCP, then generates an image with the SDXL control and retrieves its original
  PNG. Verify a cold boot with E: and a fresh Civitai publication to NTFS.
- **Demo.** Start ComfyUI, Backend and MCP with an empty model library, show
  the affected job's error, then add a model and generate and retrieve a PNG
  without restarting the services.

### Phase 8 — Civitai-to-template skill

See the [Phase 8 plan](PHASE-8.md).

- **Role.** Agent workflow. One sentence turns the resources on a Civitai page
  into a reusable image template, with the agent stopping only for the owner's
  judgment.
- **Depends on.** The Phase 7 Windows-local stack and the committed Task 1
  baseline (image-page acquisition, `civitai.red` support, 40 GiB cap).
- **Scope.** A playbook skill for Codex and Claude Code, source generation data
  on image-page acquisition, a family check before download, generation from a
  draft template, saving a template with its keep/replace split, and reuse by
  name. See the [design](../superpowers/specs/2026-12-10-civitai-template-skill-design.md#changes).
- **Remove.** Replace the image-page refusal advice in the
  [docs/mcp.md](../mcp.md) one-sentence flow with the skill for Civitai
  templates (Task 6 replaces it). Since commit 7acff48, acquisition no longer
  refuses image pages: `start_acquisition` intercepts image-page locators before
  `resolve_version_metadata`. The `locator_is_not_a_model` refusal remains for
  post pages and CDN links, and its hint now points to model or image pages.
- **Unknowns.** Whether published generation data reproduces the source image on
  our templates; which unapplied settings (expected: clip skip) break the match;
  whether agents follow the playbook order.
- **First check.** Hand-run three Civitai image pages of supported families
  through MCP and record which published settings the templates cannot apply
  before writing task specs. See the [evidence](../tasks/p8-00-first-check/evidence.md).
- **Exit.** Three consecutive real Windows runs through MCP with zero manual
  fixes, on supported families only. Owner confirmations and Adapt iterations
  are designed steps, not manual fixes.
- **Demo.** CTY gives one sentence with a Civitai page, confirms the match and
  the keep/replace split, names a character, and later reuses the saved
  template by name.

### Phase 9 — Shared image styles

See the [Phase 9 plan](PHASE-9.md) for the Windows First check, adopted test
scope and coordinated release requirements.

- **Role.** Close the MCP save, Discord `/draw` and Prompt Workbench loop
  around one versioned image recipe.
- **Depends on.** Complete Phase 8 acceptance through the registered Windows
  MCP path. Use the existing Windows stack and approved release intake.
- **Scope.** Share a saved image recipe with Discord, apply draw edits to one
  job, and create, edit, archive and restore shared recipes in Workbench.
  Verify canonical Gallery originals and the recipe revision used.
- **Remove.** Retire the legacy preset code, routes and active data, including
  `001`, after the replacement passes on Windows. Keep the exact retirement
  inventory in a verified recovery copy.
- **Unknowns.** The active client and service bindings, same-store Discord
  discovery, effective draw settings and per-image capture, and the data and
  ledger handoff during cutover and recovery.
- **First check.** Hand-run a registered MCP draft/save, open the saved recipe
  in Workbench, and check the same store through the Discord picker. Use the
  incumbent `001` draw as the comparator in an authorized test channel.
- **Exit.** Three consecutive real Windows runs with zero manual fixes and
  canonical original retrieval. Rehearse retirement and paired recovery.
- **Demo.** Save one style through MCP and draw from it in Discord with edited
  settings. Edit that style and create a second one in Workbench. Reopen
  `/draw` to see the updated revision and the second style without a restart.

### Phase 10 — Daily Patreon publishing

- **Role.** Publish one curated, tier-locked image post per eligible run
  from the Windows host. The [Phase 6.6 scheduling decision](../superpowers/specs/2026-12-17-unified-windows-release-design.md#patreon-scheduling-and-outcomes)
  puts the daily default in Codex and allows additional same-day runs.
- **Depends on.** The Windows-local stack and Backend Gallery. Implementation
  can overlap Phase 9 acceptance. Coordinate the Windows release sequence.
- **Scope.** Owner-approved Gallery images, ordered batches, Workbench, Discord,
  MCP and a scheduled publisher with attempt and recovery records.
- **Remove.** Pending the owner's decision at phase close.
- **Unknowns.** Unattended profile longevity, Patreon editor drift and the hard
  image limit beyond the verified 60-image draft.
- **First check.** Hand-run a tier-locked image post through the dedicated
  Windows Chrome profile and confirm the locked view.
- **Exit.** Three consecutive daily posts with zero manual fixes.
- **Demo.** Approve images from Discord, arrange them on the computer, and see
  the next scheduled post's right order and tier on Patreon and its link in
  Workbench and Discord.

See the [Phase 10 plan](PHASE-10.md) for evidence and verification scope.

## Not now

- LAN-worker development, additional compute hosts and paid cloud compute.
- Workflow engines such as n8n or Zapier.
- UI redesign beyond what Phase 6 needs.
- Video beyond the one fixed image-to-video workflow with interpolation. Existing Wan keyframe, Argus MLX and Discord fixed-video code is kept but not developed further.

## Thresholds

Report and reassess after 3 tasks in a row that do not advance the active milestone, a blocker longer than 2 days, or 3 review rejections of one task. At 3 review rejections of one task, Producer pauses that task and asks CTY with options (narrow the requirement, change the design, or continue) before another correction; for the other thresholds Producer adopts an in-boundary recommendation under CTY's current delegation and reports it. Ask CTY whenever resolution requires a project-boundary decision.
