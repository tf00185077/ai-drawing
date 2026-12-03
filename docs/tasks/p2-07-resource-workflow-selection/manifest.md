# p2-07 resource-bound workflow selection — Coding delivery

Delivered for independent [AID-243](/AID/issues/AID-243), not accepted.
Starting canonical main: `6895db948633ab055ddfd12dec84365945435273`.
Cleared task/report source: `327c25bac523f87650d50af851db12728b553934`.
The full candidate is the immutable Git commit containing this manifest; its exact
SHA is recorded in the [AID-242 delivery](/AID/issues/AID-242). That SHA includes
this file; no product-parent/report SHA substitutes for the delivery candidate.

## Done when

| Item | Check / level | Evidence and layer | Real / synthetic boundary |
|---|---|---|---|
| D1 | test / P1 | `backend/tests/test_resource_generation.py::test_registered_ids_compile_exact_loaders_and_record_detached_binding`; strength/default/override cases | Registered MCP in a separate interpreter → real HTTP serialization/FastAPI/SQLite → actual queue/compiler. Exact root checkpoint and managed LoRA locators, default/default_lora, zero/one loader and distinct strengths asserted on captured real graph. Only HTTP transport and ComfyUI execution/output transport are synthetic. |
| D2 | test / P1 | Same Backend file: closed shapes, conflicts, resolution errors, loader/manifest failures, path/LoRA authority, unreadable file, oversized absent ID and held locator; `mcp-server/tests/test_resource_generation.py` | Real route/SQLite/file fixtures, SQL write and admission counters; provider/download/acquire/resource-write/ComfyUI/model-read/inventory sentinels. Invalid cases assert zero effects and fixed code/hint. Synthetic configured key file, held signed locator/auth/internal notes; no owner credentials. |
| D3 | test / P1 | Same Backend file: registered submission/status/recording test, failed status and queue detachment | Real queue/recording/SQLite/canonical artifact/Gallery reads, including a fresh Session. Row, response, admitted selector and graph mutation cannot relabel binding or loaders. Synthetic PNG transport reaches real artifact storage. Legacy null metadata remains readable; held values absent from public results/logs. |
| D4 | test / P2 | Retained generate API/queue/workflow/recording/revision tests; MCP intent/catalog/generate/wait/Civitai/revision/SDK/interruption tests below | Existing callers and independent 34-name/risk expectations unchanged. Legacy omitted/empty/ordered LoRA, custom/template, seed/parent/queue-full, content/lineage/recovery/interruption remain. SDK tests use disposable loopback/storage fixtures. |

## Changes

- Backend `schemas/resource_selection.py`, `services/resource_generation.py`:
  strict closed selectors; targeted stored-path checks against configured roots;
  sole existing family projection; fixed errors; selected manifest and actual
  checkpoint/model+CLIP graph validation; closed binding and admitted graph snapshot.
- Backend `schemas/generate.py`, `api/generate.py`: early raw conflict validation,
  fixed private new-mode validation envelopes, resolution before submit, binding
  in submission and status. OpenAPI contains selector shapes and examples.
- Backend `core/queue.py`, `core/recording.py`: detach binding/selector/loader/graph
  structures; retain normal execution and seed paths; persist canonical artifact
  binding in existing nullable metadata. No migration or resource writer added.
- MCP `resource_selection.py`, `server.py`, `tools/intents.py`, `tools/generate.py`:
  advertise/validate input shape, preserve falsey conflict detection, forward the
  selection and echo binding through every status; fixed resource error projection.
  Transport schema mirrors Backend input only; Backend remains the sole resolver.
- Tests: the two resource-generation modules and the pipe-only MCP transport
  fixture under `backend/tests/fixtures/`. No existing test was changed.
- Topics: `docs/resource-records.md` (including Backend API contract), `docs/mcp.md`,
  `docs/ARCHITECTURE.md`. Task, ROADMAP, REGISTRY and owner library/config unchanged.

## Actual focused verification

`R` is the canonical repository; `S` is this run's Paperclip scratch directory.
Private `run-check.py` launches a scratch Python 3.11.15 environment with an
allowlisted environment, explicit TMPDIR/test root, no bytecode/plugin autoload,
source roots and `test_support.activate()` before imports, empty scratch CWD,
absolute selectors and `-c "$R/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout
--timeout=60 -p no:cacheprovider -q --tb=short` plus scratch basetemp/log.
`guard-*` uses unchanged `tools/offline_pytest.py` with `-I -S -B --script`.
Native revision/SDK checks permit their existing scratch processes/loopback.

```bash
python3 "$S/run-check.py" guard-backend-final backend/tests/test_resource_generation.py backend/tests/test_generate_api.py backend/tests/test_queue.py backend/tests/test_recording.py backend/tests/test_workflow.py
python3 "$S/run-check.py" retained-revision backend/tests/test_revision_context.py
python3 "$S/run-check.py" guard-mcp-final mcp-server/tests/test_resource_generation.py mcp-server/tests/test_tool_catalog.py mcp-server/tests/test_intent_boundary.py mcp-server/tests/test_generate_tools.py mcp-server/tests/test_revision_context.py mcp-server/tests/test_revision_parent_errors.py mcp-server/tests/test_wait_for_job.py mcp-server/tests/test_download_wait.py mcp-server/tests/test_civitai_tools.py
python3 "$S/run-check.py" retained-sdk mcp-server/tests/test_smoke_driver.py::test_three_pairs_exact_eight_calls_and_new_session_content_roundtrip mcp-server/tests/test_smoke_driver.py::test_actual_driver_rejects_damaged_results_retains_failures_and_recovers mcp-server/tests/test_smoke_driver.py::test_unknown_or_six_unresolved_recovery_calls_stop_without_duplicate_submit mcp-server/tests/test_smoke_interruption.py
REVISION_HTTP_EXPORT="$S/revision-http.json" python3 "$S/run-check.py" retained-revision-export backend/tests/test_revision_context.py::test_root_feedback_child_survives_real_recording_restart_and_http
REVISION_HTTP_EXPORT="$S/revision-http.json" python3 "$S/run-check.py" guard-revision-projection mcp-server/tests/test_revision_context.py::test_actual_backend_http_serialization_survives_mcp_projection
python3 "$S/run-check.py" guard-feature-delivery backend/tests/test_resource_generation.py mcp-server/tests/test_resource_generation.py mcp-server/tests/test_tool_catalog.py
```

Results respectively: **162 passed / 0 skipped**, **37 / 0**, **326 / 1**,
**17 / 0**, **1 / 0**, **1 / 0**, **168 / 0**, all exit 0. Counts overlap.
The one initially skipped MCP HTTP-export guard was then executed and passed
using the actual Backend export; no new skip/quarantine or weaker guard added.
The last invocation covers all final feature tests and independent tool discovery
following final resolver changes. Full suites/frontend/build/REGISTRY belong to QA.

D1–D3 sensitivity: one temporary smallest production violation each (wrong
checkpoint locator, omitted ambiguity check, discarded persisted binding) made
its selected feature test fail (**1 failed** each). All restored immediately;
restored checks passed. Private helpers/logs stay in scratch, not Git.

Setup: Backend's prepared interpreter has no MCP SDK/pip/timeout plugin; MCP's
prepared interpreter has another ABI and lacks Backend dependencies. The committed
pipe fixture keeps components separate. A scratch venv supports retained native
SDK checks. Initial scratch requirements selected MCP 2; corrected to the existing
`pyproject.toml` constraint `mcp>=1,<2` (actual 1.30.0), then reran affected checks.
An initial guarded legacy revision subprocess was denied; its unchanged native
scratch check passed. Reused basetemp removal also hit the guard; fresh per-call
scratch roots resolved setup. No product failure was hidden or left skipped.
Remaining warnings: existing Pydantic class-config and Starlette/AnyIO deprecations.

## Boundaries and handoff

Offline: focused checks above. Running product service: not deployed/probed.
Real generation: none. Retrieval: synthetic PNG transport/SDK round trips and real
SQLite/Gallery metadata reads only; no live provider/model/owner Gallery retrieval.
Windows and final full qualification: not run here. QA pins this full candidate.

No fresh model-byte verification, universal compatibility, restart durability,
automatic trigger/recommended defaults, phase exit or artistic acceptance claimed.
No task deviation, rewrite, acquisition, owner-library/config change or push.
No existing baseline product failure was established. Abandoned approach: importing
the MCP SDK into Backend's separate ABI; replaced with the pipe transport fixture.
Rejections remain p2-07 **0**, p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**,
historical p2-02/p2-03 **9/2**. Existing third-rejection CTY stop remains unchanged.
