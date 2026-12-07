# Current

2026-12-07 · `main` · **Phase 3 active: preparation accepted; Windows First check held for CTY's answers.**
CTY's [new completion mandate](requests/2026-12-07-complete-phase-3.md) is
[AID-299](/AID/issues/AID-299), with the execution sequence in its
[plan](/AID/issues/AID-299#document-plan). The owner-synchronized starting
commit is `be867a1b1adbdb571807a46492971c5dc6057e5d`.

## Current action and blocker

- Corrected preparation `752b0b65` from [AID-303](/AID/issues/AID-303) has
  independent [QA PASS AID-304](/AID/issues/AID-304) `ad0bbe24` and separate
  [Producer acceptance](tasks/p3-00-first-check/correction-1/acceptance.md).
  The inventory now correctly names encoder 29 and VAE 9/65/72/78 with matching
  hashes; stamp/binding gaps remain. The original D3 rejection is preserved.
  All five observations are accepted within their stated limits, including
  the admission blocker, not generation readiness or Windows success.
- Native Windows path: [Coding AID-305](/AID/issues/AID-305) →
  [independent QA AID-306](/AID/issues/AID-306) → separate acceptance on existing
  [Producer AID-302](/AID/issues/AID-302), following the
  [run-only brief](tasks/p3-00-first-check/windows/task.md).
  Execution is blocked on AID-302; AID-302 waits in review on its saved human
  question. A new Producer child was refused as a delegation cycle. At release,
  remove execution's hold first, then make AID-302 depend on QA. The mandate
  still waits on AID-302. Counts: 1 QA rejection / 1 accepted evidence repair /
  0 failed blocker fixes. No product implementation is dispatched.
- The single Mac resource-ID/worker attempt returned HTTP 422
  `invalid_resource_selection` before job admission. No generation or original
  exists. A human-only [sequencing decision](/AID/issues/AID-302#interaction-696aa465-e8b7-40ed-a532-bb27ed9a0cb9)
  asks CTY to resolve the conflict with First-check-before-implementation; no
  alternate selector or enabling code is authorized while pending.
- At 10:27 Taipei, Mac Backend health was healthy and Mac ComfyUI's queue was
  empty. The configured Windows worker `192.168.1.108:8791` timed out on a
  four-second direct status read. Its availability is unverified. A saved
  human-only question on the mandate asks for tonight's approximately
  19:00–20:00 window or another explicit time, via the Hermes channel flow.
  Recorded relay invocations reached the mapped Hermes conversation, but its tool
  lookup returned `{"not_found":["send_message"]}`. There is no Discord message
  ID or successful delivery receipt. The card remains pending; no window is
  confirmed. Producer owns recovering delivery through the existing route.
  The latest relay included both native cards and again had no delivery receipt.
- Next after explicit sequencing/window answers: record the actual agreed
  commit/path/window on AID-305, schedule a real continuation if needed, and
  release the existing path for one Phase 2 sentence through explicit
  `execution_target=worker`, with models sent from Mac through
  PowerShell and every manual fix recorded. Implementation specifications
  follow that First check. Mac preparation never substitutes for Windows.

No Phase 3 Windows generation, one-click startup, exit series or rejection
checks are accepted yet. The published [Phase 3 scope](requests/2026-12-07-phase-3-scope.md)
and exit remain intact; Phase 3.5 and later phases stay deferred. The canonical
main checkout, private configuration, data/models/outputs/Gallery, runtime lock
and retained stash `4d5b5f13c8d012d5e08d30b009920aac7fbff0c7` are preserved.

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

Phase 0 and Phase 1 are complete. The next approved [roadmap](roadmap/ROADMAP.md)
phase, now active above, is **Phase 3: the RTX 4090 Windows worker**, redefined on 2026-12-07 as
Phase 3 (image on the 4090) and Phase 3.5 (the Mac maintains the worker)
([request](requests/2026-12-07-phase-3-scope.md)). Its first check is one real
generation on the 4090, not an install test. No Phase 3 product implementation
is dispatched before it. Phases 4–6 remain later work.

Frozen p2-09 `resource_register` WIP (`9460a62`) remains unreviewed/unaccepted;
its three known MCP failures stay in the [backlog](tasks/BACKLOG.md). Keep the
canonical `main` checkout, current stack, models/data/outputs/Gallery records and
existing runtime lock. Verification and phase rules remain in
[AGENTS](../AGENTS.md), [verification](decisions/verification.md) and ROADMAP.
History and detailed evidence live in [PROGRESS](PROGRESS.md) and the task links.
