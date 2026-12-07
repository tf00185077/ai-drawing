# R1 Anima inventory correction review

Verdict: PASS
Review round: 2 overall; first review of evidence-correction attempt 1

2026-12-07 · Independent [AID-304](/AID/issues/AID-304) review of
[AID-303](/AID/issues/AID-303). **All three correction checklist items pass.**
This accepts the accuracy and scope of the R1 correction only. Producer retains
separate preparation acceptance and continuation on [AID-302](/AID/issues/AID-302).

## Exact inputs

- Corrected candidate: **`752b0b65c8b0addbe010460a38825011248f34fb`**.
  Parent/Producer brief: `f2c990d4fef73b5ffdcbc7d3c1ef25d185f4a611`.
  Reviewed immutable Git bytes, not a moving working directory. The exact
  review commit containing this file is reported on the QA card after commit.
- Original candidate: `f2202743df9c3b63125519eabe39dde1a73d7765`.
  Original FAIL review: `8a0e638cf9bccf155b2f80883963c33dcafe8dfd`.
  Its `../review.md` is byte-identical at the corrected candidate; SHA-256
  `ca8b7d072e131c24205992658f92215c04f1056cdd0edbec2e1c47d96dd67ac8`.
- Read the actual completed Coding delivery, [brief](task.md),
  [handoff](manifest.md), [Producer disposition](../disposition.md), original
  review, preflight, relevant memory and unchanged resolver/workflow source.
  The uploaded Producer brief and disposition match their dispatch Git bytes.
- Independently downloaded the [original ZIP](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content):
  **8,861 bytes**, SHA-256
  `4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.
  Its six members are intact; `model-inventory.json` is **7,685 bytes**, SHA-256
  `ccb006d55328a9d8586bd42f53bcddda2354d6e861190bb87ec68c09481cf0f8`.
  No receipt, DB entry or physical model was rewritten or rehashed.

## Checklist verdicts

All items are manual/P1. D1–D3 below refer to this correction brief; its D1
corrects the original preparation's D3.

| Item | Verdict | Independent evidence and limit |
|---|---|---|
| D1 — correct inventory summary/table/dependencies | **PASS** | Original nested `files[*].resource_records` identifies encoder **29** and VAE **9/65/72/78**, each with the same path and persisted SHA-256 as its physical observation. Corrected summary, table and Anima notes agree. Current verification-stamp limits are attributed to original QA R1, separately from existing row/hash coverage. The unchanged resolver checks fixed encoder/VAE locators directly but binds checkpoint/LoRAs only. LoRA **80** retains its matching hash and null verification stamp. No duplicate registration is directed. |
| D2 — exact provenance, original layers and counts | **PASS** | Candidate parent, executed source `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`, retained launch source `bfc8c0c14de09616d146ee158304573f22fb4e1d`, original candidate/review and immutable ZIP are distinguished. Original D1/D2/D4/D5 observation rows, source section, admission account and closing limits remain byte-identical. One HTTP 422 admission rejection, zero manual fixes and absent job/prompt/Gallery/artifact/original remain explicit. No successful generation, Windows availability or readiness success is added. Counts carry forward as below. |
| D3 — necessary engineering notes only | **PASS** | Candidate changes exactly original `manifest.md`, one repeated dependency claim in `windows-hand-run.md`, and `correction-1/manifest.md`. Whitespace and required coauthor checks pass. Original FAIL and all non-document trees are unchanged. Four downloaded uploads match their metadata; three Markdown files match exact Git bytes, and every bundle member, original ZIP and Git patch matches. Read-only remote inspection still reports published intake `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`; the candidate is not pushed. |

## Findings

No correction defect found. R1 is corrected in this candidate; the historical
FAIL remains unchanged and is not retroactively converted to PASS.

| Dependency | Existing rows | Persisted SHA-256 matching original physical observation |
|---|---|---|
| `text_encoders/qwen_3_06b_base.safetensors` | 29 | `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba` |
| `vae/qwen_image_vae.safetensors` | 9/65/72/78 | `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f` |

The two top-level null `id`/`sha256` pairs in the original inventory are observer
placeholders, not evidence of absent registry rows. The raw receipt does not
include these rows' verification-stamp fields; that limitation comes from the
retained independent R1 review, explicitly cited by the corrected manifest.
This review does not freshly certify model stats, repair stamps or add bindings.

## Commands and results

- `git show <candidate>:<path>`, `git diff-tree --no-commit-id --name-only -r
  <candidate>`, `git diff <brief> <candidate>` and
  `git diff --check <brief> <candidate>`: exact three-path scope; no whitespace
  errors. Original review equality and coauthor confirmed.
- `git diff --name-only <original-candidate> <candidate> -- .
  ':(exclude)docs/**'`: empty. `git diff --exit-code <retained-launch-source>
  <candidate> -- backend mcp-server frontend worker`: exit 0.
- Python `urllib.request` attachment GETs, `zipfile` member reads, SHA-256,
  nested field comparisons and Git-byte comparisons: **55 checks passed** in
  run-owned scratch. Bundle `candidate.patch` equals
  `git format-patch -1 --stdout <candidate>`; bundled original ZIP equals the
  independently downloaded immutable ZIP. These are evidence comparisons,
  not product tests. An initial comparison used raw `git diff` for a mail-format
  patch; checking the correct `format-patch` bytes resolved that checker error.
- `git show <candidate>:backend/app/services/resource_generation.py` lines
  228–247 and exact Anima graph: fixed locator checks and checkpoint/LoRA-only
  binding corroborate the remaining dependency-binding gap.
- `git ls-remote origin refs/heads/main`: published intake SHA above. No fetch,
  push, reset, checkout, worktree, stash operation or product mutation by QA.
  Canonical `main`, retained stash and pre-existing untracked runtime lock are
  preserved. Private/data preservation is retained evidence plus the bounded
  document-only operations, not a new live byte audit of the installation.
- Registry rebuilt from exact candidate reviews in scratch: 3 existing active
  items and the same inherited coverage-format warnings in p2-10, p2-14 and
  p2-15a. This manual-only correction parses with 0 active items and no warning
  in an isolated scratch registry. Repository registry and older reviews remain
  unchanged; these inherited warnings are not correction defects.

Downloaded Coding artifacts independently checked:

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| [Corrected original manifest](/api/attachments/7338ee63-84fc-4deb-9791-554c030426be/content) | 10,421 | `c335168c7e33a4e2b04f258e65267c897a7e1bbffcb9fb4cfd19b1c45ea6e124` |
| [Prepared procedure](/api/attachments/19e6f8f7-8557-40a9-a985-af504a3d14d5/content) | 10,880 | `6fb14f8ca4448b008a369563453a8677d0015f435425f31893ad006f877aa1f7` |
| [Correction handoff](/api/attachments/e1ece36f-1e3e-4672-a17a-2ff10d9c71bd/content) | 4,362 | `d8a124f3afffd144365ae37e4164a72356ed5e366298f45015f377acd7d43dcb` |
| [Candidate bundle](/api/attachments/1181f1ff-850e-466a-a71a-4b326f150796/content) | 38,434 | `72ab6b92ac38a41ac7c1bea9a19e490391cefc561ba2f8e77c248c8eb8bcada1` |

## Limits, counts and disposition

**Offline suites:** not run; explicitly excluded by this notes-only assignment.
**Running services:** retained original observations only; no new probe or
restart. **Real generation:** none. **Original image retrieval:** none; only
evidence attachments retrieved. **Windows/transfer:** unexecuted. No DB/model
access, new test, product change, cleanup or unrelated repair by QA.

Same-task counts: **1 QA rejection / 1 delivered evidence-correction attempt /
0 failed blocker fixes**. This correction passes independent QA; no rejection
is added. Phase 2 remains **2 rejections / 2 aborts / 1 historical product fix
attempt / 0 failed blocker fixes**. No count is reset.

Close this QA card with PASS. Producer owns separate acceptance on
[AID-302](/AID/issues/AID-302) and the existing native continuation.
The resource-ID/worker admission conflict
and Windows availability remain unresolved. No alternative run, Windows First
check acceptance or Phase 3 exit is authorized or established by this review.
Any later candidate change requires a new review.

## Coverage

All correction items are manual; no automated guarding item is added or
superseded. The registry is rebuilt in scratch only; existing suite guards are
not rerun under the explicit assignment scope.

| item | level | guarding_test | status |
|------|-------|---------------|--------|
