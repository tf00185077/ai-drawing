# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-7.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.150

## Summary

上一輪的六項發現都已處理。計畫符合 owner 原話:啟動只檢查路徑與服務是否可用,模型與工作流程的資源檢查移到各項操作。計畫也含 phase-rules 要求的欄位。計畫引用的程式碼(service_runtime.py check_storage、release_trial.py 的 _rebase_paths 與 binding_config)和文件都存在,與敘述相符。剩下的風險是 Phase 6.5 的啟用與否未知,以及部署步驟需要在真實 Windows 主機上執行。計畫把這兩點都放進 First check,並寫了分支。

## MINOR (1)

### F7 — Exit 的重複次數與固定情境耦合過緊
- 位置：PHASE-7.md:254-264
- 問題：每次計入的運行都要重新提供 fixture(Qwen、VAE、缺主模型、SDXL 對照),再加上服務重新啟動與全新的 MCP stdio 工作階段。步驟很多,但沒有寫出由誰確認 fixture 已就緒。計畫只說「Record the prepared fixture and the service PIDs before the first call」。
- 證據：PHASE-7.md:163-170、254-257。
- 建議：在 task spec 階段寫一份可重複使用的 fixture 檢查清單,以免因為準備差異而重置三連勝計數。

## Prior findings

- F1: resolved — Depends on 現在寫明 CTY 已授權在已安裝的服務上進行 Phase 7,Phase 6.5 可維持待辦。舊綁定走已核准的直接 Windows 服務程序,Phase 6.5 已啟用時走其核准程序。CURRENT.md:40-43 與此一致。
- F2: resolved — 新增「Target Windows storage checks」表,對每個角色列出 required_files、writable_dirs、hardlink_dirs 的目標內容。三個 key 都保留,hardlink_dirs 用空陣列。這符合 service_runtime.py:143-150 的直接索引和 release_trial.py:180-188 的 _rebase_paths(它可處理空 list)。部署段也有 SHA-256、ACL、原子替換與回復的步驟。
- F3: resolved — Job checks 改為有條件執行,預設不動。只有 First check 證明缺口才開 task。Civitai 的探測移動也受此條件約束。
- F4: resolved — 新增「Fixed Windows acceptance fixture」,指定 Anima 缺 anima_baseV10.safetensors,以及 SDXL Base 1.0 作為對照。這個固定情境也符合 owner 在 round 1 後的決定。
- F5: resolved — Offline 段寫明 AGENTS.md 測試政策的變更要交給 CTY 核准。
- F6: resolved — 規劃文件備份現在有明確路徑 %LOCALAPPDATA%\AI-Drawing\phase-7-plan-backup-2026-12-09,負責人是 Codex。Unknown 3 的追蹤路線也已寫出(MCP list_resources → Backend 路由 → ComfyUI 清單)。

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀,測試範圍與 Windows 驗證規則
- [confirmed] project rules: docs/CURRENT.md — CURRENT.md:36-43 有 Phase 7 planned,並寫明可在已安裝服務路徑上進行
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — 上一輪已讀;本輪計畫仍含 Role、Depends on、Scope、Remove、Unknowns、First check、Exit、Demo
- [confirmed] project rules: plans/PHASE-7.req.md — 已讀 owner 原話與 round 1 之後的決定
- [confirmed] check_storage 直接索引三個 key — service_runtime.py:143、146、150
- [confirmed] release_trial 重新對映三個 key,且可處理空陣列 — release_trial.py:90-102、180-188;_rebase_paths 對空 list 回傳空 list
- [confirmed] docs/tasks/p6-09-windows-production-exit/evidence.md 存在 — Glob 命中
- [confirmed] docs/windows-local-migration.md 與 owner request 文件存在 — Glob 命中
- [confirmed] backend 有 VIDEO_STAGING_DIR、FILM_WORK_DIR、ffprobe 的操作內檢查 — Grep 命中 generate.py、film_postprocess.py、phase4_video_output.py、config.py
- [not_found] 實際 WinSW 綁定與受保護 manifest — 位於 repository 外的 Windows 主機;計畫以 First check 處理
