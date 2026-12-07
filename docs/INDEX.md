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
| [ROADMAP](roadmap/ROADMAP.md) | destination, phases, exits, Phase 2 tasks and execution rules |
| [CURRENT](CURRENT.md) | where the project is now, next work |
| [PROGRESS](PROGRESS.md) | what each phase delivered, with commits |
| [decisions/](decisions/) | settled owner decisions: [roadmap](decisions/roadmap.md), [MCP](decisions/mcp.md), [Civitai](decisions/civitai.md), [verification](decisions/verification.md) |
| [requests/](requests/) | CTY's directions still in force, verbatim |
| [tasks/](tasks/) | Phase 2 task evidence (p2-10…p2-15), [Phase 3 First check preparation](tasks/p3-00-first-check/preflight.md) and the [backlog](tasks/BACKLOG.md) |

## System

| Topic | Document |
|---|---|
| Architecture | [ARCHITECTURE.md](ARCHITECTURE.md) |
| Operating policy | [OPERATING-POLICY.md](OPERATING-POLICY.md) |
| Setup and launcher | [setup.md](setup.md) |
| Windows-local ComfyUI migration | [windows-local-migration.md](windows-local-migration.md) |
| MCP tools and agent rules | [mcp.md](mcp.md) |
| Civitai, downloads, resource records | [civitai.md](civitai.md) |
| API contract | [api-contract.md](api-contract.md) (points to `/openapi.json`) |
| Windows worker | [windows-worker.md](windows-worker.md) |
| LoRA training | [lora-training.md](lora-training.md) |
| Prompt dashboard, templates, style presets | [prompt-dashboard.md](prompt-dashboard.md) |

## Team

- [Team guide](team/README.md) — roster, workflow, rules; [roles](team/roles/), [channel routing](team/channel-routing.md), [skill bindings](team/skill-bindings.md)
