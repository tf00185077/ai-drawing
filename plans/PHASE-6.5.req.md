# Phase 6.5 review requirements

## Owner words verbatim

> 那再來是告訴我，註冊開機服務不能跟著我每次核定的最新版本自動切換嗎？ 每次都要重新註冊最新版？
>
> 現在依照這份需求，開phase 6.5建立計劃書，這不在一開始roadmap中，所以要寫建立意圖，寫完計劃書後交給claude審核

## Owner decision after review round 1 (2026-12-09)

> 在 Codex 聊天核定（建議）

## Owner decision after the Phase 6 technical exit (2026-12-09)

> 直接切換即可，不用隔離環境

> 重開機測試通過了，繼續實作 Phase 6.5。直接用現有正式服務，Git 和目錄權限在一次性安裝時驗證，不用另外重啟做預檢。
> 且先不要測試功能，電腦我再用 不能被占用GPU

## Project rules

- `AGENTS.md`
- `docs/roadmap/ROADMAP.md#phase-rules`
- `docs/roadmap/PHASE-6.md`
- `docs/requests/2026-12-09-phase-6-5-approved-windows-releases.md`
- `docs/requests/2026-12-08-windows-primary.md`
- `docs/CURRENT.md`
- `docs/decisions/roadmap.md`
- `docs/decisions/verification.md`
- `docs/OPERATING-POLICY.md`
- `docs/tasks/p6-09-windows-production-exit/evidence.md`
- `docs/tasks/p65-00-windows-first-check/evidence.md`
