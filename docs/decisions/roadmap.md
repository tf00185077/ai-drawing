# Decisions · roadmap and way of working

Settled owner decisions. Each line: decision · why · source. Superseded decisions are
removed; Git history keeps them.

## Direction

- Core purpose: one sentence to an agent → Civitai resources found, downloaded and registered → matching workflow → image or short clip; consistent characters and styles through owner-trained LoRAs · the project's original need · owner
- Layers: core = MCP, Civitai tools and resource record, workflow selection, fixed image-to-video, LoRA training; support = Windows workers (Mac too slow); add-on = prompt dashboard · owner
- Phase order: MCP basics → one-sentence image flow → LAN Windows workers → image-to-video clip → LoRA training → prompt dashboard · core before support, support before add-ons; video and LoRA need the NVIDIA worker · owner
- This project provides Civitai search, download and registration through MCP using the free public API; the agent decides what to look for · owner
- No base model family is excluded in advance; a new family = mapping row + workflow template, no code change · owner 2026-12-03
- Any number of LoRAs per generation; Phase 2 proves it with two · owner 2026-12-03
- Use is personal and non-commercial: licenses are recorded, not filtered · owner 2026-11-26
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
- Phase 3 is redefined for the one RTX 4090 worker and split into Phase 3 (image on the 4090 with Mac-to-worker model transfer, shared-key auth, worker by default) and Phase 3.5 (ComfyUI/custom-node install and update, `git pull` + restart, same-project check); the owner chooses the target, with no automatic selection or fallback; the GPU >90 % guard only refuses; one job at a time; the planned durable-queue/auto Phase 3.6 is cancelled · one NVIDIA machine, owner games on it, Windows test time is 19:00–20:00 · owner 2026-12-07 ([exact request](../requests/2026-12-07-phase-3-scope.md))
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
