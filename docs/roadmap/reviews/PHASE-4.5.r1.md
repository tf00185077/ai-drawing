# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-4.5.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $0.517

## Summary

目標：依需求檔建立 Phase 4.5。需求有三點：(1) 沒有對應 MCP 的 Backend 端點要另外測，不因為缺 MCP 就新增 tool；(2) 說明 MCP 數量有沒有在整理後又變多；(3) 列出 Mac→Windows 要改的地方和測試方法。這些都要在 Phase 5 之前完成。

第 1、2 點已有證據支持。backend-windows-audit.md 對 52 個非 MCP 端點做了直接 TestClient 測試。mcp-windows-audit.md 的 catalog history 寫明：p2-14 清理後是 33 個，Phase 4 只多了 `image_to_video`，現在是 34 個。我數過 tool_catalog.py，確實有 34 個 `ToolCatalogEntry`。計畫引用的程式路徑和缺陷大多屬實：lora_docs 分隔符混用、resource_registration 沒加 O_BINARY、attempt_store 用 fcntl、comfyui_nodes 還提到 mcp_ping、兩處用 os.link。

主要問題在第 3 點。計畫多數項目寫成「驗證後只修重現到的部分」，沒有列出已知要改的具體位置和改法。audit 列出的一些 Mac 專屬項目在計畫裡沒有處置，例如 Bash/tmux helper、mcp_smoke_mac.py、legacy FILM 的 MPS。Exit 條件也沒要求計畫自己要修的已知失敗真的修好。兩個需要擁有者決定的事（resource_register 的去留、Discord 要不要原生化）放在計畫裡變成條件分支，結果無法確定。另外，DB 列的『reconcile』沒有方法也沒有保護措施，有資料風險。整體方向正確，不必 REJECT，但需要補具體內容後再執行。

## MAJOR (5)

### F1 — 計畫沒有列出明確的『要改的地方』，多數項目是條件式調查
- 問題：需求明確要求『列出計劃書跟要改的地方跟測試方法』。計畫除了 lora_docs 和 mcp_ping 之外，幾乎都寫成『只在重現時修』或『Inspect ...』，沒有列出已知要改的檔案、行號和預期改法。另一個 agent 執行時只能自己猜要改什麼，也無法判斷什麼時候算完成。
- 證據：PHASE-4.5.md:25『Document and fix the active launch path only where a restart demonstrates a bad default』；:26『Fix inconsistent separators or original-artifact resolution only where reproduced』，但 audit 已記錄 4 個 Gallery 失敗案例，計畫沒寫出是哪些 test ID；requirement 第 3 行『列出計劃書跟要改的地方跟測試方法』
- 建議：針對每個已知缺陷列出檔案:行號和改法。例如 lora_docs.py:125 和 :150 改用 `p.parent.as_posix()`；resource_registration.py:237 加上 `getattr(os,'O_BINARY',0)`；comfyui_nodes.py:142 改成指向 `health`；4 個 Gallery 失敗和 3 個 resource_register 失敗寫出具體 test ID 和修法。調查型項目另外列出要查哪些設定鍵、怎麼判定預設值是錯的。

### F2 — audit 列出的 Mac 專屬項目在計畫裡沒有處置
- 問題：audit 列出 Bash/tmux helper、historical Anima scripts、mcp_smoke_mac.py、legacy FILM 的 MPS/CPU 選擇、video staging 的 /Volumes 預設值。計畫只說『Keep legacy Mac video configuration scoped to its frozen callers』，沒有說 tmux helper 和 smoke harness 是保留、移植還是標成 Mac-only。這正是需求第 3 點要求列出的 Mac→Windows 差異。
- 證據：docs/mcp-windows-audit.md:35-45（Bash/tmux helper、mcp_smoke_mac.py、/Volumes 預設、FILM MPS）；PHASE-4.5.md:25、:37-38 只涵蓋 legacy video
- 建議：在 Exclusions 或某個工作項目裡，把 audit 提到的每個 Mac 專屬項目明確標成『移植／保留為 Mac-only 並註明／刪除』其中之一，並附上理由。

### F3 — Exit 條件沒有驗收計畫自己要修的項目
- 問題：Exit 只要求『不新增失敗』，而基線本來就有 7 個失敗加上 wait_for_job 的偶發失敗。所以就算 p4.5-02 的 Gallery fixture 和 wait_for_job 修正、p4.5-04 的分隔符修正都沒做，也能過 exit。同時，AGENTS.md 要求每個修好的行為加一個測試，計畫沒有寫要加哪些回歸測試。
- 證據：PHASE-4.5.md:43-44『Applicable Windows offline checks add no failures against the same-platform baseline. Record any remaining...』；AGENTS.md:68『Add one test per fixed behavior』
- 建議：Exit 加一條：已知失敗的 test ID 在 Windows 上要通過，或依擁有者決定明確移除。並列出要新增的回歸測試，例如巢狀 caption locator 使用 `/`、O_BINARY 讀取時保持 size/SHA-256。

### F4 — 『Reconcile migrated rows』沒有方法也沒有保護措施，有資料風險
- 問題：p4.5-01 要求修正『missing or ambiguous migrated rows』，但沒寫怎麼判定這些列、改哪些表或欄位、改之前要不要備份、要不要先 dry-run。OPERATING-POLICY 禁止把刪除 Gallery 記錄當作清理手段。範圍沒定義清楚的 DB 修改是這份計畫裡最容易造成不可逆損失的步驟。
- 證據：PHASE-4.5.md:25『Reconcile missing or ambiguous migrated rows without overwriting existing data』；AGENTS.md:36『never delete models/datasets/outputs/Gallery records as cleanup』
- 建議：寫清楚：要用什麼查詢找出這些列、能改的欄位（例如只改 path rebinding）、執行前備份 SQLite、先 dry-run 輸出差異，以及 rollback 步驟。

### F5 — 擁有者決策被寫成條件分支，計畫的範圍和結果無法確定
- 問題：resource_register 的去留（公開／退役／核准）和 Discord 要不要原生化都需要 CTY 決定。計畫寫的是『Decide explicitly』『If native Discord delivery is needed』，但沒寫誰決定、什麼時候決定。如果最後退役，MCP 數量會從 34 變 33，3 個 resource_register 測試也要一起移除。這直接影響需求第 2 點的答案和 exit 條件。
- 證據：PHASE-4.5.md:27『Decide explicitly whether it stays public, is retired, or is approved』；:29『If native Discord delivery is needed』；:35-36『unless CTY decides the frozen tool's disposition』
- 建議：把兩項決策放到計畫開頭，作為前置的『擁有者決策』步驟。每個選項分別寫出對應的工作、測試變更，以及 tool_catalog、docs/mcp.md、server 註冊三處要一起更新（AGENTS.md:29）。

## MINOR (3)

### F6 — hard link 不可用時沒有後續方案
- 問題：p4.5-03 只寫『verify hard-link capability』。如果模型儲存位置跨磁碟區或是不支援 hard link 的檔案系統（exFAT、網路磁碟），os.link 會失敗，計畫沒寫要怎麼處理：搬路徑、改設定，還是改程式。
- 證據：civitai_safe_download.py:319、lora_delivery.py:221 都用 os.link；PHASE-4.5.md:27
- 建議：寫出驗證失敗時的處置，例如要求 staging 和 publication 放在同一個 NTFS volume，並在設定文件寫明。

### F7 — lora_docs 的路徑包含檢查在 Windows 上不夠嚴謹
- 問題：`_resolve_image_and_caption` 用字串 startswith 判斷是否在 base 目錄內，會讓同前綴的兄弟目錄通過。Windows 路徑大小寫也可能不一致。p4.5-04 會改這個函式，卻沒提路徑包含檢查。
- 證據：backend/app/api/lora_docs.py:120 `if not str(full).startswith(str(base_resolved))`
- 建議：改分隔符時一起評估是否改用 `full.is_relative_to(base_resolved)`，或明確寫出不在範圍內。

### F8 — audit 提到的其他 Windows 待驗證項目沒有歸屬
- 問題：audit 指出 lora_train_cancel 在 Windows 上清理 accelerate 子行程還需要實測，caption_image 的 LLM 服務也要能讀到 Windows 絕對路徑。計畫沒說這些放在 4.5 還是 Phase 5。
- 證據：docs/mcp-windows-audit.md:87（lora_train_cancel）、:82（caption_image）
- 建議：在 p4.5-06 或 Exclusions 明確寫出這兩項歸到哪個 phase。

## Questions for the user

- `resource_register`（目前凍結的 WIP 公開 tool）在 Phase 4.5 要保留公開、退役（MCP 變回 33 個），還是核准使用並修 O_BINARY？
- Windows 原生主機需不需要 Discord bot？如果不需要，p4.5-05 的 fcntl 移植可以整項排除嗎？
- Bash/tmux helper 和 `scripts/mcp_smoke_mac.py` 這類 Mac 專屬腳本要移植到 Windows、保留為 Mac-only，還是移除？
- Exit 的『連續三次零人工修正』每次都要實際跑 GPU 生成，包括一支新的 MP4。這個成本和時間可以接受嗎？

## Verified claims

- [confirmed] MCP 公開 tool 共 34 個，包含 image_to_video 和 resource_register — mcp-server/mcp_server/tool_catalog.py 有 34 個 `ToolCatalogEntry('`；第 40 行 image_to_video，第 46 行 resource_register
- [confirmed] backend/app/api/lora_docs.py 的巢狀 caption locator 分隔符混用 — lora_docs.py:125 `parent = str(p.parent)`，在 Windows 上 Path 會轉成 `\`；同一模式也出現在 :150 `f"{p.parent}/{p.stem}.txt"`（list_folder_files）
- [confirmed] resource_registration.py 在 Windows 讀二進位檔有問題（沒加 O_BINARY） — backend/app/services/resource_registration.py:237 `os.open(path,os.O_RDONLY|...O_NOFOLLOW|...O_NONBLOCK)`，沒有 O_BINARY
- [confirmed] discord-bot/bot/attempt_store.py 引入 Unix fcntl — attempt_store.py:9 `import fcntl`；:43 對目錄做 os.open 來 fsync；:72 用 O_NOFOLLOW
- [confirmed] comfyui_nodes.py 的 restart 提示仍提到已退役的 mcp_ping — mcp-server/mcp_server/tools/comfyui_nodes.py:142
- [confirmed] civitai_safe_download.py 和 lora_delivery.py 的發佈使用 hard link — civitai_safe_download.py:319 `os.link(part, target, follow_symlinks=False)`；lora_delivery.py:221 `os.link(stage,target)`
- [confirmed] 計畫引用的檔案都存在：config、run-mcp-server.bat、gallery_paths.py、gallery.py、media_locators.py、gallery_content.py — Glob 全部命中
- [confirmed] 引用的文件都存在：mcp-windows-audit.md、backend-windows-audit.md、setup.md、windows-local-migration.md、requests/2026-12-08-phase-4-5.md — Glob docs/ 全部命中
- [confirmed] 52 個非 MCP 端點已在 Windows 用 TestClient 個別測過（Backend-only matrix） — docs/backend-windows-audit.md:3-14 以及三張表
- [confirmed] Windows offline 基線有 7 個已知失敗（4 個 Gallery、3 個 resource_register），另有 wait_for_job 25ms 的偶發失敗 — docs/mcp-windows-audit.md:141-153（只有文件記載，沒有實際跑測試）

_No BLOCKER, but the reviewer did not approve._
