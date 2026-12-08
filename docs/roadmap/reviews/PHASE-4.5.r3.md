# Plan review — round 3

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-4.5.md`
- Verdict: **APPROVE**  ·  Confidence: **8/10**  ·  Overlap: repeat
- Next action: **PASS**  ·  Cost: $0.226

## Summary

第 3 輪。目標仍依 plans/PHASE-4.5.req.md 判斷。主要需求計畫都有處理：
- 沒有對應 MCP 的 Backend 端點另外測試，對應第 4 節的 52 項 matrix。
- 說明 MCP 的數量，計畫維持 34 個，有 catalog history 可查。
- 列出 Mac→Windows 要改的地方和測試方法。
- Exit 條件寫明在 Phase 5 之前完成。
擁有者的四項決策也都對應到了：resource_register 啟用並修正、Discord 在 Windows 原生執行、移除 tmux 腳本和 mcp_smoke_mac.py、跑兩輪生成且 MP4 只在相關改動時測。
這一輪我抽查了計畫依賴的檔案、函式和文件錨點，都存在，內容也和計畫描述一致。和上一輪相比，計畫內文幾乎沒變，上一輪的三個 MINOR（N1–N3）都還沒處理，本輪沒有發現新的 BLOCKER 或 MAJOR。這三項都只是寫得不夠清楚，不影響執行，所以維持 APPROVE。建議作者在實作前順手補上，降低執行者需要自己猜的地方。

## MINOR (3)

### N1 — scripts/run-mcp-server.sh 要保留還是移除，計畫仍沒有點名
- 位置：PHASE-4.5.md 第 6 節（:178-185）
- 問題：需求寫的是複數的「Bash/tmux 輔助腳本」，計畫只移除 tmux-services.sh，然後寫「Keep unrelated cross-platform launchers」。scripts/run-mcp-server.sh 也是 Bash 腳本，執行者可能不確定它算不算要移除的範圍。
- 證據：plans/PHASE-4.5.req.md:8；PHASE-4.5.md:14「retirement of the two historical scripts」、:185；Glob 命中 scripts/run-mcp-server.sh
- 建議：直接點名 run-mcp-server.sh 是保留還是移除，並寫一句理由。

### N2 — candidate DB 驗證通過後怎麼成為正式使用的 DB，以及 exit 兩輪用哪個 DB，仍沒有寫
- 位置：PHASE-4.5.md 第 1 節（:50-55）
- 問題：計畫只寫了「Trial the candidate through a private database override」和失敗時怎麼 rollback，沒寫驗證成功後怎麼處理：是一直用 override，還是替換掉原本的 DB？也沒寫 exit 兩輪生成要綁定哪個 DB。
- 證據：PHASE-4.5.md:50-53
- 建議：補一句：驗證成功後，透過私有設定的 DATABASE_URL 指向 candidate，原本的 DB 保留作備份；exit 兩輪必須跑在 candidate 上。

### N3 — Discord ledger 用字串比對 cwd，在 Windows 上大小寫不同可能被誤判為 binding 不一致
- 位置：PHASE-4.5.md 第 5 節
- 問題：第 5 節要求改用 Windows 的 reparse-point 和 file identity 檢查，但沒處理 binding 裡 cwd 和 root 的字串相等比較。Windows 路徑不分大小寫，同一個路徑只要大小寫或磁碟代號寫法不同，就可能被判定 binding 不符，bot 會拒絕開啟 ledger。
- 證據：discord-bot/bot/attempt_store.py:30
- 建議：在 Windows 驗證項目中加一個案例：用大小寫不同的 cwd 或磁碟代號啟動 bot，並寫明採用哪種處理（正規化後比較，或明確拒絕）。

## Prior findings

- N1: unresolved — 第 6 節文字沒有變，仍沒有點名 run-mcp-server.sh。
- N2: unresolved — 第 1 節仍只寫 trial 和 rollback，沒寫驗證成功後怎麼採用 candidate。
- N3: unresolved — 第 5 節沒有提到 cwd 字串比對或大小寫的問題。

## Questions for the user

- `scripts/run-mcp-server.sh`（給 Cursor 用的 Bash 啟動器）算不算需求中要移除的「Bash/tmux 輔助腳本」？
- candidate DB 驗證成功後，您希望一直用私有設定裡的 override 指向它，還是直接替換掉原本的 DB 檔案（舊檔保留作備份）？

## Verified claims

- [confirmed] 需求檔包含擁有者的四項決策 — plans/PHASE-4.5.req.md:6-9
- [confirmed] 計畫引用的 owner direction、Backend audit、MCP catalog history 文件存在 — Glob 命中 docs/requests/2026-12-08-phase-4-5.md、docs/backend-windows-audit.md；docs/mcp-windows-audit.md:92 有 `## Catalog history` 標題
- [confirmed] Backend audit 記錄了 52 項直接檢查的操作 — docs/backend-windows-audit.md:4、:111；docs/mcp-windows-audit.md:120、:137
- [confirmed] resource_registration.py 的 `work` 裡有既有的 descriptor open，可以在那裡加 Windows binary flag — backend/app/services/resource_registration.py:232 def work；:237 os.open(path, os.O_RDONLY|O_NOFOLLOW|O_NONBLOCK)，目前沒有 O_BINARY
- [confirmed] lora_docs.py 有 `_resolve_image_and_caption` 和 `list_folder_files` — backend/app/api/lora_docs.py:108、:134
- [confirmed] comfyui_nodes.py 的重啟提示還在引用已退役的 mcp_ping — mcp-server/mcp_server/tools/comfyui_nodes.py:142
- [confirmed] scripts/run-mcp-server.bat、tmux-services.sh、mcp_smoke_mac.py 存在 — Glob scripts/*：另外還有 run-mcp-server.sh 和 Anima 相關腳本
- [confirmed] attempt_store 的 binding 用字串比對 cwd — discord-bot/bot/attempt_store.py:30 `str(Path.cwd().resolve()) != binding['cwd']`
