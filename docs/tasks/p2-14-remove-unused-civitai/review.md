# p2-14 independent delivery review

Verdict: PASS
Review round: 1

2026-12-04 · [QA AID-276](/AID/issues/AID-276) · delivered by
[Coding AID-275](/AID/issues/AID-275).

Reviewed product: **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`**.
Pre-task comparison: `53086e12e8dd503663af677db4743967174374f7`.
The creation-time assignment plan, revision `c2d7623f-85a0-4c95-b3f9-7b48c6307c7d`,
the actual [manifest](manifest.md), [used flow](used.md), attachments and pinned
source were reviewed. Coding completion was not treated as acceptance.

## Three original Done-when items

| Item | Verdict | Independent evidence |
|---|---|---|
| D1 — deleted files/routes/tools listed; Civitai services below 23 | **MET / P1** | Git confirms the manifest's 23 deleted files, 28 removed HTTP operations and two removed registered tools; services **23 → 8**. Retained-flow and preservation checks below. |
| D2 — frontend build passes; no new test failures against pre-task main | **MET / P1** | Recorded full suites/build and both count corrections inspected; QA ran **298 Backend passes** and **276 MCP passes / 3 baseline failures**, then independently reproduced those three failures at exact base `53086e12`. |
| D3 — one real sentence-1 MCP rerun, zero manual fixes | **MET / P1** | Original SDK wire transcript proves **one submission / ten calls / 123.11s**. QA independently queried the existing job and retrieved its PNG through registered MCP, confirming graph, resource binding, triggers, parameters and lineage. |

## D1 — removal, retained consumers and limits

The manifest's deleted-file/operation/tool lists match the pinned source.
Recipe import/build/run, variants, variation sets, generate-like, identity-ledger,
source-alias services and their consumers are disconnected. Gallery's recipe
import, replay/export branches and recipe recording/queue paths were traced;
ordinary Gallery reads, workflow replay, JSON/CSV export, recording and revision
and resource metadata remain. Historical recipe replay is retired.

The eight remaining Civitai services are `civitai_acquisition`,
`civitai_discovery`, `civitai_download_policy`, `civitai_provider`,
`civitai_resource_acquire`, `civitai_resource_legacy`, `civitai_safe_download`
and `civitai_sampling`. The used lists from p2-10, p2-11a, p2-12 and p2-13, plus
p2-11b's manifest, were traced against the removal. Current acquisition remains
in **`backend/app/api/civitai_easy.py`**; only its namesake generate-like service
was deleted. Shared locator/redaction definitions are AST-identical to pre-task
source. Provider, download bounds, legacy normalization, resource records,
download jobs, resource generation/defaults and workflow templates are unchanged.

Live OpenAPI independently confirms all 28 retired operations absent and the
retained search, inspect, acquisition, durable status, resource, generation and
Gallery operations present. Actual SDK discovery exposes **33 tools**, matching
the catalog and `docs/mcp.md`; catalog-driven registration is unchanged. Removed
tools are `civitai_source_info` and `civitai_resource_status`; the unregistered
generate-like adapter is also gone. The real smoke client's explicit count,
required-name set and Gallery-content expectation remain independent of discovery.
The original proof and QA's read-only session both passed that client admission.

Independent counts from release `c9a73699` to the candidate:

| Category | Added | Deleted |
|---|---:|---:|
| Non-test executable source, 34 paths | 18 | 10,266 |
| Existing tests/fixtures, 9 paths | 25 | 214 |
| Topic docs, 3 paths | 11 | 3 |
| Total, 46 paths | 54 | 10,483 |

Per-file line-sequence comparison confirms **10,202 pure deletions**, **64 old
replacement lines**, **12 new replacement lines** and **6 inserts** in executable
source. Added/rewritten glue is **18 new lines**, or **82 counting both sides**,
within about 300. Pure deletions use CTY's answered p2-14-only exception. Six
earlier management-doc changes between `53086e12` and `c9a73699` are excluded.
Implementation and review occurred within the same working day.

DB declarations/startup code and migrations are unchanged. The recorded
prelaunch/post-proof comparison checked all **22 tables**, schemas and existing
rows: none removed or changed; only one image and artifact row were added.
QA inspected that comparison and its implementation; the private prelaunch DB
was not attached and QA did not independently repeat the historical row comparison.
No runtime model/dataset/output/Gallery deletion or migration appears in the
delivery. QA made no product, service or runtime-data changes. The existing
download-owner lock remains untracked and untouched.

## D2 — actual checks and baseline

Coding's raw logs show one full Backend run at `ec2707ae`: **658 passed / 1 stale
35-tool expectation failed**; one full MCP run: **333 passed / 4 failed / 1 skipped**;
frontend **27 passed / build passed**. Between that removal commit and the reviewed
candidate, only two existing count assertions changed, **35 → 33**. Each corrected
node passed. No full final-candidate rerun is claimed. No added skip or unrelated
failure repair was used, and removed tests are not counted as fixes.

QA ran these affected checks on candidate-equal source, with separate roots below
TMPDIR on macOS and per-test timeout 60 seconds:

```sh
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/qa-backend-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests/test_civitai_discovery.py backend/tests/test_civitai_download_bounds.py backend/tests/test_civitai_provider.py backend/tests/test_durable_download_jobs.py backend/tests/test_resource_record_held_secrets.py backend/tests/test_download_mcp_integration.py backend/tests/test_gallery.py backend/tests/test_queue.py backend/tests/test_queue_completion.py backend/tests/test_queue_failure.py backend/tests/test_recording.py -q --timeout=60 --tb=short
# exit 0: 298 passed, 1 warning, 4.48s
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/qa-mcp-tests" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests/test_civitai_tools.py mcp-server/tests/test_wait_for_job.py mcp-server/tests/test_download_wait.py mcp-server/tests/test_gallery_content.py mcp-server/tests/test_intent_boundary.py -q --timeout=60 --tb=short
# exit 1: 276 passed, 3 baseline failures, 1.41s
```

The three failures are
`test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
cases `[None-resource_register]`, `[http-resource_register]` and
`[connection-resource_register]`, each failing `assert requests` at line 94.
QA independently extracted `git archive 53086e12e8dd503663af677db4743967174374f7`
below run scratch without switching the canonical checkout. From that archive,
using the same MCP interpreter and isolated test root, QA ran:

```sh
python -m pytest -c pytest.ini mcp-server/tests/test_intent_boundary.py -k 'catalog_registered_success_failure_envelope and resource_register' -q --timeout=60 --tb=short
# exit 1: same 3 failures, 156 deselected, 0.28s
```

Frontend source, dependencies and build inputs are unchanged, so its recorded
27-pass/build result remains applicable; QA did not repeat it. No new full suite,
test category, registry gate, product mutation or frozen p2-09 repair was added.

## D3 — original flow and independent retrieval

Fixed input: **畫零之使魔的路易斯。** The raw SDK requests and responses match
all ten saved calls: health; resources 83/82; generate; three waits on the same
job; status; artifact retrieval with content; image-record retrieval. Two normal
bounded waits returned timeout and continued on the same ID. There was exactly
one generation submission and no product/host fix or outside-MCP product action
between input and retrieved output.

The driver exited with an observer error after all ten product responses and PNG
retrieval: it looked for image lineage inside `metadata` rather than the existing
top-level field. Its saved-response verifier corrected that observation without
another product call or generation. QA independently verified the wire records,
four top-level revision contexts, and fresh MCP reads. This supports the measured
zero-fix product flow; it does not claim a clean original driver exit. The earlier
trailing-slash observer correction happened during runtime preparation.

The deployed-source admission evidence identifies candidate launch at Backend PID
3225, idle queues and preserved paths. QA checked the live removed/retained contract
and the persisted round trip; health alone was not used as source identity.

QA's separate SDK session made **five read-only calls**: `job_status`, artifact
`gallery_get(include_content=true)`, image `gallery_get`, and resources 83/82.
It submitted **zero generations**. Confirmed:

- Job **`443ea4e9-2522-4a9b-9f6c-f4662833c4e7`** completed; image **4469**,
  canonical artifact **3884**, path `2026-12-04/ComfyUI_00271_443ea4e9_0.png`.
- Installed/verified checkpoint **83**, Illustrious version `889818`, file `798303`;
  LoRA **82**, version `1877270`, file `1776884`. Their hashes match the delivered
  resource bindings; QA read stored verification and did not rehash model files.
- `default_lora`, family `sdxl`; checkpoint → LoRA model/CLIP → sampler/text
  encoders connected. Both stored LoRA triggers occur in the recorded prompt:
  `louise` and `black cape, white shirt, black skirt, black_thighhighs, pentacle`.
- 768×768, 20 steps, CFG 7, Euler/normal, seed **2541203**, LoRA strengths
  **0.8/0.8**; no provider recommendations, so applied parameter list is empty.
- Submission/status/artifact/image retain request `AID-275-sentence-1` and brief
  revision equal to the reviewed SHA. Fresh artifact/image metadata agrees.
- MCP PNG decoded and loaded with Pillow, then visually inspected: **784,511
  bytes**, SHA-256 **`d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`**.
  Bytes match Coding's attachment and original MCP response. Fixed-seed bytes also
  match the earlier baseline; no claim that every ComfyUI node recomputed.

## Findings, evidence and handoff

No checklist-specific corrections required. **Task rejections: 0; failed product
blocker fixes: 0.** Two count-assertion corrections and the disclosed observer
corrections are preserved in delivery history; this resumed QA heartbeat adds no
repair or rejection. The interrupted QA run's uploaded evidence was recovered and
checksum verified; completed tests and MCP reads were not repeated.

One nonblocking cleanup note is recorded in [BACKLOG](../BACKLOG.md): an
unregistered generation helper's stale generate-like guidance and the unused
legacy HTTP timeout specialization. Neither exposes a retired registered tool
or HTTP operation; it does not reject the three-item checklist.

- [QA raw evidence](/api/attachments/49e2d609-4ed5-42c6-a144-b2196bc4459f/content):
  independent source/count audit, affected/baseline logs, transcript audit, SDK
  reads and exact retrieved PNG; work product `ea89b1a9-13ce-4279-8623-d740fdd3fde0`.
- [Coding raw evidence](/api/attachments/e2d98416-6dbd-4ac9-826b-bda2b6db7e83/content)
  and [Coding PNG](/api/attachments/d08486a6-7214-49bb-9a68-bf2ce8b5b00e/content).
- Source identity checked with `git diff --exit-code 5f2d9efb -- . ':(exclude)docs/**'`
  at review entry and closeout. Review-only changes are this file and one backlog
  line; product/test inputs remain equal before and after the review commit.
  The closeout on [AID-276](/AID/issues/AID-276) records the actual review commit.

Raw evidence is outside Git; committed task evidence remains below 2 MB and each
file below 1 MB. Verification covers offline checks, recorded candidate deployment,
one existing real local generation and independent artifact retrieval separately.
No new download, worker execution, Windows validation, p2-15 exit run or aesthetic
acceptance was performed. CTY judges aesthetics. [Producer AID-277](/AID/issues/AID-277)
owns acceptance and publication; QA completion does not itself accept the product.
