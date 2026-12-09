# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.direct.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $0.870

## Summary

我審查的是 docs/roadmap/PHASE-6.5.direct.md。這份檔案和已經在 r3 核准的 docs/roadmap/PHASE-6.5.md 逐行相同（1–274 行，連 Status 行都一樣）。它沒有根據 owner 的「直接切換」決定改寫，也沒有納入 docs/tasks/p65-00-windows-first-check/evidence.md 已有的 First check 結果。

需求（plans/PHASE-6.5.req.md）有三點：核准的版本由現有服務自動切換、不用每次重新註冊、直接切換不另建隔離環境。計劃的大方向（stable launcher、inbox、bare Git source、journal、admission gate）可以滿足這些需求，程式碼的引用也和 repo 一致。不過照現在的寫法執行，最可能失敗的原因有三個：

1. 已註冊的 MCP 用 PYTHONPATH 直接匯入 production-checkout（p6-09 evidence:49-50、p65-00 evidence:62）。計劃卻讓每個 release 改用服務擁有的新 checkout，又沒有說 MCP 怎麼跟著切換，也沒給操作者這個 checkout 的讀取權限。結果是每次切換都得手動改 Codex 的註冊，這會算成 manual fix，Exit 就達不到。
2. 最高風險的 Unknown 1（服務 SID 能否讀 inbox、fetch bare source，以及 safe.directory 和 ACL 是否可行）被延到「first implementation increment」。這和 phase rule「First check 要在寫 task spec 之前手動跑過」衝突。
3. 有兩份相同的計劃檔，Status 自稱已核准，First check 的勾選項也還寫成待辦。執行者不知道哪份才是正式版，可能把已完成的 First check 重做一遍。

結論是 REVISE。這些都能修，不需要換方向。

## MAJOR (3)

### F1 — 計劃讓每個 release 都 checkout 到服務擁有的新 NTFS 目錄（§2 第 138-139 行），但已註
- 問題：計劃讓每個 release 都 checkout 到服務擁有的新 NTFS 目錄（§2 第 138-139 行），但已註冊的 Codex MCP 是靠 PYTHONPATH 從目前的 production-checkout 匯入 mcp-server。計劃沒有說切換後 MCP 怎麼指向新版本的程式碼。§2 第 116-118 行只給操作者帳號 status 和 exported recipe 的讀取權，所以以操作者身分執行的 MCP 可能連新 checkout 都讀不到。結果會是兩種之一：MCP 一直停在舊版，或每次切換都要手動改 config.toml 的 PYTHONPATH。Exit 第 261-262 行把 out-of-path 操作都算成 manual fix，三次連續零修正就做不到。Phase 6 cutover 也確實需要另外更新 MCP binding，而且那時已在執行的 Codex session 仍然拿到舊的 catalog。
- 證據：p6-09 evidence.md:49-50「The registration change updated only [mcp_servers.ai-drawing.env].PYTHONPATH to the production checkout」；:53-54「The already running Codex integration continued to expose its previous catalog」；p65-00 evidence.md:62「Registered MCP imports mcp-server from the loaded checkout」；計劃第 38-41 行只寫「Hold an incompatible release until the matching clients are available through their existing setup paths」，沒有說明 MCP 的路徑怎麼跟著 release 走。
- 建議：在 §2 或 §3 寫明 MCP 的綁定方式，二選一：(a) 讓 MCP 的 PYTHONPATH 指向一個穩定路徑（例如由 launcher 原子更新的 junction 或 current 指標），並給操作者帳號這個路徑的唯讀 ACL；(b) 明確規定 MCP 用固定的獨立 checkout，不隨 release 切換，並說明相容性怎麼檢查。再寫清楚已在執行的 MCP session 在切換後的預期行為，以及這是否算 manual fix。

### F2 — 風險最高的 Unknown 1（第 60-65 行）是：服務 SID 能否讀 inbox、從操作者擁有的 bare so
- 問題：風險最高的 Unknown 1（第 60-65 行）是：服務 SID 能否讀 inbox、從操作者擁有的 bare source fetch，以及在 NTFS ACL 和 safe.directory 的限制下建出 checkout。計劃沒有在 First check 手動跑過，而是寫成「The first implementation increment verifies inbox admission and service-owned staging」（第 94-96 行），等於延到第一個實作 task 才驗證。p65-00 evidence 也把這部分列為尚未驗證。Phase rule 規定 First check 必須在寫任何 task spec 之前手動跑最高風險的部分。沒有找到 owner 豁免這條規則的紀錄：decisions/roadmap.md:12 只決定要透過現有服務直接切換，沒有豁免手動跑。
- 證據：ROADMAP.md:23「*First check* is a hand run of the riskiest part before any task spec is written」；ROADMAP.md:211-213「Record remaining evidence for staging and activation before writing implementation task specs」；p65-00 evidence.md:79-81「Verify ordinary operator publication and inbox submission and the fault boundaries for exact-object staging under the real service SID. Check local Git fetch and effective ACLs before a candidate can alter the binding.」；計劃第 93-96 行。
- 建議：在 §1 加一個手動執行項目，在寫 task spec 之前完成：用服務的 SID 對一個測試用 bare repo 做 git fetch 和 checkout（例如用以服務身分執行的排程工作，或 PsExec -u "NT AUTHORITY\LocalService"），記錄 safe.directory 和有效 ACL 的結果。這一步不改動正式的 binding。如果 owner 同意延後，就把豁免記錄到 decisions/roadmap.md。

### F3 — PHASE-6.5.direct.md 和 PHASE-6.5.md 內容完全相同，計劃裡沒有任何針對直接切換的修改。第
- 問題：PHASE-6.5.direct.md 和 PHASE-6.5.md 內容完全相同，計劃裡沒有任何針對直接切換的修改。第 27 行還寫「Phase plan approved in Claude review round 3」，但這份檔案現在才第一輪審查。ROADMAP.md:197、CURRENT.md:22 和 creation intent:36 都連到 PHASE-6.5.md，執行者無法判斷哪一份才是正式版本，兩份檔案之後也會各自改動而不一致。另外 §1 的四個 First check 勾選項仍寫成未來要做的事，沒有反映 p65-00 evidence 已經記錄的服務身分、port owner、資料路徑、baseline 的四次人工介入，以及 Git 版本 2.42.0。執行者可能會重做一遍。
- 證據：兩份檔案的 1-274 行逐行相同；direct.md:27；ROADMAP.md:197「[Phase 6.5 plan](PHASE-6.5.md)」；CURRENT.md:22-26；p65-00 evidence.md:15、:22-26、:30-49；AGENTS.md「When behavior changes, update the matching topic doc」。
- 建議：只保留一份正式計劃。可以把直接切換的內容合併回 PHASE-6.5.md 後刪掉 .direct.md，或改用 .direct.md 並同步更新 ROADMAP、CURRENT 和 creation intent 的連結。Status 改成如實寫出目前的審查狀態。§1 把已完成的項目標為完成並連到 p65-00 evidence，只留下尚未驗證的項目。

## MINOR (4)

### F4 — 作為 bootstrap 起點的 checkout（%LOCALAPPDATA%\AI-Drawing\producti
- 問題：作為 bootstrap 起點的 checkout（%LOCALAPPDATA%\AI-Drawing\production-checkout）有 5 個 Workbench 產生的 untracked recipe 檔，操作者帳號也繼承了這個目錄的寫入權。計劃要「adopt as initial confirmed binding」，但第一次切換時沒有可用作三方比對 base 的 snapshot。計劃也沒說 recipe-only Git patch 要包含 untracked 檔：一般的 git diff 不會列出 untracked 檔，第一次切換時這 5 個 recipe 可能被漏掉。
- 證據：p65-00 evidence.md:70-74「Five Workbench-authored recipe files are untracked in the loaded checkout... Its inherited operator write access predates the protected release layout」；計劃第 177-180 行、第 186-191 行。
- 建議：寫明 -ExportRecipes 要包含 untracked 檔（例如用 git add -N 或 git status --porcelain 列出）。第一次切換前必須先完成一次 export，作為三方比對的 base。也要寫明起點 checkout 的操作者寫入權是保留、移除，還是只在第一次切換後失效。

### F5 — 計劃要求為 launcher 規則寫業務測試，例如未核准的 release、stale 或重複的請求、tree 不符、未
- 問題：計劃要求為 launcher 規則寫業務測試，例如未核准的 release、stale 或重複的請求、tree 不符、未確認的試行要復原（第 240-243 行）。但 launcher 放在 scripts/windows-release/，AGENTS.md 的 Verification 指令只會跑 backend/tests、mcp-server/tests 和 frontend。計劃沒說這些測試放在哪裡、用什麼指令執行，結果可能是寫了測試卻從來沒有被執行。
- 證據：AGENTS.md Verification 區塊只列出 backend/tests、mcp-server/tests 和 npm --prefix frontend；Glob scripts/windows-release/** 找不到任何檔案；AGENTS.md「Worker, prompt dashboard, Discord and launcher tests stay outside the active scope until their work is opened.」
- 建議：在第一個實作 task 寫明 launcher 測試的位置（例如 scripts/windows-release/tests）和執行指令，並在 AGENTS.md 的 Verification 和測試範圍一起補上。

### F6 — Recipe 的保存有兩套機制疊在一起：核准前用 -ExportRecipes 匯出 patch 並 commit 進
- 問題：Recipe 的保存有兩套機制疊在一起：核准前用 -ExportRecipes 匯出 patch 並 commit 進 main，切換時再對 live edit 做三方比對並帶到新 checkout。Exit 只要求「Workbench recipe 匯出進 main 後，切換後仍保留」。三方比對、carry-forward，以及再匯出的流程是額外的複雜度，會增加切換失敗的機會。
- 證據：計劃第 176-194 行；Exit 第 256-258 行。
- 建議：可以考慮簡化：切換時如果 live checkout 還有 snapshot 之後才出現、而且不在 incoming 裡的 recipe 改動，就保留舊版本並回報，要求先再 export 一次，這樣就不必做 carry-forward。也可以明確寫出保留三方比對的理由，例如使用者在核准到切換之間仍會持續編輯。

### F7 — Remove 寫「in a Windows services section of setup」，但 setup.md
- 問題：Remove 寫「in a Windows services section of setup」，但 setup.md 沒有這個章節，只有「Windows-local deployment」。
- 證據：docs/setup.md:5「## Windows-local deployment」；Grep 沒有找到「Windows services」標題。
- 建議：寫明是新增章節，還是放進既有的 Windows-local deployment 章節。

## Questions for the user

- PHASE-6.5.direct.md 和 PHASE-6.5.md 要保留哪一份當正式計劃？另一份要刪除，還是凍結？
- 服務 SID 做 fetch、staging 和 ACL 的驗證，是否同意延到第一個實作 increment，不在 First check 先手動跑？如果同意，請把這個豁免記錄到 decisions/roadmap.md。
- Codex 的 MCP 應該隨每個核准的 release 自動切換，還是固定在一份獨立的 checkout？

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀。What tests to keep 規定 launcher 測試不在目前範圍，Verification 只列出 backend、mcp 和 frontend 的指令。
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:21-26 是八個欄位、First check 要在 task spec 之前手動跑，以及 manual fix 的定義；:194-222 是 Phase 6.5 條目。
- [confirmed] project rules: docs/CURRENT.md — CURRENT.md:14-26：目前跑的是 fd06cc7，連結指向 PHASE-6.5.md 和 p65-00 evidence。
- [confirmed] project rules: docs/requests/2026-12-09-phase-6-5-approved-windows-releases.md — :28-34 是直接切換的決定；:36 連到 PHASE-6.5.md。
- [confirmed] project rules: docs/decisions/roadmap.md — :11-12 是開啟 Phase 6.5 和改用直接切換的決定，沒有豁免 First check 手動跑。
- [confirmed] project rules: docs/decisions/verification.md — 已讀：Windows 是驗收主機；pass 的意思是沒有新增失敗；回報時要分清驗證的層級。
- [confirmed] project rules: docs/tasks/p65-00-windows-first-check/evidence.md — :77-88 列出尚未驗證的項目，其中包括服務 SID 的 staging 和 ACL。
- [confirmed] project rules: docs/tasks/p6-09-windows-production-exit/evidence.md — :43-56 記錄 MCP 的 PYTHONPATH 指向 production checkout。
- [incorrect] PHASE-6.5.direct.md 是新的直接切換版本 — 和 docs/roadmap/PHASE-6.5.md 逐行相同；Status 行自稱已在 r3 核准。
- [confirmed] backend/app/maintenance.py 存在，可以擴充成 live admission gate — maintenance.py:10-24 目前只有啟動時使用的 closed_app，除了 GET /maintenance/status 以外一律回 503。
- [confirmed] backend/app/main.py 的 lifespan 會執行 init_db 並啟動各個 producer — main.py:44-54 依序執行 init_db、trainer、watcher、queue 和 history watcher；:59-70 關閉時先 request_stop，再各自以 5 秒逾時 join。
- [confirmed] backend/app/db/database.py::init_db — database.py:69
- [not_found] scripts/windows-release/service_runtime.py 等新檔案（計劃要新增） — Glob scripts/windows-release/** 沒有結果，符合計劃中「新增」的描述。
- [not_found] setup.md 有 Windows services 章節 — setup.md 的標題只有 :5「Windows-local deployment」。
- [confirmed] Remove 中的主機本地腳本存在 — p65-00 evidence.md:47「All three host-local legacy scripts named in the phase plan are present.」（repo 內無法直接驗證）

_No BLOCKER, but the reviewer did not approve._
