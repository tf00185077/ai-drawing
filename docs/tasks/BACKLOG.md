# Backlog

Needs found during a task but outside its card. One line each: date, source task, need. Nothing here is implemented until CTY or a roadmap review moves it into a task.

- 2026-12-03 · roadmap replan · Total disk budget/reservations across downloads (Phase 2 keeps the per-file limit and free-space floor).
- 2026-12-03 · roadmap replan · p2-09 general explicit local registration as a durable job (frozen WIP on main; only its smallest form returns if p2-11 needs it).
- 2026-12-03 · roadmap replan · Download cancellation, automatic resume, multi-process Backend.
- 2026-12-03 · p2-00 · Safe search: model aggregate NSFW level can be high while the selected version is marked safe.
- 2026-12-03 · p1-05 · The MCP client's real call limit is unverified; `wait_for_job` keeps the 50-second fallback.
- 2026-12-03 · p2-11a / [triage](p2-11a-suite-gate-triage/manifest.md) · Migration table-set assertion differs by three frozen registration tables (1 node); [CTY deferred unplanned repairs](../requests/2026-12-03-defer-unplanned-repairs.md), preserving legacy-value/file/no-network checks.
- 2026-12-03 · p2-11a / [triage](p2-11a-suite-gate-triage/manifest.md) · Registration graph fixtures run a synchronous worker inside the active event loop (2 nodes); deferred, with no production registration-correctness claim.
- 2026-12-03 · p2-11a / [triage](p2-11a-suite-gate-triage/manifest.md) · Registered MCP envelope fixtures supply invalid enum/relative-path arguments (3 nodes); deferred, preserving strict pre-HTTP validation.
- 2026-12-03 · p2-11a / [triage](p2-11a-suite-gate-triage/manifest.md) · Smoke CLI sends audit calls after SIGINT (3 nodes), not just stale counts; stop repair deferred unless whole agreed-flow blockage is demonstrated. No count increase, skip or gate waiver.
