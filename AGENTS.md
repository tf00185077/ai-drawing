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
| `prompt_library/`, `style_presets/` | Authored prompt and preset data |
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

- The [Phase 4 test scope](docs/roadmap/PHASE-4.md#verification) governs fixed image-to-video tests. Phase 5 adds tests for the Windows-local train → register → generate business rules once its first check identifies the changes needed. The [Phase 6 verification scope](docs/roadmap/PHASE-6.md#verification) governs the Workbench and recipe business tests. Worker, Discord and launcher tests stay outside the active scope.
- Do not add tests for schemas, documentation, migrations, cross-layer parity or test harnesses.
- Add one test per fixed behavior or new business rule. Remove a test together with the code it checks.

When reporting, separate what you verified: offline tests, a running service, a real generation, artifact retrieval.

## Team

Paperclip role agents also follow the [team guide](docs/team/README.md) and their role page in `docs/team/roles/`.

## Memory

Any agent may add or fix entries in [docs/memory/](docs/memory/MEMORY.md) when it learns a fact without which a future agent would act wrongly. One topic per question, with Context, Why, How to apply and Evidence sections and a `curated_on` date; `MEMORY.md` has one line per topic saying when to open it. Keep only design, decisions, pitfalls and facts the code cannot show; do not restate what code or other docs already say. Never store logs, receipts or incident history.
