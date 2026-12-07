# Roadmap

## Destination

**Core.** A user says one sentence to an agent ("draw character X in style Y", "make a short clip of it"). The agent searches Civitai through this project's MCP tools, downloads the checkpoint and LoRAs it needs, and registers them. This project keeps the record of every resource, picks the workflow that matches those resources, runs it on ComfyUI and returns an image or a short image-to-video clip with frame interpolation. Characters and styles stay consistent across images because the team trains LoRAs from the owner's datasets and the agent uses them by name. No human help is needed between the sentence and the result.

**Support and add-ons.** Jobs spread across same-LAN Windows machines because the Mac is too slow for real use (support). A user saves reusable prompt combinations in a dashboard and agents generate from them (add-on).

Division of work: the agent decides *what* to look for; this project provides the tools to search, download, register and generate, and owns the records. Only the ComfyUI features the owner actually uses are exposed.

Constraints: keep the FastAPI Backend, React/Vite UI, Python MCP server and host ComfyUI; the Backend owns job, artifact, resource and provenance records; Civitai is used through its free public API (an API key only where a file requires it); [operating policy](../OPERATING-POLICY.md) applies; CTY judges aesthetics. Current state: [CURRENT](../CURRENT.md).

Order: core before support, support before add-ons. MCP basics come first because every later phase is used through an agent; workers come before video and LoRA because both need the NVIDIA machine.

## Phase rules

- **Fields.** Every phase states Role, Depends on, Scope, Remove, Unknowns, First check, Exit and Demo. *Remove* names the code, tools or docs the phase deletes or freezes, so each phase leaves the project smaller outside its own scope. *First check* is a hand run of the riskiest part before any task spec is written.
- **Exit counts.** An exit is met only after **3 consecutive real runs with zero manual fixes**. A manual fix is any human action, retry, workaround or call outside MCP between the request and the result. The first run of a phase records its baseline count of manual fixes.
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
- **Tests: no new failures** ([request](../requests/2026-12-04-test-cut.md)). Run the Backend, MCP and frontend suites once at the end of the task on the macOS host. A task passes when no test fails that did not already fail on `main` before it; known failures are listed in the [backlog](../tasks/BACKLOG.md) and are not repaired inside the task.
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

### Phase 3 and 3.5 — The RTX 4090 Windows worker

CTY paused worker work on 2026-12-07 while preparing a
[Windows-local deployment](../requests/2026-12-07-windows-local-inventory.md).

Redefined 2026-12-07 ([request](../requests/2026-12-07-phase-3-scope.md)). Shared facts and rules for both parts:

- **One worker.** The owner has one Windows machine with an RTX 4090. Installing the worker already works; its PowerShell control is fully open (restricted shell execution failed). Multi-worker registry, heartbeat, load balancing and concurrent jobs are out of Phase 3 ([backlog](../tasks/BACKLOG.md)).
- **The owner chooses the target.** Image `generate` (the MCP tool and its Backend endpoint) runs on the 4090 worker unless the agent or owner names the Mac; other entry points (Gallery revision, style presets, video, LoRA training) keep their current default until their own phase. A Backend with no worker configured (Mac-only development, tests, the Discord bot) keeps running on the Mac. No automatic selection and no fallback: when a worker is configured but unreachable, stopped or its GPU is busy, the request fails with a clear error naming the Mac as the explicit alternative. A job interrupted on the worker fails with that reason and is not retried. One job runs at a time across both machines. The owner stops the worker when the 4090 must not be used (for example while gaming).
- **Owner's steps on Windows.** Before a run the owner only updates the project and double-clicks one start script in the repo; it sets up whatever is missing and starts the worker (and, once installed, ComfyUI). Everything after that is driven from the Mac. Models are never copied to Windows by hand. Until Phase 3.5 delivers Mac-driven updates, the owner pulls the latest project on Windows before a series; that is deployment, not a manual fix, and is not allowed during a series.
- **Attended Windows testing.** CTY can be beside the 4090 about 19:00–20:00 ([clarification](../requests/2026-12-07-phase-3-attended-testing-window.md)); this does not restrict all Windows access to those hours, confirm an appointment or establish unattended availability. Every task is built and checked on the Mac first by running the same worker program locally against the Mac ComfyUI (a local worker); attended Windows time is used for real acceptance runs, not debugging. Worker work is currently paused as stated above.
- **Execution rules.** Phase 2's execution rules continue: only what the task card lists, other needs to the backlog, one day / about 300 lines of non-test code per task, tests only for new business rules, checklist-only QA, real runs first, the stop rule.

#### Phase 3 — One sentence, image on the 4090

Role: support (the Mac is too slow). Depends on: Phase 2 (resource record, workflow selection), Phase 1 (`health`, `list_workers`).
Scope:
- Shared-key authentication between Backend and worker for every worker route, PowerShell control included. The key lives in private configuration on both machines, outside Git, never logged or returned through MCP. Worker control stays LAN-only.
- Models move from the Mac to the worker. Before a job, the Backend checks the job's checkpoint and LoRAs against the worker by SHA-256 (from the resource record); missing files are sent from the Mac, written to the matching ComfyUI model folder on the worker, and hash-verified there. Files already present with the same hash are not sent again. A free-space floor on the worker refuses a transfer with a clear error.
- `generate` (MCP and Backend) defaults to the worker; the Mac is an explicit choice. The worker refuses a job with a clear error when its GPU utilization is above 90 %.
- Every job and Gallery record states which machine ran it.
- A one-click start script in the repo (double-click on Windows) that prepares the worker's environment and configuration on first use and starts the worker and the existing ComfyUI; the worker keeps ComfyUI running and reports when it is not.
- Model files the selected workflow needs but that the resource record does not yet cover with a SHA-256 (for example Anima's text encoder and VAE) are recorded so they transfer like any other model; nothing is placed on Windows by hand.
Remove: the worker's LAN `/24` discovery once the worker address is configured (one fixed machine); any unauthenticated worker route.
Unknowns, riskiest first: whether a resource-ID generation submitted from the Mac Backend completes on the 4090 and returns its image; how long a 6–7 GB checkpoint takes to send over the LAN and whether one HTTP transfer survives it; whether the worker can report file hashes without rehashing every model each time.
First check: in one evening window, run one Phase 2 sentence's generation on the 4090 through today's `execution_target=worker`, getting the needed models onto the worker from the Mac through today's PowerShell control (no hand copy), and record every manual fix. This is a real generation, not an install test.
Exit: after the owner updates the project and double-clicks the start script, the three Phase 2 exit sentences each produce a Gallery image on the 4090 from one sentence, in 3 consecutive real runs with zero manual fixes; at least one run needs a model that is sent from the Mac during that run. Separately, once each: with the worker stopped and with the 4090's GPU above 90 %, `generate` returns a clear error and nothing runs on the Mac.
Demo: give an agent one sentence; show the model transfer, the job on the 4090, the image and its Gallery record naming the worker.
Not in Phase 3: Mac-driven updates, ComfyUI install and the same-project check (Phase 3.5); automatic target selection, fallback to the Mac, concurrent jobs and a durable queue; transfer resume or cancel, deleting models on the worker and total capacity accounting; running Gallery revisions, style presets, video or LoRA training on the worker; a worker UI; performance tuning.
Tests (Mac, one per rule; the local worker stands in for Windows):
- Key: every worker route, PowerShell included, refuses a missing or wrong key.
- Transfer: a file with the same hash on the worker is not sent; a missing file is sent and verified; a hash mismatch is refused and the file never enters a model folder; too little free space returns a clear error.
- Target: no target → worker; Mac named → Mac; no worker configured → Mac; worker configured but unreachable → clear error and nothing runs on the Mac.
- GPU guard: utilization above 90 % → refused, nothing runs on the Mac.
- Interruption: worker lost mid-job → job failed with that reason, not retried.
- Record: the job and Gallery record name the machine.
- Flow: one sentence through transfer to image against the local worker.
- No new failures against `main` before the task.
Tests (Windows, real): the First check; the Exit runs; the worker-stopped and GPU-busy errors once each. The start script is verified only on Windows.

#### Phase 3.5 — The Mac maintains the worker

Role: support. Depends on: Phase 3.
Scope:
- Install ComfyUI from zero and update it, and install and update its custom nodes, on the worker through the worker's PowerShell control, driven from the Backend/MCP. A fresh install never deletes or overwrites the owner's models or an existing ComfyUI; models stay in one shared location.
- Mac-driven project update: the Mac tells the worker to move its checkout to exactly the Mac's current commit, then restart, and confirms the worker comes back on that commit. The mechanism (for example fetch-and-checkout of the Mac's commit, or the Mac sending the commit) is the builder's choice; the Mac decides the version and Windows needs no separate update step by the owner.
- Same-project check: worker reports its git commit, workflow templates and custom-node names (names only, no versions), plus the ComfyUI environment's Python and PyTorch/CUDA versions for diagnosis; `generate` on the worker refuses with a clear error naming what differs from the Mac when the commit, templates or the job's node names do not match. The Mac is the reference.
- Python: the worker and ComfyUI each use a fixed Python version installed by the scripts through `uv` (as the existing worker installer does), never the system Python. Windows prerequisites are only the NVIDIA driver and Git; the start script checks them and fails with a clear error when missing.
Remove: the old worker updater, migration and packaging scripts.
Unknowns, riskiest first: whether ComfyUI installs from zero and, with custom nodes, updates unattended on the owner's machine (Python environment, CUDA wheels, node dependencies); whether a worker can restart itself through its own PowerShell control and come back reachable; what "same" means for custom nodes (names only, or versions).
First check: in one evening window, through today's PowerShell control from the Mac, install ComfyUI from zero into a new folder, install one missing custom node and move the project to the Mac's commit, recording every manual fix.
Exit: in 3 consecutive real runs with zero manual fixes, an agent brings the worker to ready through MCP and then gets the image: one run starts with no ComfyUI installed (fresh install), one with a custom node the job needs missing, one with the worker on an older project commit than the Mac.
Demo: show the mismatch error, the agent's repair calls, the worker's reported state after repair and the resulting Gallery record.
Not in Phase 3.5: installing the NVIDIA driver or Git; automatic rollback of a failed update; uninstalling ComfyUI; scheduled automatic updates; deleting or syncing away models; comparing custom-node versions.
Tests (Mac, one per rule):
- Mismatch: a different commit, template or required node name → clear error listing the differences.
- Project update: after an update the worker reports the Mac's commit; a Mac commit the worker cannot obtain → clear error.
- Fresh install: a target folder that already has content is refused, never overwritten.
- Install failure: reported with its reason and the last lines of its log.
- Restart: the worker comes back reachable after a restart it triggered.
- No new failures against `main` before the task.
Tests (Windows, real): the First check; the three Exit runs (fresh install, missing node, older commit).

### Phase 4 — One-sentence flow: image → short clip

Role: core. Depends on: Phase 2 (resource record, workflow selection), Phase 3.5 (runs on the 4090 worker; its custom nodes are installed through the worker).
Scope: one fixed image-to-video workflow with frame interpolation, exposed as one MCP tool that takes a Gallery image and returns a clip with its Gallery record; models it needs registered in the resource record; runs on the worker by default, like `generate`.
Remove: the other video code (Wan keyframe, Argus MLX, Discord fixed video) — deleted, or kept frozen only with a stated reason.
Unknowns, riskiest first: which image-to-video model and interpolation node give acceptable quality and time on the owner's NVIDIA machine; whether the workflow's custom nodes install cleanly through the same-project check.
First check: run one image-to-video + interpolation workflow by hand in ComfyUI on the worker and record model, nodes, time and VRAM, before writing task specs.
Exit: from one sentence, an agent gets an image (Phase 2) and then a short interpolated clip of it, in 3 consecutive real runs with zero manual fixes.
Demo: give an agent one sentence; show the image, the clip, the worker that ran it and both Gallery records.

### Phase 5 — LoRA training for consistent characters and styles

Role: core. Depends on: Phase 2 (resource record), Phase 3 (training runs on the NVIDIA worker).
Scope: first real training run on a small owner dataset with one base model (SDXL or Anima); the chain train → register in the resource record → generate by name through MCP → smoke image; training dispatched to a worker; LoRA MCP tools redesigned around this chain.
Remove: the Phase 1 LoRA tools replaced by the redesign; trainer paths for base models not chosen here are frozen.
Unknowns, riskiest first: whether the trainer environment on the worker actually trains the chosen base model; whether the produced LoRA loads in ComfyUI; whether the character stays recognizable across different prompts.
First check: train one small LoRA by hand on the worker with the chosen base model and load it in ComfyUI, recording every step that fails, before writing task specs.
Exit: one real training yields a clearly named LoRA that an agent uses by name through MCP to produce several images of the same character; the train → register → generate chain runs 3 consecutive times with zero manual fixes.
Demo: show the run folder, effective parameters, the resource record and a set of images from different prompts; CTY judges consistency.

### Phase 6 — Prompt-combination dashboard

Role: add-on. Depends on: Phase 2 (resource record, workflow selection), Phase 5 (LoRAs to combine).
Scope: a recipe = prompt combination + workflow template + models/LoRAs + sampler parameters, unified with style presets; template parameters rendered from `.meta.json`; progress, errors and thumbnails on the Workbench; save a result as a recipe; MCP `generate_from_recipe`.
Remove: the separate combination and style-preset data paths and UI once recipes replace them (saved presets migrated, not deleted).
Unknowns, riskiest first: whether combinations and style presets can share one data model without breaking saved presets; whether `.meta.json` describes enough to build forms for every template.
First check: turn one saved style preset and one prompt combination into a recipe by hand and generate from it, before writing task specs.
Exit: a recipe built in the UI, including a trained LoRA, is used by an agent through MCP to generate an image, in 3 consecutive real runs with zero manual fixes.
Demo: CTY builds a recipe in the Workbench, then an agent generates from it by ID.

## Not now

- Non-Windows workers (macOS, Linux) and paid cloud compute.
- Workflow engines such as n8n or Zapier.
- UI redesign beyond what Phase 6 needs.
- Video beyond the one fixed image-to-video workflow with interpolation. Existing Wan keyframe, Argus MLX and Discord fixed-video code is kept but not developed further.

## Thresholds

Report and reassess after 3 tasks in a row that do not advance the active milestone, a blocker longer than 2 days, or 3 review rejections of one task. At 3 review rejections of one task, Producer pauses that task and asks CTY with options (narrow the requirement, change the design, or continue) before another correction; for the other thresholds Producer adopts an in-boundary recommendation under CTY's current delegation and reports it. Ask CTY whenever resolution requires a project-boundary decision.
