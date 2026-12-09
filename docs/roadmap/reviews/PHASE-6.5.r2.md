# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: mixed
- Next action: **ASK_USER**  ·  Cost: $0.595

## Summary

Owner 已決定在 Codex 聊天中核准，所以簽章 manifest 和獨立部署服務都移除了，設計明顯變簡單。路徑固定、init_db 的 migration 邊界、測試範圍、Remove 和 UI/MCP 範圍都已處理。phase rules 的八個欄位齊全，相依關係也符合 CURRENT.md:21-22。

還有三個問題會讓執行失敗：
- (F1) Recipe 的 commit 流程斷了。Recipe 放在服務自己的 Git checkout，但 `.git` 不讓 Backend 寫入，一般操作者帳號又只能寫 inbox 和 staging，所以沒有人能把 Workbench 的修改 commit 回 main。這些修改只會以未 commit 的 diff 形式一版一版帶下去。只要 main 也改到同一個 recipe 就會衝突、切換被擋住，exit 系列就要重來。
- (N1) 確認時序有漏洞。計劃在 normal lifespan 對正式 DB 啟動之前，就把候選版本記為「已確認」。如果正式啟動失敗，或重開機後失敗，復原目標會是壞掉的新版本，而不是上一版。
- (F8) First check 要驗證一個不存在的機制。執行中的 Backend 目前沒有關閉受理的機制，First check 卻要「verify」它，手動跑不出來。

另有兩個小問題：Codex 已被視為可信，但 inbox ACL、staging 摘要、hook 檢查和保留完整歷史的 Git 匯入仍然偏重；操作者呼叫不算 MCP 外呼叫的例外，也應該寫得更清楚。

## MAJOR (3)

### F1 — 服務 checkout 內的 Workbench recipe 沒有可行的 Git commit 路徑
- 位置：§2 第 109-119、129-134 行；§3 第 161-173 行
- 問題：Recipe 留在服務的 Git checkout，但 `.git` 不讓 Backend 寫入，一般操作者帳號又只能寫 inbox 和 staged input、讀取 status。所以沒有任何身分能在 checkout 裡 commit Workbench 的修改，也沒辦法把修改推回 main。計劃改成每次切換時把未 commit 的 diff「carry forward」到新 checkout，這些 recipe 就永遠不會進到 main。之後只要 main 也改到同一個 recipe 檔（例如 Codex 在開發 repo 修改 recipe，或 Phase 6 的轉換工具重寫），就會衝突、擋住切換。每擋一次就算 manual fix，exit 系列要重來。PHASE-6.md 要求的是「normal Git diff and commit workflow」，不只是保留 diff。
- 證據：PHASE-6.md:92-97「A Workbench save writes JSON for the normal Git diff and commit workflow... Stop Backend writers during Git operations」；PHASE-6.5.md:133-134「Keep service code and `.git` protected from Backend runtime writes」；:109-112 操作者只有 inbox/staged input 寫入和 status 讀取的權限；:167-170「Carry forward disjoint edits as normal Git changes in the new checkout」。
- 建議：寫清楚 recipe 怎麼回到 main。例如每次切換前，由 launcher 在 fence 之後把 recipe diff 匯出成 patch 放進 status 目錄，讓 Codex 在開發 repo commit 並推上 main，下一個核准的 commit 就會包含它；或明定由哪個身分、在什麼時候對服務 checkout 執行 commit。另外在 Exit 加一項：Workbench 存檔的內容出現在 main 的某個 commit 中。

### N1 — 在正式 DB 上啟動之前就寫入「已確認」，正式啟動失敗時會復原到壞掉的版本
- 位置：§3 第 184-195 行
- 問題：計劃在 closed/read-only 試行或 DB 複本上驗證後，就「Persist confirmation before enabling normal lifespan and traffic」。但 normal lifespan 是候選版本第一次對正式 DB 跑 init_db、啟動 producer 和 watcher（main.py:44-54）。如果這一步失敗，例如 DB 檔被鎖、路徑權限不對或 watcher 啟動失敗，或在這之後重開機，「last confirmed」已經是候選版本，計劃的「recover to the last confirmed compatible release」會一直重啟壞掉的版本，不會回到上一版。另外，closed_app 除了 /maintenance/status 一律回 503（maintenance.py:19-23），所以「application reads in the read-only trial」做不到，必須新增程式碼，或只能在 DB 複本上做。
- 證據：PHASE-6.5.md:186-189；main.py:3-8（模式在 import 時就決定，切換到 normal 必須重啟程序）、:44-54；maintenance.py:19-23。
- 建議：把確認拆成兩階段：在正式 DB 上 normal 啟動成功，且通過 health 和 revision 檢查後，才寫入最終確認；在那之前失敗就自動回到上一個已確認的 binding，必要時一併還原啟動前的 DB 快照。明寫 application read 只在 DB 複本上做，或把 read-only 試行模式列為一項 Backend 實作任務。

### F8 — 執行期關閉受理的機制不存在，First check 卻要求驗證它
- 位置：§3 第 141-150 行；§1 第 87 行
- 問題：計劃寫「In the First check verify a protected service-local maintenance signal consumed by the running Backend, with a receipt that admission is closed」。但 Backend 沒有這個機制：closed 模式只在 import 時決定，關機時的 request_stop 只在 lifespan 結束時才會觸發。First check 依規定要在寫 task spec 之前手動跑，沒辦法驗證一個還沒實作的功能。計劃也沒有把這個機制列為實作項目（要改哪些檔案、哪些 endpoint 或 producer 要檢查旗標）。結果可能是第一個 task spec 就卡住，或在沒有關閉受理的情況下切換，讓競爭寫入繞過 drain。
- 證據：main.py:3-8、:57-77；maintenance.py:10-24；ROADMAP.md:23「First check is a hand run of the riskiest part before any task spec is written」。
- 建議：First check 改成用現有機制手動觀察競爭情況，例如停止服務前輪詢佇列、訓練和下載狀態直到閒置，記錄停止後會被打斷的工作。另外把「執行期關閉受理的旗標、讀取旗標的元件、會被擋下的 API」明列為第一個實作 task 的範圍，並在測試範圍中加一個業務測試：受理關閉後提交新工作會被拒絕。

## MINOR (2)

### N2 — Codex 已視為可信，部署機制仍可再簡化
- 位置：§2 第 109-137 行
- 問題：Owner 已把 Codex 視為可信操作者，但計劃仍保留 inbox ACL、request ID 重放處理、staging digest、封存檔成員和連結檢查、executable hooks 檢查，以及帶完整歷史的 Git 匯入。這些檢查防範的是不可信輸入。但輸入其實就是 CTY 審過、已在 main 上的 commit，而且 hooks 本來就不會隨 commit 傳遞。staged input 的格式（bundle、封存檔或 ref）也沒寫，執行者要自己猜。
- 證據：PHASE-6.5.md:47-50（Codex 是可信操作者）；:129-134。
- 建議：考慮讓提交內容只有 commit SHA 加核准參照，由 launcher 以服務身分從固定的本機 canonical repo 用 fetch 取得該 SHA，再驗證 tree。這樣可以省掉 staging digest 和成員路徑檢查。如果保留現行設計，請寫明 staged input 的確切格式。

### N3 — 操作者呼叫不算 manual fix 的例外，和 phase rule 的定義有出入
- 位置：Exit 第 233-235 行
- 問題：ROADMAP 規定只要在 MCP 以外呼叫就算 manual fix，但計劃寫「Planned Windows operator and MCP acceptance calls are separate paths」，把 Submit-WindowsRelease.ps1 排除在外。ROADMAP 的 Phase 6.5 Exit 也暗示這條路徑可以接受，但這個例外沒有明確記錄或取得 owner 核准。
- 證據：ROADMAP.md:24「A manual fix is any human action, retry, workaround or call outside MCP between the request and the result」；ROADMAP.md:211-213。
- 建議：在 Exit 中明列每次 run 允許的固定步驟：一次聊天核准，加一次 Submit 呼叫，再加上列出的 MCP 呼叫。超出這些的任何操作都算 manual fix，必要時請 owner 確認這個例外。

## Prior findings

- F1: partially_resolved — 計劃已選定把 recipe 留在服務載入的 Git checkout（第 163-173 行），與 PHASE-6.md 一致。但 Git commit 由誰執行、何時執行，仍沒有說明，詳見本輪 F1。
- F2: resolved — 第 151-160 行改為從受保護的機器本地設定提供所有絕對路徑，切換前比對現行版本與候選版本解析出的路徑，並拒絕解析到新的空 DB 或空 Gallery 的候選版本。load_dotenv 預設不覆寫既有環境變數（config.py:65），這個做法可行。
- F3: resolved — 第 175-183 行把 init_db 的啟動 DDL 視為 migration 邊界：先在 SQLite 複本上啟動並比對 schema，再用現行版本讀取結果，寫明保留相容的新增欄位並優先回滾 binding。剩下的確認時序問題另列為 N1。
- F4: resolved — Remove 改為凍結兩支主機本地安裝腳本及其包裝腳本（第 203-210 行），與 ROADMAP.md:205-206 的 Phase 6.5 Remove 一致。這些路徑不在 repo 內，無法在這裡驗證，First check 應記錄它們確實存在。
- F5: resolved — Owner 已決定在 Codex 聊天中核准（req.md:9-11）。計劃移除了簽章 manifest 和獨立部署服務，改把 Codex 視為可信操作者（第 47-50 行）。殘留的比例問題另列為 N2（MINOR）。
- F6: resolved — 第 216-221 行寫明在第一個實作任務更新 AGENTS.md 的測試範圍，並列出對應各規則的業務測試。
- F7: resolved — 第 34-39 行寫明 MCP 和另外啟動的 Vite UI 只做相容性檢查，不相容的 release 會暫緩。
- F8: partially_resolved — 計劃指出需要「protected service-local maintenance signal」，但 Backend 目前沒有這個機制，First check 卻要求去「verify」它。詳見本輪 F8，嚴重度提高為 MAJOR。

## Questions for the user

- Workbench 在正式服務上儲存的 recipe 要怎麼進到 main？由 Codex 在開發 repo 取得匯出的 patch 後 commit，還是由服務 checkout 自己 commit？誰有權限、在什麼時候做？
- 提交 release 時，是否可以只送 commit SHA，由 launcher 從本機 canonical repo（E:\tim-project\ai-drawing）讀取？這樣可以省掉 staging 封存檔和摘要驗證。

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀。launcher 測試目前不在範圍內；計劃第 216-218 行說明會在第一個實作任務更新測試範圍。
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:23-24 規定八個欄位和 manual fix 的定義（任何在 MCP 以外的呼叫都算）。ROADMAP.md:192-216 是 Phase 6.5 的條目。
- [confirmed] project rules: docs/roadmap/PHASE-6.md — PHASE-6.md:49「Recipes always live in the checkout」；:92-97「A Workbench save writes JSON for the normal Git diff and commit workflow... Stop Backend writers during Git operations」；:269 註冊 generate_from_recipe。
- [confirmed] project rules: docs/requests/2026-12-09-phase-6-5-approved-windows-releases.md — 第 13 行「Approve releases in the Codex chat」；第 25-26 行寫明由 Codex 在主機上提交 release。
- [confirmed] project rules: docs/CURRENT.md — 第 14-22 行：受管 Backend 目前跑 8766df2，Phase 6 cutover 尚未完成，Phase 6.5 只開放規劃。
- [confirmed] project rules: docs/requests/2026-12-08-windows-primary.md、docs/decisions/roadmap.md、docs/decisions/verification.md、docs/OPERATING-POLICY.md — 內容與上一輪相同，這次沒有重讀全文。計劃第 53-54 行引用 operating policy 的保留要求。
- [confirmed] plans/PHASE-6.5.req.md 記錄 owner 選擇在 Codex 聊天核准 — req.md:9-11「在 Codex 聊天核定（建議）」。
- [confirmed] backend/app/maintenance.py 的 closed app 只在啟動時選用，且只提供 /maintenance/status — main.py:3-8 在 import 時依環境變數選擇 closed_app；maintenance.py:19-23 除了 GET /maintenance/status 一律回 503，所以 closed 模式下無法做任何應用程式讀取。
- [not_found] 執行中的 Backend 可以接收受保護的 maintenance signal，關閉受理新工作 — main.py:41-77 只在 lifespan 結束時 request_stop()；maintenance.py 只在啟動時作用。repo 裡沒有執行期關閉受理的機制。
- [confirmed] 所有預設路徑都從 _PROJECT_ROOT 推算，.env 從 checkout 根目錄載入 — config.py:15-16、:65 load_dotenv(_ENV_PATH)、:70 database_url。計劃第 151-160 行已處理。
- [not_found] Remove 中的主機本地腳本 Install-Phase5Backend.ps1、Activate-Phase6.ps1、Run-ApprovedPhase6.ps1 — Grep 只在 PHASE-6.5.md 找到這些名稱；它們位於 %LOCALAPPDATA%，不在 repo 內，在這裡無法驗證。
- [confirmed] scripts/windows-release/ 目前不存在，是新建的位置 — Glob scripts/windows-release/** 找不到任何檔案。
- [confirmed] docs/setup.md 有 Windows-local deployment 段落可以擴充 — setup.md:5-9 有「Windows-local deployment」段落，說 Backend 讀取 repo 根目錄的私有 .env，但沒有服務或切換程序。
- [confirmed] MCP 的 wait_for_job、gallery_get 存在；generate_from_recipe 由 Phase 6 提供 — tool_catalog.py:42、:49；generate_from_recipe 還不在 catalog 中，屬於 PHASE-6.md:269 的工作，符合 Phase 6.5 依賴 Phase 6 的關係。

_No BLOCKER, but the reviewer did not approve._
