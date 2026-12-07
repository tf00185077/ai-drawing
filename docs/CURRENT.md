# Current

2026-12-07 · **Phase 3 worker work paused by CTY.** The priority is to
inventory ComfyUI resources and the project's Mac host bindings so the AI can
operate the project and ComfyUI directly on Windows. See the
[Windows-local direction](requests/2026-12-07-windows-local-inventory.md).
The [migration checklist](windows-local-migration.md) records the Mac inventory,
data transfer steps and Windows-local acceptance. Codex operates the Windows
stack directly. Paperclip and Hermes are outside the new deployment.

## Worker work on hold

- Corrected preparation `752b0b65` from [AID-303](/AID/issues/AID-303) passed
  [independent QA](/AID/issues/AID-304) and received
  [Producer acceptance](tasks/p3-00-first-check/correction-1/acceptance.md).
  The Mac resource-ID request with an explicit worker target returned HTTP 422
  `invalid_resource_selection` before job admission. No job or image exists.
- The [worker mandate AID-299](/AID/issues/AID-299),
  [Producer handoff AID-302](/AID/issues/AID-302),
  [First check AID-305](/AID/issues/AID-305), and
  [QA AID-306](/AID/issues/AID-306) are covered by one native Paperclip pause
  hold rooted at AID-299 with manual release. The original
  [Windows run brief](tasks/p3-00-first-check/windows/task.md) and its evidence
  record the previous plan. Explicit owner direction is required to resume
  worker work.
- Both former human-only questions were cancelled by `local-board` at
  04:12:55 UTC on 2026-12-07 because of this pause; neither contains an answer.
  [AID-302's pause disposition](tasks/p3-00-first-check/pause-disposition.md)
  preserves the native execution hold and the owner-controlled resume path.
  No appointment or scheduled continuation exists. The earlier
  [19:00–20:00 clarification](requests/2026-12-07-phase-3-attended-testing-window.md)
  describes attended testing, not exclusive Windows access hours.
- Preparation counts remain **1 QA rejection / 1 accepted evidence correction /
  0 failed blocker fixes**. Accepted preparation is published at `0e681639`;
  the worker phase remains incomplete.

No Phase 3 worker acceptance run took place. Phase 3.5 and later phases remain
deferred.

## Accepted Phase 2 baseline

Phase 2 remains complete; CTY received and accepted all three images. The
[fresh Phase 2 mandate](requests/2026-12-04-fresh-phase-2-completion.md) is
satisfied. [AID-264](/AID/issues/AID-264) records overall closeout after the
completed [Producer acceptance AID-283](/AID/issues/AID-283).

[Series 3](tasks/p2-15-phase-exit/series-3/manifest.md) met both original
[p2-15 criteria](tasks/p2-15-phase-exit/task.md): three consecutive fresh sessions,
**39 counted real MCP calls / 3 generations / 2 new downloads / 0 manual fixes**,
and actual owner receipt of all three originals.

| Exact sentence, in order | Required coverage | Gallery / canonical artifact |
|---|---|---|
| 畫零之使魔的路易斯。 | New checkpoint 94 and LoRA 95 fully downloaded and hash-verified | 4471 / 3886 |
| 畫 涼宮春日的憂鬱的涼宮春日。 | LoRAs 91/80, both loaders and every selected trigger | 4472 / 3887 |
| 畫LOVELIVE的穗乃果。 | Non-SDXL Anima, base 86 + LoRA 88 | 4473 / primary SaveImage 3888 |

Independent [QA PASS](tasks/p2-15-phase-exit/series-3/review.md) `9d8d4f3d`
reviewed exact combined evidence `afe74809`; separate
[Producer acceptance](tasks/p2-15-phase-exit/series-3/disposition.md) records
**D1 MET / D2 MET**. [CTY's human-only receipt](tasks/p2-15-phase-exit/series-3/owner-receipt.md)
at 15:33:05.566 UTC states **“三張都看見了 而且可行”**. The positive assessment is
recorded verbatim; no aesthetic score is inferred. The missing automated
`send_message` receipt remains explicit; actual owner acknowledgement establishes
delivery through the authorized direct conversation route.

## Source and verification

- Accepted product and recorded Backend launch source: **`bfc8c0c1`**. Exact
  reviewed evidence, technical acceptance `8d303bac` and owner-receipt closeout
  **`4f3ab5d2`** are published. Later closeout changes are documentation only.
- Retained final Mac checks: **Backend 660 passed; MCP 334 passed / 1 skipped /
  3 reproduced baseline failures; frontend 27 passed and build passed**. No new
  failures; this is not an all-green MCP suite. No suites, service admission,
  generation or artifact retrieval are repeated for overall closeout.
- Real generations, original MCP PNG retrievals and canonical provenance were
  independently checked in QA and Producer acceptance. Same-ID wait/read errors
  and observer/package limitations remain disclosed in those records.
- [p2-11 through p2-14](PROGRESS.md) retain independent QA and Producer acceptance.
  Earlier p2-15 series remain rejected: **2 rejections / 2 aborts / 1 historical
  product fix attempt / 0 failed blocker fixes**. Both bounded corrections passed;
  series 3 adds none. Historical findings and stop counts are not reset.

## Retained boundaries

Phases 0–2 are complete. The [roadmap](roadmap/ROADMAP.md) retains the worker
scope and exit criteria for reference. The Windows-local inventory takes
priority while worker work is paused.

Frozen p2-09 `resource_register` WIP (`9460a62`) remains unreviewed/unaccepted;
its three known MCP failures stay in the [backlog](tasks/BACKLOG.md). Keep the
canonical `main` checkout, current stack, models/data/outputs/Gallery records and
existing runtime lock. Verification and phase rules remain in
[AGENTS](../AGENTS.md), [verification](decisions/verification.md) and ROADMAP.
History and detailed evidence live in [PROGRESS](PROGRESS.md) and the task links.
