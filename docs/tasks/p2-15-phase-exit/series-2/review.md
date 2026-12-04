# p2-15 · Series 2 independent delivery review

Verdict: FAIL
Review round: 2

2026-12-04 · [QA AID-289](/AID/issues/AID-289) · **D1 NOT MET / D2 PENDING**.
Series 2 is invalid with **zero successful runs**. Completion of the three Coding
cards is not PASS; Phase 2 remains open. No kickoff review or replacement generation.

| Original Done when | Check / level | Verdict and actual boundary |
|---|---|---|
| D1: Three consecutive runs, zero manual fixes; each records sentence, MCP calls, resources, workflow, triggers/parameters, job, image and Gallery ID | manual / P1 | **NOT MET**. Required checkpoint download failed before generation; sentences 2–3 correctly NOT RUN. |
| D2: CTY has seen the three images; aesthetics are CTY's | owner-demo / P1 | **PENDING**. No series-2 images or owner receipt; no aesthetic judgment inferred. |

## Exact sources and evidence

Reviewed combined manifest and all six run files at
**`8e204a469cd7e74b1a5f0384835f5fecd30033d9`**. Producing candidates:

- Sentence 1: **`1808ec7c4ba0b2f6ea192821c3235221499e8057`**.
- Sentence 2: **`897a5023480ce953ce239278be3bf902d0f76de5`**.
- Sentence 3: **`8e204a469cd7e74b1a5f0384835f5fecd30033d9`**.

All nine original report-bundle files match their producing Git bytes; run-1/run-2
files remain unchanged in later candidates. Published baseline
**`48f64457b75ed0b21ac9a98d172ded09b1c44d2b`**, pre-dispatch
**`613ecb0f3de9e1d11822272080b6c169885bb49c`**, original baseline
**`f64c820c39fc6644d0fbaa0e2b43f117378e6d93`** and all candidates equal accepted
product **`5f2d9efbc6e21f0e26f7b09096339ba8675996c8`** outside `docs/**`.
QA independently ran `git diff --exit-code <accepted> <ref> -- . ':!docs'`
for every ref and checked working/staged executable inputs: all equal.

Seven original attachments match full sizes/SHA-256, including the exact
9,398-byte reviewed client ZIP and all five SHA256SUMS entries. Counted client
sources match the recovered originals; the historical generation fixture was unsent.
Per-file/archive hashes and exact source commands are in the attached audit.

## D1 finding — required download and results absent (P1)

Independently read every original input, full SDK envelope and correlated wire:
**16 initializations/discoveries, the same 33 tools, 4 preflight + 11 counted calls,
2 acquisitions, 0 generation requests**. All 15 complete request/response pairs
agree, including text/structured envelopes; exit 0 and SDK `isError=false` did not
conceal the checkpoint's `ok=false` result.

- Checkpoint **92**, provider model/version/file **1214846/1716055/1617984**,
  job `dl_e31dc9abe74d4f808c007e0d0e3e8a96`: **failed `civitai_redirect_blocked`,
  0 / 6,938,040,682 bytes**, no verified body, unavailable/uninstalled.
- Louise LoRA **93**, **1365147/1542308/1443600**,
  job `dl_14b8990b1a4a495db39b50914a7e7d52`: **228,474,988 bytes**,
  `download_verified`, `resume_used=false`, SHA-256
  `bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`.

Both selections were absent from the retained 91-row registry and 289-file
inventory. Two same-size checkpoint files had different retained pre-acquisition
fresh hashes; no same-size LoRA existed. This establishes eligible new selections,
but **only the LoRA completed a full new download**. Public licenses, safe-default
searches, Illustrious→sdxl metadata and both selected LoRA trigger strings agree
with inspection/resource responses. No trigger was applied; no compiled graph,
loader binding or effective generation settings exist. Neither the two-LoRA nor
non-SDXL case ran. Every generation/image/artifact/Gallery locator and PNG
bytes/dimensions/hash is absent; there is no actual series-2 PNG to decode or
retrieve. Historical image 4470/artifact 3885 never counts.

The acknowledged checkpoint job was followed on the same ID and confirmed by
resource detail. No resubmission, workaround or product/client fix is recorded.
The blocked destination and precise redirect rule/root cause remain unproved.

Native issue/run/session/thread records agree and all six sentence sessions across
both series are distinct. Sentence 1's actual source before/after was published
baseline above; counted UTC boundary **2026-12-04 11:12:05.167613–11:14:33.405876**.
Sentence 2 audited `1808ec7c` at **11:21:42.697831–11:24:55.311295**; sentence 3
audited `897a5023` at **11:29:10.581729–11:31:36.573796**. Both have null counted
boundaries and zero MCP calls. Exact native IDs/boundaries are retained in audit.

## Verification limits and disposition

QA's scratch `qa_audit.py` exited **0** at **11:42:20 UTC**. It verified retained
evidence locally; **no fresh project MCP/service call, generation, offline suite,
build, new test or product mutation** occurred. Predecessor-invalid rules correctly
prevented final series-2 suites. No all-green/current full-suite result is claimed.

Original p2-14 Coding/QA archives were independently recovered/hash-checked and
their complete relevant logs inspected: full Backend **658 passed/1 stale count
failure**, MCP **333 passed/4 failed/1 skipped** at
`ec2707ae5045b9ba46239438e57f2f085dc2f904`. Only two 35→33 assertions changed
before accepted product; each corrected node passed. Prior QA logs show **298
Backend passes**, **276 MCP passes/3 baseline failures**, with those same three
`resource_register` envelope failures reproduced on pre-task
`53086e12e8dd503663af677db4743967174374f7`. Frontend **27 passed/build passed**.
Source equality preserves this retained no-new-failures evidence; it does not
certify a fresh environment or a full final-candidate rerun. These limits do not
add a rejection beyond the missing D1 results.

Runtime evidence is retained accepted launch PID **3225**, original contract
snapshot and durable download/resource outcomes. No current generation round trip
or fresh QA loaded-service identity is certified. Sentence-1 direct OpenAPI,
process/config-path and inventory reads preceded its boundary; its read-only
same-size file hashes occurred inside and were disclosed. QA accessed repository,
Paperclip and retained files only, outside any counted flow.

[New QA audit and unchanged original archives](/api/attachments/263d754e-189f-4895-b540-46093bd279b5/content),
work product `09f8bc8d-653f-4850-b3e2-e8c4efaedb3e`: **1,965,060 bytes**, SHA-256
`3c73949554e11f677a42547a91899ffeb90ef4228720a1e78b7c0e06b10001c5`.
Upload read-back matches. Raw output stays outside Git; injected-secret-value
scan found zero matches. Only this review is committed; original series-1 evidence,
models/data/Gallery, unrelated WIP and download-owner lock remain preserved. No push.

Carry **1→2 task rejections / 2 aborted executions / 0 product fix attempts /
0 failed blocker fixes**; client correction attempt **1 PASSED**. This is one D1
rejection, not a new failed blocker fix; D2 pending adds none. Preserve the original
findings/counts. [Producer AID-283](/AID/issues/AID-283) owns disposition and any
separate bounded recipient-owned correction/review followed by a complete restart.
Producer also owns direct media/actual CTY receipt and aesthetics. A handoff or
missing automated send receipt proves neither owner receipt nor direct delivery
failure; notification repair is not a gate. This QA card completes with this
adverse verdict and requires no parent-card write.
