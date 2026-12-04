# p2-15 · Series 2, sentence 1

**INVALID — aborted before generation.** [AID-286](/AID/issues/AID-286)
ran only **畫零之使魔的路易斯。** The required new checkpoint download failed
with `civitai_redirect_blocked` after **0 bytes**. The new Louise LoRA completed.
No workaround, fix, alternate acquisition or generation followed. **Zero successful
runs count toward series 2.** [Structured evidence](run-1.json).

## Session, source and boundary

- Fresh issue `f3773059-2fb7-4fd6-b6c3-bcc4e00c7957`; native run `d252bcbd-5542-4a34-95bd-30e1c2044787`;
  injected session/thread `01a240be-ba32-7c21-80d5-baa03584c82f`. No earlier sentence session resumed.
- Published baseline and actual before/after-counted HEAD:
  **`48f64457b75ed0b21ac9a98d172ded09b1c44d2b`**, canonical `main`, no worktree.
  Both before and after, `git diff --name-only 5f2d9efb -- . ':!docs'` was empty.
  Existing download-owner lock preserved; no product/test/workflow/dependency edit.
- Read-only preflight started **2026-12-04T11:10:28.275758+00:00**.
  Counted boundary **2026-12-04T11:12:05.167613+00:00 → 2026-12-04T11:14:33.405876+00:00** UTC,
  first sentence search through final resource detail reads. Verification ended
  **2026-12-04T11:15:35.605792+00:00** UTC. Evidence commits follow the boundary.
- [Retained launch](../../p2-14-remove-unused-civitai/manifest.md#running-source-and-preservation)
  identifies PID **3225**, source accepted `5f2d9efb`, start 2026-12-04 15:41:21
  Asia/Taipei. Same PID/start/cwd observed; live OpenAPI retained **97 operations**,
  SHA-256 `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`.
  Historical artifact **3885** was read through MCP as metadata only to check the
  persisted graph/binding contract. This run persisted actual durable resource/download
  results; it has **no current generation round trip**. Health alone was not used
  as source proof. Local Backend/ComfyUI reachable; worker observation unavailable.

## Exact client and pre-run inventory

Recovered accepted attachment `bb614124-1d32-43e6-8c2b-aed7680ca884` into this run's
scratch: **9,398 bytes**, ZIP SHA-256
`2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`.
All five `SHA256SUMS` entries verified. Client and wire observer remained unchanged
at `a617b4a9…dcfdc3` and `431b7fb6…5da5b` (full hashes in JSON).
Canonical `mcp-server/.venv/bin/python`, SDK **1.26.0**, registered launcher;
each authorized call used a complete UTF-8 request file and `--mode send` once.
Historical `original-intended.json` was never sent.

Preflight captured **91 complete resource rows**, **289 model files / 506,289,812,516
bytes**, and **77 file-associated recorded hashes**. This is not a fresh hash of
all 506 GB. Both selected provider versions/file IDs, names and hashes were absent
from the registry and file-name inventory. No existing file had the LoRA's size.
Two existing checkpoint files shared the selected checkpoint's size; both were
freshly hashed **before acquisition** and differed from the selected SHA-256.
These read-only file-hash checks occurred inside the counted boundary using the
retained pre-run inventory. Full paths/hashes are in JSON/raw evidence. No existing
file was deleted, replaced or re-downloaded to manufacture newness.

Before the boundary, non-MCP reads were limited to repository/retained launch evidence,
process/cwd, public Backend OpenAPI, private configuration path keys and filesystem
inventory. No direct Backend/ComfyUI/Civitai call occurred inside the boundary.
Afterward, the retained launch paragraph was reread only to cite it here.

## Selected resources and durable outcomes

| Choice | Civitai model / version / file | Resource | Download job | Outcome |
|---|---|---|---|---|
| Illustrious Gehenna v40 | 1214846 / 1716055 / 1617984 | **92** | `dl_e31dc9abe74d4f808c007e0d0e3e8a96` | FAILED; 0 / 6,938,040,682 bytes |
| Louise, anime s3, Nochekaiser | 1365147 / 1542308 / 1443600 | **93** | `dl_14b8990b1a4a495db39b50914a7e7d52` | COMPLETED; 228,474,988 bytes |

- Checkpoint public SHA-256:
  `10a207c7cc89cd354a544044c13f7f0b218c75609623ff54534a24c75c1b9af2`.
  Started **2026-12-04T11:13:46.739027Z**, failed
  **2026-12-04T11:13:46.934533Z**. No body result/hash verification;
  `installed=false`, `path_available=false`. This was never a successful download.
- LoRA SHA-256:
  `bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`.
  Started **2026-12-04T11:13:47.681910Z**, completed
  **2026-12-04T11:13:52.273635Z**: `download_verified`, full body,
  `resume_used=false`, installed/available and `sha256_verified=true`.
- Both inspected using safe defaults, **Illustrious → sdxl**, version safety levels
  **1** / **3**. Both have complete recorded public licenses, `allowNoCredit=true`,
  derivatives/different-license allowed. Checkpoint commercial list `[RentCivit, Rent]`;
  LoRA `[RentCivit]`. Intended use personal/non-commercial; no commercial permission
  inferred. Both publish empty recommended parameter maps.
- An earlier new Louise candidate (602872 / 1397483 / 1299869) was inspected but
  not selected/acquired: no published triggers. The final selected LoRA publishes
  both exact trigger strings in JSON. **Neither was applied**, because no generation
  occurred. Backend-selected template, graph, binding and effective settings are null.

## Calls and failure

There were **16 stdio initializations/discoveries**, all returning the same **33 tools**:
one discovery-only invocation, four preflight calls (`health`, `list_resources`,
all `resource_records`, historical `gallery_get(artifact_id=3885)`), and these
**11 counted calls**. Every input, full SDK envelope and correlated wire is retained;
wire/request arguments and full response content matched for all **15 tool calls**.

| # | Registered tool | Result |
|---|---|---|
| 1 | `civitai_search` | ok=true |
| 2 | `civitai_inspect` | ok=true |
| 3 | `civitai_search` | ok=true |
| 4 | `civitai_inspect` | ok=true |
| 5 | `civitai_inspect` | ok=true |
| 6 | `civitai_resource_acquire` | ok=true |
| 7 | `civitai_resource_acquire` | ok=true |
| 8 | `wait_for_job` | ok=true |
| 9 | `wait_for_job` | civitai_redirect_blocked |
| 10 | `resource_records` | ok=true |
| 11 | `resource_records` | ok=true |

Exact arguments, call UTC boundaries, inspections, public licenses, selected files,
newness comparisons and download/resource results are in JSON and the raw archive.
The checkpoint acquire acknowledgment was followed using its **same job ID**.
`wait_for_job` returned `ok=false` even though SDK `isError=false` and client exit 0;
the complete envelope established failure. No timeout, SDK ingestion failure,
retry, service/host intervention, direct download, DB patch or product/client fix.
The blocked destination and precise redirect rule are not exposed by the envelope;
no root cause beyond the stable error code is claimed.

## Delivery and continuation

[Raw evidence](/api/attachments/85e2c583-e8ec-46e1-85f7-ffb562d6ec2f/content), work product `bcbff0bf-5900-4f46-9f01-decf842dc047`:
**495,269 bytes**, SHA-256 `333f2e0bfaee77645bfee471a841ed74ac1ac3d57f43716d53fe18830e5c9f17`.
Includes original wire/SDK/input records for every initialization/discovery/preflight,
source checks, inventory, same-size hashes, exact client source and outcome validation.
Secret-value audit found no actual key/header/signed-URL values; public metadata retained.
Raw files remain outside Git. No new PNG/job/image/artifact/Gallery locator exists.
Historical image 4470/artifact 3885 never counts as a series-2 result.

| Original item | Result | Verification boundary |
|---|---|---|
| D1: three consecutive zero-fix runs | **NOT MET; series 2 INVALID, 0 successful runs** | Real registered MCP/Civitai download and persisted resource results, no mocks. No generation or artifact retrieval. |
| D2: CTY saw three images | **PENDING** | No series-2 image or receipt; no aesthetic acceptance claimed. |

No offline tests, full suites or build ran, as directed. This card's bounded
deliverable is complete with an adverse result; **done is not PASS**.
[AID-287](/AID/issues/AID-287) must record **NOT RUN** without selecting resources or
submitting generation; [AID-288](/AID/issues/AID-288) must follow the actual predecessor
and skip generation/suites. [Independent QA AID-289](/AID/issues/AID-289) then reviews
the evidence; existing [Producer AID-283](/AID/issues/AID-283) owns disposition and any
separate bounded correction/review and complete restart. No push by Coding.

Carried counts stay visible: **1 task rejection, 1 prior aborted execution,
0 product fix attempts / 0 failed blocker fixes; client correction attempt 1 PASSED**.
This execution adds **1 abort**, so observed task totals are **1 rejection / 2 aborts /
0 product fixes / 0 failed blocker fixes**; it adds no self-declared QA rejection.
All series-1 evidence and installed/failed resources remain preserved. No later
sentence selection, notification repair, Hermes send or replacement generation.
