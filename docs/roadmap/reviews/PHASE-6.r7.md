# Plan review — round 7

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.745

## Summary

目標依需求檔推論：把 prompt combination 與 style preset 統一成一份 Git 追蹤的 JSON recipe。Workbench 可以編輯、生成，並把成功結果存成 recipe；agent 透過 MCP `generate_from_recipe` 依 ID 生成。本輪計劃已照 CTY 在 2026-12-09 的三項決定修訂：一、退役舊的寫入工具與端點，只保留 Discord 用到的 preset list 和 compose；二、遷移來的草稿改用凍結 snapshot；三、遷移改成停機、一次性轉換、人工審 git diff 後 commit，回滾用 git revert。Round 6 的 F1–F8 都已處理：拿掉 staging、plan-hash、雙模式 ETag 和草稿協調；Remove 段落具體列出要退役的端點、模組、MCP 工具與前端元件；`sha256_verified` 未知時，只要檔案 bytes 與登記的 SHA-256 相符即可，First check 也會記錄這個狀態；遷移正確性測試移到 cutover evidence；artifact 改用 metadata 保留 key，不改 schema；prompt_templates 列入退役清單；Discord 的驗證方式改成具體的直接 API 呼叫；外部 root 分支依 First check 結果決定。計劃引用的檔案、函式與路由都在 repo 中確認存在。剩下的都是 MINOR：首次提交時要對未快取的大型 checkpoint 算 hash，可能讓 MCP 呼叫逾時；退役程式碼對應的 MCP 測試沒有說要一起刪除；一次性 converter 和 comma-atomic 工具在拿掉舊 reader 之後的去留寫得含糊；recipe 的 archive 沒有定義 API。另外，CURRENT 顯示目前進行中的是 Phase 4.5，本計劃要等 Phase 5 exit 後才能執行，計劃的 Depends on 已標明。

## MINOR (4)

### F9 — 首次提交時要對未快取的大型 checkpoint 算 hash，可能讓 MCP 呼叫逾時
- 位置：§3 第 2 點（line 167-181）
- 問題：Recipe 提交時，如果沒有現成的驗證資料，就要對所選的 base checkpoint（數 GB）跑 `sha256_for`。快取未命中時會整檔串流計算。程式碼註解已經記錄這曾導致 MCP ReadTimeout。MCP client 預設逾時是 60 秒。exit 的第一次 agent 呼叫如果遇到冷快取而逾時，重試就算 manual fix，三次連續的計數會被重置。
- 證據：file_digest_cache.py:3-6「Hashing a multi-GB checkpoint takes tens of seconds; doing it on every resolution call caused MCP ReadTimeouts」；mcp_server/client.py:40 timeout=60.0；現有 resolver 不會呼叫 sha256_for（Grep 只在 lora_training_decision.py 與 civitai_safe_download.py 找到）
- 建議：在 First check 用同一份快取（sha256_for）計算 digest 以預熱，或在 ready save／rebind 時算一次寫進快取。task spec 要寫明提交路徑只有在快取命中時才同步計算。

### F10 — 沒有說要刪除退役程式碼對應的 MCP 測試
- 位置：Remove 第 5 點（line 295-303）與 Verification
- 問題：退役 style_preset_* 工具和 combination 寫入之後，test_intent_boundary.py 裡對這些工具與路由的參數化案例會失敗。計劃沒有寫要把這些案例和程式碼一起刪除，執行者可能把失敗當成新的 regression，或乾脆保留舊碼。
- 證據：mcp-server/tests/test_intent_boundary.py:20-23,224-230,302-303,334,359-365；AGENTS.md「Remove a test together with the code it checks」
- 建議：在 Remove 段落明列：刪除 test_intent_boundary.py 中對應的案例，以及 mcp_server/tools/style_presets.py。

### F11 — converter 與 comma-atomic 工具在舊 reader 刪除後的去留不清楚
- 位置：§2 第 4-5 點、Remove 第 1 點（line 121-139, 269-274）
- 問題：轉換和退役放在同一個 commit。converter `migrate_prompt_recipes.py` 依賴舊的 combination reader，但這些 reader 在同一個 commit 裡被刪掉。commit 之後 converter 留在 repo 卻已經跑不了。comma_atomic_migration.py 也大量處理 combination，而且仍被 /migration-status 等現行路徑引用。「Freeze ... comma-atomic conversion tooling」沒有說明這些模組刪除、保留但不可執行，還是保留它需要的最小 reader。
- 證據：core/comma_atomic_migration.py 有 19 處 combination；api/prompt_library.py:54 /migration-status；backend/scripts/migrate_comma_atomic_prompts.py:14 import comma_atomic_migration
- 建議：明定 converter 執行後在 cutover commit 中刪除（或標為不可執行的歷史檔），並說明 comma_atomic_migration 與 /migration-status 要刪除還是保留，以及保留時需要的最小相依。

### F12 — Workbench 的 archive 沒有對應的 recipe API
- 位置：§4 第 2 點（line 236）與 §2 第 3 點
- 問題：Workbench 要支援「Load, update, archive」，但 recipe API 只定義了 GET、POST、PUT，沒有說 archive 是走 PUT 的 archived 欄位還是另一個端點。執行者只能猜。
- 證據：計劃 line 109-120 只列 GET/POST/PUT；line 236「Load, update, archive and save as recipe」
- 建議：明定 archive 用 PUT 修改文件的 archived 狀態（同樣受 revision 和 ETag 約束），不另外新增端點。

## Prior findings

- F1: resolved — line 131-139 改成停機、一次性轉換、人工審 git diff 後 commit，回滾用 git revert；staging、plan-hash、雙模式 ETag 都已拿掉
- F2: resolved — Remove（line 263-303）具體列出要退役的端點、模組、MCP 工具與前端元件，只保留 Discord 用到的兩個端點
- F3: resolved — line 54-58 First check 會記錄 sha256_verified；line 174-176「Matching bytes and a valid recorded SHA-256 suffice when sha256_verified is unknown」
- F4: resolved — line 107-108 所有 recipe（包含遷移來的草稿）一律使用凍結 snapshot；CTY 的決定 2
- F5: resolved — line 307-310 改測 compose 規則本身；遷移比對移到 line 322-330 的 cutover evidence
- F6: resolved — line 199-202 改用 metadata_json 的保留 key `prompt_recipe_source`
- F7: resolved — line 275-279 退役 prompt_templates；line 325-330 Discord 改用直接 API 呼叫驗證
- F8: resolved — line 46-48「If the library uses the checkout default, task specs use that path without an external-root branch」

## Verified claims

- [confirmed] project rules: AGENTS.md（Verification、What tests to keep） — 已讀；規則「Remove a test together with the code it checks」「Do not add tests for ... migrations」
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules 與 Phase 6 條目 — ROADMAP.md:20-25, 178-189
- [confirmed] project rules: docs/CURRENT.md（目前進行 Phase 4.5） — CURRENT.md:14-15
- [confirmed] 需求檔中 CTY 在 round 6 之後的三項決定 — plans/PHASE-6.req.md:29-44
- [confirmed] style_presets API 路由清單（list、reindex、create、validate、detail、compose、workflow save/get/test） — backend/app/api/style_presets.py:96,119,127,151,172,210,238,273,288
- [confirmed] Discord 只呼叫 GET /api/style-presets/ 與 POST /{id}/compose — discord-bot/bot/api_client.py:50,60
- [confirmed] prompt_library combination 路由與 acknowledge-literal-conversion — backend/app/api/prompt_library.py:164,171,181,190
- [confirmed] DefaultPromptTemplateProvider、extract_variables/apply_variables — backend/app/core/prompt_templates.py:39,55,68
- [confirmed] DirStylePresetProvider、load_saved_workflow 依賴 provider — core/style_presets.py:514；services/style_preset_workflows.py:843-868
- [confirmed] submit_saved_workflow — core/queue.py:623；api/style_presets.py:303 現行用法
- [confirmed] file_digest_cache.sha256_for — services/file_digest_cache.py:70；以 (size, mtime_ns, inode) 快取，未命中時整檔串流計算
- [confirmed] _artifact_to_detail、_record_terminal_result — api/gallery.py:72；core/queue.py:1644
- [confirmed] server.py 中舊的 save_as 提示 — mcp-server/mcp_server/server.py:110-111
- [confirmed] tools/intents.py、tools/prompt_library.py 的 combination 分支 — intents.py:116,221-232；prompt_library.py:45-47,88-91
- [confirmed] workflow_form.py、workflow_manifest.py、prompt_search.py、prompt_composer.py、CombinationToolbar.tsx — Glob 全部找到
- [confirmed] docs/prompt-dashboard.md、docs/setup.md、docs/decisions/mcp.md、docs/mcp.md — Glob 全部找到
- [confirmed] 前端沒有呼叫 /api/style-presets 或 /api/prompt-templates — Grep：前端只有 promptLibraryApi.ts 使用 /api/prompt-library
