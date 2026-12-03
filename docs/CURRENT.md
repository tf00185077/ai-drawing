# Current

2026-12-03 · `main` · Phase 0 and Phase 1 done · **Phase 2 active: p2-05 accepted;
p2-06 registered resource reads/reuse cleared for implementation** ([roadmap](roadmap/ROADMAP.md)).

[Producer AID-217](/AID/issues/AID-217) read [Coding AID-236](/AID/issues/AID-236)
and independent [QA AID-237](/AID/issues/AID-237) review 2 **PASS** on exact
candidate `3156d87bc8a0b7c14765d4c25ecff4bc0b217d4d`.
Exact source/report/REGISTRY is published at
`b45b2d6b0bd3628a1a0554beb2137e04ade6be29`
([acceptance](tasks/p2-05-civitai-discovery/acceptance.md)). F1's retained SDK
discovery expectation is fixed without weaker guards. **1 rejected delivery
retained**; original task/CLEAR and first report remain. Adopt ordinary continuation
to the bounded [p2-06 spec](tasks/p2-06-mcp-resource-records/task.md).
[Independent QA AID-238](/AID/issues/AID-238) returned actual **CLEAR** on fixed
`95b3e7215ec1b837171ca90a79f853476a669fb0`. Producer read the complete
[kickoff report](tasks/p2-06-mcp-resource-records/kickoff-review.md), integrated
unchanged at `6e4ec56014a06da8cd117bd5021aeed3feff06e8`.
[Coding AID-239](/AID/issues/AID-239#document-plan) owns implementation after this
linkage publication; [independent QA AID-240](/AID/issues/AID-240#document-plan)
follows its native prerequisite and pins the actual final full candidate SHA.
Complete initial plans read back exact. Producer waits on delivery QA through its
native blocker and reads the actual verdict before acceptance/correction.
Adopt the thin Backend read adapter, explicit existing acquire/wait reuse and
coherent 33-to-34 runtime consumers. No routine owner vote or p2-06 acceptance.

Use canonical `tim-paperclip/projects/ai-drawing` on main under the
[Git-main source contract](requests/2026-12-03-git-main-round-continuation.md).
Existing identities/refs/WIP are preserved; no historical checkout/session restore
or new linked worktree. Product changes publish only after exact independent QA
and Producer acceptance. Management source/proposal lineage remains in that request.

## Goals at a glance

| Goal | Built | Verified in a real run | Biggest gap |
|---|---|---|---|
| 1. MCP for agents | Mostly | p1-05: three Mac flows with zero manual fixes | Client call limit unverified; 50 s fallback |
| 2. One-sentence image flow | Partly | p2-00 hand run; 20 manual interventions | Record/reuse/local identification, workflow/defaults, total budget and removals |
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
  Registered resource catalog reads/reuse and generation defaults remain open.

## Verification

p2-06 kickoff on fixed `95b3e721`: **63 existing-contract passes** plus **1 private
existing-composition pass**, real routes/SQLite/local bytes and synthetic provider
metadata, no provider model body. These check existing interfaces, not the absent
new tool. Producer verified exact report/source/docs/native handoff/publication;
no new full suites/REGISTRY or product-runtime proof for kickoff.

Latest independent macOS correction QA on exact p2-05 `3156d87b`: affected
smoke/interruption/catalog/discovery **111 passed / 0 skipped**; one active
REGISTRY invocation **991 passed / 1 inherited skip**. REGISTRY is **60 active /
40 superseded**. Counts overlap. Restoring only the old count fails the retained
SDK selector before any call; exact corrected bytes then pass. No tests weakened.

Earlier full qualification remains attributed to rejected `d50fc13a`: Backend
2440/124; MCP 658/4/20 failed; frontend 226/1/build pass. No repeated full suites or
reattribution to corrected main ([review](tasks/p2-05-civitai-discovery/review.md)).
Retained synthetic Gallery PNG and POSIX interruption checks pass. Running product
service: not deployed/probed. Real generation: none. Live provider/model/Gallery
retrieval: none. Windows: not run. Producer checks source/docs/native/publication,
without repeating product suites.

## Next work

1. [p2-06 registered resource reads/reuse](tasks/p2-06-mcp-resource-records/task.md):
   [Coding AID-239](/AID/issues/AID-239) implements the actual cleared task;
   [QA AID-240](/AID/issues/AID-240) reviews its real final candidate after the
   native prerequisite. One read intent uses existing Backend rows; generation
   availability stays distinct. Explicit acquire/wait verifies local reuse.
   Completion alone is not PASS; Producer owns acceptance/correction.
2. Unknown-local hash identification; workflow selection and trigger/recommended-
   parameter defaults with explicit overrides/provenance.
3. Aggregate download budget/reservations against accepted durable jobs; coherent
   replacement/removal of old Civitai tools/services. The observed floor is not a
   total budget. These remain required before qualification.
4. Three different real one-sentence checkpoint+LoRA flows with zero manual fixes;
   at least one fresh checkpoint+LoRA download, actual returned image/Gallery trace
   and CTY's separate artistic judgment. Phase 2 remains open.

Follow [verification scope](decisions/verification-scope.md): typed public metadata,
held secrets only, capped evidence, Git source identity, one final-candidate full
qualification, bounded corrections and no packaging loops. p2-06 has **0**, p2-05 **1** rejected
delivery; p2-04 **0**; p2-02a **1**; historical p2-02/p2-03 **9/2**. At three rejections of one
task, stop and ask CTY before another correction. ROADMAP Thresholds are unchanged.
The owner-library review-skill edit remains a proposal.

## Team

Producer, Coding and QA are active; other specialists stay paused. Producer owns
in-boundary sequencing under the [owner continuation](requests/2026-11-27-fresh-producer-continuation.md).
Task history: [PROGRESS](PROGRESS.md#task-log). Memory reviewed; no new topic.
[MCP discovery runtime consumers](memory/mcp-discovery-runtime-consumers.md) applies
to the next authorized extension and retained client expectations.
