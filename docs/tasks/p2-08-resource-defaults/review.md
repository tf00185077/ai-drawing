# p2-08 automatic resource defaults — independent delivery review

Verdict: PASS
Review round: 1
Reviewed: 2026-12-03 · [QA AID-249](/AID/issues/AID-249)
Exact full candidate: **`246c7f37060c5e993a8442564cf2cb9c61ea9f30`**, including manifest.
Coding: [AID-248](/AID/issues/AID-248) · Producer: [AID-217](/AID/issues/AID-217)

## Findings and source

No introduced defect demonstrated. Read Coding's actual completed delivery and
144-line manifest, then pinned its full SHA; clean canonical primary main matched.
Reviewed all 16 changed paths against released `39d15c1cf9494cfb4f53f67085ab30ba0833e0f9`.
Task, renewed CLEAR, ROADMAP, preceding reviews and prior REGISTRY are unchanged
from that release. Original A1 AMBIGUITY remains in `3e761121e6a7ca509d9e14f406f5346218cb1b80`
and the attachment linked by CLEAR; it was not a rejected product delivery.
Backend `invalid_resource_selection` and registered MCP `request_validation_failed`
remain distinct strict/private/no-effect boundaries. The registered schema guard
is unchanged. Finite application schema agrees with manifest/resource/API/MCP docs.

Approved narrow supersession: only the two parameterizations of p2-07's retained
binding test now expect additive application and the projected positive trigger;
that public word leaves its held-secret exclusion. Explicit sampling/seed,
loaders/strengths, detachment, persistence and actual held-secret guards remain.
No whole prior Done when item is superseded: its loader/binding/compatibility
meaning remains checked. No blanket supersession, weaker unrelated assertion,
product repair, new skip/quarantine, dependency or management/library change by QA.

## Actual D1–D4 assessment

| Item | Independent evidence and boundary |
|---|---|
| D1 / P1 | Real registered MCP child → serialized pipe HTTP → FastAPI/SQLite → actual queue/compiler. Both checkpoint-only and checkpoint+LoRA capture the submitted positive CLIP, normalized KSampler and independent latent dimensions. Exact loaders/strengths remain; only model files, transport, ComfyUI execution and PNG are synthetic. |
| D2 / P1 | Omitted/null fields, explicit/falsey overrides, independent false controls, workflow-default/seed modes, normalized agreement and same-resource/cross-resource conflicts, unsupported labels/CLIP-skip and missing/filtered suggestions are checked against application and actual graph values. Strict controls/caller provenance produce fixed errors/hints before admission; SQL/provider/download/acquire/model-read/inventory/ComfyUI counters remain zero as applicable. |
| D3 / P1 | Application matches graph changes and survives response/row/selector/admitted-parameter mutations, queued/running/failed reads, canonical recording, fresh SQLite Session and registered Gallery/status reads after memory reset. Closed typed schema and old absent/null application reads pass. Synthetic actually held key/encoded form, signed transport and internal notes/evidence stay excluded; no invented provenance. |
| D4 / P2 | All 34 names/risks and retained template/custom/LoRA/seed/revision/multipart/exact-cancel/wait/read/reuse/SDK/content/recovery/interruption guards pass. Lifecycle HTTP export also passes through isolated MCP and frontend supplements below. Windows and two inherited smoke-export checks remain limited as disclosed. |

## Commands and qualification

`R` = canonical checkout; `S` = this run's `PAPERCLIP_RUN_SCRATCH_DIR`.
Fresh scratch Python 3.11.15 venv installed unchanged Backend/MCP requirements,
`mcp==1.30.0` and pytest-timeout. Actual FastAPI 0.133.1, Starlette 1.0.1,
SQLAlchemy 2.1.9, HTTPX 0.29.0, Pydantic 2.14.4, pytest 9.2.0,
pytest-asyncio 1.5.0, pytest-timeout 2.4.0; no canonical dependency edits.
Private run-check.py supplies an allowlisted environment, per-run explicit TMPDIR/
test root, scratch MCP/Backend interpreter bindings and fresh revision/health/
multi-LoRA HTTP exports. check.py activates unchanged test_support before imports,
uses empty scratch CWD, absolute selectors and `-c "$R/pytest.ini"
-p pytest_asyncio.plugin -p pytest_timeout --timeout=60 -p no:cacheprovider
--basetemp <scratch> -o log_file=<scratch>
-o asyncio_default_fixture_loop_scope=function -q --tb=short -ra`.
Native qualification permits retained loopback/subprocess fixtures; scratch-only
source-root .pth supports children. Actual module files and unique node IDs checked.

```bash
python3 "$S/run-check.py" backend backend/tests
python3 "$S/run-check.py" mcp mcp-server/tests
python3 "$S/run-check.py" registry --registry
python3 "$S/run-check.py" lifecycle-mcp \
 mcp-server/tests/test_lora_admission_identity.py::test_real_backend_http_export_survives_independent_client
cd frontend
npm test
npm run build -- --outDir "$S/frontend/dist"
npm test -- src/pages/LoraTrain.test.tsx \
 -t 'preserves the canonical ID from actual Backend HTTP serialization'
```

- Full Backend once: **2621 passed / 124 inherited Windows skips / 0 failed**,
  105.84 s, exit 0; 159 actual modules, including 42 new defaults and 77 retained
  resource cases. Backend HTTP exports precede the independent MCP run.
- Full MCP once: **705 / 3 inherited skips / 0**, 59.64 s, exit 0; 29 actual
  modules, including 14 new strict-control and 9 actual MCP resource cases.
- Exactly one active-REGISTRY test invocation: **1251 / 1 inherited skip / 0**,
  102.80 s, exit 0; 42 actual modules. All 49 explicit selectors matched collection;
  five historical test files contribute 93 cases, including both independent_checks
  origins. Four non-test mutation/packaging scripts excluded. Directory/full-suite
  rows use this candidate's fresh full qualifications above; no full rerun.
- A collect-only preflight caught the known Backend/MCP resource basename collision
  before guard execution. A scratch collector assigns distinct MCP module identities;
  successful preflight and actual run confirm Backend 77 versus MCP 9, 1252 unique
  cases. No duplicate-module count is claimed. Preflights are not passing tests.
- Full frontend once: **226 / 1 inherited lifecycle-export skip / 0**, 3.51 s,
  23 files. Build exit **0**, 0.62 s; explicit Backend interpreter/root supplied;
  cache/output remain scratch. React Router/Browserslist/deprecation warnings persist.
- Recovered existing Backend `http-export.json` (three actual admission responses).
  Separate fresh MCP lifecycle guard with LORA_LIFECYCLE_HTTP_FIXTURE: **1 / 0 / 0**,
  0.19 s; frontend's skipped lifecycle check with that same export: **1 passed**,
  0.50 s (14 unrelated tests filtered by -t). No second full suite.
- MCP's other two skips require SMOKE_HTTP_FIXTURE_OUT/SMOKE_IMAGE_HTTP_FIXTURE_OUT;
  those export boundaries are not recertified. Mixed REGISTRY retains the lifecycle
  export skip; the same guard passed separately without Backend app imports as it
  requires. No new skip was added. Counts overlap and are never summed as distinct
  coverage; historical full results retain their original source attribution.

## Bounded sensitivity

`python3 "$S/sensitivity.py"` made one smallest production violation per test item.
Each row produced exactly **1 failure**, restored exact candidate bytes in finally,
then reran that affected selector for **1 pass**. No additional fault catalog or
full-suite-per-fault loop. Guarded checks invoke unchanged offline_pytest.py with
`-I -S -B --script`; only Python's system-version plist fallback read was denied.
SQLite receipts stay scratch/memory. Helpers/raw output remain outside Git.

| Item | Temporary violation → detecting guard |
|---|---|
| D1 | Omit composed triggers from prompt → defaults graph/fresh-read test `[True]`, actual positive CLIP assertion. |
| D2 | Remove caller-precedence branch → caller-overrides test, fixed caller_override versus conflict provenance assertion. |
| D3 | Omit binding from canonical recording → defaults graph/fresh-read test `[False]`, status recovered after queue reset. |
| D4 | Omit explicit empty LoRA forwarding → retained intent graph-default guard `[loras1-template]`. |

Before report edits, `git diff --exit-code 246c7f37060c5e993a8442564cf2cb9c61ea9f30 --`
exited 0; canonical HEAD matched that exact candidate. QA changes only this report
and generated REGISTRY. No source repair or push.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|
| D1 | P1 | backend/tests/test_resource_defaults.py::test_registered_defaults_reach_real_graph_and_canonical_fresh_reads | active |
| D2 | P1 | backend/tests/test_resource_defaults.py; mcp-server/tests/test_resource_default_controls.py; mcp-server/tests/test_resource_generation.py | active |
| D3 | P1 | backend/tests/test_resource_defaults.py::test_registered_defaults_reach_real_graph_and_canonical_fresh_reads; backend/tests/test_resource_defaults.py::test_projection_is_only_metadata_authority_in_saved_and_failed_application; backend/tests/test_resource_defaults.py::test_queue_detaches_nested_application_and_caller_parameters; backend/tests/test_resource_defaults.py::test_old_artifact_application_absent_or_null_reads_through_real_routes; backend/tests/test_resource_defaults.py::test_old_binding_without_application_is_readable_and_new_schema_is_closed | active |
| D4 | P2 | backend/tests/test_generate_api.py; backend/tests/test_argus_mlx_queue.py; backend/tests/test_fixed_video_api.py; mcp-server/tests/test_tool_catalog.py; mcp-server/tests/test_intent_boundary.py; mcp-server/tests/test_revision_context.py; mcp-server/tests/test_smoke_driver.py; mcp-server/tests/test_smoke_interruption.py; mcp-server/tests/test_wait_for_job.py; backend/tests/test_mcp_resource_records.py | active |

## Disposition and limits

Regenerated REGISTRY adds four checked items: **72 active / 40 superseded**;
prior rows/meanings remain. Offline macOS only. Running product service: not
probed/restarted/deployed. Real generation: none. Retrieval: synthetic PNG/SDK and
actual isolated recording/SQLite/Gallery metadata, no live provider/model/owner
Gallery retrieval. Windows, runtime node availability, restart durability, Phase 2
exit and artistic judgment are not established. Producer alone accepts/publishes
and chooses continuation from this actual PASS. p2-08 **0 rejections**; p2-07 **1**,
p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**, historical p2-02/p2-03 **9/2**
persist. Third rejection stops for CTY before correction; further same-class
findings after rejection two return AMBIGUITY for Producer redesign.
