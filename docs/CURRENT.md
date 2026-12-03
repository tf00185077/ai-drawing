# Current

2026-12-03 · `main` · Phase 0 and Phase 1 done · **Phase 2 active: p2-06 accepted;
p2-07 resource-bound workflow selection cleared for implementation** ([roadmap](roadmap/ROADMAP.md)).

[Producer AID-217](/AID/issues/AID-217) read [Coding AID-239](/AID/issues/AID-239)
and independent [QA AID-240](/AID/issues/AID-240) round-1 **PASS** on exact
candidate `57a17555c50286eb34a26536c6c7c29c0b654991`. Exact product/report/REGISTRY
is published at `694fe7af32be442fd6de8dbeae0f14906e5814c1`
([acceptance](tasks/p2-06-mcp-resource-records/acceptance.md)); changed-path
comparisons exit 0. Registered read -> explicit acquire -> DB-backed wait reuses
the same verified installed resource; no second Backend authority or provider body.
All old 33 names/risks plus one read addition remain. **0 p2-06 rejections** retained.

[Independent QA AID-241](/AID/issues/AID-241) returned actual **CLEAR** on fixed
p2-07 spec/source `cc0bf96640d13e208cf0eed5537d5b7b6bd94dbe`. Producer read its
complete [kickoff report](tasks/p2-07-resource-workflow-selection/kickoff-review.md),
integrated unchanged at `327c25bac523f87650d50af851db12728b553934`.
[Coding AID-242](/AID/issues/AID-242#document-plan) owns implementation after this
linkage publication; [independent QA AID-243](/AID/issues/AID-243#document-plan)
follows Coding's native prerequisite and pins the actual final full candidate.
Complete initial plans read back exact. Producer waits on that QA-owned delivery
child via its native blocker and handles the actual verdict before acceptance.
Adopt the cleared exact-ID/path/manifest binding and detached status/artifact
snapshots through existing generate/queue/recording; all 34 names/risks remain.
Automatic defaults, unknown-local identification, total budget, removals and real
qualification remain required. No routine owner vote or p2-07 product acceptance.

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

p2-07 kickoff at fixed `cc0bf966`: Backend **23 passed / 0 skipped**, MCP **8 / 0**,
plus **3 interface probes**, real queue/compiler/recording/SQLite/Gallery metadata
with synthetic ComfyUI submission capture. These qualify existing interfaces, not
new resource-selection implementation. No full suites/REGISTRY/live/file/PNG
retrieval at kickoff. Producer source/docs/native/publication checks only.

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
   [Coding AID-242](/AID/issues/AID-242) implements the cleared local one-image/
   checkpoint+0-or-1-LoRA path through existing generate. [QA AID-243](/AID/issues/AID-243)
   reviews its actual final candidate after Coding; Producer owns acceptance/
   correction. Completion alone is not PASS; all 34 names/risks stay unchanged.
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
p2-07 **0**, p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**, historical
p2-02/p2-03 **9/2**. At three rejections of one
task, stop and ask CTY before another correction. ROADMAP Thresholds are unchanged.
The owner-library review-skill edit remains a proposal.

## Team

Producer, Coding and QA are active; other specialists stay paused. Producer owns
in-boundary sequencing under the [owner continuation](requests/2026-11-27-fresh-producer-continuation.md).
Task history: [PROGRESS](PROGRESS.md#task-log). Memory adds
[exact-ID loader resolution](memory/resource-id-loader-resolution.md): existing
availability names/scans cannot identify a chosen row's exact model file.
[MCP discovery runtime consumers](memory/mcp-discovery-runtime-consumers.md) applies
to the next authorized extension and retained client expectations.
