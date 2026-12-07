# Mac First check preparation review

Verdict: FAIL
Review round: 1 (first review of this candidate)

2026-12-07 · Independent [AID-301](/AID/issues/AID-301) review of
[AID-300](/AID/issues/AID-300), for Producer acceptance on
[AID-302](/AID/issues/AID-302). **D3 fails: the delivered inventory misstates
existing Anima resource/hash coverage.** The admission blocker is supported;
neither readiness success nor Windows First check nor Phase 3 completion is
established.

## Scope and exact inputs

- Reviewed candidate/evidence commit:
  **`f2202743df9c3b63125519eabe39dde1a73d7765`**. Its only changes are
  `manifest.md` and `windows-hand-run.md` in this directory. Both uploaded
  documents match the exact committed bytes. No moving-directory candidate.
- Executed/intake source and candidate parent:
  **`0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`**, descended from owner source
  `be867a1b1adbdb571807a46492971c5dc6057e5d`. The five recorded product-file
  SHA-256 values match Git. Backend/MCP/frontend/worker trees have no difference
  from retained launch source `bfc8c0c14de09616d146ee158304573f22fb4e1d`.
- Reviewed the prerequisite's delivered comment, [preflight](preflight.md),
  AGENTS, operating policy, relevant memory, team rules and Phase 3 roadmap.
  There is no `task.md` at this commit: this authorized run-only preparation
  uses the preflight and five issue observations, with no kickoff/spec gate.
- [Original sanitized evidence ZIP](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content):
  8,861 bytes, SHA-256
  `4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.
  Independently downloaded and checked all six members. In particular:
  `mac-preflight.json` =
  `5c97e18bdedf4619c11dd6852843f2bd9eb62ce9ccd8f04aa1f979bc6358d65b`;
  `model-inventory.json` =
  `ccb006d55328a9d8586bd42f53bcddda2354d6e861190bb87ec68c09481cf0f8`.
  Coding run: `41405dcb-b0be-434d-b737-8ddbf71f009a`.

## Five observation verdicts

All are manual/P1 evidence observations. PASS below applies to the stated
observation or bounded blocker, not operational readiness.

| Item | Verdict | Independent check and limit |
|---|---|---|
| D1 — exact source/readiness | **PASS** | Source hashes and two-file candidate diff agree. Original receipts show Mac/Darwin/MPS, real worker protocol 2/version 0.3.0 and queue proxy. QA independently read canonical Backend health and idle Mac ComfyUI queue; canonical OpenAPI hash matches. Original canonical PIDs 67063/99952 still listen; temporary ports 18001/18791 do not. Isolated Backend lifespan was off, so its health proves no started generation queue. No Windows readiness inferred. |
| D2 — resource-ID worker image/original or bounded blocker | **PASS — bounded blocker** | Receipt has exactly one request selecting checkpoint 94/LoRA 95, target worker, and HTTP 422 `invalid_resource_selection`. Source `validate_resource_mode` rejects this target before handler/job submission. Request/response digest reconstruction agrees. Job, prompt, Gallery, artifact and image hash are null; no generation, original retrieval, routing success or resubmission is claimed. Stopping here with 0 manual fixes is correct. |
| D3 — resource/hash/workflow dependencies | **FAIL** | Eight fresh QA physical file hashes match the original receipt, and workflow dependencies are correctly identified. However, the manifest says Anima encoder/VAE have no resource rows or resource-ID/SHA coverage. Its own raw inventory lists matching rows/hashes; a read-only canonical DB query confirms them. See R1. |
| D4 — executable Windows hand-run preparation | **PASS — prepared, unexecuted** | Current worker source accepts the documented PowerShell POST body and command-status GET. Both Python blocks parse. The sender exposes only IDs 94/95 to the named LAN client; transfer uses staging, size/hash checks and refusal to overwrite. The procedure requires actual Windows root/device/nodes/free space, records command/job IDs, stops on ambiguous submission, retrieves the returned original artifact URL and prohibits owner model copy. Windows access and the resource-ID/worker conflict are explicit stop points. No Windows/PowerShell execution or end-to-end executability after those stop points is proved. |
| D5 — preservation, concise commits and limits | **PASS** | Original observer uses a read-only DB backup and scratch overrides, with lifespan off. QA confirms unchanged private `.env`/lock hashes, retained stash, resource/image/artifact counts 95/4474/3889, unchanged eight model stats/hashes and canonical listeners. Candidate contains only concise notes, required coauthor and no product/test/private files. No cleanup, push, reconfiguration or service restart by QA. Layer limits are explicit; R1 is localized to D3. |

## Finding R1 — correct existing Anima coverage (P1, D3)

At the reviewed commit, [manifest](manifest.md) line 31, table lines 91–92 and
lines 101–102 say the fixed encoder/VAE have no resource IDs/rows or SHA coverage.
`model-inventory.json.files[*].resource_records` contradicts that statement:

| Workflow dependency | Existing resource rows | Persisted SHA-256 matching original receipt and fresh QA physical read |
|---|---|---|
| `CLIPLoader`: `text_encoders/qwen_3_06b_base.safetensors` | **29**, text_encoder, available | `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba` |
| `VAELoader`: `vae/qwen_image_vae.safetensors` | **9**, available; **65/72/78**, installed | `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f` |

All rows resolve to the exact physical files in the receipt. Their persisted
verification stamps do not validate the current stats; that limitation remains.
LoRA 80 likewise has a matching hash and no verification stamp, correctly stated
in the manifest. These are different from an absent resource row or absent hash.

The current Anima resolver checks fixed encoder/VAE locators directly, while
the recorded resource binding includes only checkpoint/LoRAs. That workflow
dependency-binding gap also differs from missing registry coverage. No Windows
presence or completed transfer is proved by any Mac row.

Accepting the current inventory would direct later transfer preparation to
create records that already exist and obscure the actual verification/binding
gap. Correct the engineering notes from the existing evidence, identify these
rows and their limits, and deliver a new exact evidence commit for re-review.
This finding requires no product change, new implementation spec or generation.
QA has not edited Coding's manifest or procedure.

## Checks performed and results

- `git show <candidate>:<path>`, `git diff-tree --no-commit-id --name-status -r
  <candidate>`, `git diff --check <candidate>^ <candidate>`: inspected exact
  documents/source; only two added notes; whitespace check passed.
- `git diff --exit-code bfc8c0c14de09616d146ee158304573f22fb4e1d
  f2202743df9c3b63125519eabe39dde1a73d7765 -- backend mcp-server frontend worker`:
  exit 0, no product difference. Git source-file hashes match the receipt.
- Python `urllib.request` GETs downloaded the original ZIP and both document
  attachments; `hashlib.sha256`, ZIP-member reads and exact Git-byte comparisons
  passed. Request JSON serialized as in `mac_preflight.py`, and compact response
  JSON, reconstruct their recorded hashes. Original HTTP wire bytes were not
  separately retained, so this is receipt consistency plus source corroboration.
- Python `sqlite3.connect(...?mode=ro, uri=True)` selected
  `id, resource_type, local_path, file_size, sha256, status, metadata_json` from
  `downloaded_resources` for 80/86/88/91/94/95/29/9/65/72/78; compared exact
  paths, hashes and verification stats. R1 reproduced. Count queries on
  `downloaded_resources`, `generated_images`, `generated_artifacts` returned
  **95 / 4474 / 3889**, matching the preservation receipt.
- Independent Python streaming SHA-256 reads of all eight physical model files:
  **8/8 match**, stable size/mtime/inode before/after and against the receipt.
  These are model hashes; no new image hash exists.
- Read-only HTTP GETs `/health`, ComfyUI `/queue` and canonical `/openapi.json`:
  healthy/idle, contract SHA-256
  `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`.
  `lsof -nP -iTCP:8001 -iTCP:8188 -iTCP:18001 -iTCP:18791 -sTCP:LISTEN`
  lists only the two retained canonical listeners. `.env`/lock byte hashes
  match the original preservation receipt; `refs/stash` remains
  `4d5b5f13c8d012d5e08d30b009920aac7fbff0c7`.
- Inspected exact workflow loaders, validation/admission order, PowerShell
  request/result routes and Gallery artifact URL construction. Python `ast.parse`
  accepted both prepared Python blocks. No PowerShell executable was available
  for a local syntax/runtime check; Windows commands remain unexecuted.
- Rebuilt the review registry in scratch only: 3 active items, no certified
  items from this FAIL review. Backlog only: the parser reports inherited
  coverage-table format warnings in p2-10, p2-14 and p2-15a. Those unchanged
  documents and the repository registry were not edited or used as new blockers.

## Limits, counts and disposition

**Offline suites:** not run; no product changes, and this assignment excludes
full suites and unrelated repairs. **Running Mac services:** health/contract,
queue and retained receipts checked as above. **Mac generation:** none in this
preflight; not repeated by QA. **Original image retrieval:** none. **Windows:**
no probe, PowerShell call, transfer, generation, startup or exit verification.
Preservation checks are the observer/isolation/source evidence plus the listed
hashes/stats/counts, not a byte-for-byte audit of every historical output.

Same-task counts: **1 QA rejection / 0 repair attempts / 0 failed blocker fixes**;
the one admission rejection is the bounded observation, not a repair attempt.
Phase 2 counts remain **2 rejections / 2 aborts / 1 historical product fix
attempt / 0 failed blocker fixes**, unchanged.

This review is complete with FAIL; close its own card. Producer's existing
acceptance card owns the next disposition: request the bounded evidence
correction, resolve the documented ID/worker conflict and arrange Windows access
before the real First check. No acceptance, push or implementation spec is
authorized by this verdict. Every Phase 3 Windows exit item remains outstanding.
