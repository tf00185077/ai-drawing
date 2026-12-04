# p2-15 · Series 2, sentence 2

**NOT RUN — predecessor INVALID.** [AID-287](/AID/issues/AID-287) preserves
the exact authorized sentence **畫 涼宮春日的憂鬱的涼宮春日。** without
selecting resources or submitting generation. [Structured evidence](run-2.json).
Series 2 has **zero successful runs**; completion of this bounded card is not PASS.

## Predecessor gate and delivered evidence

[AID-286](/AID/issues/AID-286), candidate
`1808ec7c4ba0b2f6ea192821c3235221499e8057`, delivered
[sentence 1 INVALID](run-1.md). This session recovered both actual attachments,
verified their full byte counts/SHA-256, and matched all three report-bundle files
to committed bytes. It independently compared all **15** predecessor requests
and complete SDK responses against the retained wire, including the text and
structured envelopes. All **16** initialization/discovery records remain retained.

- Checkpoint resource **92**, Civitai model/version/file **1214846/1716055/1617984**,
  job `dl_e31dc9abe74d4f808c007e0d0e3e8a96`: **FAILED**, `civitai_redirect_blocked`,
  **0 / 6,938,040,682 bytes**, no verified body, unavailable and not installed.
- Louise LoRA resource **93**, **1365147/1542308/1443600**,
  job `dl_14b8990b1a4a495db39b50914a7e7d52`: completed **228,474,988 bytes**,
  `download_verified`, SHA-256 verified, `resume_used=false`.
- The full checkpoint wait envelope has `ok=false` although SDK `isError=false`.
  Its resource detail confirms failure; the completed LoRA alone cannot satisfy
  the required pair of new complete downloads. Predecessor wire contains **no
  generation request**. No image exists for this restart.

The predecessor [raw archive](/api/attachments/85e2c583-e8ec-46e1-85f7-ffb562d6ec2f/content)
is **495,269 bytes**, SHA-256
`333f2e0bfaee77645bfee471a841ed74ac1ac3d57f43716d53fe18830e5c9f17`.
Its [report bundle](/api/attachments/293dae64-980a-472a-bf9c-0b1b51b14cb1/content)
is **14,056 bytes**, SHA-256
`015a2557bbab1d07f0307d4fd54a3dc0615de1d5ff416d52f57e5670b2805b62`.
Both are also preserved as attributed imports in this card's audit attachment.
No new root cause or fresh service observation is claimed from imported evidence.

## Fresh session, source and timing

- Native issue `5da77e3f-d063-4d47-808a-693ccda6641c`; run
  `b513a1eb-8dd5-48dd-8e50-31671472e85d`; injected session/thread
  `01a240c8-e2a2-7a51-bdb4-11cd87f9ce08`. These differ from all three series-1
  sentence executions and series-2 sentence 1; no prior session resumed.
- Canonical `main`, actual HEAD before and after read-only verification
  **`1808ec7c4ba0b2f6ea192821c3235221499e8057`**. Published series baseline remains
  `48f64457b75ed0b21ac9a98d172ded09b1c44d2b`. Executable diff outside `docs/**`
  against accepted product `5f2d9efbc6e21f0e26f7b09096339ba8675996c8` is empty.
  Existing `auto_draw.db.download-owner.lock` remains preserved; no worktree or push.
- First recorded identity/audit capture **2026-12-04T11:21:42.697831+00:00**;
  predecessor wire verification **11:23:17.398695+00:00**; read-only verification
  ended **11:24:55.311295+00:00** UTC. Required instruction/repository reads began
  before that capture; no earlier exact timestamp is inferred. **No counted
  generation boundary was entered**: its start/end are null. Evidence writing,
  commit and control-plane delivery follow these checks.
- Current running-source identity was not checked or certified. No health,
  Backend OpenAPI, ComfyUI, Civitai, database or Gallery call occurred here.
  Outside any counted boundary, access was limited to required repository/docs,
  Paperclip issue/thread/attachment reads and local hash/wire/source comparisons.

## Client, calls and absent generation evidence

Recovered the exact reviewed client ZIP from attachment
`bb614124-1d32-43e6-8c2b-aed7680ca884` into this run's own scratch:
**9,398 bytes**, SHA-256
`2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`.
All five `SHA256SUMS` entries match, including `client.py`
`a617b4a9aac70e18c0f34eca35311ae76e0d54b4558b6a417e89af9f61dcfdc3`
and `wire_tap.py`
`431b7fb61ed9cabd50f36066d58f9988c4d1648e88ce7f0cb391d1be6535da5b`.
The client and fixtures were neither executed nor changed; historical
`original-intended.json` remained unsent. Current discovery is unnecessary because
the predecessor gate forbids proceeding.

This card has **0 MCP initializations, 0 discoveries, 0 tool calls, 0 acquisitions
and 0 generation submissions**. No sentence-2 or sentence-3 resource was selected.
Prompt, template/family, effective settings, resource binding, compiled graph,
both LoRA loaders and applied triggers are unavailable because execution did not
occur. Generation job/image/artifact/Gallery IDs, canonical media locators and
PNG bytes/dimensions/hash are null. Historical image 4470/artifact 3885 is excluded.
There was no retry, workaround, intervention, client/product fix or service restart.

## Delivery and disposition

This card's [NOT RUN audit](/api/attachments/b127caba-0e1a-446b-a560-d41ec3ea10ac/content),
work product `b93997d8-d071-4855-a561-e94cab815fef`: **441,407 bytes**, SHA-256
`0e0fc61ec933cf7569e943162bc322d628409469e250ab3d3789aedb8cd1062e`.
Upload read-back matches exact local bytes. It contains this session's issue/thread,
source/session/hash/gate checks and full relevant envelopes, plus the unchanged
client and attributed predecessor archives. Imported MCP records are not current
calls. Secret-value audit found no injected secret value in the new records/client
sources. Raw files remain outside Git. **No original PNG exists to attach.**

| Original item | Check / level | Result and boundary |
|---|---|---|
| D1: three consecutive zero-fix runs with provenance | manual / P1 | **NOT MET**; sentence 2 NOT RUN after invalid sentence 1. Retained real predecessor envelopes checked here; no new real flow or mocks. |
| D2: CTY saw three images | owner-demo / P1 | **PENDING**; no series-2 image, owner receipt or aesthetic judgment. |

Offline tests, full suites and build were **not run**, as directed. No new tests
or product changes, no new-suite/no-new-failures claim. Only these sentence-2
reports and the combined Coding manifest change; original series-1 and sentence-1
files remain unchanged. Exact local candidate/report attachment locators are on
this producing card; Coding does not push.

Counts carry forward unchanged from sentence 1: original **1 rejection / 1 abort**,
sentence 1 added **1 abort**, observed totals **1 rejection / 2 aborts / 0 product
fix attempts / 0 failed blocker fixes**. Client correction attempt 1 remains
**PASSED**. This NOT RUN card adds no abort, rejection or fix.

Existing [AID-288](/AID/issues/AID-288) must read this outcome and deliver **NOT RUN**
without selection/generation/suites. Existing [QA AID-289](/AID/issues/AID-289)
then independently reviews; [Producer AID-283](/AID/issues/AID-283) owns disposition
and any separate bounded correction/review/full restart. No new start vote,
parent-card write, Hermes delivery, notification repair or replacement generation.
