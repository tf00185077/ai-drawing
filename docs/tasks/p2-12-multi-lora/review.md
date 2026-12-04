# p2-12 delivery review

Verdict: PASS
Review round: 1

2026-12-04 · Independent QA [AID-269](http://127.0.0.1:3100/AID/issues/AID-269).
Reviewed product: `4fabe4703c15a4396494dcf5e04da8a81e1e4864`.
Pre-task main: `39748c045229b1b45dacfe60ef8f6df9f4a29a36`.
Coding delivery documents: `eb7aab671e10847bd3f9bc4b911decd4cfe5c14e`.
The delivery HEAD and tested working files have no diff from the candidate under
`backend`, `mcp-server`, `frontend`, `scripts/run-mcp-server.sh`, `pytest.ini`
or `tools`. Review is limited to the four Done-when items.

## Checklist

| Item | Verdict | Independent evidence |
|---|---|---|
| D1: real checkpoint + two LoRAs, both triggers in Gallery, zero manual fixes | MET | Inspected all eight raw MCP calls and the driver; independently read resources, the same completed job, canonical artifact and image through registered stdio MCP. Binding, graph, strengths, triggers and retrieved PNG match delivery. |
| D2: one offline two-LoRA test checks graph and record | MET | Ran the delivered business test and four existing zero/single-LoRA cases: **5 passed**. An in-memory mutation bypassing the second loader failed the delivered test at its sampler-chain assertion. Inspected its fresh MCP reads and SQLite binding/graph assertions. |
| D3: no fixed LoRA-count cap | MET | Reviewed Backend/MCP selectors, binding/application schemas, selection resolution, graph compiler, queue snapshots and recording. Lists and aggregate triggers/sources/skips are uncapped; graph growth follows selection length. Selection order and independent strengths reach the model and both CLIP paths. |
| D4: no new failures against pre-task main | MET | Read final-candidate suite/build logs and the exact three-node pre-task comparison: Backend **671 passed**; MCP **345 passed, 1 skipped, 3 baseline failures**; frontend **27 passed**, build passed. No redundant full-suite rerun. |

Evidence: [Coding manifest](manifest.md), [compact real-run record](evidence.json),
[Coding raw calls/drivers/suite logs](http://127.0.0.1:3100/api/attachments/2d7a2adf-2531-4822-8602-76a5c1f75c15/content),
[independent QA calls/drivers/results](http://127.0.0.1:3100/api/attachments/02fd6243-6612-4cc6-8fa7-4c4419de46e3/content).

## Findings

No rejected Done-when items or introduced defects found in scope.
Inherited unsuccessful blocker fixes: **0**; task rejections: **0**, unchanged.

## Verification and boundaries

**Real generation evidence:** Coding submitted job
`b4d35d3d-197d-4cf0-9a0a-dee178c61a9e` once, using checkpoint `83` and compatible
recorded Illustrious/SDXL LoRAs `82`, `80`. The eight-call completed proof has
one generate, no timeout, zero manual fixes and no intervening repair. Preparation
refreshed resource 80 metadata through accepted MCP acquisition, reusing its file.

**Running service and artifact retrieval:** QA used six read-only MCP calls on
that existing job; no new generation, restart, download or resource write.
Gallery image `4466` and canonical artifact `3881` share the same image path.
The canonical artifact binding lists both LoRAs, with model/CLIP strengths
`0.6/0.4` and `0.7/0.5`. Its stored `default_lora` graph chains checkpoint node
`4` → loader `10` → loader `11`; the sampler and both text encoders consume
`11`. Applied triggers are `louise`,
`black cape, white shirt, black skirt, black_thighhighs, pentacle`, and
`ArsMJStyle, Watercolor`, in selection order before the caller prompt.
Seed `20261204`, 4 steps, CFG 7, Euler/normal and 512×512 match the graph/record.

QA retrieved and decoded the actual PNG through
`gallery_get(artifact_id=3881, include_content=true)`: **439,066 bytes**, 512×512,
SHA-256 `66b63b0ae474c10010920e183eb06a44406483ff7fa143f16a663b2982205c10`.
Bytes match both Coding's raw MCP response and its
[uploaded PNG](http://127.0.0.1:3100/api/attachments/df7a2b31-8b15-4f1a-a1b7-db2590a10cb7/content).
Live OpenAPI and registered MCP discovery expose uncapped resource LoRA arrays.
Deployment evidence pins Backend launch to `8fc87475`, whose Backend/workflow
paths equal the candidate; QA's persisted round trip confirms loaded behavior.
Reachability alone was not treated as source identity.

**Offline checks run by QA:** with `TMPDIR="$PAPERCLIP_SCRATCH_DIR"`,
`AI_DRAWING_TEST_ROOT="$PAPERCLIP_SCRATCH_DIR/qa-regression"` and the repository's
MCP interpreter, ran:

```sh
backend/.venv/bin/python -m pytest -c pytest.ini \
  backend/tests/test_resource_defaults.py::test_two_resource_loras_chain_in_selection_order_and_persist_full_application \
  backend/tests/test_resource_defaults.py::test_registered_defaults_reach_real_graph_and_canonical_fresh_reads \
  backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding \
  -q --timeout=60
# 5 passed, 1 existing Pydantic warning; 6.59s
```

The delivered test exercises registered MCP, Backend routes, real SQLite,
admission, compiler, queue and recording. HTTP transport, model files and ComfyUI
execution/output bytes are synthetic. It checks reverse resource-ID selection
order, separate strengths, 65 triggers, six recommendation sources, caller
overrides, graph consumers and persisted records. QA's scratch-only pytest plugin
temporarily routed the sampler to the first loader; the same test failed at
`test_resource_defaults.py:95` (`['10', 0] != ['11', 0]`), then the process exited.
No repository source was modified by that check.

**Reused suite evidence:** the complete Backend/MCP/frontend suites and build ran
on implementation `8fc87475`. The only product-path change to final candidate
`4fabe470` is the registered generate tool's description; the affected two-LoRA
regression also passed afterward. The raw MCP failure nodes are
`test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
with `[None-resource_register]`, `[http-resource_register]` and
`[connection-resource_register]`. All three fail at the same `assert requests`
on the candidate and untouched archived pre-task `39748c04`, using the same
interpreter/configuration with isolated roots. Historical failure counts were
not used as today's baseline.

## Notes

The remaining six-entry application parameter bound describes the six supported
distinct parameter names, not the resource count; per-resource public metadata
and numeric strength bounds also do not cap selected LoRAs. Existing raw-template
capacity checks remain, while resource-ID mode creates the required loaders.

The complete LoRA list is in the canonical Gallery artifact binding. The legacy
image scalar `lora` retains the last loader, and resource 80's public
`sha256_verified` is null; neither is presented as stronger evidence. The
four-step image is visibly distorted per delivery; aesthetics and image quality
were not accepted here. This is not a p2-15 exit run. Cancellation, later phases
and unrelated repairs were not reviewed. Full suites were reused, not rerun by QA.

No product edits, pushes or Producer verdict changes. Separate acceptance and
publication belong to [AID-270](http://127.0.0.1:3100/AID/issues/AID-270).

## Coverage

| item | level | guarding_test | status |
|---|---|---|---|
| D2 | P1 | backend/tests/test_resource_defaults.py::test_two_resource_loras_chain_in_selection_order_and_persist_full_application | active |
