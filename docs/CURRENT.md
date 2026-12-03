# Current

2026-12-03 · `main` · Phase 0 and Phase 1 done · **Phase 2 active: p2-04 accepted;
p2-05 first delivery rejected; correction 1 prepared** ([roadmap](roadmap/ROADMAP.md)).

[Producer AID-217](/AID/issues/AID-217) read [Coding AID-224](/AID/issues/AID-224)
and independent [QA AID-225](/AID/issues/AID-225) round-1 **PASS** for candidate
`d558acfb888ebab29714218cf36d311602d7a79f`. Exact product/report publication:
`da135d9aa61c8be472ef211119dd6d262f0f1009` ([acceptance](tasks/p2-04-durable-download-jobs/acceptance.md)).
The [p2-05 task](tasks/p2-05-civitai-discovery/task.md) and actual
[kickoff CLEAR](tasks/p2-05-civitai-discovery/kickoff-review.md) remain unchanged.
Read [QA AID-235](/AID/issues/AID-235) round-1 **FAIL** on actual
[Coding AID-234](/AID/issues/AID-234) candidate
`d50fc13ac686134916b1d56d8e0ad2e162bf0013`, local and unpushed. F1: retained
`mcp_smoke_mac.py` expects 31 tools and rejects authorized discovery's 33 before
the first call. [First report](tasks/p2-05-civitai-discovery/review-round-1.md),
exact QA source `ec2101a31d1913abd3dec75900e5f582a6c3bee9`.
Adopt bounded [correction 1](tasks/p2-05-civitai-discovery/implementation-handoff.md):
[Coding AID-236](/AID/issues/AID-236) → [independent QA AID-237](/AID/issues/AID-237).
Both complete initial plans read back exact; QA follows Coding's native prerequisite
and pins its actual new full candidate SHA. Producer waits on review 2 through a
native blocker. Coding releases after docs-only publication/reconciliation.
No routine owner vote, p2-05 acceptance, phase exit or artistic judgment.

Use canonical `tim-paperclip/projects/ai-drawing` on main under the
[Git-main source contract](requests/2026-12-03-git-main-round-continuation.md).
Existing identities/refs/WIP are preserved; no historical checkout/session restore
or new linked worktree. Product changes publish only after exact independent QA
and Producer acceptance. Management source/proposal lineage remains in that request.

## Goals at a glance

| Goal | Built | Verified in a real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Mostly | p1-05: three Mac flows with zero manual fixes | Client call limit unverified; 50 s fallback |
| 2. One-sentence image flow | Partly | p2-00 hand run; 20 manual interventions | Search/inspect, record/reuse, workflow/defaults, total budget and removals |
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

## Verification

Latest independent macOS QA belongs to **rejected p2-05 `d50fc13a`**: Backend
one full invocation **2440 passed / 124 skipped**; MCP **658 / 4 / 20 failed**;
frontend **226 / 1**, build exit 0. Active REGISTRY **971 / 1 / 20 failed**, the
same F1 smoke/interruption cause. Independent discovery **5 passed**; restored
discovery/catalog **91 passed**. Counts overlap; this is not correction or main
qualification. REGISTRY stays **56 active / 40 superseded**; no new certification.
[Review](tasks/p2-05-civitai-discovery/review.md) retains commands and actual failures.

Correction checks F1, affected smoke/interruption/catalog/discovery and active
guards; no repeated full qualification. Earlier accepted p2-04 evidence remains
[separately attributed](tasks/p2-04-durable-download-jobs/acceptance.md). Running
product service: not deployed/probed. Real generation/download: none. Live
model/Gallery retrieval: none. Windows/live provider: not run. Producer checks
source/docs/native/publication, not repeated product suites.

## Next work

1. [p2-05 correction 1](tasks/p2-05-civitai-discovery/implementation-handoff.md):
   [Coding AID-236](/AID/issues/AID-236) fixes F1 without weakening retained guards;
   [QA AID-237](/AID/issues/AID-237) reviews the actual corrected SHA within bounded
   scope, then Producer handles its actual PASS/FAIL/AMBIGUITY. Failed source stays
   local; remote main receives only coordination/rejection documents until PASS.
2. MCP resource list/reuse and unknown-local hash identification; workflow selection
   and trigger/recommended-parameter defaults with explicit overrides/provenance.
3. Aggregate download budget/reservations against accepted durable jobs; coherent
   replacement/removal of old Civitai tools/services. The observed floor is not a
   total budget. These remain required before qualification.
4. Three different real one-sentence checkpoint+LoRA flows with zero manual fixes;
   at least one fresh checkpoint+LoRA download, actual returned image/Gallery trace
   and CTY's separate artistic judgment. Phase 2 remains open.

Follow [verification scope](decisions/verification-scope.md): typed public metadata,
held secrets only, capped evidence, Git source identity, one final-candidate full
qualification, bounded corrections and no packaging loops. p2-05 has **1** rejected
delivery; p2-04 **0**; p2-02a **1**; historical p2-02/p2-03 **9/2**. At three rejections of one
task, stop and ask CTY before another correction. ROADMAP Thresholds are unchanged.
The owner-library review-skill edit remains a proposal.

## Team

Producer, Coding and QA are active; other specialists stay paused. Producer owns
in-boundary sequencing under the [owner continuation](requests/2026-11-27-fresh-producer-continuation.md).
Task history: [PROGRESS](PROGRESS.md#task-log). Memory captured:
[MCP discovery runtime consumers](memory/mcp-discovery-runtime-consumers.md).
