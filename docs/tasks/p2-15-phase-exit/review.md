# p2-15 independent delivery review · series 1

Verdict: **FAIL — D1 NOT MET / D2 PENDING**
Review round: 1 · 2026-12-04 · [QA AID-282](/AID/issues/AID-282)

| Original Done when | Result | Independently checked evidence |
|---|---|---|
| D1 — three consecutive runs, zero manual fixes | **NOT MET / manual / P1** | Sentence 1 produced one verified zero-fix result. Sentence 2 aborted before submission; sentence 3 was withheld. No two-LoRA result or non-SDXL result exists. |
| D2 — CTY has seen the three images | **PENDING / owner-demo / P1** | Only one series image exists. Retained Hermes outputs report missing `send_message`, with no owner receipt. Retrieval/handoff preparation does not establish that CTY saw it, or all three. |

## Exact reviewed source

Combined evidence/manifest: **`a7212f33d4fe88879ebe7fd1abf95c02dd663641`**,
confirmed by [AID-281's delivery](/AID/issues/AID-281).
Accepted product: **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`**;
published pre-series baseline: **`f64c820c39fc6644d0fbaa0e2b43f117378e6d93`**.

| Sentence/card | Execution source SHA | Delivered evidence SHA |
|---|---|---|
| 1 · [AID-279](/AID/issues/AID-279) | `23df4090fa42c22404e6dcb095a4fe27f22bf11f` | `f29c7b49a7eca9991a5e3b7868702cc7de0c0c41` |
| 2 · [AID-280](/AID/issues/AID-280) | `f29c7b49a7eca9991a5e3b7868702cc7de0c0c41` | `1540ccf97ed5666b6e18558796906d7471dbc932` |
| 3 · [AID-281](/AID/issues/AID-281) | `1540ccf97ed5666b6e18558796906d7471dbc932` | `a7212f33d4fe88879ebe7fd1abf95c02dd663641` |

QA ran `git diff --exit-code <accepted-product> <ref> -- . ':(exclude)docs/**'`
against all six baseline/execution/evidence/HEAD refs: all exit 0. Product,
tests, workflows and dependency inputs are identical. Uploaded run reports/JSON
and each historical manifest match their pinned Git bytes. All **16** producing
attachments match their stored lengths/SHA-256. No moving-directory acceptance.

## D1 — actual outcomes

- **畫零之使魔的路易斯。** Fresh session
  `01a2406d-1e27-7bd3-bb39-20d7847eae9b`, run
  `9262d3f4-8d14-43e5-9f7b-bd24da390fcc`;
  **09:43:08.620714 → 09:46:35.709741 UTC**. Original SDK wire matches all
  **20 total / 16 counted calls**, with exactly one `generate`. The 88-row
  pre-run catalog and 278-file inventory lack checkpoint **89** and LoRA **90**.
  Downloads `dl_d0805aec96bc407695a060dc257ed747` and
  `dl_c004980f925f4607b94e8b04d7f5605f` completed with full
  **6,938,040,736 / 170,537,980 bytes**, `download_verified`, matching provider/
  resource hashes and no resume. Their Civitai version/file pairs are
  **1389133/1291776** and **1347977/1251367**. One normal wait timeout continued
  on the same job; no resubmission. Disclosed preflight/post-result observer
  corrections did not alter the counted product flow.
- **畫 涼宮春日的憂鬱的涼宮春日。** Distinct session
  `01a24078-12bd-7812-b13f-6994ad6253cf`, run
  `907b6f67-52b4-4900-9f40-7a227fa97c03`;
  **09:54:09.944933 → 09:56:53.333516 UTC**. Wire matches all
  **14 total / 11 counted calls**, but contains **zero `generate` requests**;
  server stderr contains no generation POST. The retained terminal-input failure
  caused abort without correction. Precise OS cause is unproved. Selected LoRAs
  **91** and **80** have complete trigger sets **`Haruhi Suzumiya`** and
  **`ArsMJStyle, Watercolor`** in both inspect/resource responses. They have
  **no applied-trigger or compiled-loader evidence**: the request stayed unsent.
  Resource preparation and an intended two-LoRA list cannot satisfy D1.
- **畫LOVELIVE的穗乃果。** Distinct session
  `01a24081-8ed6-7af0-8dca-162a5f2d0126`, run
  `aa7bc69c-e0f3-4866-b640-1831b0654f6a`; counted boundaries null.
  Predecessor-invalid **NOT RUN**; zero project MCP calls or selections.
  No non-SDXL workflow, job or PNG is established.

The exact sentences, order and distinct native identities are retained; only
one sentence reached an image. Finishing execution cards does not meet the exit.

## Independent image/provenance check

The only actual image is job **`9495fee6-bf29-4968-93bd-d240df3f0062`**,
Gallery **image 4470**, canonical **artifact 3885**.
QA decoded the original registered-MCP `gallery_get(include_content=true)`
base64 and compared it byte-for-byte with the [PNG attachment](/api/attachments/858050c5-b27d-4383-9fa5-6304c430e0c4/content):
**972,149 bytes**, **768 × 1024**, SHA-256
**`19a4b86bc416058c133b857bfa2cf0d87b96234f4df5c134e54b7637e4fbb3f1`**.
PNG CRCs/decompressed scanlines and visual decoding passed. Its embedded graph
equals the canonical artifact workflow, rather than relying on the legacy scalar
LoRA field. Job/status/artifact/image locators and revision context agree.

Canonical `resource_binding` selects `default_lora` / `sdxl`, checkpoint **89**
and LoRA **90**. Checkpoint → LoRA model/CLIP → sampler/both text encoders is
connected, strengths **0.8/0.8**. The complete selected trigger set,
**`sysdeep_louise`**, is applied and persisted in the positive prompt.
Recommended parameter maps are empty. Effective settings match the graph:
**768×1024, batch 1, seed 2541501, 24 steps, CFG 6, Euler/normal, denoise 1**.
Resource hashes were checked across retained responses, not freshly rehashed
from multi-GB model files.

[Actual Gallery PNG](http://127.0.0.1:8001/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png);
host path `/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png`.
Sentences 2/3 have no image/artifact/job locators; no historical substitutes count.

## Verification limits, evidence and disposition

QA ran the scratch `qa_audit.py` against pinned Git and original SDK records
(exit 0), source comparisons, attachment hashing and PNG decoding. **No project
MCP calls, generation, product edits, full suites/build or new tests were run.**
Runtime evidence is retained p2-14 launch **PID 3225 / product SHA above**, matching
preflight process/97-operation contract snapshots and sentence-1's persisted
round trip. No fresh loaded-service identity is claimed from checkout or health.

Retained p2-14 raw test logs were downloaded and inspected: full Backend
**658 passed/1 stale tool-count failure**, MCP **333 passed/4 failed/1 skipped**
at **`ec2707ae5045b9ba46239438e57f2f085dc2f904`**. The only later executable-input
changes are two **35 → 33** assertions; each correction passed. Prior independent
QA recorded **298 Backend passes**, **276 MCP passes/3 baseline failures**, and
reproduced those three `resource_register` envelope failures on exact pre-task
`53086e12e8dd503663af677db4743967174374f7`. Frontend **27 passed/build passed**.
Source equality makes that no-new-failures evidence applicable; **there is no
p2-15 final-suite run or all-green full-candidate result**. The D1 rejection is
the missing exit results.

[QA raw audit, original records, exact PNG and retained logs](/api/attachments/e94ca2a8-936a-45f3-bc0a-51f6b0c7bdbd/content),
work product `d7a78faa-7c25-4ba7-9981-8619df52efa6`: **6,262,427 bytes**,
SHA-256 `29897020a170d0648ea00d8e082b1491b7c7251299b08a6b041d2cc1fa4c721f`.
Scratch parser/timestamp corrections and one unsupported metadata-route read
are disclosed in that bundle; none touched the product. Raw evidence stays out
of Git. Only this review is committed; runtime lock/WIP preserved; no push.

Carried accounting: **0 → 1 task rejection** for D1, **0 product fix attempts /
0 failed blocker fixes**, **1 aborted execution**. D2 pending is not an additional
rejection. No count reset or unrelated rejection is introduced.
[Producer AID-283](/AID/issues/AID-283) owns disposition, any separately scoped
client-preflight correction/full three-sentence restart, and direct media/receipt
follow-up under [AID-264](/AID/issues/AID-264). Notification repair is not a gate.
CTY alone judges aesthetics. This QA card is complete with the adverse verdict.
