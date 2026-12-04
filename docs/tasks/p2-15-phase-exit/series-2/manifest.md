# p2-15 · Series 2 Coding manifest

**INVALID; zero successful runs.** Sentence 1 aborted before generation;
sentences 2 and 3 are **NOT RUN** under the approved predecessor rule. All three
bounded Coding deliveries are complete with adverse outcomes. Independent
[QA AID-289](/AID/issues/AID-289) owns verdict; existing
[Producer AID-283](/AID/issues/AID-283) owns disposition/publication and any
separate bounded correction/review/full restart. Completion is not PASS.

| Original Done when | Check / level | Evidence and real boundary | Actual result |
|---|---|---|---|
| D1: three consecutive zero-fix runs with full per-run provenance | manual / P1 | [Run 1](run-1.md), [run 2](run-2.md), [run 3](run-3.md); real registered MCP/Civitai download and persisted resource results in run 1; independent retained archive/wire checks in runs 2–3; no mocks | **NOT MET**; 0 generation submissions, 0 completed images |
| D2: CTY saw all three images | owner-demo / P1 | No series-2 PNG or owner receipt exists | **PENDING**; aesthetics reserved for CTY |

## Producing identities and sources

All sessions/threads are distinct from one another and the three series-1
sentence sessions. Native injected identities and exact source/boundary records:

| Sentence / producing card | Native run | Session = thread | Actual before/after source |
|---|---|---|---|
| 1 · [AID-286](/AID/issues/AID-286) · 畫零之使魔的路易斯。 | `d252bcbd-5542-4a34-95bd-30e1c2044787` | `01a240be-ba32-7c21-80d5-baa03584c82f` | `48f64457b75ed0b21ac9a98d172ded09b1c44d2b` counted |
| 2 · [AID-287](/AID/issues/AID-287) · 畫 涼宮春日的憂鬱的涼宮春日。 | `b513a1eb-8dd5-48dd-8e50-31671472e85d` | `01a240c8-e2a2-7a51-bdb4-11cd87f9ce08` | `1808ec7c4ba0b2f6ea192821c3235221499e8057` read-only |
| 3 · [AID-288](/AID/issues/AID-288) · 畫LOVELIVE的穗乃果。 | `c1d18545-1c97-4dab-b4a7-dfd5513d9889` | `01a240cf-caef-79b1-b608-e05907db094f` | `897a5023480ce953ce239278be3bf902d0f76de5` read-only |

All dates below are **2026-12-04 UTC**. Run 1 preflight began 11:10:28.275758;
counted boundary **11:12:05.167613–11:14:33.405876**, verification ended
11:15:35.605792. Run 2 audit capture **11:21:42.697831**, predecessor check
11:23:17.398695, read-only end **11:24:55.311295**. Run 3 audit capture
**11:29:10.581729**, predecessor check 11:31:09.365058, read-only end
**11:31:36.573796**. Runs 2–3 have null counted boundaries; instruction reads
preceded their first exact captures. Evidence writing/commits/delivery follow.

Canonical `main`, no worktrees. Published series baseline is `48f64457` above.
All listed refs and the current working product equal accepted
**`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`** outside `docs/**`.
Run 1's retained launch/contract evidence identifies accepted source and durable
download/resource behavior; no current generation round trip exists. Runs 2–3
make no fresh live-source certification. Candidate reports: run 1 `1808ec7c`,
run 2 `897a5023`; run 3 exact local candidate SHA is on its producing card and
committed-report attachment. Coding does not push.

## Calls, resources and absent media

Run 1 retained **16** initializations/discoveries of **33** registered tools:
one discovery-only invocation, four preflight calls (`health`, `list_resources`,
`resource_records`, historical `gallery_get(artifact_id=3885)` metadata only),
then **11** counted calls: search, inspect, search, inspect, inspect, two acquires,
two waits, two resource-detail reads. All **15** complete request/response pairs
were independently matched to full wire in both later cards. Exact arguments,
UTC call boundaries, inventory/newness, public metadata/hashes/licenses and
selected trigger sets are in [run-1.json](run-1.json) and its raw attachment.

| Run-1 resource | Provider model / version / file | Download job | Actual outcome |
|---|---|---|---|
| Checkpoint **92**, ILGEHENNA_V40 | `1214846 / 1716055 / 1617984` | `dl_e31dc9abe74d4f808c007e0d0e3e8a96` | **FAILED**, `civitai_redirect_blocked`, **0 / 6,938,040,682 bytes**; not installed/available/verified |
| Louise LoRA **93** | `1365147 / 1542308 / 1443600` | `dl_14b8990b1a4a495db39b50914a7e7d52` | **COMPLETED**, **228,474,988 bytes**, `download_verified`, `resume_used=false`, SHA-256 verified |

Both resources were absent from pre-series registry/file/hash evidence; only the
LoRA completed a new full-body download. Checkpoint published SHA-256
`10a207c7cc89cd354a544044c13f7f0b218c75609623ff54534a24c75c1b9af2` has no
verified body. LoRA actual SHA-256
`bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`.
Both inspected bases map **Illustrious → sdxl**, with safe-default search,
personal/non-commercial use and complete public license fields retained.
The failed checkpoint was followed on the acknowledged same ID; full `ok=false`
envelope establishes failure despite SDK `isError=false`. No exact blocked
destination/root cause beyond that stable code is established.

**Runs 2–3: zero MCP initializations/discoveries/tools, resource selections,
acquisitions and generations.** No selected workflow, compiled graph, resource
binding, loader execution, applied triggers or effective generation settings
exist for any series-2 run. No two-LoRA or non-SDXL proof was produced. All three
generation/ComfyUI/image/artifact/Gallery IDs, canonical media locators and PNG
bytes/dimensions/hashes are null. **No original series-2 PNG exists to attach or
hand to Hermes.** Historical image 4470/artifact 3885 is excluded.

## Durable original attachments

Both later cards recovered the reviewed client ZIP (9,398 bytes, SHA-256
`2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`) and verified
all five entry hashes. It remained unchanged; runs 2–3 never executed it.
Run 3 recovered all four original predecessor archives below, verified hashes
and matched all six report files to their producing candidate commits.

| Producing card / content | Original attachment | Bytes | SHA-256 |
|---|---|---|---|
| AID-286 raw MCP/source/inventory/download | [Original raw ZIP](/api/attachments/85e2c583-e8ec-46e1-85f7-ffb562d6ec2f/content) | 495,269 | `333f2e0bfaee77645bfee471a841ed74ac1ac3d57f43716d53fe18830e5c9f17` |
| AID-286 committed reports at `1808ec7c` | [Original report ZIP](/api/attachments/293dae64-980a-472a-bf9c-0b1b51b14cb1/content) | 14,056 | `015a2557bbab1d07f0307d4fd54a3dc0615de1d5ff416d52f57e5670b2805b62` |
| AID-287 NOT RUN audit | [Original audit ZIP](/api/attachments/b127caba-0e1a-446b-a560-d41ec3ea10ac/content) | 441,407 | `0e0fc61ec933cf7569e943162bc322d628409469e250ab3d3789aedb8cd1062e` |
| AID-287 committed reports at `897a5023` | [Original report ZIP](/api/attachments/6fa4d564-9152-40b9-822c-df2c73a9a60a/content) | 10,996 | `6438b11cc2555db114103b45e689c104d7fcc2e8c90d9babc3b60c6dc6754ef4` |
| AID-288 NOT RUN audit | [Current audit ZIP](/api/attachments/5034ca75-34ac-4dc9-b670-70b7b9a04bbc/content) | 968,735 | `9cb56bf7c1a566575deeb3ef15a6b6fbe4d4e76b355fd1400645e854ed6fe831` |

Current raw work product `49463877-4f3a-4b4e-a085-bffebbc760a1`; upload read-back
matched exact bytes. It retains attributed predecessor archives, exact client,
source/session checks and current full gate verification. Imported calls never
count as current calls. One scratch verifier identity-key error and corrected
rerun are disclosed in [run-3.md](run-3.md); no product/client fix occurred.
Raw logs/archives remain outside Git; current audit/client secret-value check
found 0 injected-secret matches. Exact committed run-3 reports and candidate/hash
list are attached separately on AID-288 after commit.

## Verification, limits and ownership

Offline tests, current Backend/MCP/frontend suites and frontend build **NOT RUN**
under the invalid-predecessor rule. No suite comparison or no-new-failures claim;
no tests added/edited/recreated and no unrelated baseline repair. No product,
workflow, dependency, mapping, service or host change; no alternate download,
project retry, workaround or replacement generation. Original series-1 and
run-1/run-2 evidence, models/outputs/datasets/Gallery/database, unrelated WIP and
download-owner lock preserved. No current running-service or artifact proof.

Original carried counts stay **1 rejection / 1 abort / 0 product fix attempts /
0 failed blocker fixes**. Series-2 sentence 1 added **1 abort**: observed totals
**1 rejection / 2 aborts / 0 product fixes / 0 failed blocker fixes**. Client
correction attempt 1 remains **PASSED**. Runs 2–3 add no rejection, abort or fix;
independent QA owns any new verdict. No counters reset through cards/folders.

The two checklist items remain open. QA reviews this exact local docs candidate;
Producer owns separate acceptance/disposition/publication, any correction and
future restart, media handoff if images actually exist, actual CTY receipt and
aesthetics. No blanket Phase 2 PASS, owner receipt, parent-card comment, extra
kickoff/start vote, notification repair or later-phase work is claimed.
