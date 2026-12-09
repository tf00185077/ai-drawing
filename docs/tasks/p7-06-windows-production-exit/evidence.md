# Phase 7 Windows production acceptance

CTY approved `75418e7818b880e99357a87bd57ee2544f03330c` in Codex on
2026-12-09 Asia/Taipei. The committed tree is
`058ef6cdc39a6801a04e78bb6e012d022dc5f58f`.
See the [Phase 7 acceptance requirements](../../roadmap/PHASE-7.md#verification-exit-and-demo).

## Running services and release continuity

- The existing `AIDrawingBackend` service switched from `fd06cc7` to the
  approved revision. Its installed WinSW registration and supervisor were
  retained. The Backend drained, made a checked SQLite backup, verified
  database equivalence and durable job idleness, and applied the reviewed
  same-volume replacement before starting.
- The effective production Backend manifest matched SHA-256
  `04f2e1d629fdbbbd90425d8fd880f71e86f0b19506c600229f27b364e3b2e39e`.
  The E: ComfyUI steady-state manifest matched
  `4c49c8de08583d49dbc43e12a924116ab824be999a2ef10692158faf9ddfa869`.
  Both keep their reviewed ACLs. The steady-state Backend has two required
  files, eight writable directories and an empty hard-link startup array.
- The fresh Codex MCP stdio registration used the installed candidate source
  and listed 30 tools. The cutover verified all five Workbench recipe bytes
  against their live originals and the approved commit. The existing Gallery
  returned 4542 records at steady-state restoration.
- The trainer dispatch was idle. The 408 historical queued rows were all
  untracked in memory and remained in SQLite. The installed supervisor's
  durable idle check covered registration, downloads and generation batches.

## Registered-service demonstration

The existing `LocalService` registrations temporarily used the reviewed
isolated E: fixture paths. The Backend fixture PATH omitted `ffprobe`. Fresh
MCP initialization succeeded, the Gallery read the empty fixture SQLite
database and all reported ComfyUI model categories were empty.

The Anima request used job `ca2ddbd2-3f20-4e32-a429-0ce12ca45ae4`. Its
`submission_failed` reply named `anima_baseV10.safetensors` and offered the
configured-directory and installed-model recovery choices. The compatible
SDXL checkpoint was added and registered as fixture resource `1`. Fixture
registration `reg_3d99e778695f48e89f2e61824e247c22` finished full-file hashing
after two bounded reads repeated the same ID during preparation.

ComfyUI generated the SDXL control as job
`2e2d6d03-ed94-4b50-b773-1c0f5abe57a1`. MCP retrieved canonical fixture
artifact `1`, a 330544-byte, 512 × 512 PNG with SHA-256
`ad4fccf21e6a235fa92c68ca451cd71ec692726c937db972ab8b21cb0ffde783`.
The Backend and ComfyUI listeners remained PIDs 4176 and 36572 throughout
the demonstration. The steady-state bindings were then restored with both
hashes and ACLs checked and the original Gallery count observed.

## Fresh NTFS publication

Civitai version `1506027`, file `1406088`, completed in job
`dl_607c714e84d94fd3b64ad736fdf5176c` as a fresh verified transfer. Its
exact registered resource `106` identified the new 5448608-byte file
`E:\AI-Drawing-Service\ModelPublication\loras\Add_Details_v1.2.safetensors`.
The MCP record and on-disk bytes matched SHA-256
`2bdab7fb65fc31906f42ad8945770e51add63737daeaee4343c7b669e6c621da`.

## Production exit series

The final production bindings, SQLite and Gallery were used for three
consecutive runs with zero manual fixes. Before each request, the checker
verified the active loader roots, file hashes of the Qwen encoder and VAE,
filesystem absence of the Anima main model, and exact SDXL resource `107`.
Each run started fresh service children and a fresh Codex MCP session. Those
process identities stayed stable throughout the request and retrieval.

| Verified fixture | SHA-256 |
| --- | --- |
| `sd_xl_base_1.0.safetensors` | `31e35c80fc4829d14f90153f4c74cd59c90b779f6afe05a74cd6120b893f7e5b` |
| `qwen_3_06b_base.safetensors` | `cd2a512003e2f9f3cd3c32a9c3573f820bb28c940f73c57b1ddaa983d9223eba` |
| `qwen_image_vae.safetensors` | `a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f` |

| Run | Backend / ComfyUI / MCP PID | Anima job | SDXL job | Canonical artifact |
| --- | --- | --- | --- | --- |
| 1 | 3380 / 20236 / 34336 | `52534331-96fc-4cea-962d-b24b4a18e500` | `e00756c1-a13d-47c3-b2b8-9eda6a5a1bfb` | `3964` |
| 2 | 8500 / 21020 / 30764 | `58c7cab7-53a1-4471-b6ad-4bf50b507d27` | `2af5aa14-83c7-4f68-a25f-a31def43332a` | `3965` |
| 3 | 38252 / 32064 / 35068 | `26571d47-a163-4ed4-8b69-10f7b2e31616` | `866b4805-6ee7-4547-9de4-75a3582fb602` | `3966` |

Each Anima job produced the expected dependency failure and recovery hint.
Each SDXL job generated on the RTX 4070 Ti using the registered checkpoint,
no LoRA and the same fixed seed. Both jobs reached their expected terminal
state in one `wait_for_job` call per run. The three original PNGs were
separately retrieved through MCP, each 512 × 512 pixels and 330544 bytes.
Their shared SHA-256 is
`ad4fccf21e6a235fa92c68ca451cd71ec692726c937db972ab8b21cb0ffde783`.

## Windows reboot

Before the controlled reboot the system reported its last boot on
2026-12-09 at 13:24:43 Asia/Taipei. E: was healthy NTFS. The approved
Backend and ComfyUI steady-state bindings were active, Backend health
and Gallery probes passed, and CUDA reported the RTX 4070 Ti.

The final observed boot was 2026-12-09 at 23:52:15 Asia/Taipei. At 23:54:27,
E: was healthy NTFS while both delayed-auto services were still stopped.
Windows launched the existing Backend WinSW wrapper at 23:54:47 and the
existing ComfyUI wrapper at 23:54:48. Both used `NT AUTHORITY\LocalService`.
The check used no manual starts. The Backend held loopback listener PID
23080. The ComfyUI child PID 18912 was ready by 23:57:27 on the same startup
attempt and reported CUDA on the RTX 4070 Ti. The approved Backend revision
and both steady-state manifest hashes matched. The Gallery read 4545
records from the retained database.

Fresh post-reboot Codex MCP initialized all 30 tools from the approved
revision and returned the original 330544-byte PNG for production artifact
`3966`. Its SHA-256 matched the counted run. The technical exit is met.

## Offline baseline

The exact candidate had 695 Backend tests pass, 82 fail and 1 skip on
Windows. The 82 failure IDs matched the unchanged Windows baseline. An
additional trainer cancellation timing failure in an earlier full run was
reproduced independently on unchanged Windows `main`. The MCP suite had
335 tests pass and 2 skip. All 25 Windows release tests passed.
