# Phase 6.5 Windows First check

2026-12-09 (Asia/Taipei). CTY chose [direct Windows switching](../../requests/2026-12-09-phase-6-5-approved-windows-releases.md#direct-windows-switching)
after the Phase 6 technical exit. The proposed separate-service trial received
no submission. The requested target `fd06cc7` already ran through the existing
service, so its current binding is the bootstrap incumbent.

## Actual switch and recovery

The [Phase 6 direct production evidence](../p6-09-windows-production-exit/evidence.md)
records the exact approved tree `c0d10777aa91e3e7736aee4b59a2a7492c80c8c9`,
predecessor `8766df2`, installed commit `fd06cc7e794297bfeb82999aef0f3b89faabff56`,
and its matching protected release marker. The earlier candidate `c9964c2`
has tree `79f9c809b61d68494b9078a1e4f1744370dd8523`, which differs from the
approved tree. Git is `2.42.0.windows.2`.

The first UAC request ended with Windows reporting cancellation. The next
two requests started elevated scripts. PowerShell 5 stopped the first
started attempt during Git staging and the existing service recovered its
healthy incumbent. The PowerShell 7.7.0 retry ran the unchanged helper and
confirmed the approved tree. Its verified SQLite backup followed the failed
attempt's backup by about two minutes. The two accepted elevation prompts
and two repeated launch submissions are four manual interventions in this
baseline. The change of shell was part of the second retry. The separate
MCP binding probe needed a corrected `query` argument after activation.
These are baseline observations before any Phase 6.5 counted run.

## Service and controls

- SCM registers `AIDrawingBackend` as delayed automatic under
  `NT AUTHORITY\LocalService`, with unrestricted SID
  `S-1-5-80-4131857204-1913439439-2925566537-853230881-2898583486`. The
  regular operator can query, start and stop the service. The runtime's
  access probe reported `CHANGE_CONFIG=false`. The administrator-managed
  WinSW XML gives the existing launcher 50 seconds for shutdown.
- Backend port `8001` was owned by Python PID `26456`, parent launcher PID
  `53480`, under WinSW PID `53848`. The configured local ComfyUI owns port
  `8188`. The older preview on `17864` uses a separate copy, and the Vite UI
  on `5176` reached the managed Backend during the production exit. Port
  `8002` had no listener. `NVIDIA_WORKER_URL` is empty.
- The installed `service_runtime.py` owns one child in a Windows Job
  Object and serializes listeners with a per-port mutex. It verifies the
  listener's PID, HTTP health and a DB-backed Gallery read. It waits up to
  35 seconds for graceful shutdown and up to five seconds after termination.
  The Backend joins its managed worker threads separately. The legacy
  pre-stop idle checks observed an empty set of queues but leave a window
  for new writes before stop.
- The live release calls startup DDL before acquiring the download and
  registration ownership lock. That lock's recovery may also write. Fence
  generation and replay, training, download and registration, recipe and
  library edits, workflow backfill and other mutating routes. The generation,
  trainer, watched-caption and ComfyUI history producers need the same drain
  boundary. Trainer job and log reads can reconcile smoke-test state, so a
  method-only fence would leave a writer path.
- All three host-local legacy scripts named in the phase plan are present.
  C: and D: are NTFS. E: is exFAT. Use protected NTFS paths for new
  checkouts, the release source, state, journal and atomic receipts.

## Data paths and continuity

| Data | Observed binding |
| --- | --- |
| Managed program and settings | `C:\Program Files\AI Drawing Services`, `AIDrawingBackend.xml`, `service_runtime.py`, `deployment.json`, `release-source.txt` |
| Loaded checkout | `%LOCALAPPDATA%\AI-Drawing\production-checkout`, with recipe writes in `prompt_library/recipes` and workflow writes in `backend/workflows` |
| SQLite and input staging | `E:\windows-data\ai-drawing-backend\phase-4-5-20261208-150256`, with `auto_draw.candidate.db` and `comfy-input` |
| Gallery and standard output | `E:\ai-drawing\gallery` and `E:\windows-data\ai-drawing-backend\outputs` |
| External library, digest cache, video/FILM, trainer logs and watch | `E:\windows-data\ai-drawing-backend\data\windows-services`, with `prompt-library`, `file-sha256.json`, `video-staging`, `film-work`, `trainer-logs` and `watch` |
| Trainer state and model publication | `E:\ai-drawing\trains` and `%LOCALAPPDATA%\AI-Drawing\model-publication\loras` |
| Runtime logs and temporary files | `backend-state\logs` and `backend-state\temp` under the managed program root |
| MCP and separately started UI | Registered MCP imports `mcp-server` from the loaded checkout. The separately started Vite UI used the reviewed Phase 6 frontend with a proxy to `8001`. |

The activated release's backup passed SQLite `quick_check`. A subsequent
read-only comparison found identical definitions for 71 schema objects and
retained every primary key from the snapshot in the checked tables. Generated
images went from 4,533 to 4,541 and generated artifacts from 3,954 to 3,962.
All 423 trainer jobs, 99 downloaded resources, 16 download jobs, 57 generation
batches and both resource registration jobs remained present.

Five Workbench-authored recipe files are untracked in the loaded checkout.
Bootstrap must adopt that checkout and Git revision as-is and preserve the
current MCP source path. Its inherited operator write access predates the
protected release layout. New candidate checkouts and activation state need
the planned service-owned NTFS ACLs. Keep machine-local runtime settings and
credential references private. Inventory and evidence contain paths only.

## Remaining proof for the direct implementation

- Verify ordinary operator publication and inbox submission and the fault
  boundaries for exact-object staging under the real service SID. Check local
  Git fetch and effective ACLs before a candidate can alter the binding.
- Verify live closing of admission and drain against queue, trainer, download,
  registration, recipe, workflow and autonomous writes. The prior automatic
  rollback followed a staging failure. Candidate startup failure after a
  binding attempt, interruption recovery, and boot recovery require separate
  evidence from the Phase 6.5 launcher.
- Keep the approved loaded version as the first confirmed release. A later
  activation uses a distinct exact revision with its own recorded approval.
