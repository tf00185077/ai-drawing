# p2-05 independent kickoff review

Verdict: **CLEAR**
Reviewed source: **`a24bb23f64d30a03f2b813d7314b544db7365e60`**
Date: 2026-12-03 · QA-owned [AID-233](/AID/issues/AID-233)
Coordination: [Producer AID-217](/AID/issues/AID-217)

## Owner reading and alignment

My reading: continue the approved Phase 2 flow from Git-traceable current main.
An agent must discover checkpoint/LoRA candidates, inspect an exact version and
carry its identity into acquisition without a manual provider bridge. Preserve
safe defaults, truthful incomplete metadata, Backend ownership and the current
stack. Routine bounded choices are delegated; phase exit and aesthetics remain
separate. The third rejected delivery of one task requires CTY before correction.
This reading was recorded before opening the repository task file; the wake had
already supplied the complete inline task, so this was not a blind specification read.

Compared the complete fixed task with both attributed owner continuations, the
verification reassessment, settled verification decision and active ROADMAP.
CTY's quoted words, inherited project rules and Hermes's installation/source
reports retain separate attribution. No originating Discord message ID was
supplied. Management lineage is recorded authority, not independently reapplied
or newly certified by this kickoff. The owner-library skill edit remains a proposal.

Difference: **none material**. Search/inspect is the settled next agent-facing
increment. Keeping the 31 existing intents while adding two read intents is a
bounded staging choice; removal, resource reuse/hash identification, aggregate
budget, workflow/defaults and three real flows remain required later in Phase 2.
There is no routine owner-start approval to request here.

Read the actual p2-04 [acceptance](../p2-04-durable-download-jobs/acceptance.md)
and [round-1 PASS](../p2-04-durable-download-jobs/review.md), not just its native
prerequisite: reviewed `d558acfb888ebab29714218cf36d311602d7a79f`, exact integration
`da135d9aa61c8be472ef211119dd6d262f0f1009`. Also read p2-02a acceptance,
First-check intake, resource/MCP topics, project memory and team/skill bindings.
Those accepted source results do not establish deployment or Phase 2 exit.

## Contract assessment

| Item | Kickoff assessment |
|---|---|
| D1 / P1 | Text/type/base selectors and cursor pagination are documented. One filtered page, nullable absent ratings, separate model/version metrics and unknown safety requiring inspection form a usable bounded search contract. |
| D2 / P1 | Explicit version identity, reconstructed source URL, shared allowlist/mapping/size parser and unknown diagnostics fit retained acquisition. Published creator recommendations remain distinct from example-image settings. Unsupported families remain unsupported. |
| D3 / P1 | One metadata operation can share the existing 20-second deadline across version/model enrichment. Fixed errors and actual held-key/received-locator/auth protections fit the settled threat model; no free-text credential recognizer is required. |
| D4 / P2 | Catalog-driven registration permits the two additions without replacing existing contracts. Provider metadata GETs require no job/resource/file mutation or model-body request. Delivery must verify that boundary through registered tools and real Backend routes. |

No demonstrated provider-contract conflict makes the stated safe path unusable.
The default provider flag is supplemented by explicit parent maturity and exact
version checks. Aggregate mature bits alone cannot decide a version's safety.
Missing/zero/malformed masks remain unknown; opt-in never admits blocked content
or bypasses moderation. These are conservative project rules, not a claim that
the provider's image-feed visibility algorithm certifies model safety.

Primary documentation independently read on 2026-12-03:

- [Models](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/models.md),
  List models parameters/response/notes: text uses cursor pagination;
  `metadata.nextCursor` is available without following `nextPage`. Current
  examples expose download/thumb metrics, not a guaranteed numeric rating.
- [Model versions](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/model-versions.md),
  Get a model version response/notes: exact IDs, version mask, public files,
  triggers, availability and moderation are exposed. Parent-model enrichment
  can supply license fields; absent recommendations stay unknown.
- [NSFW flags](https://github.com/civitai/civitai/blob/main/docs/features/nsfw-filtering.md),
  enum and mask limitations: PG/PG13 are 1/2, mature bits are 4/8/16,
  Blocked is 32, and zero is unrated. The document also warns that masks alone
  do not represent all provider restrictions.

These are mutable upstream documentation reads, not live provider qualification.

## Actual inspection and checks

Inspected `civitai_provider.py` credential loading, request/redirect channels,
logging filters and overall deadline; `resource_records.py`,
`resource_public_metadata.py`, `schemas/resources.py` and
`civitai_download_policy.py` for public shapes, recommendations, mapping and sizes.
Inspected acquire resolver/locator parsing, `/api/civitai` router inclusion,
MCP adapters, `server.py` registration, catalog and retained catalog assertions.
No p2-05 manifest or implementation exists at this reviewed source.

Run-owned helpers stayed outside Git. Commands used the existing environments:

```bash
S="$PAPERCLIP_RUN_SCRATCH_DIR"
TMPDIR="$S" AI_DRAWING_TEST_ROOT="$S/kickoff-state" PYTHONDONTWRITEBYTECODE=1 \
  backend/.venv/bin/python -I -S -B tools/offline_pytest.py --script "$S/kickoff_checks.py"
TMPDIR="$S" AI_DRAWING_TEST_ROOT="$S/registration-recheck-state" PYTHONDONTWRITEBYTECODE=1 \
  mcp-server/.venv/bin/python -I -S -B tools/offline_pytest.py --script "$S/registration_check.py"
```

Both final commands exited **0**. Five existing-contract assertion groups passed:
canonical model/version URL through the retained resolver using two synthetic
metadata GETs; supported/unsupported family mapping; strict sizes and unknown
recommendations/license fields; synthetic held key/received signed query/auth
filtering; and 31 baseline catalog entries. Actual FastMCP discovery separately
returned those same 31 names/risks. Neither check connected to SQLite or imported
`app.main`; network access was denied by the offline runner.

First registration attempt stopped when SDK dotenv loading reached the repository
`.env`; the guard denied the read. Changing only the helper's CWD to empty scratch
made the recheck pass. Optional macOS platform-file probes were also denied and
handled by dependencies. No production configuration or dependency was changed.
The accepted strict size parser can reject fractional-byte `sizeKB` conversions;
discovery must keep that unknown rather than round or imply downloadability.

Shared-main checks: initial checkout clean at the reviewed SHA; Producer's later
`a75d4881c31a2af39c7e0e12b4046a6b1a1ad6ed` changes only CURRENT/PROGRESS/INDEX.
`git diff --exit-code <reviewed-sha> <that-sha> -- backend mcp-server
docs/tasks/p2-05-civitai-discovery/task.md docs/requests docs/decisions
docs/roadmap/ROADMAP.md` exited **0**. Linkage edits are preserved.

## Limits and handoff

Ambiguities requiring Producer redesign: **none**. Exact schema field names and
finite collection bounds remain Coding's documented implementation choices under
the stated allowlist. Existing total-31 assertions need to reflect the authorized
two additions while preserving all prior names/risks; this is not contract removal.

Offline: only the bounded existing-contract checks above, no full suites,
REGISTRY invocation or delivery fault injection. Running product service: not
probed/deployed. Live provider API/model download: not run. Real generation and
live model/Gallery artifact retrieval: not run. No new tool behavior is accepted.
Producer reads/integrates this unchanged report, then owns separate Coding and
exact-commit delivery QA handoffs on this actual CLEAR. p2-05 retains **0** rejected
deliveries; p2-04 **0**, p2-02a **1**, historical p2-02/p2-03 **9/2**. Counts and
the unchanged three-rejection stop gate persist across cards and runs.
