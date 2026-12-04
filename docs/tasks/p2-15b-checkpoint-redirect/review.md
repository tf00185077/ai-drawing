# p2-15b · Independent delivery review

Verdict: PASS
Review round: 1 (bounded checkpoint correction)

2026-12-04 · [QA AID-291](/AID/issues/AID-291). **D1 MET / P1**: the same
checkpoint completed through registered MCP with verified, available bytes.
No blocking defect found within this task's single Done-when criterion.

Reviewed report candidate **`7c12ce9ca82ec57dd256b43765f8485285d534b1`** and
exact product/test/Backend launch source
**`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Their executable inputs agree.
Released baseline **`229d58ecb4645d2a799bd346cd20d3f40b184142`** independently
equals accepted `5f2d9efbc6e21f0e26f7b09096339ba8675996c8` outside docs.
QA checked committed, working and staged executable inputs; no source drift.

## Findings

- **Same selection:** resource **92**, model/version/file **1214846/1716055/1617984**,
  `ILGEHENNA_V40.safetensors`. Original job
  `dl_e31dc9abe74d4f808c007e0d0e3e8a96` remains failed
  `civitai_redirect_blocked`, **0 bytes**. Its complete current MCP envelope
  equals the original series-2 envelope, including component and timestamps.
- **Diagnosis connects to the change:** the released-source reproduction at
  **12:02:48 UTC** observed canonical Civitai **307 → `b2-large.civitai.com`**;
  only the explicit hostname set rejected that destination. HTTPS, default port,
  userinfo and character checks passed. The relevant LoRA comparison reached
  `b2.civitai.com`/200 without cross-origin Authorization or cookies. Diagnostic
  scripts read no model body. The historical failure did not retain Location;
  this proves a same-file reproduction, not its lost historical signed URL.
- **Smallest correction:** one product line adds that exact observed hostname;
  one regression and the Civitai topic update accompany it. No wildcard,
  credential/HTTPS/redirect-bound relaxation, transport rewrite or change to
  size, free-space, hash or atomic-publication checks. QA's affected checks pass;
  loading the exact baseline validator only inside an isolated test process
  makes the new regression fail at the required completed-body assertion.
- **Complete acquisition:** retained full input/envelope/wire proves exactly one
  new acquire, **`dl_26d7971b2afc4900982f0a38a8202d62`**, admitted
  **12:06:19 UTC**, completed **12:12:38 UTC**. Four timeout envelopes continued
  that acknowledged ID; no resubmission or intervening fix. Result:
  **6,938,040,682 bytes**, `download_verified`, **`resume_used=false`**.
  Expected hash, Backend result, Coding's physical-file hash and QA's separate
  complete local read all equal
  **`10a207c7cc89cd354a544044c13f7f0b218c75609623ff54534a24c75c1b9af2`**.
  QA checked stable file identity during its read. Fresh registered MCP reports
  resource 92 **installed / path available / SHA-256 verified**, with the exact
  selected model/version/file and matching measured size.
- **Preservation and source:** inspected queue/path/source/deployment evidence
  shows idle queues and one relaunch **3225 → 67063**, ready before acquisition
  at **12:05:58 UTC**. All 22 startup schema/row digests agree. QA independently
  matched current digests for all 19 untouched tables, the original failed job
  and LoRA **93** full public envelopes. LoRA remains available/verified,
  **228,474,988 bytes**, SHA-256
  `bc24e51a4a5c5a3252f4f3bb6be6ea29fea3b3f5f1f3be7b2a5d457de950aac3`.
  Coding's retained inspected audit reports only resource-92 update plus one
  job/component insertion; its private prelaunch DB is correctly excluded,
  so QA does not claim an independent historical row-by-row reconstruction.
  Fresh process identity is the retained launch PID; OpenAPI bytes also agree.

## Verification and limits

QA recovered/hash-checked the original, client and Coding attachments, all **285** indexed
Coding archive members and all five accepted-client SHA256SUMS members. Both
client sources remain unchanged. Independently correlated **15 original + 15
Coding + 4 fresh QA** complete calls with sent/received wire, SDK envelopes,
initialization and the same **33 discovered tools**. One extra fresh discovery
sent no tool call. Coding's only acquisition and QA's four reads are distinct;
the historical generation fixture was unsent. Neither correction nor QA generated.

Commands QA ran (full drivers/output are attached):

```sh
QA_SCRATCH="${PAPERCLIP_RUN_SCRATCH_DIR:-$PAPERCLIP_SCRATCH_DIR}"
mcp-server/.venv/bin/python "$QA_SCRATCH/qa_audit.py"
AI_DRAWING_TEST_ROOT="$QA_SCRATCH/qa-affected" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests/test_civitai_provider.py backend/tests/test_civitai_safe_download.py -q --timeout=60 --tb=short
AI_DRAWING_TEST_ROOT="$QA_SCRATCH/qa-negative" backend/.venv/bin/python "$QA_SCRATCH/qa_negative_control.py"
mcp-server/.venv/bin/python "$QA_SCRATCH/qa_live_reads.py"
```

Audit and live reads: exit **0**. Affected tests: **77 passed**. Negative control:
**1 expected failure** (baseline validator, memory only; no disk/service edit).
Fresh reads used the unchanged accepted client through the registered launcher,
complete request files and the existing MCP venv path. QA separately read the
physical file; it did not reacquire it or relaunch a service.

Reused and inspected final-candidate Mac results: Backend **660 passed**; MCP
**334 passed / 1 skipped / 3 known failures**; frontend **27 passed / build passed**.
The exact same three `resource_register` envelope cases fail at `assert requests`
in the retained pre-change reproduction. No new failure, skip or unrelated repair.
Full suites/build ran once on `bfc8c0c1`; QA did not repeat them for reporting.
This certifies offline checks, running-service reads and real model acquisition;
**no generation, image retrieval, exit run or aesthetic acceptance** is certified.

## Coverage

| item | level | guarding_test | status |
|------|-------|---------------|--------|

D1 is a real MCP acquisition check, not an automated Done-when item. The new
provider regression supports its one changed destination rule.

## Evidence and continuation

[Raw QA audit](/api/attachments/8ddea2f3-9ad8-4390-abfd-4931f30517ff/content),
work product **`97557bfa-c293-4c28-9e4a-53776462711c`**: **1,203,462 bytes**,
SHA-256 **`067d5979c8548960fc4bd9c492e10f6c6b9389571738a2e99d132e5ee4300e46`**.
Upload read-back matches; held-secret/signed-query scan found zero matches.
It retains original archives, complete new wire, audit drivers and actual test
output. Raw output stays outside Git.
Only this QA review is committed. Original findings/series evidence, unrelated WIP,
runtime lock, models, outputs, datasets, Gallery and DB records remain preserved.
No push.

Carry **2 task rejections / 2 aborted executions / 1 product fix attempt /
0 failed blocker fixes**; **one product candidate plus its docs-only handoff**.
This review adds **zero** rejections; client correction attempt **1 remains PASSED**.
QA's negative control and observer serialization adjustment are not blocker fixes.
Original p2-15 **D1 NOT MET / D2 PENDING** and series-2 zero-generation findings
remain unchanged. [Producer AID-283](/AID/issues/AID-283) owns separate
acceptance/publication, the next accepted source baseline and any authorized
three-sentence restart in new sessions/order. This downloaded file is now an
existing resource and cannot count as a new download there. Media/CTY receipt and
aesthetics also remain Producer/CTY work. This QA card completes without a parent write.
