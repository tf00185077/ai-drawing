# Windows First check hand run

Prepared by Coding on 2026-12-07 for [AID-300](/AID/issues/AID-300).
**Not executed.** This is a procedure using existing interfaces, not a product
implementation specification. See [the Mac outcome](manifest.md).

## Preconditions and stop points

Producer owns arranging Windows access and resolving the observed conflict:
intake `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f` rejects resource IDs with
`execution_target=worker`. Windows availability alone cannot resolve that.
Do not replace IDs with filenames or submit directly to ComfyUI as acceptance.
The next operator must have a Producer-approved way to satisfy the First check;
this document authorizes no product change or alternative acceptance criterion.

Before the window, deploy the agreed published commit on Windows using the
existing owner update/start route. Record deployment separately from fixes.
During the window, the Mac operator performs all following actions. Keep the
worker port restricted to the Backend host on the private LAN. Do not modify
the canonical Mac Backend target or private `.env` for preparation. Use the
assigned run scratch for scripts, receipts, isolated configuration and outputs.

1. Read `http://192.168.1.108:8791/v1/worker/status` once with a four-second
   timeout. Require hostname `DESKTOP-AV90PQ4`, protocol 2. On failure stop;
   do not invoke Backend discovery or scan the LAN.
2. From the Mac, submit the following PowerShell through the existing route.
   Require Windows, CUDA/RTX 4090, reachable idle ComfyUI and a valid actual root.
   No PowerShell command was executed on the Mac preflight worker.

```powershell
$ErrorActionPreference = 'Stop'
$root = $env:AI_DRAWING_COMFYUI_ROOT
if (!$root -or !(Test-Path -LiteralPath (Join-Path $root 'main.py'))) {
    throw 'ComfyUI root not established; inspect installed start configuration'
}
[pscustomobject]@{
    hostname = $env:COMPUTERNAME
    comfy_root = $root
    worker_root = $env:AI_DRAWING_WORKER_ROOT
    os = [Environment]::OSVersion.VersionString
    stats = Invoke-RestMethod 'http://127.0.0.1:8188/system_stats'
    queue = Invoke-RestMethod 'http://127.0.0.1:8188/queue'
    drives = @(Get-PSDrive -PSProvider FileSystem | Select-Object Name,Root,Free)
    extra_model_paths_exists = Test-Path (Join-Path $root 'extra_model_paths.yaml')
} | ConvertTo-Json -Depth 12
```

For any script file `script.ps1` in run scratch, the Mac submits UTF-8 JSON:

```python
# Run with backend/.venv/bin/python; SCRIPT is a scratch script path.
import json, os, pathlib, urllib.request
worker = 'http://192.168.1.108:8791'
body = json.dumps({'script': pathlib.Path(os.environ['SCRIPT']).read_text(),
                   'working_directory': None}).encode()
req = urllib.request.Request(worker + '/v1/powershell/commands', data=body,
                             headers={'Content-Type': 'application/json'})
with urllib.request.urlopen(req, timeout=10) as r:
    print(r.read().decode())  # save the actual command_id immediately
```

Read `GET /v1/powershell/commands/{command_id}` at bounded intervals (for a
transfer, every 10 seconds, at most 25 minutes). Require `state=completed` and
`exit_code=0`; retain stdout/stderr before any worker restart. An ambiguous POST
with no command ID is a stop, not permission to submit another copy. Text only;
never return binary model bytes through PowerShell stdout.

## Send Louise's models from the Mac

Use resource 94 and LoRA 95 from the manifest inventory (7,052,476,780 bytes in
total). This avoids Anima's additional encoder/VAE dependencies in the first
sentence; they have existing rows/hashes, with the verification-stamp and
workflow-binding limits described in the manifest.
Worker inventory is initially unknown: inspect these exact destination files
with `Get-FileHash -Algorithm SHA256`, not the Backend resource listing.

On the Mac, briefly serve **only these two files**, mapped as `/94` and `/95`,
from their listed physical paths. Use a run-owned read-only HTTP sender bound
to the Mac's verified `192.168.1.*` address, on an unused port (e.g. 18792),
allowing GET/HEAD only from `192.168.1.108`. Reject every other path/client/method;
stream bytes rather than loading 7 GB into RAM. Do not serve the repository,
model directory, `.env` or the DB. Test both mapped URLs from the Windows
PowerShell route before transfer; keep the sender alive through completion.
The following is the prepared sender; save it as `send-models.py` in the Windows
run's scratch and run the command below after setting `AID_MAC_IP` to the
verified private address. It is an operator tool, not an
existing product API. A `HEAD` request from the PowerShell route checks access
without downloading the checkpoint twice.

```sh
backend/.venv/bin/python "$PAPERCLIP_RUN_SCRATCH_DIR/send-models.py"
```

```python
import http.server, ipaddress, os, pathlib, shutil
ip = os.environ['AID_MAC_IP']
assert ipaddress.ip_address(ip) in ipaddress.ip_network('192.168.1.0/24')
root = pathlib.Path('/Volumes/AI-Drawing-16T/ai-drawing/models')
files = {'/94': root / 'checkpoints/Illustrious-XL-v1.1.safetensors',
         '/95': root / 'loras/DX888Louise.safetensors'}
class Sender(http.server.BaseHTTPRequestHandler):
    def send_file(self, body):
        if self.client_address[0] != '192.168.1.108':
            self.send_error(403); return
        p = files.get(self.path)
        if p is None:
            self.send_error(404); return
        with p.open('rb') as f:
            self.send_response(200)
            self.send_header('Content-Type', 'application/octet-stream')
            self.send_header('Content-Length', str(os.fstat(f.fileno()).st_size))
            self.end_headers()
            if body: shutil.copyfileobj(f, self.wfile, 1024 * 1024)
    def do_GET(self): self.send_file(True)
    def do_HEAD(self): self.send_file(False)
http.server.HTTPServer((ip, 18792), Sender).serve_forever()
```

Fill `$mac`, `$items` and the actual `$root` observed above into a scratch
PowerShell script. The two entries use these exact folder/name/hash values;
there is no owner hand-copy. Choose an unused staging suffix for this run.

```powershell
$ErrorActionPreference = 'Stop'
$mac = 'http://<verified-Mac-private-IPv4>:18792'
$root = $env:AI_DRAWING_COMFYUI_ROOT
$items = @(
    @{id=94; role='checkpoints'; name='Illustrious-XL-v1.1.safetensors'; bytes=6938040728L; sha='536863e9f0c13b0ce834e2f8a19ada425ee4f722c0ad3d0051ec7e6adaa8156c'},
    @{id=95; role='loras'; name='DX888Louise.safetensors'; bytes=114436052L; sha='57314ee510418e5e169ef06dd2e63a3db7688bcbb469a5be5a365b1f0317bf2b'}
)
# Check free space on the observed destination drive: all missing bytes + 20 GiB
# operator headroom. Stop if the drive/root or free-space reading is uncertain.
$drive = Get-PSDrive -Name ([IO.Path]::GetPathRoot($root).Substring(0,1))
if ($drive.Free -lt (7052476780L + 20GB)) { throw 'Insufficient transfer headroom' }
$stage = Join-Path $root 'aid-first-check-stage-<new-run-id>'
if (Test-Path -LiteralPath $stage) { throw 'Preserve existing staging directory; use a new run ID' }
New-Item -ItemType Directory -Path $stage | Out-Null
foreach ($m in $items) {
    $folder = Join-Path (Join-Path $root 'models') $m.role
    if (!(Test-Path -LiteralPath $folder -PathType Container)) { throw "Missing folder $folder" }
    $dest = Join-Path $folder $m.name
    if (Test-Path -LiteralPath $dest) {
        if ((Get-FileHash -LiteralPath $dest -Algorithm SHA256).Hash.ToLowerInvariant() -ne $m.sha) {
            throw "Existing file differs; preserve it: $dest"
        }
        "PRESENT id=$($m.id) sha=$($m.sha)"; continue
    }
    $partial = Join-Path $stage "$($m.id).partial"
    if (Test-Path -LiteralPath $partial) { throw "Preserve existing staging file: $partial" }
    & curl.exe --fail --show-error --max-time 1200 --output $partial "$mac/$($m.id)"
    if ($LASTEXITCODE -ne 0) { throw "Transfer failed for $($m.id); preserve staging" }
    if ((Get-Item -LiteralPath $partial).Length -ne $m.bytes -or
        (Get-FileHash -LiteralPath $partial -Algorithm SHA256).Hash.ToLowerInvariant() -ne $m.sha) {
        throw "Size/hash mismatch for $($m.id); preserve staging outside final filename"
    }
    [IO.File]::Move($partial, $dest) # refuses an existing destination
    "SENT id=$($m.id) sha=$($m.sha) path=$dest"
}
```

Re-read actual worker file hashes after transfer. Via PowerShell inspect
ComfyUI `/object_info/CheckpointLoaderSimple` and `/object_info/LoraLoader` for
the exact locators. Extra model roots or a different install layout must be
resolved from Windows configuration; do not invent paths. Stop the Mac sender
after the command has completed. No file cleanup/deletion is part of this run.

## One resource-ID request, then original retrieval

**Blocked at intake:** do not attempt generation while Windows is unavailable
or while the ID/target admission conflict remains unresolved. Once Producer has
settled that conflict and the above readiness checks pass, use one request to
the agreed Backend's `/api/generate/`, with the Louise sentence's prompt and:

```json
{"prompt":"1girl, solo, Louise Francoise le Blanc de la Valliere from The Familiar of Zero, pink hair, Tristain Academy uniform, standing in a sunlit academy courtyard, anime illustration","resource_selection":{"checkpoint_id":94,"loras":[{"resource_id":95,"strength_model":1.0,"strength_clip":1.0}]},"execution_target":"worker","batch_size":1}
```

Save the exact request and returned job ID. Read
`GET /api/generate/job/{job_id}` until terminal, within a 20-minute operator
budget; after any timeout inspect **that same ID** and the worker queue/history
before considering resubmission. Save the actual Comfy prompt ID and worker
history. No fallback to Mac. If rejected, retain the response and stop.

On completion, read the returned canonical artifact with
`GET /api/gallery/artifacts/{artifact_id}`; download its returned `artifact_url`
as original bytes (resolve relative URLs against that Backend). If the URL is
null, report retrieval blocked. Do not invent a URL from a basename. Record
SHA-256, byte count, job/image/artifact/prompt IDs, resource binding and workflow
loaders, plus Windows hostname, CUDA device and correlated worker history.
Read the Gallery image ID by that job's saved record; artifact IDs and image IDs
are different namespaces. Never claim machine provenance from Backend listing
or an image alone; retain missing machine labels as an observed product gap.

Record each manual intervention after deployment, including restarts, path edits
and model repairs. Two unsuccessful fixes of the same blocker end the run;
collect the last safe step and hand back to Producer. This procedure performs
one First check, never the three-run exit, startup acceptance, busy/stopped-worker
checks, implementation design or Phase 3 completion.
