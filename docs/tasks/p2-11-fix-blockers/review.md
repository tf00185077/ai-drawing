# p2-11 current Done-when evidence confirmation

Verdict: PASS
Review round: evidence confirmation following the retained p2-11b round 1 FAIL

2026-12-04 · [QA AID-265](/AID/issues/AID-265) ·
[Producer AID-264](/AID/issues/AID-264#document-plan).
Scope: only the two current [Done-when items](task.md), under owner test-cut
`718b1c7352dd79d49c280880b9c8b3a0f9b98610`. No tests or runtime operations rerun.

## Checklist

| Item | Result | Retained evidence independently inspected |
|---|---|---|
| D1 — every baseline row rerun through MCP with zero manual fixes | **MET** | All eight [original rows](../p2-10-real-run-baseline/manual-fixes.md) map to the evidence below. |
| D2 — one test per fix; no new failures against pre-fix main | **MET** | Two focused regressions, their retained red/green results, bounded pre-fix comparison and final-candidate failure logs support the current rule. Historical failures remain failures. |

- **Rows 6–8:** one shared redirect fix, not three product changes.
  [p2-11a actual calls](../p2-11a-civitai-delivery-host/used.md) and its
  [archived delivery](/api/attachments/d5e53f8d-006c-4f86-b9d9-9cc2c16ff7d8/content)
  record the initial job `dl_985ec1ff66ce41eab6d70dd8a0e3aa30` completing
  `download_verified`: resource **84**, **11,860,808 bytes**, verified SHA-256
  `d375ae7e68e1377305c168b0550a0fda33925421f570f87870fb19278786e9ac`.
  One acquire and one wait; no manual download, acquisition retry or adoption.
  Baseline resource 83's `adopted_existing` result is not new-download proof.
- **Row 2 and rows 1, 3–5:** the [p2-11b archive](/api/attachments/1993b0f3-33b8-44c6-817e-48eaac29c1a4/content)
  contains the direct script command, empty args, configured environment, driver
  and seven successful MCP calls. One generation submission completed job
  `4af6c8af-c322-43bc-96f9-f74cc111269e`, Gallery **4465**, artifact **3880**;
  the PNG was decoded (784,511 bytes, 768 × 768). The fresh configured flow
  needed zero host/product fixes or outside-MCP product requests. No runtime
  management feature is needed for the already-corrected deployment.
  [Prior independent QA readback](/api/attachments/74e6432b-d658-4926-b44c-bac5852d3180/content)
  separately confirms direct startup and matching retrieved bytes.
- **D2 regressions:**
  `backend/tests/test_civitai_provider.py::test_observed_delivery_redirect_streams_without_cross_origin_credentials`
  failed with `civitai_redirect_blocked`, then passed once; it exercises the
  real provider with HTTP replaced and checks cross-origin credential removal.
  `mcp-server/tests/test_entrypoint.py::test_mcp_entrypoint_executes_directly_from_another_directory`
  has archived OS `PermissionError` red evidence and QA green evidence
  (**1 passed**, exit 0); only uv is substituted. Both tests remain unchanged
  at the test cut.
- **D2 comparison:** [bounded triage](../p2-11a-suite-gate-triage/manifest.md)
  reproduced the same nine failure nodes on exact pre-fix main
  `c2c67eefee0056ed9a5375e066f84fe146fde475` and the redirect candidate.
  The archived p2-11b final logs contain exactly those nodes: Backend
  **3 failed, 2640 passed, 124 skipped**; MCP **6 failed, 714 passed, 4 skipped**,
  both exit 1 with `--timeout=60`. The failure-test sources were unchanged
  between baseline and p2-11b; production deltas were only the exact redirect
  host and launcher mode. This establishes no new failures for these fixes;
  it does not establish passing historical suites or today's reduced-suite result.

## Source checks and limits

Read the task, constituent manifests, actual-call records, archived driver,
SDK transcript, red/green evidence, suite logs and triage comparison. The downloaded
Coding archive SHA-256 matches the historical QA record:
`e957c2e99335a91b6a0c47f774b3a64e5a0ccfec29d4137ce75712de313789c7`.

Read-only commands: `git show` for product commits `96a81cea` and `127bc724`;
`git merge-base --is-ancestor` along baseline → redirect → entrypoint → test cut
(all exit 0); `git diff --name-status c2c67eef 127bc724` for product/test paths;
`git diff --exit-code 127bc724 718b1c73` for Backend/MCP product source, launcher,
both regressions and dependency/test configuration (exit 0); baseline-to-p2-11b
diff of the four failure-test files (exit 0). Paperclip attachment GETs and
local archive/hash inspection read evidence only.
Registry-document lint in a scratch copy reported only the existing p2-10
missing-coverage-table warning (exit 1); this review passed scoped lint (exit 0).
No registry was written to the checkout.

No current offline tests, service checks, generation, acquisition or MCP artifact
retrieval were performed. Historical running-service, real-download, generation
and retrieval evidence are distinct from this document review. Frontend, Windows,
fresh cancellation/recovery, aesthetics and p2-15 exit are unchecked.

The [historical p2-11b FAIL](../p2-11b-mcp-entrypoint/review.md) is preserved
verbatim. Its rejection, the rejected inherited-repair package and existing
fix-attempt counts carry forward; this card resets none of them. No new defect
against the two current items was demonstrated. Producer owns acceptance and
continuation; this review authorizes no push or repair.

## Coverage

This evidence-only confirmation creates no new automated guarding contract.

| item | level | guarding_test | status |
|------|-------|---------------|--------|
