# p2-15 · Series 1, sentence 1

**Technical sentence PASS; zero manual fixes.** [AID-279](/AID/issues/AID-279)
ran only **畫零之使魔的路易斯。** One generation, 16 counted registered-MCP calls,
two genuinely new full downloads, and one decoded PNG. This is **1 of 3** required
runs, subject to independent QA; it does not establish the Phase 2 exit or CTY acceptance.
Structured evidence: [run-1.json](run-1.json).

## Identity and boundary

- Native Coding issue `e69bf039-161d-4e99-8dc2-8071c3c199fe`; Paperclip run `9262d3f4-8d14-43e5-9f7b-bd24da390fcc`.
- Fresh session/thread `01a2406d-1e27-7bd3-bb39-20d7847eae9b`, from injected `CODEX_SESSION_ID`,
  `CODEX_THREAD_ID` and `PAPERCLIP_RUN_ID`; this issue did not resume an earlier sentence.
- Counted boundary: **2026-12-04T09:43:08.620714+00:00 → 2026-12-04T09:46:35.709741+00:00** (UTC),
  first sentence-specific search through final Gallery metadata read.
  PNG/graph verification finished `2026-12-04T09:47:01.133998+00:00`.
- Canonical `main`, source **`23df4090fa42c22404e6dcb095a4fe27f22bf11f`**;
  published pre-series `f64c820c`. Before and after, `git diff --exit-code
  5f2d9efb -- backend mcp-server frontend scripts worker discord-bot prompt_library
  style_presets` passed. No product/test edit or worktree; existing download-owner
  lock and unrelated work preserved. Coding did not push.
- Retained [p2-14 launch evidence](../p2-14-remove-unused-civitai/manifest.md)
  identifies Backend PID **3225**, launched from accepted `5f2d9efb` at
  2026-12-04 15:41:21 Asia/Taipei. The same process/start/cwd was observed.
  Preflight live OpenAPI retained 97 operations and no retired recipe routes;
  health was reachability only. The prior artifact read and this run's persisted
  binding/compiled graph establish the real recorded contract, separately from HEAD.

## New resources and actual downloads

Read-only preflight captured **all 88 resource records**, **278 safetensors paths**
under the configured host model tree, available files/forms and 33 registered
MCP schemas. Both selected versions, hashes and names had no pre-run resource
match; neither selected filename existed in the inventory. Actual durable jobs
then downloaded each complete body with **`download_verified`**, matching SHA-256,
**`resume_used=false`**, and new installed/verified registration rows. This is not
a filename-only claim or an acquisition that reused an existing file.

| Choice | Civitai model / version / file | New resource | Actual bytes | Durable download job |
|---|---|---|---|---|
| Illustrious XL 1.0 | 1232765 / 1389133 / 1291776 | **89** | 6,938,040,736 | `dl_d0805aec96bc407695a060dc257ed747` |
| Louise, Illustrious v1.0 (Sysdeep model) | 160527 / 1347977 / 1251367 | **90** | 170,537,980 | `dl_c004980f925f4607b94e8b04d7f5605f` |

- Checkpoint SHA-256: `735cf3fefcbdc4f7817f53247e38b836ffd27c7641af6d8daa21d245242cb4bd`.
- LoRA SHA-256: `3513c0de369b0836dd621a0a3e43cc40591a51a75ffb9846ac059c6ceba1ca10`.
- Both inspected as supported **Illustrious → sdxl**; safe search/inspection defaults
  stayed enabled. The selected versions were safe (checkpoint level 1, LoRA level 3).
  Public licenses are retained in the JSON and real resource rows. Use is personal,
  non-commercial. Both require credit; creators prohibit model derivatives.
- Download timings: checkpoint `2026-12-04T09:43:36.427690Z` →
  `2026-12-04T09:44:50.304742Z`; LoRA `2026-12-04T09:43:36.821149Z` →
  `2026-12-04T09:43:42.829863Z`. Installed paths are retained in JSON/raw evidence.

## MCP calls and recorded generation

Calls 1–4 of the SDK preflight (`health`, `list_resources`, all `resource_records`,
and historical `gallery_get(artifact_id=3884)` metadata only) precede the boundary.
They neither generate nor count as this sentence. The 16 counted calls were:

| # | Registered tool | Result |
|---|---|---|
| 1 | `civitai_search(query="Louise", resource_type="lora")` | Actual character candidates |
| 2 | `civitai_search(query="Animagine XL", resource_type="checkpoint")` | Considered, not selected |
| 3 | `civitai_inspect(version_id=1347977)` | Selected new Louise LoRA/file/trigger/license |
| 4 | `civitai_search(query="Illustrious", resource_type="checkpoint")` | Matching checkpoint candidates |
| 5 | `civitai_inspect(version_id=1389133)` | Selected new checkpoint/file/hash/license |
| 6 | `civitai_resource_acquire` | New checkpoint job/resource 89 |
| 7 | `civitai_resource_acquire` | New LoRA job/resource 90 |
| 8 | `wait_for_job` (LoRA job) | Completed; full body/hash, no resume |
| 9 | `wait_for_job` (checkpoint job) | Completed; full body/hash, no resume |
| 10 | `resource_records(resource_id=89)` | Installed/verified checkpoint metadata |
| 11 | `resource_records(resource_id=90)` | Installed/verified LoRA metadata |
| 12 | `generate(mode="template", resource_selection=…)` | One queued local job |
| 13 | `wait_for_job` (generation, 50 s) | Expected bounded timeout; status running |
| 14 | `wait_for_job` (**same** generation ID, 50 s) | Completed; image 4470/artifact 3885 |
| 15 | `gallery_get(artifact_id=3885, include_content=true)` | Actual PNG bytes and canonical graph/binding |
| 16 | `gallery_get(image_id=4470)` | Actual image metadata/locators |

Exact arguments, timestamps, results and SDK JSON-RPC messages are attached.
No direct Backend/ComfyUI/Civitai calls, shell downloads, service restarts,
DB changes, host intervention or corrective retry occurred inside the boundary.
The two acquisition calls used distinct retained idempotency keys.

Generation job **`9495fee6-bf29-4968-93bd-d240df3f0062`**, ComfyUI prompt
`5d985863-ee61-4c8e-927e-e1cc498c3add`. The Backend chose **`default_lora` / `sdxl`**.
Checkpoint node 4 → LoRA node 10 (`strength_model=0.8`, `strength_clip=0.8`) →
sampler node 3 and both CLIP encoders. The canonical artifact's
`resource_binding` matches the submitted resource IDs and compiled loader names;
the PNG's embedded workflow matches the persisted graph. No inference from the
legacy scalar LoRA field was used.

Exact input sentence is separate from the authored prompt. Submitted prompt:

> masterpiece, best quality, anime illustration, 1girl, solo, Louise Francoise Le Blanc de La Valliere from Zero no Tsukaima, long pink hair, pink eyes, black cape, white long-sleeved blouse, black pleated skirt, fully clothed, holding a wand, standing in a magical academy courtyard, gentle daylight, three-quarter view

The Backend prepended the complete selected trigger set, **`sysdeep_louise`**,
and persisted it in the effective prompt, application metadata and positive CLIP
node. Both resources report empty recommended parameter maps: no recommendation
was omitted. Effective settings: **768 × 1024, batch 1, seed 2541501 fixed,
24 steps, CFG 6, euler / normal, denoise 1**; explicit sampling overrides,
`use_workflow_defaults=false`, both resource-default application controls true.
Negative prompt and full root revision context are retained in JSON/raw evidence.

## Retrieved artifact and review scope

- Gallery image **4470**; canonical artifact **3885** (different ID namespaces).
- Gallery path: `2026-12-04/ComfyUI_00272_9495fee6_0.png`.
- [Actual Gallery PNG](http://127.0.0.1:8001/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png); host path
  `/Volumes/AI-Drawing-16T/ai-drawing/gallery/2026-12-04/ComfyUI_00272_9495fee6_0.png`.
- **972,149 bytes**, decoded static PNG **768 × 1024**, SHA-256
  `19a4b86bc416058c133b857bfa2cf0d87b96234f4df5c134e54b7637e4fbb3f1`. Returned bytes/length/hash, decoded dimensions,
  embedded workflow, persisted workflow and canonical resource binding matched.
- [Uploaded PNG](http://127.0.0.1:3100/api/attachments/858050c5-b27d-4383-9fa5-6304c430e0c4/content),
  artifact work product `838c5c2d-ed42-4027-8c22-d52e19092c29`.
- [Raw SDK/preflight/download/verification evidence](http://127.0.0.1:3100/api/attachments/523f7bbf-eeeb-4605-8bb2-bba5ac6f802c/content),
  work product `c188b6ce-2792-42b8-8638-58bb7b414c53`; ZIP **5,089,466 bytes**, SHA-256
  `0aa3d142a3403b7045fdbb2a1167496e5d77ec0b28e5133eb2adf07cf6f77156`. Raw evidence stays outside Git; secret-value audit passed.

| Original exit item | Current result | Verification boundary |
|---|---|---|
| D1 — three consecutive zero-fix runs | **Partial: sentence 1 PASS (1/3)** | Real registered MCP → Civitai body/hash/registration → Mac ComfyUI → recording/Gallery → decoded PNG, no mocks. Independent QA later. |
| D2 — CTY has seen all three images | **Pending** | No receipt or aesthetic judgement claimed. Producer owns direct image delivery and acknowledgement. |

No offline suites were run here: AID-281 owns the task's one final suite run.
This run verifies a running service, one real generation and actual artifact
retrieval. It does not claim test-suite or owner acceptance.

## Errors and limits

Before the boundary, the scratch SDK stream observer omitted `__aenter__` and
failed initialization; its protocol wrapper was completed before discovery or
product tool calls. A guessed host model root was absent, so effective configured
paths were read before inventory. These are retained preflight observations,
not hidden counted-run repairs. Inside the boundary the only error was the
normal bounded generation wait timeout; the next wait followed the same job,
with no resubmission. Zero product/manual fixes; blocker/rejection counts remain
zero for this series.

After retrieval, the first notification-orchestration tool source failed JavaScript
parsing before any command ran; the corrected invocation did not touch the product
or repeat generation. The actual Hermes handoff outcome is recorded below.
Sentences 2/3 were not selected or executed. The native continuation is
[AID-280](/AID/issues/AID-280) → [AID-281](/AID/issues/AID-281) →
[QA AID-282](/AID/issues/AID-282) → [Producer AID-283](/AID/issues/AID-283).

## Owner-media handoff

The authorized `paperclip-hermes-notify` handoff resumed mapped Hermes session
`20261204_163800_cd2d0ffe` for `discord:1562710701280202813`. Hermes reports that
it retrieved this existing PNG, matched its byte count/hash and returned a direct
`MEDIA` path, without regenerating. Its independent tool attempt returned
**`not_found: ["send_message"]`**; no Discord message ID or CTY acknowledgement
was returned. This proves handoff/preparation, not owner receipt. Producer retains
final direct delivery and judgment; no notification repair or replacement
image was attempted. [Actual handoff output](http://127.0.0.1:3100/api/attachments/ea45d4b4-3273-4bf8-8b99-7cc9a49c7b6d/content),
work product `c9d7216d-bba9-464c-aabc-eaea0fa122ea`.
