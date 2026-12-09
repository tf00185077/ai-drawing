# Plan review — round 3

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.direct.md`
- Verdict: **REVISE**  ·  Confidence: **6/10**  ·  Overlap: mixed
- Next action: **ASK_USER**  ·  Cost: $0.355

## Summary

我審查的是 docs/roadmap/PHASE-6.5.direct.md。第 1 行註明正式版是 docs/roadmap/PHASE-6.5.md。我用 Grep 確認過，這一輪新增的關鍵句在正式版也有（:46-47、:150）。

上一輪的發現大多已處理：
- F8（fd06cc7 沒有 admission gate）：已改成在一次性安裝時，另外核准一個支援 gate 的 Backend 作為起點，Exit 也改從這個起點開始計數。
- F1（MCP 更新來源）：已處理。
- F10（安裝時的重啟）：已處理。
- F4（舊 checkout 權限）：已處理。

還有兩個 MAJOR 問題，都出在修 F8、F9 時新加的內容，照現在的寫法執行可能會失敗：

1. 第一次切換時，Workbench recipe 要怎麼匯出和保留，計劃前後矛盾。計劃規定第一次 export 要在 admission 關閉、寫入停止時做，而且這份 export 是第一次切換的 snapshot。但 fd06cc7 沒有 gate，無法這樣停止寫入。計劃另外指定第一次切換用「verified attended legacy stop」程序，可是整份計劃和 evidence 都沒有定義這個程序。evidence 反而記錄舊的 idle 檢查會在 stop 前留下新寫入的空窗。
2. 核准後的「read-only compatibility probes」沒有出現在 §3 的啟用流程裡。§3 確認啟用前只檢查 revision、health 和資料庫。計劃沒寫由誰執行 probe、在什麼時間點執行，也沒寫 probe 失敗時要不要回到原版本。如果由 Codex 手動執行，按 Exit 的規則會被算成 manual fix（不在既定路徑上的手動操作）。

整體方向可行，這兩點各補一段說明就能解決。結論是 REVISE。

## MAJOR (2)

### F11 — 第一次從 fd06cc7 切換時，recipe 怎麼匯出、寫入怎麼停止，前後矛盾也沒有定義
- 位置：§2 第 151-157 行；§3 第 203-214 行、第 215-224 行
- 問題：修 F8 後，計劃改成在安裝時用「verified attended legacy stop, backup and health procedure」把系統切到一個支援 gate 的版本。但這個程序在計劃、setup 和 evidence 裡都找不到定義，所以並沒有經過驗證。

§3 規定 recipe export 要由 launcher 在 recipe 和 workflow 寫入停止時收集，而且「The first export establishes the snapshot for the first proposed switch」。可是第一次切換的對象是 fd06cc7，它沒有 live gate，無法照這個方式停止寫入。所以第一份 snapshot 要怎麼取得（例如先停掉服務再收集），以及三方比對的基準從哪裡來，計劃都沒寫。

起點 checkout 裡有 5 個沒有被 Git 追蹤的 Workbench recipe。如果執行者照字面去做，不是卡住，就是在沒有可靠 snapshot 的情況下建立新 checkout，這些 recipe 可能遺失或被覆蓋。
- 證據：計劃第 153-154 行：「Apply the verified attended legacy stop, backup and health procedure to that first transition」。
計劃第 205-207 行：「collects a revision-bound, recipe-only Git patch while recipe and workflow writers are fenced... The first export establishes the snapshot for the first proposed switch」。
p65-00 evidence.md:45-47：「The legacy pre-stop idle checks ... leave a window for new writes before stop」。
evidence.md:79：「Five Workbench-authored recipe files are untracked」。
backend/app/maintenance.py:10-24 只有 closed_app。
- 建議：把第一次切換寫成明確的步驟：先停掉 fd06cc7 服務，等 Job Object 裡的 child process 結束，再確認沒有其他程式在寫入。接著在服務停止的狀態下收集 recipe patch（包含沒有被追蹤的檔案）和 SQLite 備份，用這份當作 snapshot 和三方比對的基準，然後才啟動支援 gate 的版本。也要寫明這次停止服務對 CTY 的影響，以及在哪個時段執行。

### F12 — 核准後的 client 相容性 probe 沒有接進啟用流程，誰執行、何時執行、失敗怎麼處理都沒定義
- 位置：Scope 第 47-52 行；§3 第 235-247 行；Exit 第 290-294 行
- 問題：修 F9 後，Scope 寫了「After approval, run read-only compatibility probes against the held candidate on the managed service, including an already running MCP session」。但 §3 的 journal 和啟用流程在確認啟用、打開 admission 之前，只驗證 revision、PID、health 和資料庫是否就緒，沒有 client probe 這一步。

launcher 是服務端程式，沒辦法操作一個已在執行的 MCP session。如果改由 Codex 在 candidate 被擋住的期間執行 probe，launcher 必須等 Codex 的結果，但計劃沒有這個等待點，也沒有 timeout。

計劃也沒寫 probe 失敗時是否回到原版本。而且 Exit 規定直接部署路徑只有「one chat approval and one Codex submission」，任何「out-of-path calls」都算 manual fix。所以照字面執行，這次 probe 可能會讓計數歸零。
- 證據：計劃第 47-50 行（Scope 的 probe 要求）。
計劃第 240-242 行：「Verify the exact loaded revision, service and PID ownership, health, and live database readiness before atomically confirming the boot target and releasing the admission gate」，這裡沒有 client probe。
計劃第 290-294 行：「The planned direct deployment path is one chat approval and one Codex submission ... Count extra interventions, retries, elevation or out-of-path calls as manual fixes」。
- 建議：二選一，並寫進 §3：
(a) 由 launcher 自己做固定的唯讀 API probe，例如對 candidate 的 port 呼叫 MCP 依賴的 GET endpoint，結果列入確認啟用前的條件，失敗就回到原版本；MCP session 的實際測試則留給 Exit 裡啟用後的 MCP 驗收。
(b) 刪除核准後的 probe，只保留核准前的離線比對和啟用後的 MCP 驗收。
不論選哪一個，都要寫明這一步不算 out-of-path call。

## Prior findings

- F8: resolved — 第 151-157 行改成在安裝時另外核准一個支援 gate 的版本作為起點，Exit 也從這個起點開始計數。但第一次切換時怎麼停止寫入、怎麼匯出 recipe，仍有後續問題，見 F11。
- F9: partially_resolved — 核准前改成離線比對 catalog 和 contract，這部分可以執行。但新加的核准後 probe 沒有接進啟用流程，見 F12。
- F1: resolved — 第 45-47 行寫明 MCP 更新時指向操作者 authoring checkout 裡已審查的 commit，並列為核准前的準備工作。
- F10: resolved — 第 147-148 行寫明在安裝時重啟一次，啟動新 launcher，並在 owner 同意的時段進行。
- F4: resolved — 第 148-150 行寫明保留起點 checkout 原本的 ACL，作為舊版復原和 client 的來源；新的 release checkout 改用受保護的 ACL。

## Questions for the user

- 第一次從 fd06cc7 切走時，需要停掉正式服務一小段時間，用來收集 recipe 和備份資料庫。這可以和安裝時的那次重啟放在同一個時段做嗎？
- 核准後的 client 相容性檢查，要由 launcher 自動做唯讀 API 探測（失敗就回到原版本），還是直接刪掉，只靠核准前的離線比對加上切換後的 MCP 驗收？

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀測試範圍和 Verification 指令；計劃第 268-279 行要求在第一個實作 task 更新測試範圍和 pytest 指令。
- [confirmed] project rules: plans/PHASE-6.5.req.md — :15-18：直接切換、在一次性安裝時驗證、現在不測功能也不占用 GPU。計劃第 35-37 行和第 147-148 行（在 owner 同意的時段安裝）與這些決定一致。
- [confirmed] project rules: docs/decisions/roadmap.md — :11-13 的 Phase 6.5 決定與計劃一致。
- [confirmed] project rules: docs/tasks/p65-00-windows-first-check/evidence.md — 已讀全文。:45-47 記錄舊 idle 檢查的寫入空窗；:70 記錄 MCP 從 loaded checkout 匯入；:79-84 記錄 untracked recipe 和繼承來的寫入權；:96-97 要求第一個 confirmed release 用目前載入的版本。
- [confirmed] backend/app/maintenance.py 沒有 live admission gate — maintenance.py:10-24 只有 closed_app，所以第一次切換需要特別處理，計劃第 151 行也承認這一點。
- [confirmed] 正式版 PHASE-6.5.md 有這一輪新增的內容 — PHASE-6.5.md:46-47（離線比對和核准後 probe）、:150（fd06cc7 predates live admission control）。
- [not_found] 「verified attended legacy stop, backup and health procedure」已有定義 — 計劃第 153-154 行提到這個程序，但計劃和 p65-00 evidence 都沒有定義；evidence.md:45-47 反而記錄舊 idle 檢查有寫入空窗。

_No BLOCKER, but the reviewer did not approve._
