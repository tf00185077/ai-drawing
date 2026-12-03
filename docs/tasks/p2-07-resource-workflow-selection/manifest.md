# p2-07 resource-bound workflow selection — correction 1

2026-12-03 · [Coding AID-244](/AID/issues/AID-244) →
[independent QA AID-245](/AID/issues/AID-245). Local candidate, unaccepted/unpushed.
Starting canonical main: **`11dcc049607f7180038220666f080764a515466f`**;
separately published docs-only main: `000b271c27407b00859f72e55d4ef877a7946345`.
The immutable full candidate is the commit containing this manifest. Its exact
full SHA is recorded in the AID-244 completion delivery, including this file;
a starting, product-parent or report-only SHA is not the review candidate.

## Bounded changes

- **F1 / D4 / P2:** `ResourceGenerationRoute` uses FastAPI's captured validation
  body (`RequestValidationError.body`), rather than rereading a consumed multipart
  stream. Non-resource/form validation follows the original exception path;
  resource JSON validation retains its fixed private error envelope.
- **F2 / D4 / P2:** failed-status projection detaches a real binding when present
  without introducing an absent field into retained cancellation entries. The
  legacy four-field response, staged-file cleanup and repeated-cancel refusal stay
  intact; resource-mode failed-status bindings remain detached and visible.
- Only those two production sites and this manifest change. Existing feature
  assertions, task/CLEAR, reports, REGISTRY, ROADMAP and topic docs are unchanged.
  The topic descriptions already require these retained contracts; no description
  correction is needed. No skip, quarantine, test relaxation or refactor.

## Done when evidence

| Item | Check / level | Evidence and layer | Real / synthetic boundary and correction scope |
|---|---|---|---|
| D1 | test / P1 | Backend `test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding` (both cases) | Rerun: registered MCP child → serialized HTTP → real FastAPI/SQLite/queue/compiler/recording; exact default/default_lora graph and binding. Model files and ComfyUI/PNG transport are synthetic. |
| D2 | test / P1 | Same file: closed shapes, ignored fields, strengths, queue-full/revision-parent; separate MCP resource-generation module | Rerun affected validation: real routes/SQLite and effect counters, fixed code/hint and held-value absence. Unchanged path/family/manifest resolution evidence remains attributed to the first candidate/report, not a new exhaustive qualification. |
| D3 | test / P1 | Same file: registered graph/recording, failed status, admission detachment and legacy metadata tests | Rerun: queue/status, actual recording/canonical artifact/Gallery and fresh SQLite session; row/response/selector/graph mutation isolation. Synthetic execution/output bytes; no owner data. |
| D4 | test / P2 | Exact F1/F2 selectors below; affected Argus/video/generate/queue reads; separate MCP intent/wait/catalog guards | Rerun retained multipart 422, exact cancellation response, failed-status privacy/binding and independent 34-name/risk expectations. Prior SDK/lineage/interruption/full-suite evidence stays attributed to rejected candidate, not recertified here. |

## Actual correction checks

`R` is canonical checkout; `S` is this run's Paperclip scratch directory.
Private `run-check.py` invokes the appropriate prepared Backend Python **3.11.15**
or MCP Python **3.10.20**, using unchanged `tools/offline_pytest.py` with
`-I -S -B --script`. A scratch-only pytest-timeout **2.4.0** install supplements
the existing environments; no canonical dependency changes. Before app imports,
`test_support.activate()` sets isolated storage. Environment is allowlisted;
TMPDIR/test root, empty scratch CWD, basetemp/log and plugin paths are explicit.
Pytest uses absolute selectors, `-c "$R/pytest.ini" -p pytest_asyncio.plugin
-p pytest_timeout --timeout=60 -p no:cacheprovider -q --tb=short`.
A collection hook verifies every item's actual module file equals its requested
path; Backend/MCP same-basename modules run separately. Helpers/logs stay private.

Before edits, the three exact unchanged selectors reproduced **3 failures**:

```bash
python3 "$S/run-check.py" reproduce backend \
 backend/tests/test_argus_mlx_queue.py::test_argus_queue_cancel_removes_staged_upload \
 backend/tests/test_fixed_video_api.py::test_wan_multipart_stages_reference_and_driver_and_rejects_spoofed_content \
 backend/tests/test_fixed_video_api.py::test_fixed_video_multipart_rejects_invalid_4n_plus_1_before_staging
```

Observed: extra `resource_binding: None`; two `RuntimeError("Stream consumed")`.
After F1, affected multipart/private/legacy validation checks: **25 passed**.
After F2, exact cancellation, failed resource binding and admission detachment:
**3 passed**. These intermediate checks overlap the final checks below.

Final production bytes, after both edits:

```bash
python3 "$S/run-check.py" final-backend backend \
 backend/tests/test_argus_mlx_queue.py \
 backend/tests/test_fixed_video_api.py \
 backend/tests/test_generate_api.py \
 backend/tests/test_queue.py::test_get_job_status_returns_none_for_unknown \
 backend/tests/test_queue.py::test_get_job_status_returns_pending_job \
 backend/tests/test_resource_generation.py::test_backend_closed_shapes_safe_pre_admission \
 backend/tests/test_resource_generation.py::test_backend_rejects_ignored_new_mode_fields \
 backend/tests/test_resource_generation.py::test_strengths_reject_nonfinite_coercion_and_null \
 backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding \
 backend/tests/test_resource_generation.py::test_registered_status_keeps_binding_on_failure \
 backend/tests/test_resource_generation.py::test_queue_admission_detaches_selection_binding_and_graph \
 backend/tests/test_resource_generation.py::test_legacy_validation_and_artifact_metadata_remain_readable \
 backend/tests/test_resource_generation.py::test_resource_mode_preserves_queue_full_and_revision_parent_errors
python3 "$S/run-check.py" final-mcp mcp \
 mcp-server/tests/test_resource_generation.py \
 mcp-server/tests/test_intent_boundary.py::test_generate_preserves_omitted_empty_ordered_loras_and_graph_defaults \
 mcp-server/tests/test_intent_boundary.py::test_job_failure_preserves_domain_context_in_error_details \
 mcp-server/tests/test_wait_for_job.py::test_terminal_failure_cancellation_and_safe_training_projection \
 mcp-server/tests/test_tool_catalog.py
```

- Backend: **69 passed / 0 skipped / 0 failed**, 5.01 s, exit 0; 5 actual modules.
  Includes all three exact original failure selectors, assertions unchanged.
- MCP: **34 passed / 0 skipped / 0 failed**, 0.34 s, exit 0; 4 actual modules.
  Actual MCP resource-generation module: **9** cases; Backend counterpart: **28**
  selected cases. No duplicated-module coverage counted. Final total: **103**.
- Backend's existing Pydantic config deprecation remains. Unchanged offline guards
  denied only Python's macOS system-version plist fallback read in these runs.
  No owner key/production state, network or unguarded process was used.
- `git diff --check`: exit 0. No full suites, frontend/build, REGISTRY invocation
  or repeated D1–D4 fault catalog; independent correction QA owns active REGISTRY.

## Prior result, limits and handoff

Rejected first full candidate: **`c7c5175808816e5f214aa6aa834e77c72a9b18b8`**.
Its original implementation/delivery is retained in Git and the
[first FAIL](review-round-1.md); full qualification and bounded sensitivity there
apply to that rejected SHA. The original combined 154 feature passes were Backend
77 cases twice; they are not distinct Backend+MCP coverage. This correction's
separate collection/results supersede that counting claim, not prior QA history.

Offline macOS checks only. Running product service: not probed/deployed/restarted.
Real generation: none. Artifact retrieval: synthetic PNG transport into real
isolated recording/SQLite/Gallery only; no live provider/model/owner Gallery read.
Windows, phase exit, restart durability and artistic acceptance: not established.
No test deviations or abandoned implementation. The only pre-edit failures checked
in this correction were the three demonstrated F1/F2 regressions.

p2-07 retains **1 rejection** across cards/runs. p2-06 **0**, p2-05 **1**, p2-04
**0**, p2-02a **1**, historical p2-02/p2-03 **9/2** remain. At three p2-07 rejections,
stop for CTY before another correction; a further same-class finding after rejection
two returns AMBIGUITY to Producer. AID-245 independently reviews the actual final
full candidate; Producer AID-217 reads its verdict before acceptance/publication.
