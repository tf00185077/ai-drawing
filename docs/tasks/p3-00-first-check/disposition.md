# Preparation disposition

This original rejection is preserved. The R1 correction now has independent QA
PASS and [separate Producer acceptance](correction-1/acceptance.md); its bounded
Windows continuation and pending human decisions are recorded there.

2026-12-07 · Producer [AID-302](/AID/issues/AID-302).
**Preparation rejected at D3; a bounded evidence correction is dispatched.**
This disposition accepts individual observations within their limits, not Mac
generation readiness, the Windows First check or Phase 3 delivery.

## Exact evidence and judgment

Coding candidate: `f2202743df9c3b63125519eabe39dde1a73d7765`.
Independent QA: `8a0e638cf9bccf155b2f80883963c33dcafe8dfd`, **FAIL**.
Executed source remains `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`;
retained product/Backend launch source remains `bfc8c0c1`.

Producer downloaded the original [evidence ZIP](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content)
and verified its 8,861 bytes and SHA-256
`4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.
The six member hashes match the pinned evidence. Producer inspected the raw
encoder/VAE `resource_records`, the source admission predicate and exact
candidate/review documents. Product trees still equal retained `bfc8c0c1`.
QA's physical hashes and service/preservation observations are retained evidence;
Producer did not repeat their live checks or full model reads.

| Observation | Producer disposition | Evidence and limit |
|---|---|---|
| D1 — source/readiness | Accept observation | Exact source and real Mac health/status/queue evidence are coherent. The isolated Backend had lifespan disabled; no running generation queue or Windows readiness is established. |
| D2 — image/original or bounded blocker | Accept bounded blocker | One resource-ID request for checkpoint 94 / LoRA 95 with `execution_target=worker` returned HTTP 422 `invalid_resource_selection`. The current validator requires `local`. No job, prompt, Gallery record, original or image hash exists. No retry or bypass; zero manual fixes. |
| D3 — resource/hash dependencies | Reject; R1 correction required | The raw inventory already names encoder row **29** and VAE rows **9/65/72/78**, with persisted hashes matching observed physical bytes. Missing current verification stamps and missing workflow dependency bindings are separate limitations. Claims of absent rows/hash coverage are false. No Windows presence is proved. |
| D4 — Windows procedure | Accept prepared procedure within stop points | PowerShell transfer, staging/hash verification, original retrieval and actual machine evidence are specified. The procedure is unexecuted and explicitly stops at unavailable Windows access and the ID/worker admission conflict. It is not yet a runnable accepted First check path. |
| D5 — preservation/handoff | Accept observation | Exact evidence-only changes and retained preservation checks support the stated limits. No product change, canonical service restart or data/model/output/Gallery cleanup is accepted or requested. |

## Bounded continuation

- [Coding AID-303](/AID/issues/AID-303) corrects R1 from the existing receipts,
  following the [notes-only brief](correction-1/task.md). No product, database,
  resource registration, stamp/binding repair, generation or transfer work.
- [Independent QA AID-304](/AID/issues/AID-304) depends natively on AID-303 and
  reviews the exact corrected candidate. AID-302 remains the separate Producer
  acceptance card and depends on AID-304. A completed correction/review is not
  automatically PASS. No rejected inventory is pushed to origin/main.
- A human-only [sequencing question](/AID/issues/AID-302#interaction-696aa465-e8b7-40ed-a532-bb27ed9a0cb9)
  is pending on AID-302 with `wake_assignee`: today's required resource-ID worker
  request is rejected before admission, while the current rule forbids product
  work before that First check. Producer recommends a one-time existing
  filename-interface Windows hand run with the same physical models/hashes;
  alternatively CTY may allow minimal enabling implementation first. Neither
  exception is authorized until CTY explicitly answers. The existing procedure's
  prohibition on substituting filenames remains in force meanwhile.
- The original human-only [availability question](/AID/issues/AID-299#interaction-5620561c-9a6f-4458-888a-29742e84117d)
  remains pending on AID-299. No window is confirmed; no execution is scheduled
  from the approximate 19:00–20:00 preference. After usable preparation and CTY's
  decision, create recipient-owned execution, independent QA and Producer
  acceptance cards; schedule a real continuation for the confirmed window when
  needed. Require explicit worker target, Mac-to-Windows PowerShell model
  transfer, real Windows/CUDA evidence, originals and every manual fix.

The required Hermes relay reused mapped session `20261207_102254_9a066f60` and
channel `1562710701280202813`, reporting this result and both existing native
cards. It again returned `{"not_found":["send_message"]}`. There is **no Discord
message ID or successful delivery receipt**. Native questions remain pending;
Producer owns delivery recovery through the existing route. No duplicate
availability card or inferred owner answer was created.

## Verification and counts

**Offline suites:** not run; engineering notes only. **Running services:**
retained Coding/QA observations, no new Producer service admission. **Real
generation:** none in this preparation. **Original image retrieval:** none;
Producer retrieved the evidence ZIP only. **Windows:** unexecuted.

Same-task counts: **1 QA rejection / 0 delivered repair attempts / 0 failed
blocker fixes**. Evidence-correction attempt 1 is dispatched, pending review;
the admission rejection is an observation, not a repair attempt. Phase 2 remains
**2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed blocker
fixes**. No stop threshold is reset. The parent Phase 3 mandate remains
incomplete, with its native blocker relationship to AID-302 unchanged. Phase 3.5
and all unobserved Phase 3 implementation and exit work remain deferred.
