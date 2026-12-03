# Current

2026-12-03 · `main` · Phase 0 and Phase 1 done · **Phase 2 active: p2-06 accepted;
p2-07 first delivery rejected; bounded correction and review 2 assigned** ([roadmap](roadmap/ROADMAP.md)).

[Producer AID-217](/AID/issues/AID-217) read [Coding AID-239](/AID/issues/AID-239)
and independent [QA AID-240](/AID/issues/AID-240) round-1 **PASS** on exact
candidate `57a17555c50286eb34a26536c6c7c29c0b654991`. Exact product/report/REGISTRY
is published at `694fe7af32be442fd6de8dbeae0f14906e5814c1`
([acceptance](tasks/p2-06-mcp-resource-records/acceptance.md)); changed-path
comparisons exit 0. Registered read -> explicit acquire -> DB-backed wait reuses
the same verified installed resource; no second Backend authority or provider body.
All old 33 names/risks plus one read addition remain. **0 p2-06 rejections** retained.

[Independent QA AID-241](/AID/issues/AID-241) kickoff **CLEAR** remains unchanged
at `327c25bac523f87650d50af851db12728b553934`, fixed spec/source
`cc0bf96640d13e208cf0eed5537d5b7b6bd94dbe`. Read actual
[Coding AID-242](/AID/issues/AID-242) full candidate
`c7c5175808816e5f214aa6aa834e77c72a9b18b8` and [QA AID-243](/AID/issues/AID-243)
round-1 **FAIL**, report `ac6e8ae2420dfce9a4b28468e3e4330ef83599c7`.
F1/F2: new error handling crashes retained malformed multipart validation;
legacy cancellation status adds an absent binding field. The existing no-new-
failures gate fails; D4 remains P2, no new-path P0/P1 defect demonstrated.
**1 p2-07 rejection** retained. [First report](tasks/p2-07-resource-workflow-selection/review-round-1.md)
and [bounded handoff](tasks/p2-07-resource-workflow-selection/implementation-handoff.md)
preserve the unchanged original task/CLEAR.

[Coding AID-244](/AID/issues/AID-244#document-plan) repairs only these retained
contracts without weaker assertions, new skips or lost new-mode privacy/binding.
[Independent QA AID-245](/AID/issues/AID-245#document-plan) follows Coding natively,
pins its actual final full SHA and checks findings/affected regressions/active
REGISTRY. Both complete initial plans read back exact; Producer waits on that
QA-owned verdict through the first-class blocker. Coding releases after this
docs-only publication and reconciliation into the retained local failed feature;
the release comment records both source SHAs. Failed product remains local and
unpushed; remote publication contains only report/handoff/state/memory documents
over accepted `6895db948633ab055ddfd12dec84365945435273`. No p2-07 acceptance.
All 34 names/risks and automatic defaults/remaining Phase 2 work remain required.

Use canonical `tim-paperclip/projects/ai-drawing` on main under the
[Git-main source contract](requests/2026-12-03-git-main-round-continuation.md).
Existing identities/refs/WIP are preserved; no historical checkout/session restore
or new linked worktree. Product changes publish only after exact independent QA
and Producer acceptance. Management source/proposal lineage remains in that request.

## Goals at a glance

| Goal | Built | Verified in a real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Mostly | p1-05: three Mac flows with zero manual fixes | Client call limit unverified; 50 s fallback |
| 2. One-sentence image flow | Partly | p2-00 hand run; 20 manual interventions | Resource-bound generation/defaults, local identification, total budget and removals |
| 3. LAN Windows workers | Partly | No | Registry/auth/project identity/durable concurrency |
| 4. Image-to-video clip | Partly; frozen legacy code | No | One fixed tool, NVIDIA worker |
| 5. LoRA training | Mostly | No | Real training and worker execution |
| 6. Prompt dashboard | Mostly | Not end-to-end | Reusable recipe includes template/models |

## Accepted source

- **Phase 1:** 31 MCP intents, common envelope, bounded wait/result locators,
  health/worker reads, MCP PNG retrieval and three real Mac original/revision flows
  ([p1-05](tasks/p1-05-mcp-e2e-smoke-mac/acceptance.md)).
- **Phase 2 foundation:** private key file ([p2-01](tasks/p2-01-civitai-key-file/acceptance.md));
  one Backend resource row and bounded reads ([p2-02](tasks/p2-02-resource-record/acceptance.md));
  8 GiB/file, observed 20 GiB free floor, safetensors/hash/resume/no-overwrite
  ([p2-03](tasks/p2-03-bounded-download/acceptance.md)); typed public allowlist and
  actual held-secret filtering ([p2-02a](tasks/p2-02a-allowlist-projection/acceptance.md)).
- **Durable downloads:** persisted `dl_` jobs/resource IDs, idempotency/concurrent
  ownership, progress/component outcomes, truthful restart interruption and DB-only
  MCP wait ([p2-04](tasks/p2-04-durable-download-jobs/acceptance.md)). Both known
  immediate-expiry install guards are fixed/re-enabled. Single Backend process;
  no aggregate budget/cancel/automatic resume. Source is accepted; the running
  product Backend has not been deployed/probed for these changes.
- **Civitai discovery:** `civitai_search` / `civitai_inspect`, truthful bounded
  metadata, exact-version safety/identity and existing acquire source; 33 intents
  preserve all original 31 names/risks. Retained SDK smoke accepts 33 with all
  content/lineage/interruption guards ([p2-05](tasks/p2-05-civitai-discovery/acceptance.md)).
- **Registered catalog/reuse:** `resource_records` provides Backend-authoritative
  list/filter/page/detail, strict selectors and truthful retained projection;
  explicit acquire/wait verifies/reuses the same local resource. Actual discovery
  is 34 with retained SDK/content/lineage/interruption checks
  ([p2-06](tasks/p2-06-mcp-resource-records/acceptance.md)). Resource-bound generation
  and automatic defaults remain open.

## Verification

p2-07 rejected full candidate `c7c51758`: independent Backend **2576 passed /
124 skipped / 3 failed**, MCP **691 / 3 / 0 failed** after actual Backend HTTP
export. Frontend **225 / 1 / 1 QA setup failure** from a missing test root;
only that unchanged fixture rechecked **1 / 0**, build exit **0**. REGISTRY selected
**1200 / 1** plus omitted-only **93 / 0**; full-suite rows fail through F1/F2,
prior **64 active / 40 superseded** meanings remain. Combined **154** feature
passes are duplicate Backend collection (77 twice), standalone MCP **9 / 0**;
separate full suites cover both actual modules. Counts overlap; no correction
qualification is inferred. [Actual review](tasks/p2-07-resource-workflow-selection/review-round-1.md)
records setup/collection limits and restored bounded sensitivity. Correction QA is
F1/F2/affected tests plus one complete active-REGISTRY invocation, no repeat full
qualification or fresh D1–D4 fault catalog. Producer verified source mechanisms,
docs/native/publication only, with no product suite repetition.

Independent final-candidate macOS QA on exact p2-06 `57a17555`: Backend
**2502 passed / 124 skipped**, MCP **681 / 4**, frontend **226 / 1**, build exit **0**.
One active REGISTRY invocation **1133 / 1 inherited skip**; strict guarded new
feature **62 / 0**. Smallest D1–D4 violations were detected and restored; affected
feature/catalog **76 / 0** plus SDK selector **1 passed**. Counts overlap. Registry
is **64 active / 40 superseded**, prior meanings retained, no new skip/weaker guard.
Actual commands, setup and private bookkeeping corrections are in the
[review](tasks/p2-06-mcp-resource-records/review.md). No full suite repeated.
Producer checked source/merge/docs/native/publication, not product suites.

Disposable lifecycle/SQLite/CLI/SDK loopback and synthetic model/PNG fixtures only.
Running product service: not deployed/probed. Real generation: none. Live provider/
model/Gallery retrieval: none. Windows: not run. Earlier p2-05 rejected-source
qualification remains separately attributed in its acceptance; it is not the new
p2-06 final-candidate qualification above.

## Next work

1. [p2-07 resource-bound workflow selection](tasks/p2-07-resource-workflow-selection/task.md):
   [Coding AID-244](/AID/issues/AID-244) bounded correction 1, then
   [QA AID-245](/AID/issues/AID-245) actual exact-candidate review 2. Preserve
   multipart validation and legacy cancellation shape with real resource bindings
   intact. Producer reads the actual verdict before acceptance/publication;
   completion alone is not PASS. Keep 1 rejection and all 34 names/risks.
2. Trigger/recommended-parameter defaults with explicit overrides/provenance after
   binding; unknown-local hash identification remains required.
3. Aggregate download budget/reservations against accepted durable jobs; coherent
   replacement/removal of old Civitai tools/services. The observed floor is not a
   total budget. These remain required before qualification.
4. Three different real one-sentence checkpoint+LoRA flows with zero manual fixes;
   at least one fresh checkpoint+LoRA download, actual returned image/Gallery trace
   and CTY's separate artistic judgment. Phase 2 remains open.

Follow [verification scope](decisions/verification-scope.md): typed public metadata,
held secrets only, capped evidence, Git source identity, one final-candidate full
qualification, bounded corrections and no packaging loops. Rejected deliveries:
p2-07 **1**, p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**, historical
p2-02/p2-03 **9/2**. At three rejections of one
task, stop and ask CTY before another correction. ROADMAP Thresholds are unchanged.
The owner-library review-skill edit remains a proposal.

## Team

Producer, Coding and QA are active; other specialists stay paused. Producer owns
in-boundary sequencing under the [owner continuation](requests/2026-11-27-fresh-producer-continuation.md).
Task history: [PROGRESS](PROGRESS.md#task-log). Memory captures
[distinct pytest collection](memory/pytest-distinct-module-collection.md) before
combining same-basename layer tests, alongside
[exact-ID loader resolution](memory/resource-id-loader-resolution.md): existing
availability names/scans cannot identify a chosen row's exact model file.
[MCP discovery runtime consumers](memory/mcp-discovery-runtime-consumers.md) applies
to the next authorized extension and retained client expectations.
