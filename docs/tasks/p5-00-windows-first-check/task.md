# Phase 5 first check — Windows Anima

On 2026-12-08, the Phase 4.5 release `8b1c91a48e4359ae242e110d7865e81a6ae78f11` ran
on an isolated Windows Backend with a SQLite snapshot, a verified copy of the
owner dataset and the production host's CUDA ComfyUI. Both data watchers were
disabled in the trial. The registered MCP implementation was pointed at the
trial Backend. The production Backend's preflight had failed because its
LocalService deployment lacks the trainer bindings.

## Training

- `first_test` had 20 images, 20 nonempty captions and trigger `hnkblue` in
  every caption. Both dataset and profile hashes matched the production reads.
- Resource `86` is Anima v1.0. Its file hash
  `bd43b7cffe1ed1153d9c41e7beb2f18cb1273eafbaa3af3edd6a173dc90a006e`
  matched both the catalog and preflight. The recipe's Qwen text encoder and
  VAE hashes also matched the two local files used by the generation graph.
- Trainer `sd-scripts` revision `c162e9039cc3228057b3fc6ae64ce770b87ab9bf`,
  Python 3.10.11, PyTorch 2.6.0+cu124 and Accelerate 1.6.0. The local Qwen and
  T5 tokenizers loaded offline. The bounded recipe used 768px, batch size 1,
  BF16, a frozen text encoder and 20 optimizer steps.
- Job `e61e7300-254d-4ef7-8f70-4712bd4e2694` ran for 58 seconds and produced
  183,607,768 bytes in
  `hnkblue_anima_phase5_first_check__20261208T102018Z`. Validation then failed
  with `invalid_lora_output` because the artifact contains 280 scalar F32
  `.alpha` entries. A separate safetensors read verified those scalars and
  their 280 matched LoRA pairs. Its SHA-256 is
  `4a5ee0f229bfb52a11198bc96ae9ecc840acf307c00f0895a1fa3c8c42cdd9ca`.

## Generation and original retrieval

The baseline used two manual workarounds after the failed validation. The
validated file was copied into a fresh directory in the shared NTFS LoRA root.
The smoke wrapper requires a completed training job, so a separate MCP custom
workflow used the exact nested filename advertised by local ComfyUI.

Generation job `af8b1859-fa1b-48fb-b1b8-c6c1f3b78dce` produced trial Gallery
SaveImage artifact `3940`. The 512 × 512 PNG obtained through `gallery_get`
matched the recorded file by SHA-256. Its embedded prompt graph confirmed
`LoraLoaderModelOnly` used the trained file at strength 1. The custom request
used MCP's default positive prompt, so this artifact is evidence of loading
and retrieval.

A direct validation probe using the slash-delimited form of the same loader
name returned HTTP 400 `value_not_in_list` with no ComfyUI prompt ID. The
Windows ComfyUI advertised the path with backslashes.

## Cancellation

Dedicated job `0faaf669-4862-4728-95c1-f32fb508d7cb` reached the running
trainer and returned canonical `cancelled`. Two Python descendants stayed
alive after the terminal response and were stopped by their recorded process
identities. The dataset was then available again. The run folder was
preserved.

## Implementation scope

Use the reviewed Phase 5 plan for catalog admission, recovery and name
selection. The first check adds three bounded corrections: validate Kohya
scalar alpha metadata, translate the nested loader name at the same-host
Windows generation boundary, and wait for the owned trainer process tree to
exit on cancellation. A managed-service run still requires administrator
configuration of the trainer bindings and their read access.

## Candidate verification

The Phase 5 worktree ran against the same isolated Backend data and CUDA
ComfyUI. Cancellation job `96f9942e-707e-4a13-bb7d-d9069a3175f5` reached
Accelerate and its Python descendants. The same ID returned `cancelled` with
zero remaining trainer descendants and no final or published LoRA. The
subsequent training run acquired the dataset lock and used the same dataset.

Job `e60b4f0a-0918-46cd-a321-6679a136ca43` trained for 59 seconds. CUDA
process samples showed the Python 3.10 trainer during optimization. Its
first completed status contained resource ID `98`. An exact MCP search for
`hnkblue_anima_phase5_e2e` returned that same ID and training provenance.
The final and published artifacts both had SHA-256
`69cb1191e6acb980ab53453c5138cc0c517fedaff4784cba72c126b956ba2e10`.

| Generation job | Trial SaveImage artifact |
| --- | --- |
| `6b7b9e9e-6070-457d-8285-246d554c0a85` | 3942 |
| `2fbc5c56-ab55-4ec6-97d5-31d527c51ff6` | 3944 |

Both distinct 512 × 512 originals came from the ordinary MCP `generate`
and `gallery_get` tools. The saved workflow and embedded PNG graph used the
same Windows LoRA name at strength 1. Each prompt included the `hnkblue`
trigger and the Gallery provenance matched resource `98` and its hash.
This was a technical run at 20 optimizer steps. The three-run production
series and owner assessment of character consistency are pending.

## Offline verification

- The Windows Backend candidate reported 645 passed, 82 failed and 1 skipped.
  The unchanged `main` checkout reported 627 passed, 82 failed and 1 skipped.
  All 82 failing test IDs matched.
- The Windows MCP suite reported 354 passed and 2 skipped. The Phase 4.5
  release reported 356 passed and 2 skipped. The net difference is three
  legacy smoke-wrapper catalog cases retired and one managed-publication
  recovery-hint case added. The registered Phase 5 catalog exposes 33 tools.
- The frontend reported 27 passing tests and a successful production build.
