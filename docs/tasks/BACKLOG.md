# Backlog

Needs found during a task but outside its card. One line each: date, source task, need. Nothing here is implemented until CTY or a roadmap review moves it into a task.

- 2026-12-03 · roadmap replan · Total disk budget/reservations across downloads (Phase 2 keeps the per-file limit and free-space floor).
- 2026-12-03 · roadmap replan · p2-09 general explicit local registration as a durable job (frozen WIP on main; only its smallest form returns if p2-11 needs it).
- 2026-12-03 · roadmap replan · Download cancellation, automatic resume, multi-process Backend.
- 2026-12-03 · p2-00 · Safe search: model aggregate NSFW level can be high while the selected version is marked safe.
- 2026-12-03 · p1-05 · The MCP client's real call limit is unverified; `wait_for_job` keeps the 50-second fallback.
- 2026-12-03 · p2-11a / [triage](p2-11a-suite-gate-triage/manifest.md) · Smoke CLI (`scripts/mcp_smoke_mac.py`) still sends audit calls after SIGINT. Its tests were removed in the 2026-12-04 test cut; the defect remains.
- 2026-12-04 · test cut · Known failing on `main`: three `resource_register` cases in `mcp-server/tests/test_intent_boundary.py::test_catalog_registered_success_failure_envelope` (frozen p2-09 tool is registered). Gone if p2-09 is removed from `main`.
- 2026-12-04 · p2-13 · Resource list `model_family` filters still accept only `sdxl`; Anima can be read by exact ID or `base_model=Anima`. Generalize filters when that query behavior is in scope.
- 2026-12-04 · p2-13 · Existing Anima acquisition routes `qwen_3_06b_base.safetensors` to diffusion-model storage because its name lacks `_txt`; generation uses the already installed encoder in the configured text-encoder root. Review package routing separately.
- 2026-12-04 · p2-14 QA · Remove stale generate-like endpoint guidance from the unregistered `generate_image` helper and unused retired-route timeout specialization in `mcp_server/client.py`; retired HTTP operations and registered MCP tools are already absent.
- 2026-12-07 · Phase 3 redefinition · Durable job queue that survives Backend restarts (one job at a time today; reassess for Phase 4 long video jobs).
- 2026-12-07 · Phase 3 redefinition · Multi-worker registry, heartbeat, load and automatic target selection; concurrent jobs across machines (only one worker exists).
- 2026-12-08 · [Direct Backend audit](../backend-windows-audit.md#other-behavior-found) · Gallery CSV export writes empty cells for zero-valued seed and CFG.
- 2026-12-08 · [Direct Backend audit](../backend-windows-audit.md#other-behavior-found) · Frozen Wan keyframe submission can leave a staged first frame when a later input is rejected.
- 2026-12-08 · [Direct Backend audit](../backend-windows-audit.md#other-behavior-found) · Workflow backfill leaves prompt and noise seed values in a `SamplerCustomAdvanced` graph.
