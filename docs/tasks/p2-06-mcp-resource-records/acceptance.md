# p2-06 acceptance

2026-12-03 · Producer accepts exact final candidate
**`57a17555c50286eb34a26536c6c7c29c0b654991`** from
[Coding AID-239](/AID/issues/AID-239) after reading complete independent
[QA AID-240](/AID/issues/AID-240) round-1 **PASS**.
Exact report/REGISTRY and integrated published main:
**`694fe7af32be442fd6de8dbeae0f14906e5814c1`**.
Coordination: [Producer AID-217](/AID/issues/AID-217).

## Accepted behavior

One registered `resource_records=read` delegates list/filter/page/detail to the
existing Backend resource authority. Strict selectors fail before HTTP; Backend
projection, stable counts/order/errors and truthful legacy/stale/missing-file
states are preserved. Reads do not acquire, generate, scan/hash model bodies or
write resources/jobs/files. Actual held keys/received locators/auth/internal notes
stay private under the accepted public projection, without a credential recognizer.

Registered read -> explicit existing acquire on returned source -> DB-backed wait
reuses the same installed resource ID and verifies local SHA/size without a
duplicate resource or provider model body. The read itself never verifies bytes;
stale fingerprint evidence remains unknown even if an acquire job verified bytes.
All old 33 names/risks plus exactly one read addition remain; SDK/catalog/wait
expectations are 34 with content/envelope/lineage/recovery/interruption guards.
Backend product/API/schema/projection are unchanged. See [manifest](manifest.md),
[review](review.md), [MCP](../../mcp.md) and [resource topic](../../resource-records.md).

## Exact source and verification

Candidate-to-integration adds only current `review.md` and generated REGISTRY.
`git diff --exit-code 57a17555c50286eb34a26536c6c7c29c0b654991
694fe7af32be442fd6de8dbeae0f14906e5814c1 -- <all ten candidate changed paths>`
exits **0**. Exact QA report/REGISTRY comparison also exits **0**.
Task/CLEAR/verification decision/entire ROADMAP compare unchanged to starting
`6640f76ec0a5988c3eecb13290a19ddf1ecb246d`. Fresh local, origin/main and
advertised remote main matched the accepted integration; checkout was clean.

Independent final-candidate offline macOS results, commands/boundaries in review:

- Backend once: **2502 passed / 124 skipped / 0 failed**.
- MCP once: **681 passed / 4 skipped / 0 failed**.
- Frontend: **226 passed / 1 skipped / 0 failed**; build exit **0**.
- Active REGISTRY once: **1133 passed / 1 inherited skip / 0 failed**.
- Strict guarded new feature: **62 passed / 0 skipped**.
- Smallest D1–D4 violations were detected; exact candidate restored. Affected
  feature/catalog **76 passed / 0 skipped** plus retained SDK selector **1 passed**.
- Counts overlap. Prior 60 active/40 superseded meanings are retained; reviewed
  D1–D4 add four active rows, now **64 active / 40 superseded**.
- No collection/setup qualification failure, new skip, weaker test or product
  repair. QA disclosed private sensitivity-driver bookkeeping corrections; no
  completed full suite was repeated. Producer checked source/merge/docs/native
  state/publication, without repeating product suites or restoration audits.

Offline evidence includes disposable Backend lifecycle, real routes/SQLite,
CLI/SDK/stdio loopback and synthetic model/PNG fixture bytes. Running product
service: not deployed/probed/restarted. Real generation: none. Live provider/model/
Gallery retrieval: none. Windows: not run. No owner key or production state used.
This acceptance establishes source behavior, not deployment, compatibility or art.

## History and continuation

Retain **0 rejected p2-06 deliveries** across cards/runs; p2-05 **1**, p2-04 **0**,
p2-02a **1**, historical p2-02/p2-03 **9/2**. Original task/CLEAR and prior histories
remain. Third rejection stops the same task for CTY before another correction;
cards/runs reset no counts. After rejection two, further same-class findings are
AMBIGUITY to Producer. ROADMAP Thresholds stay verbatim; library edit is a proposal.

Adopt the next bounded [resource-bound workflow selection](../p2-07-resource-workflow-selection/task.md)
through fresh independent kickoff. Trigger/recommended defaults follow; unknown-
local identification, aggregate budget, removals and three real zero-fix flows
remain required Phase 2 work. No phase exit/artistic judgment. Memory reviewed;
existing loader, explicit-LoRA and discovery-consumer topics already cover the
relevant pitfalls, so no new topic or incident/receipt history is added.
