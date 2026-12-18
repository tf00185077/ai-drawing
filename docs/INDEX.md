# Document map

Docs keep current facts and the reasons behind them. Running logs, facts the code
already states and task-process records are not kept here; Git history has them.
Source code and the live API schema (`/openapi.json`) are authoritative over prose.

## Start

- [README](../README.md) — what the system is, components, quick start
- [AGENTS.md](../AGENTS.md) — agent guide, conventions, verification
- [Project memory](memory/MEMORY.md) — lessons a future agent would otherwise get wrong

## Direction and state

| Document | Holds |
|---|---|
| [ROADMAP](roadmap/ROADMAP.md) | destination, phases, exits, [Phase 4 video](roadmap/PHASE-4.md), [Phase 4.5 Windows migration](roadmap/PHASE-4.5.md), [Phase 5 LoRA training](roadmap/PHASE-5.md), [Phase 6 prompt recipes](roadmap/PHASE-6.md), [Phase 6.5 Windows release deployment](roadmap/PHASE-6.5.md) and [Phase 7 Windows service startup](roadmap/PHASE-7.md) |
| [CURRENT](CURRENT.md) | Windows-local deployment, accepted milestones and paused worker work |
| [PROGRESS](PROGRESS.md) | what each phase delivered, its source and verification evidence |
| [decisions/](decisions/) | settled owner decisions: [roadmap](decisions/roadmap.md), [MCP](decisions/mcp.md), [Civitai](decisions/civitai.md), [verification](decisions/verification.md) |
| [requests/](requests/) | owner directions and their decision history |
| [tasks/](tasks/) | Phase 2 task evidence (p2-10…p2-15), [paused Phase 3 preparation](tasks/p3-00-first-check/pause-disposition.md), [Phase 4 Windows acceptance](tasks/p4-03-windows-local-exit/task.md), and the [backlog](tasks/BACKLOG.md) |

## System

| Topic | Document |
|---|---|
| Architecture | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Operating policy | [OPERATING-POLICY.md](OPERATING-POLICY.md) |
| Setup and launcher | [setup.md](setup.md) |
| Unified Windows releases and version checks | [Operator procedure](unified-releases.md), [Phase 6.6](roadmap/PHASE-6.6.md) and [design](superpowers/specs/2026-12-17-unified-windows-release-design.md) |
| Windows-local ComfyUI migration | [windows-local-migration.md](windows-local-migration.md) |
| MCP tools and agent rules | [mcp.md](mcp.md) |
| MCP coverage and Windows compatibility | [mcp-windows-audit.md](mcp-windows-audit.md) |
| Direct Backend checks outside MCP | [backend-windows-audit.md](backend-windows-audit.md) |
| Civitai, downloads, resource records | [civitai.md](civitai.md) |
| API contract | [api-contract.md](api-contract.md) (points to `/openapi.json`) |
| Remote Windows worker (paused) | [windows-worker.md](windows-worker.md) |
| LoRA training | [lora-training.md](lora-training.md) |
| Prompt Workbench, templates, shared image styles | [prompt-dashboard.md](prompt-dashboard.md) |
| Series Generator, one-time XLSX import, results and backup | [series-generator.md](series-generator.md) |
| Patreon publishing in Codex | [Patreon skill](../publisher/codex/patreon-publish/SKILL.md) and [Gallery claims and results](../publisher/codex/patreon-publish/references/gallery.md) |
| Publishing API, approvals, batches, queue, claims and error codes | [publishing.md](publishing.md) |
| Editable publishing folders, Gallery status filters, backfill and archive recovery | [publishing-folders.md](publishing-folders.md) |
| Gallery retouch, previews, local models, presets and automatic delivery choices | [gallery-retouch.md](gallery-retouch.md) |

## Team

- [Former Paperclip workflow](team/README.md) — roster, rules, [roles](team/roles/), [channel routing](team/channel-routing.md), and [skill bindings](team/skill-bindings.md)
