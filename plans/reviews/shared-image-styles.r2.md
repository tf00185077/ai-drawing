# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\plans\shared-image-styles.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.565

## Summary

本輪計畫已處理上輪所有 MAJOR 問題，可以核准執行。四項主要修正如下：(1) 依 owner 最新的「從頭開始、把 preset 資源拿掉」指示，計畫明確把 `001` 納入退役，並保留原始 bytes 作為復原用。(2) API 的 `archive_only` 比較與 `RecipeStore.update` 都改為把 `shared_style` 視為 metadata-only 欄位，並新增「缺模型時仍可取消分享」的業務測試。(3) 寫明 owner 採納計畫後，要登錄 ROADMAP、記錄 decisions、建立 PHASE-9，並在 AGENTS 的測試範圍加入窄範圍的 Discord shared-style 規則。也寫明這個 phase 要等 Phase 8 完成後才開始。(4) 列出完整的退役清單，包括 Backend 模組、Dockerfile、測試、前端型別、`style_presets/` 資料目錄與文件參照。另外，Discord 張數預設值已改正為 4，seed 改由後端統一強制 random，`execution_target` 選項也明定移除，並合併成單次切換。主要技術聲明我都已查證屬實，例如 `build_generation_forms`、`resolve_selection`、`verify_resource_hash(measure=...)`、`cached_sha256_for` 不讀模型檔，以及錯誤碼都存在。剩下的都是 MINOR：退役清單漏列少數檔案、空 library 時 Discord 的呈現方式沒寫、readiness 投影可能比需求所需的更重。這些都可以在撰寫 task spec 時補上。

## MINOR (4)

### N1 — 退役清單漏列幾個仍引用 legacy 的測試與現行文件
- 位置：plans/shared-image-styles.md:87、:90（Legacy retirement inventory）
- 問題：Backend 測試只點名 `test_queue.py` 和 `test_multi_lora.py`。實際上 `backend/tests/test_recipe_presets.py` 整份都在測 legacy preset，`backend/tests/test_prompt_recipes.py:129-156` 也有一個 `kind: "preset"` 的 archive 測試，兩者都沒點名。Docs 修補清單也漏了 `docs/mcp-windows-audit.md:70-73,123` 與 `docs/backend-windows-audit.md:57-59`。這兩份文件直接連到 `backend/app/api/style_presets.py` 與 `style_preset_workflows.py` 的行號，移除後會變成壞連結。`docs/ARCHITECTURE.md:30,58` 雖已在清單內，但要改的是 router 清單與 `style_presets/agent/` 那一行，計畫沒有寫出來。
- 證據：Grep `preset` backend/tests：test_recipe_presets.py 18 處、test_prompt_recipes.py 10 處；docs/mcp-windows-audit.md:70-73 連到 ../backend/app/api/style_presets.py#L210；docs/backend-windows-audit.md:57-59 為 `/api/style-presets/*` 的稽核列。
- 建議：在 Backend 一項明列 `test_recipe_presets.py`（整檔移除）和 `test_prompt_recipes.py` 中的 migrated-preset 測試。在 Docs 一項加入兩份 audit 文件，並寫明這些列要標成 retired，還是改指向復原副本。

### N2 — 切換後 library 為空時，Discord `/draw` 怎麼呈現沒有寫
- 位置：plans/shared-image-styles.md:30、:41、:46
- 問題：Demo 明說切換後 Discord library 會先是空的，直到第一次 shared save。但 Discord 的 select menu 至少要有一個 option。計畫只寫了「inventory 不可用」要和「library 為空」用不同錯誤區分，沒有寫 library 為空時 Bot 要回什麼。實作者如果照舊建立 select，送出空 options 會被 Discord API 拒絕。
- 證據：discord-bot/bot/views.py:19-25 `build_preset_options` 直接把結果做成 select options；計畫 :30「the fresh Discord library is empty until the first shared save」。
- 建議：在 Discord 段落補一句：library 為空時回覆一則 ephemeral 訊息，說明如何透過 agent 或 Workbench 儲存 shared style，而且不建立 select。

### N3 — readiness 預檢加上 Workbench 投影，可能比需求所需的更重
- 位置：plans/shared-image-styles.md:41
- 問題：`shared_styles=true` 的列表要拆出 `_prepare_image` 的表單檢查，每次請求取一次 ComfyUI capability snapshot，並對每筆記錄跑 `resolve_selection`、root 與 loader 可見性檢查。另外還有 `include_style_readiness=true` 這個 Workbench 投影。需求只要求 Bot 能讀到、Workbench 能載入並編輯。提交時本來就會重新驗證並回傳可行動的錯誤，所以列表預先過濾屬於加分功能。如果在 First check 發現拆分 `_prepare_image` 的成本很高，可以先只過濾 `shared_style && !archived`，讓不可用的 style 在提交時才報錯。這樣能省掉一個重構點和一個查詢參數。
- 證據：backend/app/api/prompt_recipes.py:104-189 `_prepare_image` 把表單檢查、resource binding 和 source 組裝綁在一起；:264 generate 路徑每次提交都會重新驗證。
- 建議：在 task spec 階段，把 readiness 預檢標成可延後的項目。至少把 `include_style_readiness` 列為選用，第一版只保留 Discord 端過濾。

### N4 — `draw_overrides` 和現有 `SavedRecipeSubmit` 的 schema 關係不明
- 位置：plans/shared-image-styles.md:48-68
- 問題：`RecipeGenerateRequest` 目前是 `SavedRecipeSubmit | DraftRecipeSubmit` 這個 strict union。計畫沒說 `draw_overrides` 要做成 `SavedRecipeSubmit` 的選用欄位（這樣要和 `character` 互斥），還是做成第三個 variant。如果做成另一個也帶 `recipe_id` 的 model，union 的判別會和現有 MCP 單張路徑互相干擾。
- 證據：backend/app/schemas/prompt_recipes.py:172-181。
- 建議：在增量 2 寫明：新增 `SharedStyleDrawSubmit(recipe_id, draw_overrides)` 作為獨立 variant（`draw_overrides` 必填），並禁止和 `character` 同時出現。

## Prior findings

- F1: resolved — 計畫 :19 引用需求 :12 最新的 fresh-start 指示，明確把 `001` 納入退役並保留原始 bytes；owner 的最新指示已涵蓋這個決定。
- F2: resolved — 計畫 :40 把 API 與 store 兩處比較都擴充為接受只改 `shared_style` 的變更；:126 新增缺模型時取消分享的測試。
- F3: resolved — 計畫 :24 依賴 Phase 8 完成；:97 寫明 ROADMAP/decisions/PHASE-9/AGENTS 測試範圍的登錄步驟。
- F4: partially_resolved — 計畫 :85-90 已列出大部分項目；還漏少數測試與 audit 文件，見 N1（MINOR）。
- F5: resolved — 計畫 :46 改為「1–8, default 4」。
- F6: resolved — 計畫 :68 寫明所有 Discord draw 都以 `seed_policy: "random"` 建立 source；count 1 與 count 2–8 各走哪條路徑也有說明。
- F7: resolved — 計畫 :140-151 附上 live inventory 表，並註明 checkout 落後的情形；First check :102 要求比對 live 與 authoring checkout。
- F8: resolved — 計畫 :46 寫明移除 `execution_target` 選項，並重新同步 guild 指令。
- F9: resolved — 計畫 :72、:81 改為單次切換，在同一個 candidate 內同時退役 legacy 路徑。

## Verified claims

- [confirmed] project rules: AGENTS.md（含 What tests to keep） — 已讀；Discord 測試不在 active scope，計畫 :97 提出窄範圍增補並要求 owner 採納
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:24-29；計畫具備 Role/Depends/Scope/Remove/Unknowns/First check/Exit/Demo 全部欄位
- [confirmed] project rules: docs/CURRENT.md — 上輪已讀，Phase 8 為 active；計畫 :24 依賴 Phase 8 完成
- [confirmed] project rules: plans/shared-image-styles.req.md — 第 12 行最新指示「把preset資源拿掉…從頭開始」
- [confirmed] PHASE-9 尚不存在，編號沒有衝突 — Glob docs/roadmap/PHASE-9* 無結果；Grep 'Phase 9' 在 docs（不含 reviews）無結果
- [confirmed] build_generation_forms 存在 — backend/app/core/workflow_form.py:123
- [confirmed] resolve_selection 存在 — backend/app/services/resource_generation.py:259
- [confirmed] verify_resource_hash(measure=False) 只使用快取證據，不讀模型檔 — recipe_generation.py:55；file_digest_cache.py:78-89 cached_sha256_for 快取未命中時回傳 None
- [confirmed] 錯誤碼 recipe_resource_mismatch/unmeasured/incompatible_template/revision_conflict 存在 — api/prompt_recipes.py:114,123,296；recipe_generation.py:16,62；services/prompt_recipes.py:39,43
- [confirmed] archive_only 比較位置（API） — backend/app/api/prompt_recipes.py:309-313
- [confirmed] Discord modal 張數預設 4，5 個欄位 — discord-bot/bot/views.py:41-65,57
- [confirmed] backend/Dockerfile 含 COPY style_presets — backend/Dockerfile:13
- [confirmed] test_queue.py、test_multi_lora.py 含 legacy preset 引用 — Grep count：test_queue.py 9、test_multi_lora.py 7
- [incorrect] 退役清單涵蓋所有 legacy 測試與文件參照 — 漏列 test_recipe_presets.py、test_prompt_recipes.py:129-156、docs/mcp-windows-audit.md、docs/backend-windows-audit.md
- [confirmed] .agents/skills/civitai-to-template/SKILL.md 存在 — Glob 命中
- [confirmed] MCP server 已無 style_preset 工具或引用 — Grep style_preset 未命中 mcp-server/
- [confirmed] RecipeGenerateRequest 為 SavedRecipeSubmit | DraftRecipeSubmit — backend/app/schemas/prompt_recipes.py:172-181
- [not_found] Windows live inventory（只有 001 未封存，其餘 13 筆已封存） — repo 內無法查證；計畫 :140-151 已標明這是 live 觀察結果，並寫明 authoring checkout 的封存旗標要等 recipe export 後才會同步
