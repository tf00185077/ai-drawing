# Current

**Windows is the permanent target for real-machine verification.** Codex
connects to the Backend and ComfyUI directly on the Windows RTX 4070 Ti host.
The verified setup leaves `NVIDIA_WORKER_URL` empty and runs independently
of Paperclip and Hermes. CTY paused Phase 3 and 3.5 remote-worker work on
2026-12-07 and confirmed the [permanent Windows direction](requests/2026-12-08-windows-primary.md)
on 2026-12-08.

The [migration checklist](windows-local-migration.md) records the original
Mac inventory, remaining transfer checks, and acceptance of Windows-local
image generation and Gallery retrieval. Phase 4 functionality was accepted
on 2026-12-08 after three consecutive real runs with zero manual fixes.
Phase 5 [production verification](tasks/p5-01-windows-production-exit/task.md)
recorded three consecutive technical runs with five retrieved originals.
The Phase 6 release `fd06cc7` ran under the existing `AIDrawingBackend` service.
The [production cutover evidence](tasks/p6-09-windows-production-exit/evidence.md)
records the approved Git tree, the SQLite backup, the updated MCP binding and
delayed automatic service startup after reboot.
The [Phase 6 recipe exit](roadmap/PHASE-6.md#exit-and-demo) met its technical
gate with three consecutive production runs and zero manual fixes. See the
[MCP catalog audit](mcp-windows-audit.md#catalog-history) and
[direct Backend checks](backend-windows-audit.md) for the baselines.

## Phase 6.6 unified Windows releases

CTY authorized [unified Windows deployment](roadmap/PHASE-6.6.md) and review
on 2026-12-17. The [first check](tasks/p66-00-first-check/evidence.md) records
the baseline. The Windows host now uses the unified coordinator. Follow the
[single-approval procedure](unified-releases.md) for routine updates. Check
the active version with `-Current` and the running Backend. Full phase exit
verification remains separate. Keep the automation paused.
The [project Patreon Skill](../publisher/codex/patreon-publish/SKILL.md)
and its [Gallery reference](../publisher/codex/patreon-publish/references/gallery.md)
supply the instructions for the user installation and the Codex task.
Codex controls the trigger. The release checks file copies only.
Legacy HTTP access remains available for open operations.

## Phase 6.5 accepted by CTY

After [independent review of the original Phase 6.5 plan](roadmap/reviews/PHASE-6.5.r3.md),
CTY chose to switch releases through the existing Windows service and verify
its Git and directory access during the one-time installation. The
[First check](tasks/p65-00-windows-first-check/evidence.md) records the approved
incumbent and observed rollback.
The [release foundation](tasks/p65-01-release-foundation/task.md) adds held
Backend admission and installation-time staging. The
[managed activation implementation](tasks/p65-02-managed-activation/task.md)
adds recipe handoff, an approved bootstrap and journaled routine activation.
CTY confirmed on 2026-12-10 that the Windows acceptance checks passed in
testing on 2026-12-09. See the [owner acceptance record](PROGRESS.md#phase-65-owner-acceptance).

## Phase 7 technical exit met

The [Phase 7 plan](roadmap/PHASE-7.md) follows CTY's decision to check service
readiness at startup and defer model and workflow resource checks to the
operations that use them. The Windows ComfyUI service now runs from
`E:\AI-Drawing-Service\ComfyUI` on NTFS, and model publication uses
`E:\AI-Drawing-Service\ModelPublication`. The migration passed Windows
service restart, MCP health, authenticated Civitai download, CUDA generation
on the RTX 4070 Ti, and Gallery PNG readback. The Phase 7 reboot verified
E: readiness ahead of delayed automatic service startup. CTY approved
proceeding on the installed Windows service path
while Phase 6.5 verification was pending. The plan passed
[Claude review round 2](roadmap/reviews/PHASE-7.r2.md). The
[First check](tasks/p7-00-windows-first-check/evidence.md) confirmed the active
legacy bindings, reproduced the old pre-launch gate and started the isolated
stack with empty model roots. The [implementation plan](../plans/phase-7-implementation.md)
uses the gaps observed on Windows.

CTY approved exact release `75418e7818b880e99357a87bd57ee2544f03330c`.
The Phase 7 cutover put the existing Windows Backend and the fresh Codex MCP
registration on that revision. The [production acceptance record](tasks/p7-06-windows-production-exit/evidence.md)
covers activation and the registered-service demonstration. The three
production verification runs passed with zero manual fixes and retrieved
canonical Gallery originals `3964`, `3965` and `3966`. The check also
verified a fresh Civitai publication to E: and confirmed the approved
Backend revision, CUDA and original Gallery bytes after reboot.

## Phase 8 accepted by CTY

The [Phase 8 Civitai-to-template implementation](roadmap/PHASE-8.md) is on
`main`. Its [Windows candidate First check](tasks/p8-00-first-check/evidence.md)
retrieved three original PNGs and recorded the owner's visual verdicts.
An isolated draft/save/reuse check also passed. CTY confirmed the formal
acceptance result of 3/3 on 2026-12-10. The running local Windows service
still uses Phase 7 while CTY is away from the computer. See the
[owner acceptance record](PROGRESS.md#phase-8-owner-acceptance).

## Phase 9 in implementation

CTY authorized [shared image styles](roadmap/PHASE-9.md) implementation on an
isolated Windows candidate before the local production service can switch to
Phase 8. Production activation remains subject to exact-revision approval.
The [Windows rehearsal](tasks/p9-01-shared-image-styles/evidence.md) verified
shared MCP saves, Workbench authoring, a real two-image Backend draw with
canonical originals, and recipe recovery readback after legacy retirement.
Native Discord interactions and the paired production transition are pending.

## Phase 10 in implementation

CTY authorized [daily Patreon publishing](roadmap/PHASE-10.md) in parallel
with Phase 9 acceptance. The Windows candidate unifies manual Gallery approval,
ordered post batches and publishing status across Workbench, Discord and MCP.
The [First check](tasks/p10-00-first-check/evidence.md) established the tier-locked
editor flow and a 60-image working cap. Candidate verification includes an
isolated SQLite migration and predecessor recovery before proposing an exact
production release. [Windows candidate verification](tasks/p10-candidate-verification/evidence.md)

## Workbench Series Generator and Discord candidate

The [Series Generator](series-generator.md) adds a local combination list,
series previews and durable single-image dispatch. The
[Windows candidate checks](tasks/series-generator/evidence.md) used isolated
storage and CUDA ComfyUI. The Workbench generator and one-time import are active
on Windows. The next candidate adds saved selection presets and optional owner-only
Discord commands. See [release setup](setup.md#discord-series-release).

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

Phase 3 paused before its worker acceptance run. Phase 3.5 remains paused.

## Windows-local video

CTY accepted the exploratory ComfyUI trial on RTX 4070 Ti. Wan 2.2 and FILM
produced a 512 × 512, 49-frame H.264 MP4 at 16 FPS. The
[p4-01 task](tasks/p4-01-local-video-workflow/task.md) records the fixed profile
and implements Backend admission and model binding. The
[p4-02 task](tasks/p4-02-recording-mcp/task.md) adds MCP submission, final MP4
validation, and Gallery provenance. The
[p4-03 preflight](tasks/p4-03-windows-local-exit/task.md#cpu-only-preflight-2026-12-08)
verified the native Windows Backend, `ffprobe`, Codex MCP and a migrated Gallery
PNG with generation workers disabled. It provisioned the fixed video resources
and resolved an installed image resource pair. CTY confirmed RTX 4070 Ti as the
formal Windows target. The live prerequisite passed with the resource-ID image
and retrieval of both PNG originals. The first series attempt exposed a transient
status gap during recording. The restarted series opened all three source PNGs
and final MP4s from their Gallery records. CTY deferred assessing visual fidelity.
The verified Windows candidate used base commit `5d890901` and local Phase 4
changes. See the
[live p4-03 record](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08).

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

## Phase 2 source and verification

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

Phases 0–2 are complete. The [roadmap](roadmap/ROADMAP.md) retains the paused
worker scope and exit criteria for reference.

`resource_register` handles Civitai-known local files. Phase 5 admits verified
Anima output from its owned training job.
Keep the canonical `main` checkout, current stack, models/data/outputs/Gallery
records and existing runtime lock. Verification and phase rules remain in
[AGENTS](../AGENTS.md), [verification](decisions/verification.md) and ROADMAP.
History and detailed evidence live in [PROGRESS](PROGRESS.md) and the task links.
