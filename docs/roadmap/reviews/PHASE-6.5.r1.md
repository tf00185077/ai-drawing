# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.md`
- Verdict: **REVISE**  ·  Confidence: **4/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.007

## Summary

計劃書具備 phase rules 要求的八個欄位，相依順序也正確：現在只開放規劃，First check 和 task specs 要等 Phase 6 關卡通過，與 CURRENT.md:21-22、ROADMAP.md:199-201 一致。但仍有五個問題。(1) Recipe 存放位置衝突：Phase 6 把 recipe 當作 Git 追蹤的 JSON 放在 checkout 裡，由 Workbench 寫入；本計劃卻把每個 release 改成從 commit 封存檔解開、受保護的目錄樹。計劃沒說線上 recipe 要放哪、Git 歷史怎麼保留、怎麼帶到下一版。只要有衝突就會停止切換，「零人工修正」的 exit 系列會一再歸零。(2) 預設路徑綁在程式碼目錄：config.py 的 DB、Gallery、prompt_library、digest cache、lora_train 和 .env 位置都從 _PROJECT_ROOT 推算。每個 release 各有目錄後，這些路徑都會跟著搬家，而計劃沒有把它們固定下來的步驟。(3) 啟動時的 schema 變更繞過 migration 關卡：init_db 每次啟動都會跑 create_all 和 ALTER TABLE ADD COLUMN，等於繞過計劃的「具名 migration」核准模型和回滾假設。(4) Remove 指向 repo 裡不存在的程序：setup.md 是 Docker launcher 指南，沒有任何每版 Backend 替換指令；同時計劃新增了安裝程式、部署服務和 launcher，違反「Remove 要讓專案變小」的規則。(5) 設計可能超出 owner 所問，測試範圍也不清楚：owner 只問「服務能不能跟著我核定的版本、不用每次重新註冊」，計劃卻加了簽章 manifest（金鑰要讓 Codex 無法使用）、獨立部署服務和專屬 service SID、交易 journal、migration 關卡，這是否必要應回問 owner。另外，計劃沒有更新 AGENTS.md 的測試範圍，而目前 launcher 測試被排除在範圍外。整體方向可行，但資料配置和 Remove 要修正後才能執行。

## MAJOR (6)

### F1 — Phase 6 把 recipe 當作 Git 追蹤的 JSON 放在 checkout，Workbench 直接寫入再
- 問題：Phase 6 把 recipe 當作 Git 追蹤的 JSON 放在 checkout，Workbench 直接寫入再 commit。Phase 6.5 則把每個 release 改成從 commit 封存檔解開、受保護的目錄樹。計劃只寫了「Preserve live recipes... Plan each carry-forward against the approved checkout and stop before switching for a conflicting change」，沒說線上 recipe 放在每個 release 目錄裡還是固定的資料根目錄，也沒說沒有 checkout 之後 Git commit 流程和歷史怎麼延續。任何尚未合併的 Workbench 編輯都可能擋住切換，每次擋住都算人工修正，三次 exit 系列就會歸零。
- 證據：PHASE-6.md:87-97「Use one versioned UTF-8 JSON file per recipe in the checkout's prompt_library/recipes/... A Workbench save writes JSON for the normal Git diff and commit workflow」；PHASE-6.5.md:121-123「keep execution roots protected from runtime writes」；PHASE-6.5.md:139-145（carry-forward）。
- 建議：現在就選定設計，或在 First check 列為明確的決策項目：一是把線上 recipe、prompt_library 等執行期可寫資料移到 release 目錄外的固定資料根目錄；二是保留單一 repo checkout 放 recipe，並定義 release 如何吸收它。兩種做法都要寫清楚 Phase 6 的 Git commit 流程怎麼處理。若會改動 Phase 6 架構，要先問 CTY。

### F2 — 所有預設資料路徑和 .env 位置都從程式碼目錄（_PROJECT_ROOT）推算。每個 release 解開到自己的目
- 問題：所有預設資料路徑和 .env 位置都從程式碼目錄（_PROJECT_ROOT）推算。每個 release 解開到自己的目錄後，DB、Gallery、prompt_library、digest cache、lora_train 和 .env 都會跟著搬家。計劃只寫了「Preserve the stable SQLite path」和「Identify credential locations」，沒有把所有相對路徑固定到同一位置的步驟，也沒說新 release 如何在不複製密鑰的情況下取得私有設定。候選版本可能對著全新的空 DB 和空 Gallery 啟動。
- 證據：backend/app/config.py:15-16（_PROJECT_ROOT、_ENV_PATH）、:70（database_url）、:138-139（outputs、gallery）、:160（prompt_library_dir）、:164、:170、:186。
- 建議：在第 2 或第 3 節加一步：列出所有相對於 _PROJECT_ROOT 的預設值，透過受保護的服務環境變數或固定的外部 .env，把每一項都固定到資料根目錄。啟用前加一項檢查，比對候選版本和現行版本解析出的路徑。

### F3 — 計劃只讓具名且驗證過的 migration 通過，並暫緩回滾需要刪除資料的 release。但 Backend 每次啟動
- 問題：計劃只讓具名且驗證過的 migration 通過，並暫緩回滾需要刪除資料的 release。但 Backend 每次啟動都會跑 init_db，執行 create_all 和 ALTER TABLE ADD COLUMN，所以候選版本第一次啟動就可能在確認前改掉正式 DB 的 schema，等於繞過具名 migration 關卡。計劃也沒說失敗的試行要還原 DB 備份，還是只把 binding 切回去。
- 證據：backend/app/db/database.py:18（註解：本專案沒有 migration 框架）、:69-84；PHASE-6.5.md:147-152、:157-159（「Restore the old binding automatically on a failed trial」）。
- 建議：把 init_db 隱含的 schema 變更當成一類 migration。切換前在複製的資料上比對候選版本和現行版本的 schema。寫清楚試行失敗時 DB 怎麼處理：保留新增的欄位或還原備份，以及各自適用的情況。

### F4 — 規則要求 Remove 指名要刪除或凍結的程式碼、工具或文件，讓專案變小。計劃的 Remove 對象是「routine
- 問題：規則要求 Remove 指名要刪除或凍結的程式碼、工具或文件，讓專案變小。計劃的 Remove 對象是「routine setup guide 中需提權的每版 Backend 替換指令」，但 docs/setup.md 是 Docker launcher 指南，沒有這類指令；「recorded Phase 5 and 6 procedures」也不在 repo 裡。同時計劃新增了安裝程式、部署服務和納入版控的 launcher，專案只會變大。計劃還寫要「在 Windows setup 補安裝與復原說明」，但 setup.md 並不是 Windows 服務指南。
- 證據：ROADMAP.md:23「Remove names the code, tools or docs the phase deletes or freezes, so each phase leaves the project smaller」；PHASE-6.5.md:168-172；在 setup.md 搜尋 service/startup 只找到 Docker/launcher 內容（第 49-165 行）。
- 建議：列出實際要刪除或凍結的文件或腳本路徑。若這些程序只存在主機上，就記錄這點，並把 Remove 改成凍結那些已安裝的腳本。也可評估 setup.md 中過時的 Docker launcher 段落是否該列入 Remove。

### F5 — Owner 只問開機服務能不能跟著他核定的版本、不用每次重新註冊。計劃卻加了獨立的 AIDrawingDeploy 服務
- 問題：Owner 只問開機服務能不能跟著他核定的版本、不用每次重新註冊。計劃卻加了獨立的 AIDrawingDeploy 服務和專屬 service SID、owner 簽章的 manifest（金鑰不能讓無人值守的 Codex 使用）、拒絕重放和過期請求、交易 journal、migration 關卡，以及封存檔成員路徑和連結檢查。Owner 的話和 operating policy 都沒有提到「Codex 可能偽造核准」這個威脅模型，OPERATING-POLICY 甚至預設允許 push 到 main。如果 Codex 和 CTY 共用同一個 Windows 帳號，「Codex 用不到的金鑰」可能根本做不到（Unknown 1），而計劃沒有備案。
- 證據：PHASE-6.5.req.md:5；OPERATING-POLICY.md:25；PHASE-6.5.md:53-56、:100-120。
- 建議：先和 CTY 確認威脅模型。若 Codex 被視為可信，有更簡單的做法：做一次 ACL 設定後，CTY 用一個不需提權的指令更新固定的「核定版本」指標，穩定的 launcher 就啟動那個版本。這樣就不需要簽章、防重放和獨立部署服務。若保留簽章，就要寫明 Unknown 1 不成立時的備案，例如改用硬體金鑰或 Windows Hello 確認。

### F6 — AGENTS.md 目前把 launcher 測試排除在範圍外，範圍清單也不含 Phase 6.5 的部署規則。計劃只寫
- 問題：AGENTS.md 目前把 launcher 測試排除在範圍外，範圍清單也不含 Phase 6.5 的部署規則。計劃只寫「Apply AGENTS.md test scope. Keep a focused behavior check only where needed」，既沒有更新 AGENTS.md（Phase 6 有明確做這件事），也沒列出業務測試。結果是安全關鍵的規則要嘛沒有測試，要嘛加了測試卻違反 AGENTS.md。這些規則包括：拒絕未簽章、被改動、過期或重放的請求，journal 的復原判斷，以及封存檔路徑檢查。
- 證據：AGENTS.md「Worker, prompt dashboard, Discord and launcher tests stay outside the active scope until their work is opened」；PHASE-6.md:334-336 有更新測試範圍；PHASE-6.5.md:176-183。
- 建議：加一個步驟：Phase 6.5 開始時更新 AGENTS.md 的測試範圍。每條規則對應一個業務測試，包括簽章／重放／過期請求的拒絕、封存檔成員路徑拒絕、journal 復原判斷。

## MINOR (2)

### F7 — 範圍一節說「The initial managed release is the Backend」，又說只有在 MCP
- 問題：範圍一節說「The initial managed release is the Backend」，又說只有在 MCP 和 served UI 相容，「或其對應 build 能經由驗證過的 Windows 部署路徑切換」時才接受 release。後半句暗示部署路徑也可能切換 MCP 和 UI，與只管 Backend 的範圍矛盾。計劃也沒說 Windows 上 UI 由誰提供；Backend 只掛載了 /gallery。
- 證據：PHASE-6.5.md:32-37；backend/app/main.py:133。
- 建議：寫明本 phase 只管理 Backend，MCP 和 UI 只做相容性檢查；把切換 MCP 和 UI 列為不在範圍內，並說明 UI 由哪個程序提供。

### F8 — 計劃正確指出 maintenance.py 擋不住執行中的 Backend，但沒提出執行期關閉受理的機制；現有關機收尾每
- 問題：計劃正確指出 maintenance.py 擋不住執行中的 Backend，但沒提出執行期關閉受理的機制；現有關機收尾每個 worker 只等 5 秒。計劃也沒說是否需要新增關閉受理的 endpoint 或旗標、由誰呼叫，Unknown 2 的核心因此沒有方向。
- 證據：backend/app/main.py:57-77（timeout=5.0）；queue.py 中找不到執行期關閉受理的控制；PHASE-6.5.md:130-138。
- 建議：列出候選機制，例如由部署服務呼叫的內部關閉受理 endpoint，或等佇列閒置後才停止，並讓 First check 驗證；把 5 秒收尾上限也列入觀察項目。

## Questions for the user

- 在同一台 Windows 主機上無人值守的 Codex，是否被視為可能偽造核准的對象？如果不是，由 CTY 自己用一個指令更新固定指標，是否就夠了，不需要簽章 manifest 和獨立部署服務？
- Phase 6 之後，線上 recipe 和 prompt_library 資料要放在哪裡：Git checkout（保留 Workbench → Git commit 流程），還是 release 目錄外的固定資料根目錄？這會決定 Phase 6 架構要不要改。
- 核准動作是什麼形式？CLI、本機網頁，還是用硬體金鑰／Windows Hello 簽章？CTY 能否在 Windows 主機上、用與 Codex 不同的 Windows 帳號操作？

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀 AGENTS.md。測試範圍寫明 launcher 測試不在目前範圍內，也不為測試框架加測試。
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:21-26 要求 Role / Depends on / Scope / Remove / Unknowns / First check / Exit / Demo 八個欄位，並規定 Remove 必須讓專案在本 phase 範圍外變小。
- [confirmed] project rules: docs/roadmap/PHASE-6.md — PHASE-6.md:87-97 把 recipe 放在 checkout 的 prompt_library/recipes/，由 Workbench 寫入 JSON 供 Git commit。
- [confirmed] project rules: docs/requests/2026-12-09-phase-6-5-approved-windows-releases.md — 意圖是讓既有開機服務跟隨 CTY 核定的版本，註冊保持不變。
- [confirmed] project rules: docs/requests/2026-12-08-windows-primary.md — Windows 是永久主機。
- [confirmed] project rules: docs/CURRENT.md — CURRENT.md:14-22：受管 Backend 目前跑 8766df2，Phase 6 cutover 尚未完成，Phase 6.5 只開放規劃。
- [confirmed] project rules: docs/decisions/roadmap.md — 第 11 行記錄 Phase 6.5 的決策；第 21 行規定 Remove 要讓專案縮小。
- [confirmed] project rules: docs/decisions/verification.md — 通過的定義是沒有新增失敗；回報時要分清驗證到哪一層。
- [confirmed] project rules: docs/OPERATING-POLICY.md — 預設允許 push 到 main；禁止刪除或覆寫模型、輸出和 Gallery 紀錄。
- [confirmed] backend/app/maintenance.py 只在啟動時產生關閉狀態的 app — maintenance.py:10-24 是 closed_app()；main.py:3-8 只在啟動時依 AI_DRAWING_MAINTENANCE 選擇它。
- [confirmed] backend/app/main.py 的關機流程會先擋住 producer 再收尾 — main.py:57-77：對每個 producer 呼叫 request_stop()，再以 timeout=5.0 停止各 worker，結果寫入 maintenance_drain。
- [not_found] 執行中的 Backend 有關閉新工作受理的控制 — 在 queue.py 搜尋 admission/drain，只有 queue.py:1766 的關機阻擋，沒有執行期關閉受理的 endpoint。
- [not_found] service_runtime.py、WinSW XML、deployment.json、release-source.txt、AIDrawingBackend 存在或有文件 — Glob **/service_runtime* 找不到；Grep 只命中計劃本身和 p2-15 的執行紀錄。這些是主機上安裝的檔案，不在版本控制內。
- [incorrect] 日常 setup 指南裡有需提權的每版 Backend 替換指令（Remove 的對象） — docs/setup.md 是 Docker/launcher 流程（第 49-165 行），沒有 Windows service 或每版替換指令。在 docs 搜尋 elevation/Program Files/switch procedure 只找到 Phase 6.5 相關文件。
- [incorrect] 固定的 SQLite 路徑和資料路徑與程式碼位置無關 — config.py:15-16 設定 _PROJECT_ROOT 並從那裡載入 .env；config.py:70、138-139、160、164、170、186 的 DB、outputs、gallery、prompt_library、digest cache、lora_train、sd-scripts 預設都相對於專案根目錄。
- [incorrect] Schema 只會經由具名 migration 變更 — database.py:18、69-84：init_db 每次啟動都跑 create_all 和 ALTER TABLE ADD COLUMN，程式註解寫明沒有 migration 框架。
- [not_found] Backend 負責提供 UI（計劃中「served UI」的相容性） — main.py:133 只掛載 /gallery 靜態檔；計劃沒說明 Windows 上 UI 由誰提供。

_No BLOCKER, but the reviewer did not approve._
