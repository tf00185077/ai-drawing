# Phase 6 Windows First check

Checked on 2026-12-09 (Asia/Taipei) before writing implementation tasks. The
[Phase 5 production series](../p5-01-windows-production-exit/task.md) completed
three technical runs. Character fidelity remains for CTY to assess.

## Running service

The healthy managed Backend on port 8001 ran `8766df2069f1361f8535a600d1598f927aa4a020`.
ComfyUI on port 8188 reported CUDA on the RTX 4070 Ti. The effective worker
URL was empty.

| Source | Effective location |
| --- | --- |
| DB | `E:/windows-data/ai-drawing-backend/phase-4-5-20261208-150256/auto_draw.candidate.db` |
| Prompt Library | `E:/windows-data/ai-drawing-backend/data/windows-services/prompt-library` |
| Presets and sidecars | `C:/Program Files/AI Drawing Services/release/style_presets/agent` |
| Template graphs and manifests | `C:/Program Files/AI Drawing Services/release/backend/workflows` |

The library root is external. Keep its entries and categories there at
cutover. The deployed release has no Git metadata and the service has read and
execute access to it. Recipe writes need access to a Git checkout.

| Selected resource | Verification | Registered and measured SHA-256 |
| --- | --- | --- |
| Anima v1.0 base 86 | Installed, available, true | `bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e` |
| `hnkblue_anima_phase5_exit_01`, LoRA 97 | Installed, available, true | `65243460c503509be75901a33861f1065157204de391b82ecf13ae0e7eedf7e2` |

The deployed `sha256_for` read both exact files with a fresh scratch cache.
Base 86 took 3.78 seconds for 4,182,218,328 bytes, and LoRA 97 took 0.17 seconds
for 183,607,760 bytes. Their file identities stayed stable. LoRA 97's trigger
is `hnkblue`.

## Legacy inventory and hand conversion

The deployed store scanned copies. The external library reported finalized
comma-atomic validation and enforcement. It contains five combinations, three
flagged variable templates, 43 categories, no scan diagnostics and no archived
combinations. Three categories were archived. The copied presets include 13
details with matching index entries, 28 named profiles, one base graph, 29
sidecars total, and 13 notes plus the template. Every sidecar structurally
matched its selected source graph. Deployed sidecar bytes use CRLF and their
Git blobs use LF. The Shattered Dreams candidate note marks it for
re-verification.

`niji基礎瑟瑟` revision 2 returns its original spaced renders on detail, while
compose renders the frozen atoms with nine fewer post-comma spaces in positive
and fourteen fewer in negative. Retain both. Nine preset/profile surfaces
produce blank comma slots in legacy composition. Retain raw preset strings
and detail metadata the old parser does not project.

The sample is `portrait-detail` revision 2 plus `digital-painting-a/warm-pastel`.
The combination has five positive literals, weight 1 at orders 10, 20, 30,
40 and 50, and an empty negative lane. Its stored prompt is
`1girl, {人物}, {風格}, solo, {細節}`. Substitution gave
`1girl, hnkblue, watercolor illustration, solo, orange hair, in a sunlit garden`.
Legacy compose assembled base, prefix, content and suffix in order and joined
base and profile negatives. The copied Backend renderer reproduced the
composed strings exactly. An omitted profile with whitespace content gave
the base text and settings.

The candidate used exact template `anima`, base 86 and an explicit empty LoRA
list to preserve the preset's binding. The legacy Qwen encoder and VAE matched
the template-fixed components. Some other presets bind ambiguous files or
unsupported encoders, such as `soft-mist-skin-anima`. Keep their raw compose
and replay behavior and require explicit binding for an editable image recipe.

The candidate used `sa_solver_pece`, `simple`, 24 steps, CFG 4.5, denoise 1,
512 × 512, batch 1 and fixed seed `61209`. The size and seed were explicit
First check inputs. Explicit steps and CFG won over profile defaults of
30 and 4. Replay retained the sidecar's 1024 × 1024 and seed 1241472295.

## Generation and original retrieval

| Operation | Completed job | Canonical SaveImage | Retrieved original |
| --- | --- | ---: | --- |
| Preset replay | `8549db43-699a-43c8-83dc-b3a1f52de5e0` | 3952 | 1024 × 1024, 1,183,081 bytes |
| Candidate via `POST /api/generate/` | `aba32f9d-e126-4d76-812c-afef5850e019` | 3954 | 512 × 512, 462,990 bytes |

The original URLs returned PNGs with the recorded lengths and dimensions.
Replay's recorded graph equals the selected ten-node sidecar graph. The
deployed sidecar SHA-256 is
`73c80b37b2c8af8133d71a2641a1bdfb0586d0cc8d06a84c82e9c5696e3c2673`.
The candidate graph and binding matched both prompts, exact resources, fixed
components, and all explicit sampler and latent settings. The legacy service
also recorded one preview per job. Both jobs completed with zero unplanned
manual fixes. The manual conversion and direct API calls were planned First
check steps. These are baseline jobs outside the Phase 6 exit series.

## Workflow and binding inspection

| Template | Minimum LoRAs | Strength fields | Anima fixed encoder |
| --- | ---: | --- | --- |
| `default` | 0, maximum 0 | | |
| `default_lora` | 1 | model and CLIP | |
| `anima` | 0, maximum 0 | | `qwen_3_06b_base.safetensors` |
| `gen_txt2img_anima_lora_model_only` | 1 | model | `qwen_3_06b_base.safetensors` |
| `gen_txt2img_anima_lora_model_only_multi_lora` | 3 | model | `anima_baseV10_txt.safetensors` |

Live forms expose sampler and latent defaults, filename selectors and live
ComfyUI choices. They omit LoRA controls. Offline Windows graph compilation
checked explicit settings, sampler values, size and ordered LoRA expansion.
ComfyUI advertised both encoders and the fixed `qwen_image_vae.safetensors`.
An empty negative uses an empty string because null keeps the graph default.
The Phase 5 resolver streams a managed LoRA on each resolve. Recipe submission
needs a non-streaming path that retains managed ownership and native Windows
locators. Production resources 86 and 97 fit the single-LoRA Anima graph.
No project regression suite ran as part of this First check.
