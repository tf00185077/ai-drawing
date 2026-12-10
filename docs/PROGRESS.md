# Progress

How the project got here, by phase. "Real run" means verified with real
Civitai/ComfyUI/Gallery, not offline tests. Details of any step are in the Git
history at the listed commit.

## Phase 0 — Clean foundation (done 2026-11-24)

`main` integrated, docs rebuilt in English, history and OpenSpec removed, every
test suite passing on Windows (Backend 2018, MCP 314) and later macOS.

## Phase 1 — MCP for agents (done 2026-11-26)

| Result | Commit |
|---|---|
| One envelope and one intent tool per action | `ef8302c` |
| Bounded `wait_for_job` with result locators (50 s) | `10d4593` |
| `health` and `list_workers` | `c5e10eb` |
| **Exit:** three consecutive real Mac flows (image + revision), zero manual fixes; CTY accepted the demo | `411544f` |

Baseline before Phase 1: 23 manual interventions per flow.

## Phase 2 — One-sentence image flow (complete 2026-12-04)

The fresh [completion mandate AID-264](/AID/issues/AID-264) is satisfied after
the completed [Producer closeout AID-283](/AID/issues/AID-283): independent QA
and separate acceptance cover p2-11 through p2-15, and CTY explicitly confirmed
all three exit originals, **“三張都看見了 而且可行”**. Product `bfc8c0c1`, reviewed
series-3 evidence `afe74809`, QA `9d8d4f3d`, technical publication `8d303bac` and
owner-receipt publication `4f3ab5d2` remain the accepted lineage. Overall closeout
adds documentation only; original failed series, counters and applicable checks
below remain unchanged. Phase order is unchanged. Phase 3 starts in the new
2026-12-07 round below, separately from this closeout.

| Result | Commit | Real run |
|---|---|---|
| First check by hand: search → key download → register → `default_lora` image; 20 manual interventions | `a9de233` | Yes, once |
| Private key file; key only on the final request | `24dad88` | No |
| Resource record with typed metadata and SDXL-group mapping | `211208a` | No |
| Bounded downloads: 8 GiB/file, 20 GiB free floor, safetensors, hash, no overwrite | `0508ac4` | No |
| Typed public allowlist for resource metadata | `3e70e04c` | No |
| Durable download jobs, truthful restart interruption | `d558acfb` | No |
| Civitai search and version inspect | `3156d87b` | No |
| Registered resource reads and reuse through MCP | `57a17555` | No |
| Generation from resource IDs (checkpoint + 0/1 LoRA) | `b2b27727` | No |
| Automatic trigger words and recommended parameters | `246c7f37` | No |
| Explicit local registration (p2-09) — stopped, unreviewed WIP | `9460a62` | No |
| p2-10: sentence 1 through real MCP to Gallery `4464` / artifact `3879`; 19 calls, eight explicit manual interventions; independent checklist QA passed | `9d6293e8` (delivery), `2fb83801` (QA) | Yes, once; not exit |
| p2-11a: Civitai delivery redirect allowed; first real MCP download, resource `84` | `96a81cea` | Yes, download only |
| p2-11b: MCP launcher directly executable; seven-call flow, zero fixes, Gallery `4465` | `127bc724` | Yes |
| Test cut: tests kept only for Phase 1–2 business logic and key functions (≈60,000 lines removed); acceptance becomes "no new failures" | 2026-12-04 | No |
| Fresh round from test-cut `718b1c73`: [AID-264](http://127.0.0.1:3100/AID/issues/AID-264); p2-11 current checklist independently confirmed and accepted | `b2041ca7` ([QA](tasks/p2-11-fix-blockers/review.md)); [Producer acceptance](tasks/p2-11-fix-blockers/acceptance.md) | Retained evidence; no rerun |
| p2-12 accepted and published: arbitrary resource-ID LoRA lists, ordered loader chain and complete provenance; no new failures against pre-task main | `4fabe470` (product), `7779c7ab` ([QA](tasks/p2-12-multi-lora/review.md)), `c6188a37` ([acceptance/publication](tasks/p2-12-multi-lora/acceptance.md)) | Yes: checkpoint `83` + LoRAs `82`/`80`, Gallery `4466` / artifact `3881`; eight MCP calls, zero fixes; not exit or aesthetic acceptance |
| p2-13 accepted and published: resource family/template selected from manifests and loader capacity; mapping-only Anima addition; no new failures against pre-task main | `8562b4f3` (product), `cd8bca92` (family), `709ad7ee` ([QA](tasks/p2-13-any-base-model/review.md)), `71efd4e0` ([acceptance/publication](tasks/p2-13-any-base-model/acceptance.md)) | Yes: Anima base `86` + LoRA `88`, Gallery `4467` / artifact `3882`; eight MCP calls, zero fixes, PNG retrieved; not exit or aesthetic acceptance |
| p2-14 accepted and published: Civitai services 23 → 8; 23 files, 28 HTTP operations and two registered tools removed; no new test failures, frontend build passed; CTY's deletion-only exception observed | `5f2d9efb` (product), `f572e0f7` ([QA](tasks/p2-14-remove-unused-civitai/review.md)), `f0050322` ([acceptance](tasks/p2-14-remove-unused-civitai/acceptance.md)/publication); owner delivery/start documentation published at `f64c820c`; [AID-277](/AID/issues/AID-277) done | Yes: checkpoint `83` + LoRA `82`, Gallery `4469` / artifact `3884`; one submission, ten MCP calls, zero product/host fixes, PNG retrieved and matched; CTY accepted this image through the [direct route](requests/2026-12-04-p2-14-delivery-and-p2-15-start.md); not a p2-15 run |
| p2-15 series 1 rejected: **D1 NOT MET / D2 PENDING**; exact sessions/order retained, one image only. Carry 1 task rejection, 1 aborted execution, 0 product fixes/failed blocker fixes | Evidence `f29c7b49` → `1540ccf9` → `a7212f33`; [QA](tasks/p2-15-phase-exit/review.md) `eda9087e`; separate [Producer disposition](tasks/p2-15-phase-exit/disposition.md). All product/test/workflow inputs equal accepted p2-14. Bounded [client correction AID-284](/AID/issues/AID-284) → [QA AID-285](/AID/issues/AID-285) → [Producer AID-283](/AID/issues/AID-283), before complete restart | Sentence 1: real MCP, both new verified downloads, Gallery 4470/artifact 3885, PNG retrieved; zero fixes. Sentence 2: client input aborted, zero generate requests. Sentence 3: NOT RUN. No p2-15 final suites/build or CTY receipt; no Phase 2 exit/aesthetic acceptance |
| p2-15a client ingestion accepted: complete request files/pipes, exact recoverable SDK client and full request/response records; correction attempt 1 passes without increasing stop counts | Coding `c330f915`, [QA PASS](tasks/p2-15a-client-transport/review.md) `613ecb0f`, separate [Producer acceptance](tasks/p2-15a-client-transport/acceptance.md) | Retained real non-saving `prompt_compose`, 48,357 argument bytes / 290,919-byte response, independently matched; original generation unsent. No product edit, generation, suites/build or owner receipt; original exit remains open |
| p2-15 series 2 rejected: **D1 NOT MET / D2 PENDING**, zero successful runs; counts now 2 rejections/2 aborts/0 product fixes/0 failed blocker fixes | Evidence `1808ec7c` → `897a5023` → `8e204a46`; [independent QA](tasks/p2-15-phase-exit/series-2/review.md) `b0172cd9`; separate [Producer disposition](tasks/p2-15-phase-exit/series-2/disposition.md). Product still equals accepted p2-14 | Real MCP: new checkpoint 92 failed `civitai_redirect_blocked`, 0 bytes; LoRA 93 fully verified. Zero generation/PNGs; sentences 2–3 NOT RUN. No final suites/build or CTY receipt; client correction stays accepted |
| p2-15b bounded checkpoint correction accepted: exact observed host added, protections retained; counts 2 rejections/2 aborts/1 product fix/0 failed blocker fixes | Product/actual launch `bfc8c0c1`, [Coding evidence](tasks/p2-15b-checkpoint-redirect/manifest.md) `7c12ce9c`, [independent QA PASS](tasks/p2-15b-checkpoint-redirect/review.md) `525bc44e`, separate [Producer acceptance](tasks/p2-15b-checkpoint-redirect/acceptance.md) | Same resource 92/version 1716055/file 1617984 completed through MCP: 6,938,040,682 bytes, SHA-256 verified/available. Backend 660 passed; MCP 334 passed/1 skipped/3 reproduced failures; frontend 27 passed/build passed. No generation/exit run; this file is existing inventory for future series |
| p2-15 series 3 accepted: **D1 MET / D2 MET**; Phase 2 exit complete; prior counters preserved | Published start `ca638f3a`; evidence `f99b123d` → `4a434ea8` → `afe74809`, [independent QA PASS](tasks/p2-15-phase-exit/series-3/review.md) `9d8d4f3d`, separate [Producer disposition](tasks/p2-15-phase-exit/series-3/disposition.md)/technical publication `8d303bac`; [owner receipt](tasks/p2-15-phase-exit/series-3/owner-receipt.md); product equals accepted bfc8c0c1 | Three fresh sessions,39 counted MCP calls,3 generations,2 new full verified downloads,0 manual fixes. Gallery4471/4472/4473, artifacts3886/3887/3888; both LoRAs/triggers and non-SDXL Anima proven. Final Mac Backend660 passed; MCP334 passed/1 skipped/3 baseline failures; frontend27 passed/build passed. CTY explicitly saw all three and assessed them **“三張都看見了 而且可行”**; no aesthetic score invented. No generation/QA/suites repeated for receipt closeout |

Lesson: ten tasks produced well-tested parts but no second real run; review rounds
reached nine rejections on one task. On 2026-12-03 CTY replanned the rest as
p2-10…p2-15 with real runs first ([ROADMAP](roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26)).
p2-11 then stalled on a "full suites pass" gate that `main` already failed (frozen
p2-09 and old tests); on 2026-12-04 CTY [cut the tests](requests/2026-12-04-test-cut.md)
and changed acceptance to "no new failures".

## Phase 3 — Remote worker (started and paused 2026-12-07)

[CTY's new mandate](requests/2026-12-07-complete-phase-3.md),
[AID-299](/AID/issues/AID-299), opens execution from owner-synchronized main
`be867a1b1adbdb571807a46492971c5dc6057e5d`, under the redefined
[Phase 3 scope](requests/2026-12-07-phase-3-scope.md). Today's worker proxy and
explicit worker target are the hand-run starting point. CTY reports worker
installation works; no real worker generation is recorded yet.

The first dispatched work is run-only [Mac preparation AID-300](/AID/issues/AID-300),
then [independent QA AID-301](/AID/issues/AID-301) and
[Producer preparation acceptance AID-302](/AID/issues/AID-302).
The [preflight brief](tasks/p3-00-first-check/preflight.md) preserves the
roadmap's real Windows First check before implementation specifications.
At intake, Mac Backend health and an idle Mac ComfyUI were observed, while the
configured Windows worker's direct status probe timed out. The evening window
is requested in a saved native question. The mapped Hermes relay was attempted
but returned `{"not_found":["send_message"]}` with no Discord delivery receipt;
the question is pending and no Windows window is confirmed.

No new offline suites, real generation, original artifact retrieval or Windows
acceptance is claimed by intake. Phase 3's authentication, transfers/resource
coverage, target rules, machine provenance, one-click startup and full real exit
remain to deliver. Phase 2's evidence and rejection/repair counts are unchanged.

Preparation candidate `f2202743` received independent [QA FAIL](tasks/p3-00-first-check/review.md)
`8a0e638c`: D3 falsely reports missing Anima encoder/VAE resource/hash coverage.
The original raw inventory already names encoder 29 and VAE 9/65/72/78 with
matching hashes; current verification stamps and dependency bindings are
separate gaps. [Producer disposition](tasks/p3-00-first-check/disposition.md)
rejects D3 and retains D1/D2/D4/D5 only within their stated observation limits.
One real Mac admission attempt returned HTTP 422 before a job; no image/original
or Windows run. Notes-only [Coding AID-303](/AID/issues/AID-303) → native
[QA AID-304](/AID/issues/AID-304) → separate acceptance on
[AID-302](/AID/issues/AID-302) is the bounded correction path, with no product
implementation or rejected-evidence push. Counts: 1 QA rejection / 0 delivered
repair attempts / 0 failed blocker fixes; evidence-correction attempt 1 pending.

A new human-only sequencing question on AID-302 asks CTY to resolve the existing
resource-ID/worker rejection versus First-check-before-implementation; no
exception is inferred. The original AID-299 availability question remains
pending. Hermes recovery reused the mapped conversation and returned the same
`{"not_found":["send_message"]}`; no Discord message ID or successful receipt.
No window is confirmed or scheduled. Producer verified original ZIP/member
digests and source/evidence consistency, without repeating services, generation,
model hashing or suites. All Phase 3 Windows exit items remain outstanding.

R1 evidence correction `752b0b65` subsequently passed independent
[QA AID-304](tasks/p3-00-first-check/correction-1/review.md) `ad0bbe24` and
[separate Producer acceptance](tasks/p3-00-first-check/correction-1/acceptance.md).
Producer matched the original ZIP/nested hashes and four uploaded Markdown
documents to exact committed bytes. All five preparation observations are now
accepted within their limits; the historical D3 rejection remains. Counts are
**1 QA rejection / 1 accepted evidence-correction attempt / 0 failed blocker
fixes**. No generation/readiness/Windows success, suites or live checks are added.

The planned Windows continuation was [Coding AID-305](/AID/issues/AID-305) →
[QA AID-306](/AID/issues/AID-306) → existing Producer acceptance on
[AID-302](/AID/issues/AID-302), with a [run-only brief](tasks/p3-00-first-check/windows/task.md).
The API refused a new Producer child with `409 delegation_cycle`; acceptance
continues on its existing card instead. AID-305 is natively blocked by AID-302
until the two existing human-only sequencing/window questions are answered.
AID-302 waits in review with the saved interaction; no duplicate cards, invented
window or schedule. At authorized release, remove that hold before setting
AID-302 to depend on AID-306. Accepted publication covers documentation only in
public origin/main; the exact pushed/read-back SHA is recorded on AID-302.
Full Phase 3 exit remains outstanding and Phase 3.5 stays deferred.

CTY subsequently [paused worker work](requests/2026-12-07-windows-local-inventory.md)
to prioritize resource and Mac-binding inventory for operating directly on
Windows. The board cancelled both former human-only questions at 04:12:55 UTC;
their answer arrays are empty. The [pause disposition](tasks/p3-00-first-check/pause-disposition.md)
supersedes the pending-question continuation above without changing accepted
preparation `0e681639` or its verdicts. AID-302 retains the execution hold;
AID-305 remains blocked on AID-302 and AID-306 on AID-305. Explicit CTY direction
is required to resume; no timer, replacement question or worker work is opened.
The attendance clarification is captured separately and does not establish
unattended access. Counts remain 1 QA rejection / 1 accepted evidence correction /
0 failed blocker fixes. This state reconciliation adds no service check,
generation, original-image retrieval or Windows acceptance. Phase 2 history
and counts remain unchanged; no new memory topic is needed for current state.

Phase 3.5 worker maintenance is also paused. Its previous scope included
Mac-driven project, ComfyUI and node updates, fresh installs and same-project
checks. The [backlog](tasks/BACKLOG.md) retains queue and multi-worker work.

## Phase 4 — Windows-local image-to-video (functionality accepted 2026-12-08)

[p4-01](tasks/p4-01-local-video-workflow/task.md) made the fixed Wan 2.2 and FILM
profile Backend-owned and bound the verified local resources.
[p4-02](tasks/p4-02-recording-mcp/task.md) added the `image_to_video` MCP tool,
MP4 validation and Gallery provenance.

The [Windows image prerequisite](tasks/p4-03-windows-local-exit/task.md#live-windows-image-prerequisite)
produced a resource-ID image and retrieved both its original PNG and a migrated
Phase 2 PNG through MCP. The
[formal exit](tasks/p4-03-windows-local-exit/task.md#formal-technical-results-2026-12-08)
then passed three consecutive real runs on the Windows RTX 4070 Ti with zero
manual fixes. Every original PNG and final MP4 was retrieved and opened. CTY
accepted the functionality and deferred visual assessment.

The verified candidate used base commit `5d890901` plus local Phase 4 changes,
including the Gallery path and queue recording fixes. Targeted offline checks,
running-service checks, generation and artifact retrieval are recorded in
[p4-03](tasks/p4-03-windows-local-exit/task.md).

## Phase 4.5 — Windows migration and verification (exit met 2026-12-08)

The [Windows candidate checks](windows-local-migration.md#phase-45-candidate-verification)
covered 52 direct Backend operations, the 34-tool MCP catalog, Civitai
registration, native Discord fixtures and trainer readiness. Release `8b1c91a`
met the [production exit](windows-local-migration.md#phase-45-production-acceptance)
with two consecutive resource-ID image runs, original retrieval, direct
Gallery exports and a linked MP4 recheck.

## Phase 5 — Windows-local LoRA training

The [production check](tasks/p5-01-windows-production-exit/task.md) ran three
consecutive training, registration and generation flows on `8766df2` and
retrieved five original images. A separate cancellation confirmed that the
owned trainer processes exited and released the dataset lock. Trained LoRA
`97` supplied the Phase 6 production recipe acceptance runs.

## Phase 6 — Prompt recipes (technical exit met 2026-12-09)

The managed Windows Backend activated the approved recipe release `fd06cc7`
through the existing boot service. Three consecutive real production runs
saved Workbench recipes and used `generate_from_recipe`, `wait_for_job` and
`gallery_get` with zero manual fixes. The canonical originals were artifacts
`3956`, `3957` and `3958`. Workbench save and reload, named replay and base-only
replay were verified separately. [Production exit evidence](tasks/p6-09-windows-production-exit/evidence.md)

## Phase 6.5 — Approved Windows release deployment

The [reviewed plan](roadmap/PHASE-6.5.md) opens its Windows First check after
the Phase 6 exit. CTY chose direct use of the existing service. The
[First check](tasks/p65-00-windows-first-check/evidence.md) records the managed
incumbent and staging-failure recovery as the deployment baseline.

The [release foundation](tasks/p65-01-release-foundation/task.md) and
[managed activation](tasks/p65-02-managed-activation/task.md) are implemented.

### Phase 6.5 owner acceptance

CTY confirmed in Codex on 2026-12-10 that the following Windows acceptance
checks passed in the owner's testing on 2026-12-09 Asia/Taipei.

- One-time installation on the existing Backend service, including the
  ordinary operator's submission path, the service account's Git and NTFS
  access, and the initial confirmed release with admission control.
- Three consecutive switches to distinct approved revisions through the
  same service with zero manual fixes. Each switch included MCP recipe
  generation, original Gallery PNG retrieval and data continuity. The
  series included a Workbench recipe exported before approval and
  retained through the switch.
- Automatic startup on the confirmed revision after a Windows reboot.
- Automatic rollback after a candidate failure, with the active revision
  and data checked after recovery, and recovery from an interrupted switch.

## Phase 7 — Windows service startup (technical exit met 2026-12-09)

CTY approved and deployed `75418e7` to the existing Windows Backend service
and Codex MCP registration. The registered-service demo started with empty
model roots and an unavailable optional utility, returned the expected Anima
dependency error, and generated an SDXL image after adding the model during the
same service lifetime. Civitai resource `106` completed a fresh verified
publication to E:.

All three consecutive production runs had zero manual fixes and retrieved
Gallery originals `3964`, `3965` and `3966`. E: was available before the
services started automatically after reboot. The new MCP session opened
the approved release and retrieved artifact `3966` with the same SHA-256.
[Production acceptance evidence](tasks/p7-06-windows-production-exit/evidence.md)

## Phase 8 — Civitai-to-template candidate verification

The 2026-12-10 Windows First check reproduced three supported-family Civitai
sources and retrieved all originals. The owner judged two matches and one
different image in the same style. One original required the MCP locator
because it exceeded the inline limit. A separate real draft/save/reuse
fixture passed on the candidate. [First check](tasks/p8-00-first-check/evidence.md)

### Phase 8 owner acceptance

CTY confirmed in Codex on 2026-12-10 that Phase 8 passed formal acceptance
at **3/3**. This count is owner-reported. The local Windows Backend and
registered MCP binding still use Phase 7 because CTY is away from the
computer. CTY authorized Phase 9 implementation before that local cutover.

## Phase 10 Windows candidate

On 2026-12-10, the Phase 10 branch integrated Gallery approvals, ordered daily
batches, Workbench, MCP, Discord and the local Patreon publisher. The named
additive release was rehearsed on native Windows with a held Backend child
and a rollback to the predecessor using the same SQLite data. Existing rows,
the synthetic Gallery original and publishing rows survived recovery.
[Candidate verification](tasks/p10-candidate-verification/evidence.md)
