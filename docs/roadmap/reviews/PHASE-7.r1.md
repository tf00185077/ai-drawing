# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-7.md`
- Verdict: **REVISE**  ·  Confidence: **6/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $0.204

## Summary

沒有提供其他需求,故以 plans/PHASE-7.req.md 的 owner 原話為準:不要因模型/資料缺少而擋住 ComfyUI、Backend、MCP 啟動,只檢查路徑與服務是否可用。計畫方向正確,層級也對:把啟動閘門縮到核心路徑,並把資源檢查移到各項操作。計畫包含 phase-rules 要求的欄位(Role、Depends on、Scope、Remove、Unknowns、First check、Exit、Demo),也已列入 ROADMAP 與 CURRENT。主要風險是與 Phase 6.5 尚未完成安裝與驗證的相依順序寫得不清楚、若干部署步驟措辭模糊,以及 Job checks 範圍偏大。這些可在進入 task spec 前修正,不需要重寫方向。

## MAJOR (3)

### F1 — Phase 7 的 Windows 部署政策步驟依賴 Phase 6.5 的核准部署流程,以及 release_chil
- 問題：Phase 7 的 Windows 部署政策步驟依賴 Phase 6.5 的核准部署流程,以及 release_child.py、release_trial.py 的檢查。但 CURRENT.md 寫明 Phase 6.5 的安裝與 Windows runtime 驗證仍未完成。計畫只寫「follows the approved exact-revision procedure available on the host at that point」,沒有說明 Phase 6.5 尚未安裝時該走哪條路,也沒有說明 Phase 7 是否必須等 Phase 6.5 完成。
- 證據：docs/CURRENT.md:34「Installation and Windows runtime verification remain pending.」;PHASE-7.md:21-22、139-142「Preserve Phase 6.5 authorization and recovery」。
- 建議：在 Depends on 明確寫出:Phase 6.5 是否為硬性前置條件。若不是,說明未安裝時以哪個確切程序套用 manifest 變更。First check 第 1 步已經要記錄 Phase 6.5 是否 active,可以把這個結果直接綁定為分支決策。

### F2 — 部署政策段的核心動作寫成「smallest supported configuration migration for
- 問題：部署政策段的核心動作寫成「smallest supported configuration migration for the confirmed baseline」。管理員位置的 ACL、原子發佈、備份、以及「refuse unexpected changes」都沒有可執行的規格。管理員保護的 production manifest 若寫錯,會讓服務無法啟動。計畫沒有把已知的 required_files、writable_dirs、hardlink_dirs 三個 key 的目標形態寫出來。
- 證據：scripts/windows-release/service_runtime.py:142-165 的 check_storage 對 required_files 逐一開檔、對 hardlink_dirs 做 hard link。release_trial.py:18、180 會重新對映這些 key。PHASE-7.md:126-142 只有原則,沒有目標 schema。
- 建議：在 First check 的產出中要求列出各 manifest key 刪除或保留的清單,以及驗證指令。同時說明新 manifest 缺少某個 key 時,check_storage 與 release_trial 的 _rebase_paths 是否仍能處理;若不能,需要改程式,這在計畫中沒有寫。

### F3 — Job checks 一段把 Civitai 下載重構(先做 hard-link 探測、再讀 provider body
- 問題：Job checks 一段把 Civitai 下載重構(先做 hard-link 探測、再讀 provider body)、訓練 runtime 探測、LoRA delivery 和影片檢查綁在一個階段。真正的需求只是「啟動不要被缺少的資源擋住」。把 hard-link 與工作目錄檢查移到下載路徑,屬於新增行為,不是只刪除閘門,會動到已通過驗收的 hash 驗證、no-overwrite 和 recovery 路徑。計畫也沒有說明如果 First check 證明各操作已經擁有該檢查,這些改動就應該省略。
- 證據：PHASE-7.md:143-158 列出 civitai_resource_acquire.py、civitai_safe_download.py、lora_delivery.py 的改動;PHASE-7.md:85-87 又說「Remove duplicate preflight checks where the First check demonstrates…」。兩處之間的條件關係不清楚。
- 建議：把每個 Job checks 項目標成「僅在 First check 證明缺口時才做」,預設為不動。優先順序應是先刪閘門,再補診斷。Civitai hard-link 探測移動只在 First check 證明 NTFS 失敗會洩漏成通用錯誤時才納入。

## MINOR (3)

### F4 — Exit 要求每次運行都使用「missing optional resource」並產生圖片,但沒有指定要使用哪個 op
- 問題：Exit 要求每次運行都使用「missing optional resource」並產生圖片,但沒有指定要使用哪個 optional 資源或哪個操作(例如 FILM 影片或 Anima 工作流程)。「The planned startup and fixture setup precede each MCP request」也沒有定義固定的 fixture。三次連續零人工修復的判斷因此可能不一致。
- 證據：PHASE-7.md:191-201。
- 建議：在 First check 的輸出中固定一個具名的缺少資源情境與一個具名的相容資源。

### F5 — 計畫要求先修改 AGENTS.md 的 Phase 7 測試範圍才能加測試。這與 AGENTS.md「What test
- 問題：計畫要求先修改 AGENTS.md 的 Phase 7 測試範圍才能加測試。這與 AGENTS.md「What tests to keep」一致,但沒有指定誰在什麼時間點做,也沒有說明是否需要 owner 核准。AGENTS.md 是專案規則,擅自修改屬於規則變更。
- 證據：PHASE-7.md:168-169;AGENTS.md「What tests to keep」。
- 建議：標明 AGENTS.md 範圍修改要由 CTY 核准,並放在第一個實作 task 之前。

### F6 — 「Keep a private recovery copy of the planning documents outs
- 問題：「Keep a private recovery copy of the planning documents outside E:」放在 owner handoff 中,與 Phase 7 的目標沒有明確關聯,而且沒有說明複製到哪裡、由誰負責。另外,「Unknown 3」(MCP 是否能在同一服務生命期內看到模型增減)沒有指出可能的修復位置。
- 證據：PHASE-7.md:57-58、95-97。
- 建議：改成一個可驗證的動作(例如具體的備份位置),或刪除這一句。

## Questions for the user

- Phase 7 是否必須等 Phase 6.5 的安裝與 Windows runtime 驗證完成後才能實作與部署?若不必,Phase 6.5 未安裝時的 manifest 變更要走哪個核准路徑?
- Exit 中「missing optional resource」要用哪個具體工作流程或資源作為固定情境?

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀,含 What tests to keep 與 Windows 驗證規則
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:23-28;所需欄位與 3 次零人工修復的規則
- [confirmed] project rules: docs/CURRENT.md — 已讀;CURRENT.md:36-41 有 Phase 7 planned,CURRENT.md:34 寫明 Phase 6.5 安裝與驗證仍待完成
- [confirmed] project rules: docs/roadmap/PHASE-6.5.md — 已讀 PHASE-6.5.md:24-37(Status 段落)
- [confirmed] Phase 7 已列入 ROADMAP 與 INDEX — ROADMAP.md:226-252;INDEX.md:17;decisions/roadmap.md:14
- [confirmed] owner request 文件存在 — docs/requests/2026-12-09-phase-7-service-startup.md
- [confirmed] scripts/windows-release/service_runtime.py、release_child.py、release_trial.py 存在 — Glob 命中三個檔案
- [confirmed] Backend 服務檔案存在:generate.py 以外的 phase4_video.py、resource_generation.py、lora_trainer.py、civitai_resource_acquire.py、civitai_safe_download.py、lora_delivery.py — Glob 在 backend/app/services/ 命中;generate.py 未單獨檢查
- [confirmed] scripts/run-mcp-server.bat 存在 — Glob 命中 scripts\run-mcp-server.bat
- [confirmed] supervisor 啟動閘門含 required_files、writable_dirs、hardlink_dirs,並檢查 ComfyUI /system_stats 的 CUDA 與 Backend /health — service_runtime.py:142-189
- [confirmed] release_trial.py 引用 VIDEO_STAGING_DIR、FILM_WORK_DIR 並重新對映 required_files — release_trial.py:18、180
- [not_found] 實際的 WinSW 綁定與受保護 manifest 內容 — 在 repository 外的 Windows 主機上,無法驗證;計畫也把它列為 Unknown 1 與 First check
- [not_found] FastAPI lifespan 是否有啟動閘門 — 未檢查;計畫自己把它列為待 First check 確認的 Unknown

_No BLOCKER, but the reviewer did not approve._
