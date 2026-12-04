# Progress

How the project got here, by phase. "Real run" means verified with real
Civitai/ComfyUI/Gallery, not offline tests. Details of any step are in the Git
history at the listed commit.

## Phase 0 — Clean foundation (done 2026-11-24)

`main` integrated, docs rebuilt in English, history and OpenSpec removed, every
test suite passing on Windows (Backend 2018, MCP 314) and later macOS.

## Phase 1 — MCP for agents (done 2026-11-26)

| Result | Commit |
|---|---|
| One envelope and one intent tool per action | `ef8302c` |
| Bounded `wait_for_job` with result locators (50 s) | `10d4593` |
| `health` and `list_workers` | `c5e10eb` |
| **Exit:** three consecutive real Mac flows (image + revision), zero manual fixes; CTY accepted the demo | `411544f` |

Baseline before Phase 1: 23 manual interventions per flow.

## Phase 2 — One-sentence image flow (active)

| Result | Commit | Real run |
|---|---|---|
| First check by hand: search → key download → register → `default_lora` image; 20 manual interventions | `a9de233` | Yes, once |
| Private key file; key only on the final request | `24dad88` | No |
| Resource record with typed metadata and SDXL-group mapping | `211208a` | No |
| Bounded downloads: 8 GiB/file, 20 GiB free floor, safetensors, hash, no overwrite | `0508ac4` | No |
| Typed public allowlist for resource metadata | `3e70e04c` | No |
| Durable download jobs, truthful restart interruption | `d558acfb` | No |
| Civitai search and version inspect | `3156d87b` | No |
| Registered resource reads and reuse through MCP | `57a17555` | No |
| Generation from resource IDs (checkpoint + 0/1 LoRA) | `b2b27727` | No |
| Automatic trigger words and recommended parameters | `246c7f37` | No |
| Explicit local registration (p2-09) — stopped, unreviewed WIP | `9460a62` | No |
| p2-10: sentence 1 through real MCP to Gallery `4464` / artifact `3879`; 19 calls, eight explicit manual interventions; independent checklist QA passed | `9d6293e8` (delivery), `2fb83801` (QA) | Yes, once; not exit |
| p2-11a candidate, unaccepted: first MCP acquisition verified resource `84`; focused regression passed; Backend/MCP gate remains unmet (3/6 failures). [Triage](tasks/p2-11a-suite-gate-triage/manifest.md) reproduced all nine on pre-fix source; CTY [deferred the repair package](requests/2026-12-03-defer-unplanned-repairs.md). Findings are backlogged; [workflow impact](tasks/p2-11a-suite-gate-repair/impact.md) does not establish whole-flow blockage | `96a81cea` (product), `3a51db88` (download evidence), `321d920c` (offline triage), local and unpushed | Initial download only; no new image |

Lesson: ten tasks produced well-tested parts but no second real run; review rounds
reached nine rejections on one task. On 2026-12-03 CTY replanned the rest as
p2-10…p2-15 with real runs first ([ROADMAP](roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26)).
CTY then requested a [fresh Producer continuation](requests/2026-12-03-fresh-phase-2-continuation.md)
from updated `main` and supplied the [three fixed sentences](requests/2026-12-03-phase-2-fixed-sentences.md).
The [accepted baseline](tasks/p2-10-real-run-baseline/task.md) now identifies the
observed blockers; [p2-11](tasks/p2-11-fix-blockers/task.md) fixes only those.
CTY [accepted the p2-11b sequencing exception](requests/2026-12-04-p2-11b-sequencing.md):
planned implementation and real MCP verification may proceed while p2-11a's
suite gate, acceptance and publication remain held. The nine repairs remain
deferred. This decision adds no test or live-run evidence.
Producer has dispatched the [p2-11b spec](tasks/p2-11b-mcp-entrypoint/task.md) to
[Coding AID-262](http://127.0.0.1:3100/AID/issues/AID-262), with
[independent QA AID-263](http://127.0.0.1:3100/AID/issues/AID-263) waiting natively
for its exact candidate and measured checklist. Gate coordinator AID-259 waits
for that verdict; p2-11a and its existing QA remain held. This is an authorized
handoff, with no additional test, service, generation or retrieval evidence yet.

## Phases 3–6 — existing code, no real run yet

- **Phase 3 workers:** worker proxy, `execution_target=worker`, LAN discovery exist;
  never installed successfully. Missing: authentication, same-project check, durable
  concurrent queue, registry/heartbeat/`auto`, updater replacement.
- **Phase 4 clip:** Wan image-to-video workflows and FILM interpolation exist (frozen).
  Missing: the one fixed MCP tool and a real run.
- **Phase 5 LoRA:** datasets, captioning, preflight, recipe compiler, sd-scripts runner,
  registration, smoke test, UI and MCP tools exist. Missing: a real training run and
  training on a worker.
- **Phase 6 dashboard:** Prompt Workbench, comma-atomic library, templates with
  manifests, style presets exist. Missing: one recipe (prompts + template + models +
  parameters), Workbench feedback, `generate_from_recipe`.
