# Plan review — round 3

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.5.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: mixed
- Next action: **PASS**  ·  Cost: $0.424

## Summary

上一輪的三個 MAJOR 都已處理。
- Recipe 的 commit 流程現在走得通：launcher 產生只含 recipe 的 patch，由 Codex 經一般 authoring 流程 commit 進 main（第 176-184 行）。
- 寫入「已確認」的時間點改到候選版本在正式 DB 上啟動成功、各項檢查都通過之後（第 202-214 行）。
- 執行期 admission control 已列為第一個實作 task，並附一個業務測試（第 148-160 行）。First check 也改成只用現有機制手動執行。

Phase rules 的八個欄位齊全。相依於 Phase 6 的寫法符合 CURRENT 和 ROADMAP.md:199-201。Remove 與 ROADMAP.md:205-206 一致。測試範圍的更新放在第一個實作 task，符合 AGENTS.md 的規定。

剩下的都是 MINOR，屬於寫清楚就能解決的問題，交給實作 task spec 補即可：
- recipe snapshot 由誰、透過什麼介面觸發（N4）
- snapshot 之後同一路徑再被修改時，三方比對怎麼判定（N5）
- 殘留的 staging 用語和相應測試（N6）
- publish 步驟算不算進 Exit 的允許步驟（N7）
- 服務 SID 對操作者擁有的 bare repo 做 fetch 時，Git 的 safe.directory 檢查（N8）

這份計劃我會讓它執行。

## MINOR (5)

### N4 — Recipe snapshot 由誰觸發、透過什麼介面，沒有寫
- 位置：§3 第 176-180 行
- 問題：計劃寫「collect a revision-bound, recipe-only Git patch ... from the launcher while recipe and workflow writers are fenced」，但沒說是誰、用什麼方式要求 launcher 做 snapshot：是 inbox 裡的另一種請求類型？還是 Submit-WindowsRelease.ps1 的子命令？操作者只有 inbox 寫入權限，以及 status 和匯出檔的讀取權限（第 116-119 行）。執行者得自己決定介面和權限。
- 證據：第 116-119 行只授予 inbox 和 bare source 的寫入權；第 176-180 行沒有寫觸發方式。
- 建議：寫明 snapshot 是 inbox 裡的一種請求類型，例如 `Submit-WindowsRelease.ps1 -ExportRecipes`，並說明它的輸出位置，以及重複提交同一 request ID 時的行為。

### N5 — Snapshot 之後同一路徑又被修改時，「same-path conflict」的判定不清楚
- 位置：§3 第 185-190 行
- 問題：Recipe A 已經放進 snapshot 和 main，之後在 Workbench 又被修改。這時 incoming 等於 snapshot，live 是更新的版本。若照字面判為 same-path conflict，切換會被擋下，exit 系列要重來。這其實是乾淨的三方合併（base=snapshot、theirs=incoming 未變更），可以保留 live 版本並匯出。
- 證據：第 186-190 行「Compare them with the snapshot and the approved incoming checkout ... A same-path conflict leaves the incumbent active」。
- 建議：定義成三方比對：只有當 incoming 相對 snapshot 有改動，而且 live 相對 snapshot 也有改動時，才算衝突。

### N6 — 殘留的 staging 用語和測試，跟 bare Git fetch 設計對不上
- 位置：第 60 行、第 239-240 行
- 問題：Unknowns 仍寫「staging packages」，Offline checks 也還要求「rejected staging paths」測試，但現在的設計已改成從 bare Git source fetch，不再有 staging 封存檔。執行者可能因此去實作一個已不存在的機制，或寫出沒有對應程式碼的測試，違反 AGENTS.md「Remove a test together with the code it checks」的精神。
- 證據：Grep 搜尋 staging，命中第 60 行和第 239 行；第 136-142 行是新的 fetch 設計。
- 建議：刪掉這兩處，或改成「拒絕不存在的 Git 物件或不符的 tree」，這個情況第 143-144 行已經描述。

### N7 — Exit 的允許步驟沒有說明 publish 到 bare source 算在哪一步
- 位置：第 133-137 行；Exit 第 253-257 行
- 問題：Exit 只允許「one chat approval and one Codex submission」，但流程還有一步「Codex publishes that commit to the fixed local bare Git source」，Workbench recipe 那次 run 還要加上 snapshot 匯出。這些步驟沒有寫明是否屬於 submission，計算 manual fix 時可能有爭議。
- 證據：第 136 行；ROADMAP.md:24 定義 manual fix 為 MCP 以外的任何呼叫。
- 建議：寫明由 Submit-WindowsRelease.ps1 一次完成 push 和送出請求，並把 recipe 匯出和 authoring commit 定義為核准之前的步驟，不計入該次 run。

### N8 — 服務 SID 對操作者擁有的 bare repo 做 fetch，可能被 Git 的 safe.directory 擋下
- 位置：§2 第 116-121 行、第 136-139 行
- 問題：Bare source 由 CTY/Codex 帳號寫入、也歸它擁有，fetch 卻由 AIDrawingBackend 服務 SID 執行。較新版本的 Git 對本機來源也會做 ownership 檢查（dubious ownership），沒設定 safe.directory 就會失敗。Unknown 1 大致涵蓋這個風險，但計劃沒有點名。
- 證據：第 117-120 行（操作者寫入 bare source，服務 SID 從中 fetch）。這是 Git 版本的行為，無法在 repo 內驗證。
- 建議：在 First check 記錄主機上的 Git 版本和 fetch 結果；需要的話，在一次性安裝時為服務身分設定 system 層級的 safe.directory，只限這個固定路徑。

## Prior findings

- F1: resolved — 第 176-184 行的新流程是：在提案前由 launcher 圍住寫入，產生綁定版本、只含 recipe 的 Git patch。Codex 在一般的 authoring checkout 套用這個 patch，再經正常審查進到 main，所以最後提案的 commit 會包含這些修改。第 185-191 行處理 snapshot 之後才出現的修改。Exit 第 252-253 行也要求驗證 Workbench recipe 確實進入 main commit，並在切換後保留。剩下的是 snapshot 怎麼觸發、同一路徑三方比對怎麼判定，這兩點寫得不清楚，另列為 N4 和 N5（MINOR）。
- N1: resolved — 第 202-214 行改為：先在 DB 複本上驗證讀取和啟動造成的變更，再對正式 binding 啟動候選版本。啟動時 admission 和背景寫入保持關閉，producer 也維持暫停。等 revision、PID、health 和正式 DB 都檢查通過後，才寫入確認並打開 gate。live startup 失敗或啟用中途被中斷，都會回到上一個已確認的版本。第 91-92 行也把 application reads 明確限定在 DB 複本上做，避開了 closed_app 一律回 503 的限制（maintenance.py:19-23）。
- F8: resolved — 第 148-160 行把執行期 admission control 列為第一個實作 task，寫明要改的檔案（maintenance.py、main.py 和各入口）、control file 加 receipt 的交握方式、要擋下的 API，以及 drain 逾時要重新開放。也寫了一個業務測試：admission 關閉後提交的工作要在進佇列前被拒絕。First check 第 85-87 行改用現有的佇列、訓練、下載狀態，加上 Windows stop/start 來觀察競爭情況，可以手動執行。
- N2: partially_resolved — staged 封存檔已改成由 launcher 從固定的本機 bare Git source fetch（第 136-142 行），digest 和封存檔成員檢查都拿掉了，比上一版簡單很多。但第 60 行仍寫「staging packages」，第 239-240 行也還有「rejected staging paths」測試，跟新設計對不上。詳見 N6。
- N3: partially_resolved — Exit 第 253-257 行寫明：直接部署路徑是一次聊天核准加一次 Codex 提交，MCP 路徑從生成請求開始算，超出的操作都算 manual fix。這和 ROADMAP.md:214-216 一致，owner 也已核准這個 Exit 文字。不過第 136 行「Codex publishes that commit to the fixed local bare Git source」是不是包含在「one Codex submission」裡，仍然沒寫清楚。詳見 N7。

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀。What tests to keep 規定 launcher 和 worker 測試不在目前範圍，且「Do not add tests for ... test harnesses」。計劃第 235-243 行寫明在第一個實作 task 更新測試範圍，fixture 程序也不放進保留的測試。
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:23-26 規定八個欄位、exit 計數和 manual fix 的定義。ROADMAP.md:192-219 是 Phase 6.5 條目，其中 :214-216 寫「one chat approval and one Codex submission」，和計劃 Exit 第 253-257 行一致。
- [confirmed] project rules: docs/roadmap/PHASE-6.md — :49「Recipes always live in the checkout」；:88 每個 recipe 一個檔案，放在 checkout 的 `prompt_library/recipes/`；:93「normal Git diff and commit workflow」。計劃第 174 行的路徑和這些一致。
- [confirmed] project rules: plans/PHASE-6.5.req.md 及其列出的 docs/requests、CURRENT、decisions、OPERATING-POLICY — req.md:9-11 記錄 owner 選擇在 Codex 聊天核准。其他文件上一輪已讀，這一輪計劃沒有改到相關依據。
- [confirmed] closed_app 只在啟動時選用，而且只回應 GET /maintenance/status — main.py:3-8 在 import 時選擇模式；maintenance.py:19-23 其他請求一律回 503。計劃第 91-92 行已改為只在 DB 複本上做 application reads。
- [confirmed] 目前的 lifespan 會在啟動時執行 init_db，並啟動 trainer、watcher、queue 和 history watcher；計劃需要新增「activation-aware lifespan」讓 producer 保持暫停 — main.py:44-54 會依序啟動這些元件，沒有暫停的選項。計劃第 148-156 行和第 205-207 行把這部分列為新增工作。
- [confirmed] init_db 位於 backend/app/db/database.py — database.py:69 `def init_db() -> None:`
- [confirmed] 關機時的 drain 使用五秒逾時 — main.py:70 `await asyncio.to_thread(stop, timeout=5.0)`。計劃第 95 行提到要量測這個逾時。
- [not_found] Remove 中的主機本地腳本位於 %LOCALAPPDATA% — repo 內找不到這些腳本，無法在這裡驗證。計劃第 77-78 行要求 First check 確認它們存在。
- [incorrect] staging 封存檔已被 bare Git source 取代 — Grep 搜尋 staging，在第 60 行「staging packages」和第 239 行「rejected staging paths」仍有命中，和第 136-142 行的 bare Git fetch 設計不一致。
