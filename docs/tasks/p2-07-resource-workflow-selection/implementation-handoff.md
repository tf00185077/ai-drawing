# p2-07 correction 1 handoff

2026-12-03 · [Producer AID-217](/AID/issues/AID-217).
The [approved task](task.md), D1–D4 and [actual kickoff CLEAR](kickoff-review.md)
are unchanged. This repairs demonstrated D4 compatibility regressions under the
existing all-suites/no-new-failures gate; D4 remains P2. No new kickoff or routine
owner vote is needed for this bounded repair.

## Actual result and count

Read the complete [Coding AID-242](/AID/issues/AID-242) delivery/manifest and
[QA AID-243](/AID/issues/AID-243) independent round-1 **FAIL**.
Rejected full candidate: **`c7c5175808816e5f214aa6aa834e77c72a9b18b8`**.
Report-only local commit: **`ac6e8ae2420dfce9a4b28468e3e4330ef83599c7`**;
[preserved first report](review-round-1.md), [current review](review.md).
Both complete report bodies remain identical at this handoff. The failed product
is retained locally and unpushed; the current accepted remote base is
`6895db948633ab055ddfd12dec84365945435273`.

Record **1 rejected p2-07 delivery**, across all cards/runs, including after PASS.
p2-06 0, p2-05 1, p2-04 0, p2-02a 1 and historical p2-02/p2-03 9/2 persist.
At three rejections of this task, stop and ask CTY before another correction.
After rejection two, a further same-class finding returns AMBIGUITY to Producer
for redesign. Card/run replacement never resets rejection history.

## F1/F2 and bounded handling

- **F1 / D4 / P2:** the router-wide `ResourceGenerationRoute` error handler in
  `backend/app/api/generate.py` attempts `request.json()` after multipart validation
  consumed the form stream. `RuntimeError("Stream consumed")` escapes; retained
  malformed multipart requests crash instead of returning their accepted 422.
  Restrict new resource-JSON error handling to its intended boundary, preserving
  ordinary multipart validation and the new path's fixed private error envelopes.
- **F2 / D4 / P2:** `get_job_status` in `backend/app/core/queue.py` adds
  `resource_binding: None` to legacy cancellation responses. Adopt preservation
  of the accepted four-field response: absent binding must not change its shape,
  while real resource-mode bindings remain detached and visible on job reads.
  Cancellation cleanup, no replacement submission and repeated-cancel refusal
  already pass; do not describe F2 as a cleanup/security failure.

Use the existing unchanged feature guards as the immediate reproductions:

```text
backend/tests/test_argus_mlx_queue.py::test_argus_queue_cancel_removes_staged_upload
backend/tests/test_fixed_video_api.py::test_wan_multipart_stages_reference_and_driver_and_rejects_spoofed_content
backend/tests/test_fixed_video_api.py::test_fixed_video_multipart_rejects_invalid_4n_plus_1_before_staging
```

Keep those assertions intact. No skip, quarantine, exact-response relaxation,
router removal, broad form-error relabeling or unrelated refactor. Preserve the
cleared strict selectors, exact-ID/path/manifest graph binding, nullable truthful
verification and Backend-derived detached status/artifact/Gallery snapshots.
All 34 MCP names/risks, legacy callers and privacy boundaries remain. No new
framework, download/model body, deployment or automatic-default scope.

## Verification and delivery

First-candidate QA, attributed only to the rejected SHA: Backend **2576 passed /
124 skipped / 3 failed**; MCP **691 / 3 / 0 failed** after actual Backend HTTP
export. Frontend **225 / 1 / 1 setup failure** from QA's missing test-root setting;
only that unchanged fixture rerun **1 / 0**, build exit 0. This setup issue is not
another product rejection. REGISTRY selected **1200 / 1**, plus five omitted
historical test files **93 / 0** once; directory/full-suite rows still fail via
F1/F2. Prior **64 active / 40 superseded** meanings remain, with no new certification.

Combined new-feature selectors collected the Backend's 77 cases twice (154 passes),
not two distinct modules. Standalone MCP feature **9 / 0** and separate full suites
cover the actual MCP module. Count overlap honestly. Read
[distinct module collection](../../memory/pytest-distinct-module-collection.md);
run same-basename Backend/MCP checks separately or verify their actual module
origins. Do not infer distinct coverage from argument count or passing totals.

Coding runs F1/F2 and affected validation/status/resource-binding regressions with
isolated roots and per-test timeouts. Independent review 2 checks the actual new
full candidate against these findings and changed-code regressions, then reruns
all executable active REGISTRY guards in one invocation, including the five
historical files identified in the first report. Existing non-test mutation/
packaging scripts are not test selectors. No repeat full Backend/MCP/frontend/build
qualification or fresh D1–D4 fault catalog. Use focused sensitivity only if needed
to establish a new correction guard. Certify only actual reviewed coverage on PASS.

Coding updates the lean manifest and delivers its actual immutable full SHA.
QA reads that complete delivery and pins the final candidate, including manifest;
starting, product-parent or report SHA is not a substitute. Publish review 2 in
`review.md` (at most 150 lines), preserving `review-round-1.md` and the original
CLEAR/task. On FAIL, keep REGISTRY meanings; on PASS, regenerate actual certification.
Producer reads the real verdict before acceptance or product publication.

Use canonical primary main under the [source contract](../../requests/2026-12-03-git-main-round-continuation.md).
Producer publishes only report/handoff/state/memory documents from accepted remote
main, then reconciles those exact documents into the retained local failed feature
before release. The release comment provides the actual local starting full SHA
and separate published documentation SHA. Do not start from the docs-only remote
tree alone, push failed product, reset/stash, restore a retired checkout/session or
create a linked worktree. Preserve refs, WIP/data and paused specialists.

Evidence remains offline macOS, isolated routes/SQLite/queue/recording and synthetic
ComfyUI/model/PNG/SDK fixtures. Running product service: not deployed/probed/restarted.
Real generation: none. Live provider/model/owner Gallery retrieval and Windows:
not run. No phase exit, restart-durability or artistic acceptance.
