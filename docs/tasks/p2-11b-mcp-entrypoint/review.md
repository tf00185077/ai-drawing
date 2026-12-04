# p2-11b independent delivery review

Verdict: FAIL
Review round: 1

2026-12-04 · [QA AID-263](/AID/issues/AID-263) ·
[Coding AID-262](/AID/issues/AID-262) ·
[Producer AID-259](/AID/issues/AID-259).

**Exact product candidate: `127bc724b8048d7afd60d689563e4ae2593d76e3`.**
D1 and D2 are MET; **D3 is NOT MET and acceptance remains held**. Completing
this review records the adverse verdict. It grants no acceptance, publication,
suite-gate adjustment or repair authorization.

## Checklist verdict

| Item | Level | Result | Independently checked evidence |
|---|---|---|---|
| D1 — direct startup | P1 | **MET** | QA started a fresh Python MCP SDK session with the absolute script as `command`, `args=[]`, and a scratch cwd. Initialize, discovery of 35 tools and `health` succeeded. No client shell wrapper, chmod workaround or host repair. |
| D2 — deployed flow | P1 | **MET** | Reviewed Coding's complete seven-call session and driver, including its one real generation. QA separately read resources 83/82, waited on the same completed job and retrieved artifact 3880 plus image 4465 through a fresh direct MCP session. Decoded bytes match the submitted PNG exactly. |
| D3 — regression and suites | P1 | **NOT MET** | QA's focused direct-execution regression passed; the retained pre-fix run fails with `PermissionError`. Final-candidate full-suite logs contain **3 Backend and 6 MCP failures**, both exit 1. Existing failures remain failures. |

## Findings

**F1 — P1 / D3: passing full suites are missing.** The final candidate's Backend
result is **3 failed, 2640 passed, 124 skipped, 86 warnings**, 111.73 s. MCP is
**6 failed, 714 passed, 4 skipped**, 60.36 s. Both commands use separate isolated
test roots and `--timeout=60`; no test timed out. These are the nine inherited
nodes already reproduced by [bounded triage](../p2-11a-suite-gate-triage/manifest.md):

```text
backend/tests/test_resource_record_migration.py::test_startup_backfill_whole_old_schema_values_aliases_and_files_preserved
backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph[checkpoint]
backend/tests/test_resource_registration.py::test_registered_entry_wait_reads_and_real_resource_graph[lora]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[None-resource_register]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[http-resource_register]
mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope[connection-resource_register]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[health-health-1-2]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[admitted-wait-wait_for_job-4-3]
mcp-server/tests/test_smoke_interruption.py::test_sigint_finishes_active_attempt_and_retains_sent_call[uncertain-submit-generate-3-3]
```

The migration assertion sees three extra registration tables; the two graph
tests return `resource_registration_failed` with coroutine warnings; the three
envelope fixtures observe no HTTP request. The interruption cases count
11/14/13 calls against 9/12/11. The prior diagnosis includes post-SIGINT audit
traffic, so this is not certified as a stale-count-only problem.

Matching inherited failures establish neither a passing baseline nor a passing
gate. The [deferred findings](../BACKLOG.md) remain deferred. This review does
not request the rejected repair package. Producer owns disposition under the
accepted sequencing decision; p2-11a and its original redirect review remain
held.

## Source and offline verification

The candidate changes only `scripts/run-mcp-server.sh` mode `100644` → `100755`,
`docs/mcp.md`, and the new `mcp-server/tests/test_entrypoint.py`. The launcher
blob is identical to its parent (`8d12e2ce9a4e114d5d94daf29cf1d421bb544348`).
Setup instructions explain the absolute command, empty arguments, PATH and
existing Backend/Gallery environment. The regression directly executes the
launcher from another directory and checks cwd plus uv arguments; only uv is
replaced with a stand-in. The red log proves loss of execution permission
reaches the OS boundary. Product code/tests were not mutated for this review.

At review execution, HEAD was documentation-only
`60609052c44aa60743e5cee31dc62b27c7a6fd8e` after the product candidate. The
candidate-to-HEAD diff contains only this task's manifest. QA checked matching
product source before executing the regression and SDK readback:

```bash
git diff --name-status 127bc724b8048d7afd60d689563e4ae2593d76e3 HEAD
git diff --exit-code 127bc724b8048d7afd60d689563e4ae2593d76e3 -- backend mcp-server scripts frontend worker discord-bot docs/mcp.md pytest.ini
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/qa-p2-11b/focused-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" mcp-server/.venv/bin/python -m pytest -c pytest.ini --timeout=60 -q --tb=short mcp-server/tests/test_entrypoint.py
```

Source comparison: exit 0. Focused regression: **exit 0, 1 passed in 0.48 s**.
The full-suite evidence was downloaded and read, including complete failure
summaries, exit codes and isolated-root records. It applies to the exact final
product candidate; full suites were not rerun on identical source, as directed.
Their recorded commands are:

```bash
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/backend-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/mcp-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short
```

## Running service, generation and retrieval

Both Coding and QA used this non-secret configuration, inheriting PATH with uv
available:

```json
{
  "command": "/Users/tf00185088/Desktop/tim-project/tim-paperclip/projects/ai-drawing/scripts/run-mcp-server.sh",
  "args": [],
  "env": {
    "MCP_BACKEND_API_URL": "http://127.0.0.1:8001",
    "MCP_GALLERY_DIR": "/Volumes/AI-Drawing-16T/ai-drawing/gallery"
  }
}
```

Coding's session at **01:02:59–01:03:06 UTC** initializes and discovers tools,
then calls `health`, `resource_records(83)`, `resource_records(82)`, `generate`,
`wait_for_job` with a 45-second bound, `gallery_get(artifact_id=3880,
include_content=true)`, and `gallery_get(image_id=4465)`. All seven succeed.
The driver submits once and retains job
`4af6c8af-c322-43bc-96f9-f74cc111269e`; no retry/resubmission occurs.

The exact sentence **畫零之使魔的路易斯。**, composed prompts and bounded
settings match [p2-10](../p2-10-real-run-baseline/used.md): one local image,
768 × 768, 20 steps, CFG 7, Euler/normal, seed 2541203 and LoRA strengths 0.8.
Resource records report installed checkpoint 83 and LoRA 82, available paths
and their previously verified hashes. Stored workflow wiring connects those
loaders to KSampler with the requested settings and triggers. The measured
session has **0 host/product fixes and 0 outside-MCP product requests**.
The two earlier client-assertion preflights contain no generation submissions;
their disclosed driver corrections made no product or deployment repair.

QA's own fresh session at **01:09:52–01:09:57 UTC** independently completed
initialize, discovery, health, those two resource reads, the bounded same-job
wait, and both Gallery reads. Command:

```bash
mcp-server/.venv/bin/python "$PAPERCLIP_RUN_SCRATCH_DIR/qa-p2-11b/qa_readback.py"
```

Result: **exit 0**. Backend reachable; local ComfyUI external/connected/reachable.
Worker observation remains `not_observed` after a Backend worker-status read
timeout. This is local-flow evidence, not worker verification. Health does not
identify the loaded Backend commit; the real round trip does preserve the
candidate's revision context and selected resources. No service was restarted.

QA decoded and loaded the PNG, compared the MCP content hash and count, matched
it byte-for-byte to Coding's attachment, and visually inspected it:

- Gallery image **4465**; separate canonical artifact **3880**.
- Path: `2026-12-04/ComfyUI_00269_4af6c8af_0.png`.
- **784,511 bytes, 768 × 768 PNG**.
- SHA-256: `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.

Coding's new job, image/artifact IDs and dated path establish a new completed
product result. Its PNG matches the fixed-input baseline; recomputation of
every ComfyUI node was not established. QA reused the existing job and submitted
no generation. No model acquisition, path investigation, migration or host
repair was needed. Cancellation/recovery after timeout was not exercised by
this successful flow; the driver's bounded same-ID handling was inspected.

## Evidence and limits

- [QA verification archive](http://127.0.0.1:3100/api/attachments/74e6432b-d658-4926-b44c-bac5852d3180/content): fresh SDK transcript/driver, source comparisons, focused result and evidence audit; work product `21b12719-c39f-4c02-99dc-6e578e4eb663`.
- [Coding verification archive](http://127.0.0.1:3100/api/attachments/1993b0f3-33b8-44c6-817e-48eaac29c1a4/content): actual generation calls, driver, discovered schemas, preflights, red regression and full-suite logs. Downloaded archive SHA-256 `e957c2e99335a91b6a0c47f774b3a64e5a0ccfec29d4137ce75712de313789c7`.
- [Retrieved PNG](http://127.0.0.1:3100/api/attachments/8cad10bc-4ead-4677-871e-da185e6ec635/content): independently matched to QA's MCP-decoded bytes.

No registry existed at review start; no standing registry tests were added to
this checklist. The registry helper checked this review in a scratch mirror:
exit 0, zero certified items, no structural problems. Frontend, Windows
execution, worker generation, model rehashing
and aesthetics were not verified. CTY retains aesthetic judgment. No new
outside-checklist defect was found. Raw evidence remains outside Git; this
review is compact. Unrelated memory edits and the existing download-owner lock
were preserved. No product/test/skip change, resource reacquisition, p2-12 work
or push occurred. Later product changes require review of their exact SHA.
