# Agent guide

Read this file, then [project memory](docs/memory/MEMORY.md) and the [document map](docs/INDEX.md). The [README](README.md) explains what the system is. Goals and phases are in the [roadmap](docs/roadmap/ROADMAP.md); the active phase and current state are in [CURRENT](docs/CURRENT.md).

Plans, phase plans and task specs must follow the [phase rules](docs/roadmap/ROADMAP.md#phase-rules) and the [test scope](#what-tests-to-keep) below. Reviewers judge plans against them and against the active phase in CURRENT.

The Windows RTX 4070 Ti is the permanent host for Codex, MCP, the Backend and
CUDA ComfyUI. Use the Windows-local stack for real acceptance. Phase 3 and 3.5
LAN-worker work stays paused. See the [owner direction](docs/requests/2026-12-08-windows-primary.md).

## Repository layout

| Path | Contents |
|---|---|
| `backend/app/api/` | FastAPI routers |
| `backend/app/schemas/` | Request/response contracts |
| `backend/app/core/`, `backend/app/services/` | Queue, ComfyUI client, domain logic |
| `backend/workflows/` | ComfyUI API graph templates + `.meta.json` |
| `backend/tests/` | Backend tests |
| `mcp-server/mcp_server/` | MCP server; `tool_catalog.py` is the tool list |
| `frontend/src/` | React UI |
| `worker/windows/` | Remote Windows worker |
| `discord-bot/` | Discord bot |
| `prompt_library/` | Authored prompts and versioned recipe documents |
| `scripts/launcher/` | Lifecycle launcher |

## Conventions

- Backend: Python 3.11, FastAPI, Pydantic, SQLAlchemy. ComfyUI is called over REST/WebSocket.
- Frontend: React + Vite + Tailwind, functional `.tsx` components.
- MCP: intent-level tools. Keep `tool_catalog.py`, server registration and the catalog block in [docs/mcp.md](docs/mcp.md) aligned.
- Job state, artifacts and provenance live in the Backend. Return stable error codes and recovery hints so agents never reconstruct state.
- Keep the current stack. Do not add workflow engines (n8n, Zapier-style) as an incidental change.
- Documentation is English only. When behavior changes, update the matching topic doc.

## Operating policy

Follow [docs/OPERATING-POLICY.md](docs/OPERATING-POLICY.md). In short: almost every operation is allowed by default, including generation, downloads, training, ComfyUI restart, node installs, worker PowerShell and pushing to `main`. Never commit secrets, never delete models/datasets/outputs/Gallery records as cleanup, never expose worker control beyond the LAN, and check a job ID before resubmitting after a timeout.

## Workbench saves and Windows releases

Workbench saves update recipe files for immediate use by the running Backend.
A resulting Git diff is an ordinary recipe edit. Keep the running release and
its Windows service registration in place when saving or committing recipes.

Windows releases follow `origin/main`. Merge phase branches, reconcile live
recipe exports, verify the changes and push them to `origin/main`. Ask the
owner **once** whether to deploy the current `main`. Include the proposed
scope and recovery target in that question. A push alone leaves production
unchanged.

After approval, resolve the current `origin/main` commit and tree. Codex runs
the [full release procedure](docs/unified-releases.md) automatically through
backup, cutover, routine Discord ledger rebind, checks, reopening the approved
capabilities, acknowledgement and verification that the service accepts work.
Use the same approval for every stage of this release. Keep separate command
receipts. Do not ask again or send intermediate updates on a normal run.
Report completion once. Interrupt only for an exception such as a changed
scope, a failed required check or an uncertain outcome.

## Verification

```powershell
$env:TMPDIR = [System.IO.Path]::GetTempPath()
$env:MCP_TEST_PYTHON = (Resolve-Path 'mcp-server/.venv/Scripts/python.exe').Path
$env:AI_DRAWING_TEST_ROOT = Join-Path $env:TMPDIR 'ai-drawing-backend-tests'
python -m pytest -c pytest.ini backend/tests -q --timeout=60
$env:AI_DRAWING_TEST_ROOT = Join-Path $env:TMPDIR 'ai-drawing-mcp-tests'
python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60
npm --prefix frontend test
npm --prefix frontend run build
```

When Windows release launcher verification is in scope, run
`python -m pytest -c pytest.ini scripts/windows-release/tests -q --timeout=60`
from the repository root. These focused tests use their own scratch storage.

Run from the repository root with the test dependencies and `pytest-timeout`
installed. Adjust `MCP_TEST_PYTHON` if the MCP venv lives elsewhere. The scratch
test root must be below `TMPDIR`.

Use Windows for applicable offline regression checks and as the real service and
GPU acceptance target. Compare failures with the same suite on unchanged `main`
on Windows. Earlier runs reported Windows-specific failures from symlinks, FIFOs,
file locking and signals. Keep those findings and the historical macOS results
with their respective platforms. Existing failures do not require unrelated repairs.

### What tests to keep

Keep business-logic tests for the accepted MCP, image, Gallery and Civitai flows,
including resource selection, recording, revisions, key secrecy and download bounds.

- The [Phase 4 test scope](docs/roadmap/PHASE-4.md#verification) governs fixed image-to-video tests. Phase 5 adds tests for the Windows-local train → register → generate business rules once its first check identifies the changes needed. The [Phase 6 verification scope](docs/roadmap/PHASE-6.md#verification) governs the Workbench and recipe business tests. The [Phase 6.5 scope](docs/roadmap/PHASE-6.5.md#verification-exit-and-demo) governs approved Windows release intake, exact Git staging, recovery and admission tests. Worker and unrelated launcher tests stay outside the active scope.
- When Phase 9 becomes active, its [verification scope](docs/roadmap/PHASE-9.md#verification) covers shared-style business rules in Backend, MCP and Workbench. Discord tests are in scope only for shared-style selection, confirmed rejection and forwarding of draw overrides during Phase 9.
- [Phase 10 verification](docs/roadmap/PHASE-10.md#verification) covers publishing business rules in Backend, MCP, Workbench, Discord and the publisher. Use the Phase 6.5 focused launcher suite for managed admission and recovery changes.
- [Phase 6.6 verification](docs/roadmap/PHASE-6.6.md#verification-and-exit) covers changed release admission, job handling and recovery business rules across the Windows launcher, Backend, Workbench, MCP, project Skills and Discord. Record the [single deployment approval](docs/unified-releases.md) and any exception decisions.
- [Series Generator verification](plans/series-generator.md#verification-and-exit) covers one-time import, catalog edits, selection, literal composition, position-based reuse, frozen admission, single-slot dispatch, recovery and Gallery links in the Backend and Workbench.
- Do not add tests for schemas, documentation, migrations, cross-layer parity or test harnesses.
- Add one test per fixed behavior or new business rule. Remove a test together with the code it checks.

When reporting, separate what you verified: offline tests, a running service, a real generation, artifact retrieval.

## Team

Paperclip role agents also follow the [team guide](docs/team/README.md) and their role page in `docs/team/roles/`.

## Memory

Any agent may add or fix entries in [docs/memory/](docs/memory/MEMORY.md) when it learns a fact without which a future agent would act wrongly. One topic per question, with Context, Why, How to apply and Evidence sections and a `curated_on` date; `MEMORY.md` has one line per topic saying when to open it. Keep only design, decisions, pitfalls and facts the code cannot show; do not restate what code or other docs already say. Never store logs, receipts or incident history.
