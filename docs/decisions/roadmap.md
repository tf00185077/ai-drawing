# Decisions · roadmap and way of working

Settled owner decisions. Each line: decision · why · source. Superseded decisions are
removed; Git history keeps them.

## Direction

- Core purpose: one sentence to an agent → Civitai resources found, downloaded and registered → matching workflow → image or short clip; consistent characters and styles through owner-trained LoRAs · the project's original need · owner
- Windows is the permanent host for real operation and acceptance. Codex, the MCP server, Backend and CUDA ComfyUI run on the same RTX 4070 Ti machine. Phase 3 and 3.5 LAN-worker work stays paused · direct Windows operation replaces the Mac-to-worker deployment · [owner 2026-12-08](../requests/2026-12-08-windows-primary.md)
- Phase 4.5 qualifies the native Windows deployment and tests the Backend operations outside MCP directly. Finish it before Phase 5 LoRA training, then proceed to Phase 6 prompt recipes · the migration audit identified Windows-specific work beyond the accepted video flow · [owner 2026-12-08](../requests/2026-12-08-phase-4-5.md)
- Open Phase 6.5 to make the registered Windows Backend service follow each release CTY approves in Codex chat after one-time setup · the Phase 5 and 6 switch procedures exposed recurring elevation for protected deployment files · [owner 2026-12-09](../requests/2026-12-09-phase-6-5-approved-windows-releases.md)
- Run the Phase 6.5 First check and switches through the existing Windows Backend service · CTY chose direct switching after the Phase 6 technical exit · [owner 2026-12-09](../requests/2026-12-09-phase-6-5-approved-windows-releases.md#direct-windows-switching)
- Verify the real service SID's Git fetch, staging and directory access during the Phase 6.5 one-time installation, before admitting a new binding · CTY authorized this timing to avoid a separate production restart · [owner 2026-12-09](../requests/2026-12-09-phase-6-5-approved-windows-releases.md#direct-windows-switching)
- Open Phase 7 for service-level startup checks and operation-time resource checks on Windows-local ComfyUI, Backend and MCP · model and data inventories change during normal use · CTY will initialize E: and move ComfyUI before implementation · [owner 2026-12-09](../requests/2026-12-09-phase-7-service-startup.md)
- Allow Phase 7 to proceed after the E: migration with the installed Windows service and administrator-approved deployment path while Phase 6.5 is pending. Use an Anima text-to-image request with its main model missing as the fixed negative acceptance case · [owner 2026-12-09](../requests/2026-12-09-phase-7-service-startup.md#decisions-after-review-round-1)
- Adopt Phase 9 after the registered Windows Phase 8 exit. MCP, Discord and Workbench share one image recipe. Retire all legacy presets, including `001`, with exact data retained for recovery · the owner asked to implement the reviewed [shared image styles plan](../../plans/shared-image-styles.md) on 2026-12-10 · [requirements](../../plans/shared-image-styles.req.md#current-request)
- Open Phase 10 for owner-curated, tier-locked Patreon posts from the Windows host. Implement in parallel with Phase 9 acceptance and coordinate the production cutovers · [owner direction](../requests/2026-12-10-phase-10-patreon-publishing.md)
- Codex controls the default daily trigger. Each invocation can publish the next eligible batch, even on the same date. Keep successful batches out of the queue and archive the captured version. Report failures for correction and retry. Let an active claim settle under its original terms before switching releases · [owner decisions 2026-12-17](../superpowers/specs/2026-12-17-unified-windows-release-design.md#patreon-scheduling-and-outcomes)
- CTY approves each Windows deployment once. Codex completes all normal stages automatically and interrupts only for exceptions. The single approval is excluded from the manual-fix count. Recovery sessions, unplanned retries and manual repairs still count · [owner direction 2026-12-18](../unified-releases.md) · [Phase 6.6 verification](../roadmap/PHASE-6.6.md#verification-and-exit)
- This project provides Civitai search, download and registration through MCP using the free public API; the agent decides what to look for · owner
- No base model family is excluded in advance; a new family = mapping row + workflow template, no code change · owner 2026-12-03
- Any number of LoRAs per generation; Phase 2 proves it with two · owner 2026-12-03
- The original image workflow records resource licenses for personal use · owner 2026-11-26. The owner authorized tier-locked Patreon publishing of individually approved Gallery images for Phase 10 · [owner 2026-12-10](../requests/2026-12-10-phase-10-patreon-publishing.md)
- Video scope: one fixed image-to-video workflow with frame interpolation · owner
- Not now: non-Windows workers and paid cloud, workflow engines (n8n, Zapier), UI redesign beyond Phase 6, video beyond the fixed workflow · owner

## Phases and exits

- Every phase states Role, Depends on, Scope, Remove, Unknowns, First check, Exit and Demo; Remove makes each phase shrink what is outside its scope · the project drifted by adding without removing · owner
- A phase exit needs 3 consecutive real runs with zero manual fixes (any human action, retry, workaround or non-MCP call) · earlier runs worked only after repeated manual fixes · owner
- Finish first, then correct through real runs: a phase reaches a real end-to-end run early and fixes only what real runs trip on · ten Phase 2 tasks polished parts without one real run · owner 2026-12-03
- Phase 2 tasks follow the execution rules in the [ROADMAP](../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26): only what the card lists, other needs to the backlog, one day / ~300 lines per task, tests only for changed behavior, no kickoff review, checklist-only QA · owner 2026-12-03
- p2-14 alone may exceed the line cap through pure deletions, fully counted separately; added/rewritten non-test glue stays about 300 lines, with the one-day limit and existing scope, QA, real-run and data-preservation rules unchanged · the named unused modules exceed 4,000 lines · owner-confirmed@"可以不受300行約束。", selected `bulk_deletion_exception` ([exact request and native answer](../requests/2026-12-04-p2-14-removal-size-exception.md))
- Unplanned repairs this round are recorded and deferred unless concrete evidence shows that the entire agreed work cannot proceed; only the smallest necessary scope may then be considered. The p2-11a nine-repair package was rejected, with no full-suite gate waiver · owner-confirmed, 2026-12-03 ([exact request](../requests/2026-12-03-defer-unplanned-repairs.md))
- Planned p2-11b implementation and real MCP verification may proceed before p2-11a acceptance; a's D3, acceptance and publication stay held, and all nine repairs remain deferred · supersedes only the requirement to wait for a's acceptance, allowing agreed work to continue · owner-confirmed by accepted native confirmation, plan revision 2 ([decision record](../requests/2026-12-04-p2-11b-sequencing.md)); no free-form owner wording was supplied
- The current main may be published as a WIP snapshot, preserving unaccepted candidates and actual failed gates; Hermes owns the push/readback after Producer's checkpoint · supersedes the preceding publication hold for this snapshot only, with no acceptance, repair, p2-12 or deployment approval · owner-confirmed, 2026-12-04 ([exact request](../requests/2026-12-04-publish-current-main-snapshot.md))
- Thresholds: report and reassess after 3 non-advancing tasks in a row or a blocker over 2 days; 3 review rejections of one task pause it for a CTY decision · owner 2026-11-27

## Authority

- Inside the approved roadmap Producer adopts its recommended options, proceeds and reports choices with results; changes to scope, order, architecture or constraints go to CTY · avoid routine approval waits · owner ([request](../requests/2026-11-26-phase-2-start-and-key-file.md))
- CTY alone judges aesthetics; technical checks never imply artistic acceptance · owner
- Nearly all operations are allowed by default ([operating policy](../OPERATING-POLICY.md)) · owner removed approval gates · owner
- The company is paused until CTY resumes it ([request](../requests/2026-12-03-owner-pause-and-main-snapshot.md)) · owner 2026-12-03

## Documents

- Docs are English only · owner preference; AI translates on demand · owner
- The repo adapts to the fixed `project-roadmap-steering` skill (ROADMAP, CURRENT, PROGRESS, requests, decisions) · the skill does not change · owner
- Task specs in `docs/tasks/<task>/task.md` are the only spec format (no OpenSpec) · owner
- Docs keep current facts and reasons only: no running logs, no facts the code already states, no task-process records; durable lessons go to `docs/memory/` in the `project-memory-curation` shape · old content misled agents · owner 2026-11-24, 2026-12-03

## Open questions

- Remove, rather than freeze, the video code outside the fixed image-to-video workflow? Decided in Phase 4 (its Remove field).
