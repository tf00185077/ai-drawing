# p2-08 automatic resource defaults — independent kickoff

Verdict: AMBIGUITY
Reviewed: 2026-12-03 · [QA AID-246](/AID/issues/AID-246)
Fixed spec/product source: **`0cb3a3a5292ae8e4a1baebb39d31dc53b858cca7`**.
Checkout baseline: **`7c2ec6c285e39823ff52c6bb1959dc8da8eec1ee`**, canonical main.
Producer: [AID-217](/AID/issues/AID-217). Specification/interface review only.

## Owner alignment and source

My independent reading of CTY's attributed direction and active Phase 2: ordinary
resource-ID generation should use the selected records' triggers and usable
recommendations without agents copying metadata, preserve caller control and record
actual application under Backend authority. Routine bounded choices are delegated;
three real zero-fix flows, remaining scope and artistic judgment remain separate.
The assignment supplied the task inline; this is not a blind pre-spec reading.
The task advances that goal. One error-contract contradiction needs clarification.

Read the attributed 2026-11-26, 2026-11-27 and 2026-12-03 requests, separating owner
words from inherited rules/operator framing; complete task, verification decision,
Phase 2/Thresholds, resource/MCP topics, relevant memory and preceding acceptance.
No p2-08 manifest exists; no delivery/new-behavior claim is reviewed.
Read the actual completed [AID-245 PASS comment](/AID/issues/AID-245#comment-5cc88cc3-2db4-401c-8ef4-b79da5b7af21),
not completion alone: accepted candidate `b2b277279e869806aa36ea565107cda468b09894`,
exact report/REGISTRY/integration `6ddcedb05e145a0781878bfadc2aec72589c9d74`.
Those historical results retain their original scope and disclosed limits.

Initial checkout was clean. Local HEAD, origin/main and live `git ls-remote origin
refs/heads/main` matched the checkout baseline. Fixed-source-to-baseline changes
only CURRENT/INDEX/PROGRESS and ROADMAP execution references; Thresholds compare
identical. `git diff --exit-code <fixed> <baseline> -- backend mcp-server frontend
docs/tasks docs/requests docs/decisions docs/resource-records.md docs/mcp.md
docs/api-contract.md` exited 0. Accepted integration to fixed source also compares
unchanged for product, tools, pytest.ini, prior task/review and REGISTRY. No reset,
worktree, session/history restore, product repair, library/config edit or push.

## A1 — incompatible retained MCP schema-error requirement

The task's first Scope bullet requires null/coerced controls and unknown selector
keys to fail with `invalid_resource_selection`, while extending Backend/MCP
identically. Its compatibility bullet and D4 permit changing only pending-default
expectations and retain all other feature guards. Unlike the preceding task, it
contains no exception for registered MCP schema validation.

The actual registered MCP contract rejects malformed selection before HTTP using
`request_validation_failed`: `mcp-server/mcp_server/server.py`, `call_tool`'s
resource-validation branches. The unchanged executable guard
`mcp-server/tests/test_resource_generation.py::test_registered_selection_schema_is_strict_and_never_echoes_bad_values`
requires that exact code, including an unknown nested key. Its HTTP client is
patched to fail on access, and all five cases passed independently in this run.
The preceding p2-07 task explicitly allows this MCP exception (Scope, lines 77–81).

Concrete contradiction: for a registered request with checkpoint_id 1, loras []
and an extra selector key, retaining this guard yields `request_validation_failed`,
contrary to the new unqualified wording. Returning `invalid_resource_selection`
fails the retained guard; that change is unrelated to applying defaults. This is
a spec reconciliation, not a demonstrated production defect or rejected delivery.

**Recommendation to Producer:** retain the accepted boundary explicitly: Backend
selection validation uses fixed `invalid_resource_selection`; registered MCP schema
rejection may retain fixed `request_validation_failed`, its safe hint and zero HTTP/
admission effects. Both schemas must strictly reject malformed controls/extra keys.
Publish that narrow clarification, preserving the existing guard, then obtain actual
kickoff CLEAR on the revised fixed source before Coding. No CTY choice is reserved;
no task amendment or implementation was made by QA.

## Other interface findings

No further material mismatch demonstrated. These remain implementation obligations:

- Extend the two closed selectors with strict true-default booleans; MCP uses
  `model_dump(exclude_unset=True)`, which must preserve explicit false. Resolve
  metadata only from the selected rows' existing public projection at admission.
- Projection already bounds ordered words and seven recommendation keys, numeric
  ranges and accepted source_field values. Compose metadata words only, checkpoint
  then LoRA, exact deduplication; retain supplied prompt bytes on trigger opt-out.
- Route forwarding uses non-null checks. Keep explicit invalid/falsey values on
  their existing validation path; fill each omitted dimension independently.
  Workflow-default mode suppresses resource parameters, independently of triggers,
  preserving existing seed modes, explicit overrides and fallback behavior.
- Pure civitai_sampling helpers intentionally pass unknown labels through. Add the
  task's bounded eligibility check around recommendation normalization; preserve
  existing caller-string handling. Resolve suffix/explicit scheduler candidates
  together, use agreement per output field, and record conflicts/unsupported values.
- Actual default/default_lora graphs and compiler expose all six target fields;
  no CLIP-skip node exists. Do not add graph/CLIP-skip support. Extend the existing
  closed binding with nullable typed application; snapshot/detach once and carry
  it through existing status, canonical recording and fresh-session Gallery reads.
  Record only applied recommendations, accepted provenance and fixed skip codes.
- Retain exact-ID/path/family/graph checks, explicit empty LoRAs, multipart/cancel,
  legacy/custom/seed/revision/wait/read/reuse/SDK guards and held-secret boundary.
  Only pending-default assertions are explicitly superseded; no broad weakening.

## Actual bounded checks

`R` is canonical checkout; `S` is PAPERCLIP_RUN_SCRATCH_DIR. Scratch-only Python
3.11.15 venv installed backend/requirements.txt, mcp-server/requirements.txt,
`mcp==1.30.0` and pytest-timeout. No dependency/config changes in the project.
Private run-check.py uses an allowlisted environment, per-run TMPDIR/test root,
scratch MCP interpreter, disabled bytecode/plugin autoload and unchanged
`python -I -S -B tools/offline_pytest.py --script` protection. check.py calls unchanged
`test_support.activate()` before app imports. Pytest uses absolute selectors,
`-c "$R/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout --timeout=60
-p no:cacheprovider`, scratch basetemp/log, function asyncio fixture scope, `-q
--tb=short`. Collection verifies actual module paths and unique node IDs.

```bash
python3 "$S/run-check.py" backend-start \
 backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding \
 backend/tests/test_resource_generation.py::test_strength_defaults_retained_verification_and_explicit_overrides \
 backend/tests/test_resource_generation.py::test_legacy_validation_and_artifact_metadata_remain_readable \
 backend/tests/test_resource_generation.py::test_queue_admission_detaches_selection_binding_and_graph \
 backend/tests/test_resource_record_allowlist.py \
 backend/tests/test_workflow.py::test_apply_params_replaces_width_height_sampler \
 backend/tests/test_workflow.py::test_apply_params_keeps_template_values_when_param_none \
 backend/tests/test_queue.py::test_process_pending_template_path_defaults_steps_cfg_and_random_seed_when_omitted
python3 "$S/run-check.py" mcp-start mcp-server/tests/test_resource_generation.py
```

Backend: **22 passed / 0 skipped / 0 failed**, 7.01 s, four actual modules.
Separate actual MCP: **9 / 0 / 0**, 0.41 s. Both exit 0; counts are distinct.
Private guarded probe-interfaces.py: **4 interface cases passed**, exit 0, 60 s
process bound: existing alias/suffix/unknown behavior; public/generate bounds,
null/falsey/seed controls; both actual graphs' six fields/independent dimensions;
detached existing binding and application-less/null reader. No new behavior mocked.
Two scratch wrapper setup failures occurred before collection (helper/TMPDIR outside
the guard's writable root); corrected only scratch paths. Existing AnyIO/Pydantic
deprecations remain. Receipts show scratch/memory SQLite only; the sole denied
read was Python's macOS system-version plist fallback. No owner key/state accessed.

## Limits and disposition

Offline macOS starting interfaces only; no full suites, frontend/build, REGISTRY
qualification or fault injection for absent p2-08 behavior. Running product service:
not probed/restarted/deployed. Real generation: none. Artifact retrieval: synthetic
PNG transport plus isolated actual recording/SQLite/Gallery metadata only; no live
provider/model/owner Gallery or Windows claim. Scratch helpers/logs stay outside Git.
Producer owns A1 clarification and renewed kickoff; this AMBIGUITY does not permit
Coding. No software/phase/artistic acceptance. Rejections remain p2-08 **0**, p2-07
**1**, p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**, historical p2-02/p2-03
**9/2**. Third same-task rejection stops for CTY before another correction; after
rejection two, further same-class findings return AMBIGUITY for Producer redesign.
