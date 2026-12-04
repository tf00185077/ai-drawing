# p2-15 · Series 1, sentence 2

**NOT RUN: client transport failure; series invalid.** [AID-280](/AID/issues/AID-280)
attempted only **畫 涼宮春日的憂鬱的涼宮春日。** Resource preparation completed,
but the scratch terminal did not accept the generation command. The SDK protocol
contains **zero `generate` requests**. There is no generation job, image, artifact
or PNG for this sentence. No client correction or generation retry was attempted.
Structured evidence: [run-2.json](run-2.json).

## Prerequisite and identity

[AID-279](/AID/issues/AID-279), [run-1.md](run-1.md) and its attached raw SDK evidence
were read before proceeding. Sentence 1 actually passed with zero manual fixes:
new checkpoint 89 and LoRA 90 completed full downloads with verified hashes and
`resume_used=false`. Its raw ZIP hash matched the committed evidence. Completion
of its card alone was not used as proof. Its image remains a valid historical
sentence-1 result; this failed second execution prevents a consecutive series.

- Native issue `a4e65903-0bb2-46c8-8cf2-5bf393d15865`; Paperclip run
  `907b6f67-52b4-4900-9f40-7a227fa97c03`.
- Fresh native session/thread `01a24078-12bd-7812-b13f-6994ad6253cf`, from injected
  `CODEX_SESSION_ID` / `CODEX_THREAD_ID`; distinct from sentence 1.
- Source **`f29c7b49a7eca9991a5e3b7868702cc7de0c0c41`**, canonical `main`.
  Product/test paths equal accepted `5f2d9efb`, published baseline `f64c820c`
  and sentence-1 source before and after. No worktree or push. The existing
  `auto_draw.db.download-owner.lock` is unchanged.
- Retained p2-14 Backend PID **3225**, start time and canonical Backend cwd match.
  Read-only preflight OpenAPI has 97 operations and SHA-256
  `9ba0d5e0c9b02cff1d7904b67797ae0ff5fbc77919f22feb0af440d37a20393d`,
  matching sentence 1. Registered MCP read persisted artifact 3885 before the
  boundary. Health establishes reachability only; no current round trip is claimed.
- Counted boundary: **2026-12-04T09:54:09.944933Z → 09:56:53.333516Z**,
  first sentence-specific resource read through explicit abort. Last completed
  MCP call ended **09:55:02.443215Z**; final verification **09:57:22.191030Z**.

## Fresh-session choices and actual MCP calls

All 90 registered rows were read in this session. Checkpoint **89** was selected
for reuse. Safe-default Civitai search/inspection selected a Haruhi character
LoRA and the registered watercolor style. Both inspected versions were safe
(level 1), Illustrious → `sdxl`. Use is personal/non-commercial; public license
metadata is retained in JSON. The checkpoint and character LoRA require credit.

| Resource | Civitai model / version / file | Actual acquisition outcome |
|---|---|---|
| Checkpoint 89, Illustrious XL 1.0 | 1232765 / 1389133 / 1291776 | Reused sentence-1 installed/verified record; no new checkpoint download here |
| LoRA 91, Haruhi Suzumiya | 676890 / 1867631 / 1767384 | New full 228,471,388-byte download; `download_verified`, no resume |
| LoRA 80, Ars MidJourney Watercolor | 551903 / 1843039 / 1743033 | Existing 228,518,900-byte file; `verified_existing`, no replacement download |

Haruhi download job **`dl_3109bfd1186a46a6988519484521183b`** ran
`09:54:44.048175Z → 09:54:49.787711Z`, SHA-256
`abbdda3c6ece10dc2bc6763a3f983f9c19b9bd57a67a878250e4457688018f2c`.
Watercolor verification job **`dl_d492a6ff197f4949bfea8d666a1e7e0b`** completed
at `09:54:45.512383Z`, SHA-256
`77d71396e29a26225a6dce2544930e58983fc12a754f8fb602df11ee383ee34b`.
The watercolor resource row still reports `sha256_verified=null` and
`verification_unknown`; its durable acquisition independently reports
`verified_existing` with matching bytes/hash. No row was patched.

Discovery returned 33 current registered schemas. Preflight used `health`,
`list_resources` and historical `gallery_get(artifact_id=3885)` metadata only.
The **11 completed counted calls** were:

| # | Registered tool | Outcome |
|---|---|---|
| 1 | `resource_records(limit=100)` | 90 rows; choices made here |
| 2 | `civitai_search(Haruhi Suzumiya, lora, Illustrious)` | Safe candidates |
| 3 | `civitai_inspect(1843039)` | Watercolor file/license/trigger |
| 4 | `civitai_inspect(1867631)` | Haruhi file/license/trigger |
| 5 | `resource_records(resource_id=89)` | Reused installed checkpoint |
| 6 | `civitai_resource_acquire` | New Haruhi download/resource 91 |
| 7 | `civitai_resource_acquire` | Verified existing watercolor/resource 80 |
| 8 | `wait_for_job` | Haruhi download completed |
| 9 | `wait_for_job` | Watercolor verification completed |
| 10 | `resource_records(resource_id=91)` | Installed/verified character metadata |
| 11 | `resource_records(resource_id=80)` | Existing style metadata |

All completed tool envelopes were successful. Exact arguments, timestamps,
responses, discovery and SDK messages are uploaded. Both acquisition calls used
distinct retained idempotency keys. No direct Backend/ComfyUI/Civitai request,
shell download or database patch occurred inside the boundary.

## Failure and limits

One intended `generate` command was written to the scratch SDK driver's PTY.
Echo stopped inside the `revision_context` key; another newline returned a bell
and produced no SDK request. This is consistent with terminal line capacity;
the precise OS mechanism was not separately probed. Protocol and server stderr
show no `generate` call or generation HTTP submission. This failed input is
disclosed even though it never reached the product.

The execution was aborted instead of correcting the transport inside the counted
boundary. Ctrl-C did not end the scratch driver; only that verified scratch PID
78629 was terminated. Backend and ComfyUI were untouched. There was no product
fix, transport correction, resubmission or second generation attempt. The product
fix/rejection counts remain zero; this records one aborted execution and does
not establish a product defect.

The intended, **unsubmitted** request is retained separately from CTY's exact
sentence. It selected checkpoint 89 and ordered LoRAs 91 (0.85 model/CLIP) and
80 (0.5 model/CLIP), with both automatic-default controls true. Selected trigger
sets were **`Haruhi Suzumiya`** and **`ArsMJStyle, Watercolor`**; all recommended
parameter maps were empty. Planned sampling was 768 × 1024, batch 1, fixed seed
2541502, 24 steps, CFG 6, euler/normal, denoise 1. These are intentions only:
**no Backend-selected workflow, compiled loader chain, applied triggers,
effective parameters or rendered image exists for sentence 2.** No historical
image is substituted and no PNG attachment is invented.

| Exit item | Actual result | Evidence boundary |
|---|---|---|
| D1 — three consecutive zero-fix runs | **Not met; series invalid** | Sentence 1 passed; sentence 2 aborted before submission. Real resource preparation only; no mocks or current generation proof. |
| D2 — CTY has seen three images | **Pending** | No sentence-2 image or owner receipt exists. |

No offline suites ran, as directed. Running Backend/local ComfyUI reachability,
live contract and real MCP resource preparation were checked. Real generation,
two-loader compilation and artifact retrieval were **not** verified here.
Sentences 1/3 were not generated in this session. Downstream
[AID-281](/AID/issues/AID-281) must read this invalid result and record NOT RUN.
[Producer AID-283](/AID/issues/AID-283) owns a separate client-preflight correction
and complete three-sentence restart; [QA AID-282](/AID/issues/AID-282) receives
the actual adverse evidence. Finishing this bounded execution card is not Phase 2
acceptance.

## Uploaded evidence and owner handoff

[Raw SDK/preflight/acquisition/failure evidence](http://127.0.0.1:3100/api/attachments/57601e13-ec5e-4af9-ad41-e6a028a757a0/content),
work product `f8a9dbd0-5570-4666-8c5b-3a01f7e59ec7`: **142,944 bytes**,
SHA-256 `6b2087a3004f439c56c22bf188f9399208a70e21aa443419e8f90f76eb1f81a4`.
Raw evidence stays outside Git; credential-value audit passed. The authorized
`paperclip-hermes-notify` handoff resumed mapped session
`20261204_163800_cd2d0ffe` for `discord:1562710701280202813`. Hermes reports that
it matched this raw ZIP size/hash and returned the actual adverse result. Its
independent tool attempt returned **`not_found: ["send_message"]`**; no Discord
message ID or CTY acknowledgement exists. No owner receipt or aesthetics is
inferred. No notification repair was attempted.
[Actual handoff output](http://127.0.0.1:3100/api/attachments/c9c575c9-e85e-41df-a315-1e9029901b84/content),
work product `bf6e9853-a13d-4c9c-8c82-9edf268943c3`.
