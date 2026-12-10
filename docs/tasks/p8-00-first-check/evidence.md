# Phase 8 First check

**Status at the check: Windows candidate First check completed on 2026-12-10.**
See the later [owner acceptance record](../../PROGRESS.md#phase-8-owner-acceptance).

The [Phase 8 plan](../../roadmap/PHASE-8.md) governs this check. The isolated
candidate used source `44adebe811261fcec8c4f95526e74c92c30047a2`, a Windows
RTX 4070 Ti, separate loopback Backend and CUDA ComfyUI processes, and
an isolated SQLite database, model directory, recipe checkout and Gallery.
Fresh MCP stdio sessions used the registered command and arguments with
the candidate source and local endpoints. They exposed 31 tools, including
image-page acquisition, draft recipe generation and `recipe_save`.
The running Windows service and normal MCP binding remained on Phase 7
`75418e7818b880e99357a87bd57ee2544f03330c`.

## Procedure

On Windows, pick three Civitai image pages of supported families with
published settings, including a Pony or Illustrious example. Use these MCP
steps for every case.

1. `civitai_resource_acquire`, then `wait_for_job`.
2. `generate(mode="template", resource_selection=..., prompt=..., seed=..., ...)`
   with the published settings, then `wait_for_job`.
3. `gallery_get`.

The three cases used exact checkpoint version IDs, the `default` txt2img
template, a fixed seed, and explicit resource selection with automatic
trigger words and recommendations disabled. The isolated SDXL fixture was a
copy of the existing model file prepared before the run. MCP verified the
file against the provider fingerprint and registered or reused it. The
candidate downloaded and verified Illustrious XL 2.0 from Civitai.

A manual fix is defined in the [phase rules](../../roadmap/ROADMAP.md#phase-rules).

## Results

| Civitai page | Published inputs applied | Unsupported or absent input | Owner visual verdict | Manual fixes |
| --- | --- | --- | --- | --- |
| [2078270](https://civitai.com/images/2078270), balloon hot dog, SDXL version `126601` | Positive and negative prompts, seed `1275644649`, `dpmpp_2m` / `karras`, 30 steps, CFG 7, 1024 × 1024 | No unapplied generation field reported | Differs. The owner recognized the same style. No causal setting was identified. | 0 |
| [2113889](https://civitai.com/images/2113889), hourglass miniature city, SDXL version `126601` | Positive and negative prompts, seed `1130841278`, `dpmpp_2m_sde` / `karras`, 53 steps, CFG 8, 1080 × 1080 | No unapplied generation field reported | Matches | 1 for original retrieval |
| [67392699](https://civitai.com/images/67392699), watercolor river, Illustrious version `1546777` | Positive prompt, seed `1444981605`, `euler_ancestral`, 25 steps, CFG 3.5, 1216 × 832 | Published `clipSkip=2` was unapplied. No negative prompt or scheduler was published. Used an empty negative prompt and the template's `normal` scheduler. | Matches | 0 |

The owner's visual assessment was provided in Codex on 2026-12-10. The river
case also reported page fields such as creation date, base model label,
draft status and quantity, with duplicate width and height keys. These
fields were unnecessary for the single-image test. The applied dimensions
and sampling settings were verified against the compiled Gallery workflows
and decoded PNGs.

### Acquisition, generation and original retrieval

| Source | Download job / resource ID | Generation job | Isolated Gallery original / retrieval |
| --- | --- | --- | --- |
| 2078270 | `dl_a42ff07f69704cfe9ebeeecc4cfa480e` / `2` | `bd81bae9-f678-4887-91cc-c7907022c804` | `1`, 1,028,453 bytes via MCP inline, SHA-256 `2067f4fb3db0aebe6c04d7c660540c4bda53eb29f1050ae45d95b53febc73943` |
| 2113889 | `dl_a5cd566e77a549babe8bf9b25e00cb83` / `2` | `2b9c31ea-bf63-46b6-a2de-08ac904b3e41` | `2`, 2,339,072 bytes via the MCP locator and a local byte read, SHA-256 `12df13188ba873ca87cc6e6ee72ddd8c983a00e5027132ab285bf13c59243c2d` |
| 67392699 | `dl_27d7525b3d734748856bd3216d1c0aac` / `1` | `79bbc914-50c2-4f26-9926-41189908ce0e` | `3`, 1,527,845 bytes via MCP inline, SHA-256 `83b86df70cd35dc9bc3a7a946641b9c95f865bc724fa3fcc802f2a7f3603b4e3` |

Resource `2` used verified SDXL checkpoint SHA-256
`31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b`.
Resource `1` was a new 6,938,040,286-byte download with verified SHA-256
`2337449913e911cb3130558a9662527393afb05acea76ca6bc701a310605e6f6`.

**Baseline manual-fix count: 1.** For source 2113889,
`gallery_get(include_content=true)` returned `artifact_content_too_large`
because the original exceeded 2 MiB. A metadata-only MCP call returned the
locator for artifact `2`. The acceptance operator read and verified the
original bytes at that locator. This host read falls outside the skill's
inline-only retrieval step and counts as one manual fix. No generation or
download was resubmitted. Normal waits reused the same job IDs.

### Supplementary recipe smoke check

The isolated candidate also generated a fixed-seed draft with the replaceable
subject “a red ceramic teapot”, saved the canonical PNG through `recipe_save`,
and reused recipe `p8-smoke-teaware` revision `1` with the same subject and
with “a blue porcelain mug”. This controlled fixture exercises save and reuse
independently of the Civitai visual decisions.

| Step | Generation job | Isolated Gallery original |
| --- | --- | --- |
| Draft and save source | `e11e0bff-834f-4a6e-aaca-85878136d0cf` | `4` |
| Same-subject replay | `826f384d-1964-47cf-b207-d9a99c8364c5` | `5` |
| Changed-subject reuse | `c9256273-589a-4443-ba2d-bf0a4dc1720b` | `6` |

All three 640 × 512 originals were retrieved through MCP inline. The first
two matched byte-for-byte with SHA-256
`cbb510b11ba151aeb558a5eca44dc8e5313e1baddde5517b24823cc402927ff1`.
The third kept seed `1012312809` and the surrounding style fragments while
substituting the subject. The saved recipe stayed at revision `1` and its
file bytes stayed unchanged. The verifier corrected its expected whitespace
delimiter and reread the same three jobs and artifacts. It submitted no
duplicate jobs. This smoke check does not count as a production exit run.

### Offline regression checks

| Windows check | Candidate | Phase 7 baseline on the same host |
| --- | --- | --- |
| Backend, full | 713 passed, 82 failed, 1 skipped | 695 passed, the same 82 failures, 1 skipped |
| MCP, full | 338 passed, 2 skipped | 335 passed, 2 skipped |
| Frontend | 32 passed, build passed | No frontend source diff in the candidate |

The failed Backend case IDs reproduced on the exact Phase 7 baseline. The
focused Phase 8 rerun had 170 Backend passes with three reproduced baseline
failures and 154 MCP passes. The native Windows Python environment lacked
`pytest-timeout`. The pytest runs used a 60-second fault-handler setting.

## Gate

The three First check generations, original retrievals and visual verdicts
are recorded. The differing image had no identified missing setting. The owner
accepted the image whose published clip skip was unapplied. The evidence does
not establish a clip-skip implementation requirement.

The published skill still needs a defined recovery for an original larger
than its MCP inline limit before such a case can count as a zero-fix run.
At this check, the formal series had **0 of 3 runs**. CTY subsequently
reported [formal acceptance at 3/3](../../PROGRESS.md#phase-8-owner-acceptance).
