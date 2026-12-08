# Windows worker

A small FastAPI service next to ComfyUI on another Windows machine on the LAN, so
the Backend can run jobs there. Phase 3 and 3.5 are paused. The deployment and
real-machine verification target uses [same-host Windows ComfyUI](setup.md#windows-local-deployment)
with `NVIDIA_WORKER_URL` empty.

```
Backend ──HTTP :8791──► worker.py ──loopback──► ComfyUI :8188 (worker host)
```

## Status

- **Built:** ComfyUI proxy, Backend client with optional `/24` LAN discovery and
  hostname/protocol check, `execution_target=worker`, read-only worker status.
- **Historical installation:** the owner reported on 2026-12-07 that installing the worker
  on the RTX 4090 machine works; restricted shell execution did not, so PowerShell
  control was opened fully. No generation through the worker has been recorded yet.
- **Gaps:** one worker URL only (no registry, heartbeat or scheduling); no check that
  the worker runs the same commit, nodes and models; unauthenticated PowerShell
  routes; in-memory single-job queue (see [Architecture](ARCHITECTURE.md#known-limitations-to-optimize));
  legacy updater/migration scripts to be removed.

## Rules

- **The PowerShell routes have no authentication.** Anyone reaching port 8791 runs
  commands as the worker's Windows account. Keep it reachable only from the Backend
  host on the private LAN.
- The worker's ComfyUI URL must be loopback.
- A failed worker job is reported, never retried on local ComfyUI.
- LAN discovery runs only after a connection error, accepts exactly one host whose
  hostname and protocol match, and caches it in memory until Backend restart.
- Worker status is configuration plus the current probe; reachability does not prove
  remote ComfyUI, model/node parity or generation readiness.
- PowerShell behaviour (UTF-8 text only, memory-only records, updates by script):
  [memory](memory/worker-powershell-control.md).
- `setup`/`reconfigure` drop the `NVIDIA_WORKER_*` settings from `.env`; re-add them.

Code: `worker/windows/worker.py`, `worker/windows/powershell_control.py`, install
scripts in `worker/windows/`; Backend side `backend/app/services/nvidia_worker.py`,
`backend/app/api/workers.py`.
