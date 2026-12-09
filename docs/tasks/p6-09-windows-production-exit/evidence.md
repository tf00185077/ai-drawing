# Phase 6 Windows production cutover and exit evidence

The managed Windows Backend switched from Phase 5 to Phase 6 on 2026-12-09
(Asia/Taipei). The technical exit met the three-consecutive-run requirement
with zero manual fixes in the counted series.

## Review and activation

- CTY approved the prepared cutover in Codex chat. The approved Git tree was
  `c0d10777aa91e3e7736aee4b59a2a7492c80c8c9`, based on `c9964c2`. The
  review receipt covered 18 converted recipes and 29 retained replay graph
  sidecars. The cutover diff, conversion inventory, retirement patch and
  Discord baseline matched the receipt hashes.
- The first elevated attempt stopped during `git clone`. Windows PowerShell
  5 turned Git's stderr progress into `NativeCommandError` under the reviewed
  wrapper's redirection and error settings. Automatic rollback restored the
  healthy Phase 5 Backend at `8766df2`. The failed checkout was preserved as
  `production-checkout.failed-20261209-123437594`. The failed log and receipt
  were preserved under `failed-powershell5-20261209-123437594` in the review
  directory. The SQLite backup for that attempt was retained.
- A minimal native-stderr probe reproduced the interruption in Windows
  PowerShell 5 and passed in PowerShell 7.7.0. The elevated retry used
  PowerShell 7.7.0 and the same hash-pinned activation scripts and approved
  review files. Its SQLite backup passed `quick_check`, and the activation
  receipt reported `completed`. The successful backup and rollback files
  are in `C:\Program Files\AI Drawing Services\phase6-backup-20261209-123445333`.
  The retry and shell change preceded the three-run exit series.
- The activation check compared the converted production data with the
  recorded Discord baseline. The preset list contained 13 items. Both compose
  cases matched the baseline, one with omitted profile and whitespace content
  and one with a named profile and explicit overrides.

## Running service

| Check | Observed result |
| --- | --- |
| Installed checkout and release marker | `fd06cc7e794297bfeb82999aef0f3b89faabff56`, with the approved Git tree |
| Deployment binding | Protected `deployment.json` points to the approved `production-checkout` on NTFS |
| Windows service | `AIDrawingBackend`, automatic startup, `NT AUTHORITY\LocalService` |
| Port and ownership | Port `8001` listener PID `26456`, parent Python PID `53480`, WinSW service PID `53848` |
| Health and compute target | `/health` reported `healthy` and `NVIDIA_WORKER_URL` was empty |

## Registered MCP setup

The binding helper's read-only probe originally passed `q` to
`prompt_search`. The registered schema uses `query`. Running the helper
with that argument corrected in memory verified `health`, `prompt_search`
and the 30-tool catalog containing `generate_from_recipe`. The registration
change updated only `[mcp_servers.ai-drawing.env].PYTHONPATH` to the production
checkout. The original configuration was backed up as
`config.before-phase6.20261209-123618-431568.toml`.

The already running Codex integration continued to expose its previous
catalog. The production series uses a fresh MCP stdio client session with the
registered command, arguments and environment. This verifies the updated
registration through stdio.

## Offline checks

The cutover did not rerun the offline suites. The isolated candidate check
and its unchanged-main comparison remain in the Phase 6 Windows candidate
evidence.

## Real generation and original retrieval

An initial generation from `phase6-windows-exit-01` created artifact `3955`.
It needed a second `wait_for_job` call on the same ID after the 50-second
budget elapsed. The original was retrieved and the run was excluded from
the counted series.

The three recipes below were created and saved through the production
Workbench. Each run called `generate_from_recipe`, `wait_for_job` and
`gallery_get(include_content=true)` once, in order. The three replies yielded
canonical SaveImage PNGs with matching SHA-256 and byte lengths.

| Workbench recipe | Job | Canonical artifact | Original PNG SHA-256 |
| --- | --- | --- | --- |
| `phase6-windows-exit-02` | `8aab81d7-5012-4579-b92a-195283e9d953` | `3956` | `a2fd46ac4b5dc23fd9b6eeef06e4de96fe37f07834e5a422e55acfbe37eb041d` |
| `phase6-windows-exit-03` | `a32d0726-c202-4bbd-b45f-ab01c0263603` | `3957` | `bef3dd628750b47dc61affe5a7827bb8b410302536ed226f640422943fe4986e` |
| `phase6-windows-exit-04` | `e3f5d3d0-e1d2-4c12-909f-567e7c38af55` | `3958` | `bf21f998377f9ba567c1d43bbdf819eef38946c04a7a08f0b1285d25d5045be9` |

All three Gallery records matched their saved template
`gen_txt2img_anima_lora_model_only`, base `86`, ordered LoRA `97` at model
strength `0.8`, recorded resource hashes, and the visible `hnkblue` trigger.
The recorded sampler used `sa_solver_pece`, `simple`, 8 steps, CFG 4.5,
denoise 1 and 512 × 512. The fixed seeds were `61210`, `61211` and `61212`,
respectively. The evidence records technical behavior. CTY judges the images.

## Workbench and migrated preset demonstration

- Workbench job `e42152d5-dcb0-414c-a723-5243aa6bbe38` displayed its
  completed image and original link. The Workbench saved and reloaded
  `phase6-windows-saved-result` with source artifact `3959` and seed `61212`.
  MCP returned the source original PNG and its hash matched the retrieved bytes.
- The Workbench composed `digital-painting-a` with `warm-pastel` and replayed
  its saved graph as job `92d8e0ea-0719-41aa-8de3-c47e73091f1b`, canonical
  artifact `3961`. The recorded graph matched `warm-pastel.api.json`, whose
  SHA-256 is `73c80b37b2c8af8133d71a2641a1bdfb0586d0cc8d06a84c82e9c5696e3c2673`.
- The base-only `anima-shattered-dreams-detailer-candidate` replay completed
  as job `4ddeb424-3ebf-40e0-9009-f9f057877d5b`, canonical artifact `3962`.
  The recorded graph matched `__base__.api.json`, whose SHA-256 is
  `d507793f84a29e986accbe397805e7e0930cc5787b8f1ac924c8e14e018230d7`.
  MCP returned the canonical originals for both replay jobs.

## Windows restart baseline

On 2026-12-09 at 13:14 Asia/Taipei, before CTY's requested restart,
Windows reported its last boot as 2026-12-07 00:54 Asia/Taipei. Both
`AIDrawingBackend` and `AIDrawingComfyUI` were healthy under `LocalService`
with delayed automatic startup. Their WinSW PIDs were `53848` and `43956`.
Their managed children owned loopback ports `8001` and `8188`. The installed
marker and checkout matched `fd06cc7e794297bfeb82999aef0f3b89faabff56`.
Generation, ComfyUI and training queues were empty. Persisted download,
resource registration and batch jobs were terminal.

The Backend listed 23 recipes including `phase6-windows-saved-result`
revision `1`, and Gallery returned artifact `3958`. After restart, confirm
that Windows reports a new boot and that both services own their listeners
under the same registrations without a manual start. Check the loaded
release, that recipe and the canonical artifact again. This is the boot
baseline for the installed Phase 6 release.

## Windows restart result

Windows reported a new boot at 13:24:43 Asia/Taipei on 2026-12-09.
The existing delayed automatic registrations ran under `LocalService`.
SCM launched the Backend WinSW process at 13:27:14 (PID `26928`) and the
ComfyUI WinSW process at 13:27:15 (PID `28828`). Their Python descendants
owned `127.0.0.1:8001` (PID `29896`) and `127.0.0.1:8188` (PID `22136`),
respectively. The verification used no service start commands. The release
marker and Git HEAD both matched `fd06cc7e794297bfeb82999aef0f3b89faabff56`
and the approved tree `c0d10777aa91e3e7736aee4b59a2a7492c80c8c9`.

Registered MCP reported the Backend and local ComfyUI reachable, with the
LAN worker unconfigured. MCP retrieved the 424,892-byte SaveImage PNG for
artifact `3958`. Its SHA-256 agreed with the pre-restart value
`bf21f998377f9ba567c1d43bbdf819eef38946c04a7a08f0b1285d25d5045be9`.
An independent read through the restored Vite proxy returned bytes with the
same SHA-256. The Workbench listed all 23 recipes and loaded
`phase6-windows-saved-result` revision `1` with its saved seed `61212`.
Vite was started separately after observing the automatic service startup.
The restart check used existing jobs and artifacts.
