# p2-15 · Series 2, sentence 3

**NOT RUN — both predecessors fail the required gate.** [AID-288](/AID/issues/AID-288)
preserves **畫LOVELIVE的穗乃果。** without selecting resources or submitting
generation. [Structured evidence](run-3.json). Series 2 is **INVALID, zero successful
runs**. This completes the bounded Coding deliverable with an adverse outcome.

## Actual predecessor checks

Recovered BOTH producing cards' actual raw and report attachments into this run's
scratch, verified every full byte count/SHA-256 and matched all three report files
from each bundle to their exact candidate Git bytes:

- [AID-286](/AID/issues/AID-286), candidate `1808ec7c4ba0b2f6ea192821c3235221499e8057`:
  [sentence 1 INVALID](run-1.md). Checkpoint **92**, Civitai model/version/file
  **1214846/1716055/1617984**, job `dl_e31dc9abe74d4f808c007e0d0e3e8a96`, failed
  **`civitai_redirect_blocked`, 0 / 6,938,040,682 bytes**. It is unavailable,
  uninstalled and unverified. LoRA **93**, **1365147/1542308/1443600**, job
  `dl_14b8990b1a4a495db39b50914a7e7d52`, completed **228,474,988 verified bytes**,
  SHA-256 `bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`,
  `resume_used=false`. This does not satisfy the required pair of new full downloads.
- [AID-287](/AID/issues/AID-287), candidate `897a5023480ce953ce239278be3bf902d0f76de5`:
  [sentence 2 NOT RUN](run-2.md), no two-LoRA generation or image. Its full raw audit
  and report bundle agree with the committed record and preserve the failed gate.

Independently compared all **15** sentence-1 inputs and full SDK responses with
correlated wire, including text/structured envelopes; **16** initialization/discovery
records retained. **No generation request exists.** The checkpoint wait has
`ok=false` although SDK `isError=false`; the resource record confirms failure.
No new provider diagnosis, blocked destination or fresh service observation is
inferred from this imported evidence. Original raw/report links and hashes for
both cards are in the [combined manifest](manifest.md).

## Session, source and boundaries

- Native issue `19cd5486-8af1-4b43-bb78-1e4a3583275f`; run
  `c1d18545-1c97-4dab-b4a7-dfd5513d9889`; injected session/thread
  `01a240cf-caef-79b1-b608-e05907db094f`. Distinct from all five prior sentence
  identities; no earlier session resumed.
- Canonical `main`, before/after-read-only HEAD **`897a5023480ce953ce239278be3bf902d0f76de5`**.
  Published series baseline **`48f64457b75ed0b21ac9a98d172ded09b1c44d2b`** and both
  predecessor candidates, plus the current working tree, equal accepted product
  **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`** outside `docs/**`.
- Exact audit capture **2026-12-04T11:29:10.581729+00:00**; predecessor verification
  **11:31:09.365058+00:00**; read-only verification end **11:31:36.573796+00:00** UTC.
  Required reads began before the first capture; no earlier timestamp inferred.
  **No counted boundary entered; start/end null.** Evidence writing/commit/delivery
  follow these checks. Exact candidate is on the producing card/report bundle.
- Running-source identity was not checked or certified here. Access outside any
  counted boundary: required repository/docs, Git comparisons, Paperclip issue/
  attachment reads and local archive/hash/wire checks. No direct project service,
  database, host intervention, resource selection or live preflight call.

## Client and absent flow evidence

Exact reviewed client recovered from `bb614124-1d32-43e6-8c2b-aed7680ca884`:
**9,398 bytes**, ZIP SHA-256
`2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`.
All five SHA256SUMS entries verified, including `client.py`
`a617b4a9aac70e18c0f34eca35311ae76e0d54b4558b6a417e89af9f61dcfdc3`
and `wire_tap.py`
`431b7fb61ed9cabd50f36066d58f9988c4d1648e88ce7f0cb391d1be6535da5b`.
Neither client nor fixtures executed/changed; historical original-intended.json
unsent. No discovery needed after the gate failed.

**0 current MCP initializations, discoveries, tools, acquisitions and generation
submissions.** Prompt, selected family/template, resource binding, compiled graph,
loader compatibility, triggers and effective settings are unavailable because the
non-SDXL flow did not run. Generation/ComfyUI/image/artifact/Gallery IDs, canonical
media locators and PNG dimensions/bytes/hash are null. Historical image 4470 /
artifact 3885 is excluded. No generated PNG exists for any series-2 sentence.

One local scratch verifier initially stopped with `KeyError: run_id` on the older
series-1 sentence-3 identity naming. Alias handling was corrected locally and the
verifier rerun successfully; both scripts/error are retained. No product/client
fix, project retry, service change or counted boundary was involved. A later
documentation replacement patch was rejected before mutation because delete/add
targeted one path; the manifest was written directly. This drafting error is also
recorded in the final report bundle.

## Delivery and checklist

[Current audit attachment](/api/attachments/5034ca75-34ac-4dc9-b670-70b7b9a04bbc/content),
work product `49463877-4f3a-4b4e-a085-bffebbc760a1`: **968,735 bytes**, SHA-256
`9cb56bf7c1a566575deeb3ef15a6b6fbe4d4e76b355fd1400645e854ed6fe831`.
Downloaded/read back and matched exact local bytes. Contains the current audit,
unchanged client and attributed original predecessor ZIPs; imported MCP records
are historical calls. Raw files stay outside Git. Current audit/client secret-value
scan: 28 files, 1 injected secret source, 0 matches. No PNG attachment exists.

| Original item | Check / level | Actual result and evidence boundary |
|---|---|---|
| D1: three consecutive zero-fix runs with complete provenance | manual / P1 | **NOT MET**; sentence 1 INVALID, sentences 2–3 NOT RUN; retained real download/wire evidence verified, no new live flow or mocks. |
| D2: CTY saw three images | owner-demo / P1 | **PENDING**; no series-2 PNGs, owner receipt or aesthetic judgment. |

Offline tests, full Backend/MCP/frontend suites and frontend build **not run**, as
required after invalid predecessors. No tests or product changes; no new-suite or
no-new-failures claim. Original series-1 and run-1/run-2 files, resources/data,
unrelated work and download-owner lock preserved; no worktree or push.

Original carried counts **1 rejection / 1 abort / 0 product fixes / 0 failed blocker
fixes**, plus sentence 1's **1 abort**, remain observed totals **1 rejection / 2 aborts /
0 product fixes / 0 failed blocker fixes**. Client correction attempt 1 **PASSED**.
This NOT RUN card adds no rejection, abort or fix. Independent [QA AID-289](/AID/issues/AID-289)
owns verdict; existing [Producer AID-283](/AID/issues/AID-283) owns disposition,
publication and any separate bounded correction/review/full restart. No three-image
handoff is possible; no owner receipt, blanket Phase 2 PASS, notification repair,
replacement generation or extra start vote is claimed.
