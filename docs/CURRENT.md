# Current

2026-12-04 · `main` · Phase 2 active · **fresh Producer continuation authorized**
([request](requests/2026-12-03-fresh-phase-2-continuation.md)).

## State

- Phase 0 and Phase 1 are done. Phase 2 has an accepted real MCP baseline:
  [p2-10](tasks/p2-10-real-run-baseline/task.md), 19 calls, eight manual interventions,
  Gallery `4464`, artifact `3879`; independent checklist QA passed. The earlier
  hand-run First check needed 20 interventions. Neither is a Phase 2 exit run.
- CTY replanned the rest of Phase 2 on 2026-12-03 as p2-10…p2-15: real run first, fix
  only what it trips on, then any number of LoRAs, any base model, removals and the
  exit ([ROADMAP](roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26)).
- p2-09 (explicit local registration) is frozen, unreviewed WIP on `main` (`9460a62`);
  its `resource_register` tool is registered but not accepted.
- [AID-253](http://127.0.0.1:3100/AID/issues/AID-253) coordinates the fresh
  continuation. CTY supplied all three [fixed sentences](requests/2026-12-03-phase-2-fixed-sentences.md);
  they are recorded verbatim in p2-15. p2-10 is accepted at `9d6293e8`, with
  QA at `2fb83801`; its image was retrieved through MCP and independently checked.
- p2-11a candidate `96a81cea` completed its first real MCP download: resource `84`,
  11,860,808 bytes, verified hash ([delivery](tasks/p2-11a-civitai-delivery-host/manifest.md)).
  It is unaccepted: final Backend/MCP suites have three/six failures. Snapshot
  publication is separately authorized below; it does not satisfy acceptance.
  [Bounded triage](tasks/p2-11a-suite-gate-triage/task.md) compares those failures
  with pre-fix source: all nine reproduce there. No passing full-suite baseline
  is certified. The smoke failures include post-SIGINT audit traffic, not merely
  stale counts. CTY [rejected and deferred](requests/2026-12-03-defer-unplanned-repairs.md)
  the whole repair package: record and defer unplanned repairs unless evidence shows
  the entire agreed work cannot proceed. The [impact assessment](tasks/p2-11a-suite-gate-repair/impact.md)
  establishes no such workflow blocker; the nine findings are in the backlog.
  The suite gate remains unmet; p2-09 stays frozen and no repair is dispatched.
- p2-11b candidate `127bc724` now starts directly and completed a seven-call real
  MCP flow using installed resources `83`/`82`, with zero host/product fixes:
  Gallery `4465`, artifact `3880` ([delivery](tasks/p2-11b-mcp-entrypoint/manifest.md)).
  Independent [QA](tasks/p2-11b-mcp-entrypoint/review.md) at `c97115dd` confirms
  D1/D2 MET and **FAIL — D3 NOT MET**: Backend 3 / MCP 6 failures remain. Both
  candidates remain unaccepted; the rerun is not exit evidence.
- CTY [authorized committing and pushing the current main snapshot](requests/2026-12-04-publish-current-main-snapshot.md).
  This publication-only request includes the existing candidates, failed QA
  evidence, deferred findings and memory cleanup. It does not approve the pending
  gate exception, accept the product, dispatch repairs or start p2-12. Historical
  delivery documents describe their earlier unpushed state.

## Goals at a glance

| Goal | Built | Real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Yes | 3 Mac flows, zero fixes | Client call limit unverified |
| 2. One-sentence image flow | Mostly | Baseline; initial download; direct-start configured flow | Suite gate/acceptance, multi-LoRA, other families, removals |
| 3. LAN Windows workers | Partly | No | Never installed; registry, auth, durable queue |
| 4. Image-to-video clip | Partly (frozen code) | No | One fixed tool on the NVIDIA worker |
| 5. LoRA training | Mostly | No | First real training run |
| 6. Prompt dashboard | Mostly | No | One recipe with template/models |

## Next work

1. [p2-11](tasks/p2-11-fix-blockers/task.md): CTY accepted
   [plan revision 2's sequencing](requests/2026-12-04-p2-11b-sequencing.md).
   The permitted p2-11b Coding/QA handoff is complete, with an adverse D3 verdict;
   prerequisite closure does not resolve the gate. The nine repairs remain
   deferred. [AID-259](http://127.0.0.1:3100/AID/issues/AID-259) now presents a
   [bounded gate exception](tasks/p2-11-fix-blockers/gate-proposal.md) for CTY:
   cover only the two exact p2-11 candidates and nine inherited failure nodes,
   retaining actual failed results and independent checklist reviews. **Pending;
   no gate adjustment is authorized yet.** The alternative is to keep p2-11 held.
   The p2-11a executor and existing redirect QA remain blocked; no repair or new
   implementation card is opened. The later owner request authorizes snapshot
   publication only; acceptance and continuation remain held.
   After accepted p2-11 work, continue with
   [p2-12](tasks/p2-12-multi-lora/task.md) → [p2-13](tasks/p2-13-any-base-model/task.md)
   → [p2-14](tasks/p2-14-remove-unused-civitai/task.md) → [p2-15](tasks/p2-15-phase-exit/task.md).
   Anything else goes to the [backlog](tasks/BACKLOG.md).
2. p2-10 diagnosed the current flow and recorded manual fixes. The final three
   consecutive zero-fix runs remain p2-15; the baseline does not count toward them.

## Working rules in force

- Work in the canonical `tim-paperclip/projects/ai-drawing` checkout on `main`
  ([request](requests/2026-12-03-git-main-round-continuation.md)).
- Phase 2 execution rules and Thresholds: [ROADMAP](roadmap/ROADMAP.md).
- Verification levels and evidence size: [decision](decisions/verification.md).
