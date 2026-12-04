# p2-15 · Series 2 Coding manifest

**INVALID after sentence 1; sentence 2 NOT RUN; zero successful runs.** Bounded
deliveries on [AID-286](/AID/issues/AID-286) and [AID-287](/AID/issues/AID-287)
are complete with adverse outcomes.
[run-1.md](run-1.md) and [run-1.json](run-1.json) contain exact identities,
boundaries, source checks, all calls, public resource metadata and attachment handles.
[run-2.md](run-2.md) and [run-2.json](run-2.json) independently verify the actual
predecessor attachments and preserve sentence 2's fresh-session NOT RUN outcome.

| Original Done when | Check | Level | Evidence | Real boundary / mocks | Result |
|---|---|---|---|---|---|
| D1: three consecutive runs, zero manual fixes, complete per-run provenance | manual | P1 | [Sentence 1](run-1.md), [sentence 2](run-2.md) and attached raw evidence | Sentence 1: registered MCP → real Civitai and persisted Backend resources; sentence 2: independent retained wire/envelope verification only; no mocks | NOT MET; checkpoint download failed before body, new LoRA completed; sentence 2 NOT RUN; 0 generation requests |
| D2: CTY saw all three images | owner-demo | P1 | [Sentence 1 unavailable-image result](run-1.json) | No current image, owner receipt or aesthetics evidence | PENDING |

Sentence-1 source before/after counted boundary is published `48f64457b75ed0b21ac9a98d172ded09b1c44d2b`;
executable inputs outside docs equal accepted `5f2d9efbc6e21f0e26f7b09096339ba8675996c8`.
Sentence-2 actual start/end-read-only HEAD is `1808ec7c4ba0b2f6ea192821c3235221499e8057`,
with the same executable equality and no counted boundary. Its handoff adds only
`run-2.md/json` and updates this manifest; exact local candidate SHA is on AID-287.
Coding does not push.

Verification: every one of 15 tool request/response pairs matched its full retained
wire; 16 initializations/discoveries retained; all returned the same 33 tools.
Client hashes unchanged. Checkpoint resource 92/job `dl_e31dc9abe74d4f808c007e0d0e3e8a96`
failed with `civitai_redirect_blocked` at 0 bytes; LoRA 93/job
`dl_14b8990b1a4a495db39b50914a7e7d52` completed 228,474,988 verified bytes.
No generation/image/artifact/PNG exists for this attempt.

Sentence 2 independently recovered both sentence-1 archives, matched their hashes
and committed reports, and compared all 15 full request/response pairs with the
wire. Exact reviewed client recovered and all five entry hashes verified without
execution. Fresh run `b513a1eb-8dd5-48dd-8e50-31671472e85d`, session/thread
`01a240c8-e2a2-7a51-bdb4-11cd87f9ce08`; no current MCP call, resource selection,
generation or live-source certification. Its
[audit attachment](/api/attachments/b127caba-0e1a-446b-a560-d41ec3ea10ac/content)
is 441,407 bytes, SHA-256 `0e0fc61ec933cf7569e943162bc322d628409469e250ab3d3789aedb8cd1062e`;
upload read-back verified. No PNG exists. Exact timing and null provenance fields
are explicit in run-2.json.

Tests/build: not run, as this bounded card requires. No new tests, product fixes,
workflow/dependency edits, direct provider calls, service changes or workarounds.
No new-suite or no-new-failures claim is made; the known prior baseline remains.
Deviation from the intended execution: required checkpoint download blocked the
flow before any generation request was authored. No alternate model or repair was
attempted. Exact blocked destination/root cause is not exposed by the MCP envelope.
Sentence 2 follows the specified invalid-predecessor rule rather than attempting
the intended two-LoRA flow. No unrelated test repair or later-phase work.

Carried task counts: 1 rejection, 1 prior abort, 0 product fix attempts / 0 failed
blocker fixes; client correction attempt 1 PASSED. This failed execution adds
1 abort: observed totals 1 rejection / 2 aborts / 0 fixes / 0 failed blocker fixes.
Existing series-1 files remain immutable and do not count toward this restart.
Sentence 2 adds no abort, rejection or fix; all totals above remain unchanged.

[AID-287](/AID/issues/AID-287) has recorded NOT RUN.
[AID-288](/AID/issues/AID-288) must follow that actual outcome and record NOT RUN,
with no later selections/generations or final suites/build.
[QA AID-289](/AID/issues/AID-289) and existing [Producer AID-283](/AID/issues/AID-283)
own independent review and disposition. Producer owns any separate correction
path and future restart. No CTY kickoff/start vote or notification repair needed.
