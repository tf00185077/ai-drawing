# Document map

## Start

- [README](../README.md) — what the system is, components, quick start
- [AGENTS.md](../AGENTS.md) — agent guide, conventions, verification
- [Project memory](memory/MEMORY.md) — durable facts for agents

## Product

| Topic | Document | State |
|---|---|---|
| Architecture | [ARCHITECTURE.md](ARCHITECTURE.md) | current |
| Operating policy | [OPERATING-POLICY.md](OPERATING-POLICY.md) | current |
| Current state | [CURRENT.md](CURRENT.md) | current |
| Owner-paused source snapshot | [Owner request and scope](requests/2026-12-03-owner-pause-and-main-snapshot.md) | current; p2-09 interrupted WIP, not accepted |
| Progress history | [PROGRESS.md](PROGRESS.md) | current |
| Decisions | [decisions/](decisions/) | current |
| Owner requests (verbatim) | [requests/](requests/) | current |
| Task specs | [tasks/](tasks/) (`p<phase>-<nn>-<name>/task.md`) | current |
| Roadmap | [roadmap/ROADMAP.md](roadmap/ROADMAP.md) | current |
| Setup | [setup.md](setup.md) | current |
| Civitai credentials | [civitai-credentials.md](civitai-credentials.md) — owner Mac key-file locator and safe loading | current |
| Phase 2 resource identity | [topic](resource-records.md), [decision](decisions/civitai-resource-record.md), [p2-02 acceptance](tasks/p2-02-resource-record/acceptance.md) | exact review10 PASS; Backend foundation accepted |
| Phase 2 download limits | [topic](civitai-downloads.md), [decision](decisions/civitai-download-limits.md), [acceptance](tasks/p2-03-bounded-download/acceptance.md) | exact review3 PASS; bounded stock execution accepted |
| Verification scope | [decision](decisions/verification-scope.md), [request](requests/2026-11-27-verification-reassessment.md) | owner-directed 2026-11-27; allowlist metadata, capped evidence |
| Phase 2 download jobs | [decision](decisions/civitai-download-jobs.md), [acceptance](tasks/p2-04-durable-download-jobs/acceptance.md), [review](tasks/p2-04-durable-download-jobs/review.md) | accepted `d558acfb`, independent round-1 PASS; exact integration `da135d9a`; 0 rejections |
| Civitai agent discovery | [acceptance](tasks/p2-05-civitai-discovery/acceptance.md), [review 2](tasks/p2-05-civitai-discovery/review.md), [first FAIL](tasks/p2-05-civitai-discovery/review-round-1.md) | accepted `3156d87b`, integrated `b45b2d6b`; 1 rejection retained |
| MCP registered resource reads/reuse | [acceptance](tasks/p2-06-mcp-resource-records/acceptance.md), [review](tasks/p2-06-mcp-resource-records/review.md) | accepted `57a17555`, exact integration `694fe7af`; 0 rejections, 34 tools |
| Resource-bound workflow selection | [acceptance](tasks/p2-07-resource-workflow-selection/acceptance.md), [review 2](tasks/p2-07-resource-workflow-selection/review.md), [first FAIL](tasks/p2-07-resource-workflow-selection/review-round-1.md) | accepted `b2b27727`, exact integration `6ddcedb0`; 1 rejection retained, offline only |
| Automatic resource defaults | [acceptance](tasks/p2-08-resource-defaults/acceptance.md), [review](tasks/p2-08-resource-defaults/review.md), [renewed CLEAR](tasks/p2-08-resource-defaults/kickoff-review.md) | accepted `246c7f37`, exact integration `76dae173`; 0 rejections, offline only |
| Explicit local resource registration | [cleared task](tasks/p2-09-local-resource-registration/task.md), [kickoff CLEAR](tasks/p2-09-local-resource-registration/kickoff-review.md) | owner-paused interrupted WIP snapshot; report `ebe8772b`; [Coding AID-251](/AID/issues/AID-251) → [QA AID-252](/AID/issues/AID-252), 0 rejections; no implementation acceptance |
| Allowlist projection | [acceptance](tasks/p2-02a-allowlist-projection/acceptance.md), [review 2](tasks/p2-02a-allowlist-projection/review.md), [review 1](tasks/p2-02a-allowlist-projection/review-round-1.md) | accepted exact correction `3e70e04c`; 1 rejection retained |
| MCP server | [mcp.md](mcp.md) | current |
| Prompt dashboard | [prompt-dashboard.md](prompt-dashboard.md) | current |
| Windows worker | [windows-worker.md](windows-worker.md) | current |
| LoRA training | [lora-training.md](lora-training.md) | current |

Source code and live API schemas (`/docs`, `/openapi.json` on a running Backend) are authoritative over prose.

## Team

- [Team guide](team/README.md) — roster, workflow, rules; [roles](team/roles/), [channel routing](team/channel-routing.md), [skill bindings](team/skill-bindings.md)

## History

Earlier history is in git; it is not needed to understand the current state.
