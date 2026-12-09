# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.direct.md`
- Verdict: **REVISE**  ·  Confidence: **6/10**  ·  Overlap: mixed
- Next action: **ASK_USER**  ·  Cost: $0.616

## Summary

我審查的是 docs/roadmap/PHASE-6.5.direct.md。第 1 行註明這是暫時的審查輸入，正式版是 docs/roadmap/PHASE-6.5.md。我用 Grep 比對過，兩份的關鍵段落內容一致。

上一輪的發現大多已處理：
- F2：owner 已同意把服務 SID 的檢查延到一次性安裝時做，並記錄在 decisions/roadmap.md:13。
- F3：已確定哪份是正式版，Status 和 First check 也已更新。
- F5、F6、F7：已補上。
- F1、F4：只處理了一部分。

這版仍有兩個新的 MAJOR 問題，照現在的寫法執行可能會失敗：
1. 起點版本 fd06cc7 本身沒有 live admission gate。backend/app/maintenance.py 只有啟動用的 closed_app。但計劃規定 launcher 必須先收到「已關閉 admission」的回條，才會檢查 queue。所以第一次從 fd06cc7 切走時一定會等到逾時，然後計劃會把 fd06cc7 重新打開。計劃沒寫第一次切換要怎麼離開舊版，結果不是切換永遠失敗，就是要靠手動部署（算 manual fix）。
2. Scope 要求在核准前讓兩個 client 對 candidate 測相容性，包括一個已在執行的 MCP session。可是在直接切換、不另建隔離環境、而且現在不能占用 GPU 的前提下，candidate 在核准前根本沒有地方可以跑。這一步照寫的內容沒辦法執行。

整體方向可行，不需要換方向。結論是 REVISE。

## MAJOR (2)

### F8 — 起點版本 fd06cc7 沒有 live admission gate，第一次切換會一直等到逾時
- 位置：§3 第 160-172 行；§1 第 95-97 行；Exit 第 265-266 行
- 問題：計劃把目前跑的 fd06cc7 當作第一個已確認的 release。切換流程規定 launcher 要透過 control file 發出請求，等 incumbent 回「已關閉 admission」的回條，才去檢查 queue；如果 drain 逾時，就重新打開 incumbent。但 live admission gate 是這個 phase 才要加進 Backend 的功能，fd06cc7 本身沒有，所以它永遠不會回條。結果是第一次從 fd06cc7 切走一定逾時、一定被復原。計劃沒有寫第一次怎麼離開不支援 gate 的舊版。真正執行時，只能靠一次額外的手動或提權部署，或臨時繞過 gate，而這兩種都算 manual fix，也違反「一次核准、一次提交」的路徑。
- 證據：backend/app/maintenance.py:10-24 只有 closed_app，除了 GET /maintenance/status 以外一律回 503，沒有 control file，也沒有 live gate。計劃第 163-164 行：「The launcher issues a request through a service-local control file and waits for a closed-admission receipt before checking queues」；第 171-172 行：「A drain timeout reopens the incumbent」。p65-00 evidence.md:45-47：舊的 pre-stop idle 檢查「leave a window for new writes before stop」。
- 建議：明確寫出第一次怎麼切換，二選一：(a) 在一次性提權安裝時，同時裝好新的 launcher 和第一個支援 gate 的 Backend release，並說明這次是安裝的一部分、不列入 Exit 的計數；(b) launcher 對不支援 gate 的舊版 incumbent 改用一套明確的 fallback，例如停掉服務的方式 drain，再加上 queue 和 writer 檢查，並寫出這樣做會留下什麼寫入風險。同時寫明 Exit 的三次切換要從第一個支援 gate 的 release 之後才開始算。

### F9 — 核准前對 candidate 做 client 相容性測試，在直接切換的前提下沒地方可以跑
- 位置：Scope 第 41-49 行
- 問題：Scope 要求在把 candidate 提交核准之前，讓兩個已安裝的 client 對 candidate 測相容性，其中包括一個已在執行的 MCP session。但 owner 選的是直接切換、不另建隔離環境，而且現在不能占用 GPU。直接切換下，candidate 只有在核准、切換之後才會在正式服務上跑起來。計劃沒有說核准前的 candidate 要跑在哪裡、用哪個 port、使用哪份資料，也沒說這一步能不能只做離線測試。執行者只能自己猜：自己架一個 preview，等於違反 owner 的決定；或者在切換後才測，那不相容的版本已經上線了。
- 證據：計劃第 45-49 行：「Test both installed clients against the candidate, including an already running MCP session. Complete any client update and verify compatibility before presenting an incompatible candidate for approval.」plans/PHASE-6.5.req.md:15「直接切換即可，不用隔離環境」、:18「先不要測試功能…不能被占用GPU」。計劃第 249 行雖然保留了「intentional isolated test previews」，但沒有把它和這一步連起來。
- 建議：把相容性檢查改成有定義、可以執行的步驟。例如：核准前只做離線檢查，比對 MCP tool catalog 和 API schema 的差異；切換後再由 Exit 裡的 MCP 驗收流程確認實際可用。或者明確說明可以用暫時的 preview port，並請 owner 確認這不算違反「不用隔離環境」。

## MINOR (3)

### F1 — MCP 固定綁在舊的 production-checkout，之後要更新 client 時讀取權限不足
- 位置：Scope 第 42-49 行；§2 第 121-124 行
- 問題：現在已寫明 MCP 和 UI 在 Backend 切換時不跟著切，並保留現有 mcp-server 路徑的讀取權。但這個路徑就是起點的 production-checkout，所以 MCP 會一直跑 fd06cc7 的程式碼。當某個 release 需要更新 MCP 時，計劃只寫「through their existing setup paths」。現有的做法是把 config.toml 的 PYTHONPATH 改指向某個 checkout，但 §2 只給操作者 status 和 exported recipe 的讀取權，沒有給新的服務 checkout 的讀取權，所以要指向哪裡並沒有定義。
- 證據：p65-00 evidence.md:70「Registered MCP imports mcp-server from the loaded checkout」；p6-09 evidence.md:49-50 記錄現有做法是改 PYTHONPATH；計劃第 121-124 行。
- 建議：寫明 MCP 更新時的來源：例如操作者自己的 authoring checkout 裡固定 commit 的版本，或某個服務 checkout 加上操作者的唯讀權限。也寫明這個更新屬於核准前的 client 更新，不列入 Exit 的 manual fix 計數。

### F10 — 一次性安裝需要重啟正式服務，但計劃沒寫出這一步和它的時機
- 位置：§2 第 114-120 行、第 137-142 行；Status 第 35-37 行
- 問題：新的 launcher 就是這個服務的主程式，要讓它生效就必須重啟服務；用服務 SID 做的 fetch、staging 探測也要等新 launcher 跑起來才能做。owner 說過「不用另外重啟做預檢」，而且 CTY 正在用這台電腦。計劃沒寫安裝時要重啟一次服務、重啟時 incumbent 怎麼重新起來，以及何時做這件事。
- 證據：plans/PHASE-6.5.req.md:17-18；計劃第 137-142 行「During the one-time installation, exercise … the running service SID's local Git fetch」；p65-00 evidence.md:41-44：launcher 擁有並管理 child process。
- 建議：在安裝步驟寫明：替換 launcher 後要重啟一次服務、這次重啟仍跑 incumbent、要在 CTY 同意的時段做，並且把這次重啟算進安裝，不是額外的預檢。

### F4 — 起點 checkout 的操作者寫入權沒有交代
- 位置：§1 第 95-97 行；§3 第 189-192 行
- 問題：上一輪的 untracked 檔和第一次 export 已經補上。但起點 production-checkout 的操作者寫入權是繼承來的，計劃仍沒寫要保留、移除，還是第一次切換後就不再使用。這個目錄同時是 MCP 的 source 路徑，也還放著 recipe。
- 證據：p65-00 evidence.md:81-83「Its inherited operator write access predates the protected release layout」；Grep 計劃中沒有提到這個目錄的權限處理。
- 建議：寫明第一次切換後，起點 checkout 的權限要怎麼處理，以及 MCP 是否繼續從這裡匯入。

## Prior findings

- F1: partially_resolved — 已寫明 client 不跟著 Backend 切換，也保留了讀取權；但 MCP 更新時的來源路徑和對應權限仍沒有定義。
- F2: resolved — owner 已在 decisions/roadmap.md:13 同意延到一次性安裝時驗證，計劃 §2 第 137-142 行也寫了探測步驟和失敗時的處理。
- F3: resolved — direct.md:1 已註明正式版是 PHASE-6.5.md，Status 和 First check 都已更新。
- F4: partially_resolved — 已補上 untracked 檔和第一次 export 當 snapshot；起點 checkout 的操作者寫入權仍沒有交代。
- F5: resolved — 第 263-264 行已寫明 scripts/windows-release/tests，以及要把執行指令加進 AGENTS.md。
- F6: resolved — 第 203 行已說明保留三方比對的理由：要保留核准到 drain 之間的 recipe 編輯。
- F7: resolved — 第 247 行已改成 Windows-local deployment 章節。

## Questions for the user

- 第一次從 fd06cc7（沒有 admission gate）切走時，要在一次性提權安裝時順便裝好第一個支援 gate 的 release，還是讓 launcher 對舊版改用停掉服務的方式 drain？
- 核准前的 client 相容性檢查，可以只做離線比對（tool catalog 和 API schema），等切換後再用 MCP 實際驗收嗎？還是允許開一個暫時的 preview port？
- 一次性安裝需要重啟正式服務一次，請指定一個不影響你使用電腦和 GPU 的時段。

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀：測試範圍和 Verification 指令。launcher 測試要等相關工作開啟後才納入範圍。
- [confirmed] project rules: docs/decisions/roadmap.md — :13 已記錄 owner 同意在一次性安裝時才驗證服務 SID 的 Git 存取和目錄權限。
- [confirmed] project rules: docs/requests/2026-12-09-phase-6-5-approved-windows-releases.md — :36-39 是安裝時驗證和延後功能測試的決定；:41 連到 PHASE-6.5.md。
- [confirmed] project rules: docs/CURRENT.md — :14-26：目前跑的是 fd06cc7，連結指向 PHASE-6.5.md。
- [confirmed] project rules: docs/tasks/p65-00-windows-first-check/evidence.md — 已讀全文。:70 記錄 MCP 的綁定方式；:79-84 記錄 untracked recipe 和操作者寫入權；:86-97 列出尚未驗證的項目。
- [confirmed] project rules: plans/PHASE-6.5.req.md — :15-18 是直接切換、安裝時驗證、不能占用 GPU 的決定。
- [confirmed] direct.md 是暫時的審查輸入，正式版 PHASE-6.5.md 內容相同 — direct.md:1 有註明；用 Grep 在 PHASE-6.5.md 找到相同的關鍵句（:34、:43、:201、:246、:262）。
- [confirmed] backend/app/maintenance.py 目前只有啟動用的 closed_app — maintenance.py:10-24，沒有 live gate，也沒有 control file 機制，所以 fd06cc7 不會回「已關閉 admission」的回條。
- [confirmed] setup.md 有 Windows-local deployment 章節 — 上一輪已確認 setup.md:5；計劃第 247 行已改用這個章節名稱。
- [confirmed] First check 的四個項目已完成，並有 evidence 支持 — p65-00 evidence.md 記錄了服務身分、port、資料路徑、Git 2.42.0，以及 baseline 的四次人工介入。

_No BLOCKER, but the reviewer did not approve._
