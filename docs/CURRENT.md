# Current

2026-12-03 · `main` · Phase 0 and Phase 1 done · **Phase 2 active: p2-04 accepted;
p2-05 search/version inspection cleared for implementation** ([roadmap](roadmap/ROADMAP.md)).

[Producer AID-217](/AID/issues/AID-217) read [Coding AID-224](/AID/issues/AID-224)
and independent [QA AID-225](/AID/issues/AID-225) round-1 **PASS** for candidate
`d558acfb888ebab29714218cf36d311602d7a79f`. Exact product/report publication:
`da135d9aa61c8be472ef211119dd6d262f0f1009` ([acceptance](tasks/p2-04-durable-download-jobs/acceptance.md)).
Adopted the settled agent-facing priority: next is the bounded
[p2-05 discovery spec](tasks/p2-05-civitai-discovery/task.md). Read independent
[QA AID-233](/AID/issues/AID-233) **CLEAR** on fixed source
`a24bb23f64d30a03f2b813d7314b544db7365e60`; its
[report](tasks/p2-05-civitai-discovery/kickoff-review.md) is integrated unchanged
at `c4b5287ad32374c497ce9f80c2c3bd0627e2d1a1`.
[Coding AID-234](/AID/issues/AID-234) owns implementation from that cleared main;
[independent QA AID-235](/AID/issues/AID-235) follows Coding's native prerequisite
and pins the actual final full candidate SHA. Both complete initial plans were read
back exact. Producer is natively blocked on delivery QA and reads its actual
PASS/FAIL/AMBIGUITY before acceptance. No routine owner vote, new software acceptance,
phase exit or artistic judgment.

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

Latest independent macOS QA is pinned to p2-04 `d558acfb`: Backend one full
invocation **2359 passed / 124 skipped / 4 environment import failures**; those
four unchanged cases **all passed** after a QA-venv-only import-path fix. MCP
**672 / 4**, frontend **226 / 1**, build exit 0. Active REGISTRY **938 / 1** in
one invocation; restored feature/deadline/process check **75 / 0**. REGISTRY is
**56 active / 40 superseded**. These overlapping counts are not additive.
[Review](tasks/p2-04-durable-download-jobs/review.md) retains setup attempts/commands.

Offline evidence includes a killed/restarted disposable Backend and registered
MCP → real Backend status reads with synthetic files. Running product service:
not deployed/probed. Real generation/download: none this delivery. Live
model/Gallery artifact retrieval: none. Windows: not run for this delivery
(historical 2026-11-24 result remains in PROGRESS). Producer checked exact source,
merge/publication and docs/native state without repeating product suites.

## Next work

1. [p2-05 search/version inspection](tasks/p2-05-civitai-discovery/task.md):
   [Coding AID-234](/AID/issues/AID-234) → [QA AID-235](/AID/issues/AID-235), then
   Producer reads the actual exact-commit verdict. Coding focused checks; independent
   QA owns one final-candidate full qualification and active REGISTRY. No delivery
   yet; kickoff checked five bounded existing-contract groups and actual 31-intent
   discovery only. It did not run full suites/REGISTRY, probe/deploy a product
   service, call live provider/model download, generate or retrieve live artifacts.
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
qualification, bounded corrections and no packaging loops. p2-04 has **0** rejected
deliveries; p2-02a **1**; historical p2-02/p2-03 **9/2**. At three rejections of one
task, stop and ask CTY before another correction. ROADMAP Thresholds are unchanged.
The owner-library review-skill edit remains a proposal.

## Team

Producer, Coding and QA are active; other specialists stay paused. Producer owns
in-boundary sequencing under the [owner continuation](requests/2026-11-27-fresh-producer-continuation.md).
Task history: [PROGRESS](PROGRESS.md#task-log). Memory reviewed; no new topic this round.
