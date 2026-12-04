# p2-11b candidate and verification

2026-12-04 · [Coding AID-262](http://127.0.0.1:3100/AID/issues/AID-262)
· [independent QA AID-263](http://127.0.0.1:3100/AID/issues/AID-263)
· [task](task.md).

**Product candidate: `127bc724b8048d7afd60d689563e4ae2593d76e3`.** Local,
unaccepted and unpushed. D1 and D2 are measured as met; **D3 NOT MET**.
Completing the evidence-delivery card releases QA's native prerequisite; it
does not accept the product, p2-11a or the inherited suite gate.

## Changes and checklist

The only launcher change is Git mode `100644` → `100755` on
`scripts/run-mcp-server.sh`; its body is unchanged. `docs/mcp.md` documents the
absolute stdio command, empty arguments, client PATH requirement and configured
Backend/Gallery environment. One new regression executes the launcher from an
unrelated working directory and checks the selected directory and uv arguments.

| Item | Result / level | Check and evidence | Layer / real boundary / mocks |
|---|---|---|---|
| D1 — direct startup | **MET / P1** | Real SDK session below; [actual calls and logs](http://127.0.0.1:3100/api/attachments/1993b0f3-33b8-44c6-817e-48eaac29c1a4/content), `configured-flow.json` | Direct executable script → real uv → real stdio MCP; initialize, discover 35 tools, complete health. No mocks, client bash wrapper or client chmod. |
| D2 — deployed flow | **MET / P1** | Seven calls below; [retrieved PNG](http://127.0.0.1:3100/api/attachments/8cad10bc-4ead-4677-871e-da185e6ec635/content); archive includes actual request/response payloads with base64 omitted after decoding | Real deployed Backend/resource authority, local ComfyUI generation job and Gallery content read through MCP. No mocks or outside-MCP product requests. |
| D3 — regression and suites | **NOT MET / P1** | `mcp-server/tests/test_entrypoint.py::test_mcp_entrypoint_executes_directly_from_another_directory`; full-suite results and exact failure nodes below; raw logs in linked archive | Offline: real OS direct execution and cwd handling, with only uv replaced by a local executable stand-in. Windows uses the existing batch launcher branch; this run exercised macOS. Full suites retain nine inherited failures. |

## Direct session and running services

The completed session ran **01:02:59.831–01:03:06.837 UTC** on macOS, using the
Python MCP SDK. `StdioServerParameters` supplied:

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

The client inherited its existing PATH, including `/Users/tf00185088/.local/bin/uv`;
the full non-secret PATH and run-scratch cwd are in `configured-flow.json`.
The SDK initialization returned server `AI Drawing`, protocol `2025-11-25`,
version `1.26.0`; discovery returned 35 tools. The call read timeout was 60 seconds.

`health` returned `ok=true`, Backend reachable and Backend-local ComfyUI
`mode=external`, `state=connected`, `reachable=true`. The worker status read timed
out and returned `not_observed`; this was a local generation, not a worker check.
Health is reachability evidence, not proof of the loaded Backend commit. No
service was restarted or claimed to have loaded this candidate. Submission,
wait and Gallery reads preserved this run's revision context and resource binding.

## Real generation and artifact retrieval

Input unchanged: **畫零之使魔的路易斯。** Positive/negative prompts and bounded
settings reproduce [p2-10 used.md](../p2-10-real-run-baseline/used.md#resources-and-generation):
one local image, 768 × 768, 20 steps, CFG 7, Euler / normal, fixed seed `2541203`,
LoRA model/CLIP strengths `0.8`. The exact arguments are in `configured-flow.json`.
Revision context: request `AID-262-sentence-1`, brief revision equal to the product SHA.

| Order | Actual MCP call | Measured outcome |
|---|---|---|
| 1 | `health({})` | Completed in 5.038 s; observations above. |
| 2 | `resource_records(resource_id=83)` | Installed checkpoint `Illustrious-XL-v0.1.safetensors`, SDXL/Illustrious, verified stored hash, path available. |
| 3 | `resource_records(resource_id=82)` | Installed LoRA `Zero_no_Tsukaima_-_louise_-_illustrious.safetensors`, SDXL/Illustrious, verified stored hash, path available. |
| 4 | `generate(mode="template", resource_selection={checkpoint_id:83, loras:[{resource_id:82, strength_model:0.8, strength_clip:0.8}]}, …)` | One submission, queued job `4af6c8af-c322-43bc-96f9-f74cc111269e`; Backend bound `default_lora` and applied both recorded trigger strings. |
| 5 | `wait_for_job(job_id="4af6c8af-c322-43bc-96f9-f74cc111269e", timeout_seconds=45)` | Completed in 1.602 s with image `4465` and canonical artifact `3880`; no timeout or resubmission. |
| 6 | `gallery_get(artifact_id=3880, include_content=true)` | Canonical PNG content returned through MCP, decoded and independently checked. |
| 7 | `gallery_get(image_id=4465)` | Same new Gallery path, prompt, model selections and revision context. |

Resource 83's stored SHA-256 is
`3e15ba00387db678ab4a099f75771c4f5ac67fda9e7100a01d263eaf30145aa9`;
resource 82's is `d28e607bac76e6c152b21c9101c9e481a929e18b9a39478b847cf5e94a190fa9`.
These reads report existing verification; no model was reacquired or rehashed by this driver.

**Manual product/host fixes during the completed flow: 0.** No path investigation,
service restart, migration, download, outside-MCP product request, alternate
locator or workaround occurred between the session's input and retrieval.
The same job ID was used throughout. The returned graph connects the selected
checkpoint and LoRA to KSampler with the requested strengths and settings.

Retrieval independently decoded base64, loaded the PNG with Pillow, compared
the returned byte count/hash and visually inspected the saved bytes:

- Job: `4af6c8af-c322-43bc-96f9-f74cc111269e`.
- Gallery image **4465**, canonical artifact **3880**: separate ID namespaces.
- Gallery path: `2026-12-04/ComfyUI_00269_4af6c8af_0.png`.
- PNG: **768 × 768, 784,511 bytes**; SHA-256
  `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.
- [PNG attachment](http://127.0.0.1:3100/api/attachments/8cad10bc-4ead-4677-871e-da185e6ec635/content),
  work product `ae45dcd4-7694-42b1-9db5-61eafabac8e5`.

The new job, Gallery/artifact IDs and dated path differ from p2-10, while the PNG
bytes match its fixed-input result. This establishes a new completed product job
and retrieved output; it does not establish that every ComfyUI node recomputed.
No cache manipulation or extra generation was performed. Aesthetic acceptance
remains CTY's; this is not p2-15 exit evidence.

## Offline tests

Before changing the tracked mode, direct execution and the new regression both
raised `PermissionError: [Errno 13] Permission denied` on the script. After the
mode change, the focused command returned **1 passed in 0.71 s**:

```bash
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/focused-tests" mcp-server/.venv/bin/python -m pytest -c pytest.ini --timeout=60 -q --tb=short mcp-server/tests/test_entrypoint.py
```

Full suites ran **once each on the final product candidate**, concurrently with
separate roots below TMPDIR, using Backend Python 3.11.15 and MCP Python 3.10.20:

```bash
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/backend-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/mcp-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short
```

| Suite | Exit | Actual pytest result |
|---|---|---|
| Backend | 1 | **3 failed, 2640 passed, 124 skipped, 86 warnings**, 111.73 s |
| MCP | 1 | **6 failed, 714 passed, 4 skipped**, 60.36 s |

No per-test timeout occurred. No assertion or existing test was changed, and no
skip was added. Frontend and Windows execution were not exercised by this run.

Exact failing nodes:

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

Migration line 58 reports unexpected `resource_registration_jobs`,
`resource_registration_keys` and `resource_registration_claims`. Both registration
graph cases fail at line 88 with `resource_registration_failed` and unawaited
coroutine warnings. All three envelope cases fail at line 94 with no fixture
HTTP request. Interruption line 129 observes totals **11/14/13** against
**9/12/11**. These match the nine nodes reproduced before the redirect change in
the [inherited diagnosis](../p2-11a-suite-gate-triage/manifest.md).
The deferred findings were not repaired, weakened, skipped or rerun for a pass.

## Evidence, deviations and handoff limits

The [verification archive](http://127.0.0.1:3100/api/attachments/1993b0f3-33b8-44c6-817e-48eaac29c1a4/content)
is 46,078 bytes, work product `6df90e76-c1b2-4fd8-8cfe-802e894a6e9d`.
It preserves actual SDK requests/responses, discovered schemas, stderr, the
private driver, red regression output, complete suite logs and exit codes.
Base64 is omitted from the transcript after independent decoding; the exact
decoded PNG is separately attached. Raw logs stay outside Git; this compact
manifest is the only committed task evidence and is below the 2 MB limit.

Two earlier private-driver preflights are also retained. The first completed
health but stopped on an extra client assertion about `not_observed` ComfyUI;
the second read installed resource 83 but used `id` instead of `resource_id` in
its client assertion. Both ended before any generation submission. Correcting
these driver assertions changed no product code, service, path configuration
or data. The completed third session used the same direct command and environment
and performed all seven calls without intervention. These are disclosed harness
corrections, separate from the zero host/product fixes in the measured flow.

No product-scope deviation or abandoned implementation. Canonical `main` was
used as required, overriding the generic role's worktree instruction. Unrelated
memory edits and `auto_draw.db.download-owner.lock` remain outside these commits.
No resource-84 acquisition, deletion, runtime-management feature, frozen p2-09
change, p2-12 work or push occurred. Existing held cards remain separate.

QA owns the next checklist verdict on its existing card. This is delivery of an
**unaccepted candidate with D3 NOT MET**, not a request to waive the gate.
