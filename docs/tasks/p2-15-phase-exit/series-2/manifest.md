# p2-15 · Series 2 Coding manifest

**INVALID after sentence 1; zero successful runs.** Bounded delivery on
[AID-286](/AID/issues/AID-286) is complete with an adverse result.
[run-1.md](run-1.md) and [run-1.json](run-1.json) contain exact identities,
boundaries, source checks, all calls, public resource metadata and attachment handles.

| Original Done when | Check | Level | Evidence | Real boundary / mocks | Result |
|---|---|---|---|---|---|
| D1: three consecutive runs, zero manual fixes, complete per-run provenance | manual | P1 | [Sentence 1](run-1.md) and its attached raw input/wire/SDK/inventory/download records | Registered MCP → real Civitai and persisted Backend resources; no mocks; generation never reached | NOT MET; checkpoint download failed before body, new LoRA completed; 0 generation requests |
| D2: CTY saw all three images | owner-demo | P1 | [Sentence 1 unavailable-image result](run-1.json) | No current image, owner receipt or aesthetics evidence | PENDING |

Source before/after counted boundary is published `48f64457b75ed0b21ac9a98d172ded09b1c44d2b`;
executable inputs outside docs equal accepted `5f2d9efbc6e21f0e26f7b09096339ba8675996c8`.
This handoff changes only these three series-2 evidence documents; exact local
candidate SHA is on the producing card. Coding does not push.

Verification: every one of 15 tool request/response pairs matched its full retained
wire; 16 initializations/discoveries retained; all returned the same 33 tools.
Client hashes unchanged. Checkpoint resource 92/job `dl_e31dc9abe74d4f808c007e0d0e3e8a96`
failed with `civitai_redirect_blocked` at 0 bytes; LoRA 93/job
`dl_14b8990b1a4a495db39b50914a7e7d52` completed 228,474,988 verified bytes.
No generation/image/artifact/PNG exists for this attempt.

Tests/build: not run, as this bounded card requires. No new tests, product fixes,
workflow/dependency edits, direct provider calls, service changes or workarounds.
No new-suite or no-new-failures claim is made; the known prior baseline remains.
Deviation from the intended execution: required checkpoint download blocked the
flow before any generation request was authored. No alternate model or repair was
attempted. Exact blocked destination/root cause is not exposed by the MCP envelope.

Carried task counts: 1 rejection, 1 prior abort, 0 product fix attempts / 0 failed
blocker fixes; client correction attempt 1 PASSED. This failed execution adds
1 abort: observed totals 1 rejection / 2 aborts / 0 fixes / 0 failed blocker fixes.
Existing series-1 files remain immutable and do not count toward this restart.

[AID-287](/AID/issues/AID-287) and [AID-288](/AID/issues/AID-288) must record actual
NOT RUN outcomes, with no later selections/generations or final suites/build.
[QA AID-289](/AID/issues/AID-289) and existing [Producer AID-283](/AID/issues/AID-283)
own independent review and disposition. Producer owns any separate correction
path and future restart. No CTY kickoff/start vote or notification repair needed.
