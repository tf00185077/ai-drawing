# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-4.5.md`
- Verdict: **APPROVE**  ·  Confidence: **8/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.547

## Summary

第 2 輪。目標仍依需求檔：沒有對應 MCP 的 Backend 端點另外測試、說明 MCP 數量、列出 Mac→Windows 要改的地方和測試方法，並且在 Phase 5 前完成。需求檔已補上擁有者決策：resource_register 啟用並修正、Discord 要在 Windows 原生執行、移除 Bash/tmux 輔助腳本和 mcp_smoke_mac.py、跑兩輪生成、MP4 只在相關功能改動時才測。修訂後的計畫逐項對應了這些決策，上一輪的 F1–F8 都已處理：已知缺陷都寫出了具體的檔案、函式和 test ID，我核對過，這些都存在；DB 重新綁定改成先在還原出來的 candidate 上，用 transaction 套用，並先記錄修改前後的值，不修改 production 的 Gallery 列；Exit 條件明確要求 7 個已知失敗和 wait 回歸案例要通過；hard link 有失敗時的處置方式；lora_docs 改用 Path containment 判斷路徑包含；caption LLM 的探測放在 4.5，取消訓練中的 trainer 歸到 Phase 5；MCP 維持 34 個，這和「resource_register 要啟用」的決策一致。剩下的都是 MINOR 等級的模糊處：run-mcp-server.sh 也是 Bash 腳本，要不要一起移除？candidate DB 驗證通過後，怎麼成為正式使用的 DB，寫得不夠清楚；Discord ledger 的 binding 在 Windows 上用字串比對路徑，大小寫可能造成誤判。這些不影響執行，可以進入實作。

## MINOR (3)

### N1 — 需求寫「Bash/tmux 輔助腳本」，計畫只移除 tmux-services.sh，run-mcp-server.sh 保留
- 位置：PHASE-4.5.md 第 6 節
- 問題：需求用的是複數的「Bash/tmux 輔助腳本」。scripts/ 底下另有 Bash 腳本 run-mcp-server.sh（給 Cursor 用的啟動器）。計畫寫「Keep unrelated cross-platform launchers」，但沒有點名這個檔案。執行者可能不確定它算不算要移除的範圍。
- 證據：scripts/run-mcp-server.sh:1-4（#!/bin/bash，cd mcp-server && uv run）；plans/PHASE-4.5.req.md:8；PHASE-4.5.md:185
- 建議：直接點名 run-mcp-server.sh 是保留還是移除，並寫出理由，例如：它和 Mac 無關，只依賴 bash 和 uv。

### N2 — candidate DB 驗證通過後怎麼成為正式使用的 DB，沒有寫清楚
- 位置：PHASE-4.5.md 第 1 節
- 問題：計畫寫了 candidate 的 transaction、私有 override 試用和失敗時的 rollback，也寫了「不修改 production Gallery 列」。但沒寫 candidate 驗證通過後，要怎麼成為 exit 兩輪生成時使用的 DB：是一直用私有 override，還是替換掉 production 檔案？如果 exit 跑在沒重新綁定的原 DB 上，resource-ID 生成的結果可能和 candidate 試用時不一樣。
- 證據：PHASE-4.5.md:50-53「Trial the candidate through a private database override. A failed check rolls back ... restores the previous database binding」
- 建議：補一句：驗證通過後，正式改用 candidate 的方式（例如私有設定裡的 DATABASE_URL 指向 candidate，舊檔保留作備份），以及 exit 兩輪要用哪一個 DB。

### N3 — Discord ledger 的 binding 用字串比對路徑，在 Windows 上大小寫可能造成誤判
- 位置：PHASE-4.5.md 第 5 節
- 問題：_path 用 str(Path.cwd().resolve()) 和 binding['cwd'] 做字串相等比較。Windows 路徑不分大小寫，磁碟代號也可能有大小寫差異，這樣會誤判 binding 不一致，導致 bot 無法開啟 ledger。計畫提到要做 reparse-point 和 file identity 檢查，但沒提這個比對。
- 證據：discord-bot/bot/attempt_store.py:30 `str(Path.cwd().resolve()) != binding['cwd']`
- 建議：在 Windows 驗證項目中加一個案例：用大小寫不同的 cwd 或磁碟代號啟動 bot，確認行為符合預期（拒絕或正規化），並寫明採用哪一種。

## Prior findings

- F1: resolved — 每個已知缺陷都列出了檔案、函式和 test ID（第 2-4 節），也寫了改法。
- F2: resolved — 第 6 節逐項處置：tmux 和 smoke 移除；Anima 封存；/Volumes、FILM MPS、Argus MLX 限定由 legacy 呼叫端使用。
- F3: resolved — Exit 要求 7 個已知失敗和 same-ID wait 回歸案例通過，每個改動的行為都要有 focused Windows check。
- F4: resolved — 改成先備份並 quick_check；只在 candidate 上以 transaction 套用，先記錄修改前後的值；只有唯一的 role+hash 對應才套用；不刪除，也不修改 production Gallery 列。
- F5: resolved — 需求檔已記錄擁有者決策，計畫依此確定範圍：resource_register 啟用、MCP 維持 34 個、Discord 原生化。
- F6: resolved — probe 失敗時，把 staging 和 publication 綁到同一個本機 NTFS volume。
- F7: resolved — 第 4 節要求改用 resolved Path containment。
- F8: resolved — caption LLM 探測放在 4.5；正在執行的 trainer 的原生取消歸到 Phase 5。

## Questions for the user

- `scripts/run-mcp-server.sh`（給 Cursor 用的 Bash 啟動器）算不算需求中要移除的「Bash/tmux 輔助腳本」？

## Verified claims

- [confirmed] 需求檔已記錄擁有者決策（resource_register 啟用、Discord 原生、移除 tmux/smoke、兩輪生成、MP4 只在相關改動時測） — plans/PHASE-4.5.req.md:6-9
- [confirmed] test_gallery_content.py 中四個指名的測試存在 — mcp-server/tests/test_gallery_content.py:75、:139、:169、:182
- [confirmed] test_pending_timeout_then_same_id_recovery_without_mutations 有 generation/training × queued/running 四種組合 — mcp-server/tests/test_wait_for_job.py:313-315 兩個 parametrize
- [confirmed] test_catalog_registered_success_failure_envelope 存在，且 resource_register 是目前已知失敗 — mcp-server/tests/test_intent_boundary.py:87；docs/tasks/BACKLOG.md:11
- [confirmed] main.py::run_bot 使用 POSIX 專用的 loop.add_signal_handler — discord-bot/bot/main.py:244、:248、:263
- [confirmed] attempt_store.py 使用 fcntl.flock、O_NOFOLLOW、對目錄 os.open 做 fsync、用 st_ino 判斷檔案身分 — discord-bot/bot/attempt_store.py:9、:43-45、:65、:72-73、:87
- [confirmed] scripts/tmux-services.sh 和 scripts/mcp_smoke_mac.py 存在，docs 以外沒有其他程式引用 — Glob scripts/*.sh；Grep 排除 docs/** 後只命中腳本自己
- [confirmed] BACKLOG 有 legacy smoke-driver 項目，移除腳本後可以關閉 — docs/tasks/BACKLOG.md:10
- [confirmed] lora_training_decision_preflight、resource_records 是現有的 MCP tool — mcp-server/mcp_server/tool_catalog.py:45、:46、:60
- [confirmed] 95 筆已匯入的 resource 列是 migration inventory — docs/windows-local-migration.md:12、:43
- [confirmed] ledger 規則文件存在 — docs/memory/discord-bot-config-and-ledger.md（Glob 命中）
- [confirmed] resource_register 的 frozen 說明出現在多份文件，需要一起更新 — docs/mcp.md:55、docs/CURRENT.md:116、docs/mcp-windows-audit.md:69、:144、docs/tasks/BACKLOG.md:11
- [confirmed] audit 列出的 Mac 專屬項目（Bash/tmux helper、Anima scripts、mcp_smoke_mac、/Volumes、FILM MPS） — docs/mcp-windows-audit.md:35-45；計畫第 6 節逐項處置
