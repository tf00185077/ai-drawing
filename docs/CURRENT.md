# Current

2026-12-03 · `main` · Phase 2 active · **fresh Producer continuation authorized**
([request](requests/2026-12-03-fresh-phase-2-continuation.md)).

## State

- Phase 0 and Phase 1 are done. Phase 2 has its parts built and tested offline, but
  only one real run (the hand-run First check, 20 manual interventions).
- CTY replanned the rest of Phase 2 on 2026-12-03 as p2-10…p2-15: real run first, fix
  only what it trips on, then any number of LoRAs, any base model, removals and the
  exit ([ROADMAP](roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26)).
- p2-09 (explicit local registration) is frozen, unreviewed WIP on `main` (`9460a62`);
  its `resource_register` tool is registered but not accepted.
- [AID-253](http://127.0.0.1:3100/AID/issues/AID-253) coordinates the fresh
  continuation. p2-10 has not started its sentence-dependent run: all three
  p2-15 sentence fields still await CTY's input.

## Goals at a glance

| Goal | Built | Real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Yes | 3 Mac flows, zero fixes | Client call limit unverified |
| 2. One-sentence image flow | Mostly | First check only | Real flow, multi-LoRA, other families, removals |
| 3. LAN Windows workers | Partly | No | Never installed; registry, auth, durable queue |
| 4. Image-to-video clip | Partly (frozen code) | No | One fixed tool on the NVIDIA worker |
| 5. LoRA training | Mostly | No | First real training run |
| 6. Prompt dashboard | Mostly | No | One recipe with template/models |

## Next work

1. CTY supplies the three fixed exit sentences for [p2-15](tasks/p2-15-phase-exit/task.md)
   through the [pending question card](http://127.0.0.1:3100/AID/issues/AID-253#interaction-0043aacb-b81c-4bb2-9fa4-4c89e8fbf1fd).
   The response wakes Producer; no additional start approval is needed.
2. [p2-10](tasks/p2-10-real-run-baseline/task.md) → [p2-11](tasks/p2-11-fix-blockers/task.md)
   → [p2-12](tasks/p2-12-multi-lora/task.md) → [p2-13](tasks/p2-13-any-base-model/task.md)
   → [p2-14](tasks/p2-14-remove-unused-civitai/task.md) → [p2-15](tasks/p2-15-phase-exit/task.md).
   Anything else goes to the [backlog](tasks/BACKLOG.md).

## Working rules in force

- Work in the canonical `tim-paperclip/projects/ai-drawing` checkout on `main`
  ([request](requests/2026-12-03-git-main-round-continuation.md)).
- Phase 2 execution rules and Thresholds: [ROADMAP](roadmap/ROADMAP.md).
- Verification levels and evidence size: [decision](decisions/verification.md).
