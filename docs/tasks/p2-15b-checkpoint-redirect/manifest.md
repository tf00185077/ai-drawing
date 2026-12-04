# p2-15b · Coding delivery

2026-12-04 · [Coding AID-290](/AID/issues/AID-290) · correction attempt 1.
Independent [QA AID-291](/AID/issues/AID-291) is pending; no push.

Product/test candidate and actual Backend launch source:
**`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Released baseline:
**`229d58ecb4645d2a799bd346cd20d3f40b184142`**, independently compared equal
to accepted `5f2d9efb` outside docs. Canonical `main`; generic worktree guidance
is superseded by this task's explicit workspace instruction.

| Done when | Coding result / level | Evidence / layer / real boundary |
|---|---|---|
| D1 — same legitimate checkpoint completes through registered MCP, full body/hash verified and durably available | MET / P1, pending independent review | `verify-01-acquire`, `verify-02-wait`…`verify-06-wait`, `verify-final-record`, `verification.json` in the raw attachment. Real stdio SDK → registered launcher/wrapper → Backend → Civitai → filesystem/SQLite; no mocked boundary in this proof. |

## Diagnosis and smallest correction

Original complete request, envelope and wire agree: resource **92**, selected
model/version/file **1214846/1716055/1617984**, failed
`civitai_redirect_blocked` at zero bytes. Its historical response does not retain
the Location header. At **12:02:48 UTC**, a no-model-body diagnostic on the exact
released source reproduced that error for the same selected file: canonical
`civitai.com/api/download/models/1716055` returned **307** to
**`b2-large.civitai.com`**. The explicit hostname set rejected it; HTTPS, default
port, no userinfo, no backslash and control/whitespace checks passed.
This is a fresh reproduction, not a recovered historical signed URL.

The relevant working comparison, existing LoRA **93**, redirected **307** to
allowed `b2.civitai.com`, then **200**, without Authorization or cookies on that
second origin. Neither diagnostic consumed a model body or installed a file.
`redirect-diagnosis.json`, `lora-redirect-comparison.json` and their scripts retain
non-secret facts only; metadata bodies were read normally.

**One product fix attempt:** add only the observed exact hostname to the existing
set (one source line replaced), plus the matching Civitai topic update. All other
URL, redirect-count, credential/cookie, size, free-space, hash and publication
checks remain in place. No abandoned product approach or stacked fix.

## Real acquisition and preservation

- Old job **`dl_e31dc9abe74d4f808c007e0d0e3e8a96`** was checked before retry and
  after completion: original failed result, **0 bytes**, remains unchanged.
- Queues for generation, training, ComfyUI and downloads were idle before one
  graceful relaunch **3225 → 67063**, ready **12:05:58 UTC**. Same captured process
  environment/data paths; private backup excluded. All **22** table schemas and
  row digests matched immediately after startup. OpenAPI stayed byte-identical,
  SHA-256 `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`.
- Target and partial were absent before the controlled MCP acquisition. New job
  **`dl_26d7971b2afc4900982f0a38a8202d62`**, resource **92**, admitted
  **12:06:19 UTC**, completed **12:12:38 UTC**. Four bounded wait timeouts continued
  that same ID; no resubmission or intervening repair.
- **6,938,040,682 bytes**, `download_verified`, **`resume_used=false`**. Expected,
  Backend result and independently streamed physical-file SHA-256 all equal
  **`10a207c7cc89cd354a544044c13f7f0b218c75609623ff54534a24c75c1b9af2`**.
  `resource_records(92)` reports installed, path available and hash verified.
  File: `/Volumes/AI-Drawing-16T/ai-drawing/models/checkpoints/ILGEHENNA_V40.safetensors`.
- Final database comparison found only resource **92** updated and one new job
  and component inserted. Every other existing row and every schema matched;
  original failed job/component and LoRA **93** remained unchanged. LoRA 93 still
  reports installed/available, **228,474,988 bytes**, SHA-256
  `bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`.
- Accepted client ZIP and all five SHA256SUMS members verified before use and
  unchanged after. All **15 new calls** have complete input, SDK envelope and
  correlated sent/received wire; all discover the same **33 tools**. Exactly
  **one acquisition**, **zero generation calls**. The historical generation
  fixture was unsent. Original series evidence and the runtime lock are preserved.

## Offline verification

One new regression:
`backend/tests/test_civitai_provider.py::test_large_checkpoint_redirect_downloads_verified_body_without_credentials`.
It uses the real provider, safe download, hash verification and temporary file;
only external HTTP I/O is mocked. It failed before the hostname correction and
passed after it; the red run exercised production with this allowance absent.

Actual commands (run from the repository unless noted):

```sh
AI_DRAWING_TEST_ROOT="$TMPDIR/affected-backend" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests/test_civitai_provider.py backend/tests/test_civitai_safe_download.py -q --timeout=60 --tb=short
# 77 passed
AI_DRAWING_TEST_ROOT="$TMPDIR/final-backend" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short
# 660 passed; final full run once
AI_DRAWING_TEST_ROOT="$TMPDIR/final-mcp" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short
# 334 passed, 1 skipped, 3 known failures; final full run once
cd frontend && npm test && npm run build
# 27 passed; build passed; each once
```

The three MCP `test_catalog_registered_success_failure_envelope` cases
`[None-resource_register]`, `[http-resource_register]`,
`[connection-resource_register]` fail at the existing `assert requests`. All three
were reproduced on the released pre-product-change source with isolated
`$TMPDIR/baseline-mcp`, `-k 'catalog_registered_success_failure_envelope and resource_register'`
and `--timeout=60`. No new failures. Existing Pydantic/React Router/Browserslist
warnings remain. No unrelated repair, new skip or forbidden test category.

Observer limits: the first `job_status(dl_...)` read returned 404; the correct
registered `wait_for_job` read then retained the original failure, before retry.
Frontend redirection initially captured only build output; both actual test stdout
chunks were retained separately, without rerunning. An evidence-packager syntax
error was corrected before its first upload. These changed no product, client or
runtime and are not additional blocker fixes. No task-scope deviation.

## Durable handoff and limits

[Raw evidence archive](/api/attachments/f92f1ae9-ea54-46d1-baed-de62e2470e34/content),
work product **`42a789eb-7f59-4fa2-a613-6d491ee6b2ef`**: **836,101 bytes**,
SHA-256 **`569b3545437ba3be61a9ed56a67e55ed9dcdd0275dd8ddb418077418d3de092f`**.
Contains original full archive/client ZIP, new complete MCP records, diagnosis,
source/deployment/database audits, actual test output, drivers and attempt ledger.
Held-secret scan found zero matches; no signed queries/headers, private DB backup,
environment or model body is included. Raw output stays outside Git.

Carry **2 task rejections / 2 aborted executions / 1 product fix attempt /
0 failed blocker fixes**. Client correction attempt 1 remains PASSED. Coding does
not add a QA rejection. This verifies a running service and real model acquisition;
no generation, image retrieval, exit run or aesthetic acceptance is claimed.
Original p2-15 **D1 NOT MET / D2 PENDING** stays unchanged. Producer owns reviewed
acceptance/publication and any authorized full three-sentence restart after QA;
this now-existing downloaded file cannot count as a new download in that series.
