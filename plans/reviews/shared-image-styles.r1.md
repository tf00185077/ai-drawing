# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\plans\shared-image-styles.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.378

## Summary

計畫以 ImageRecipe 加上 shared_style 標記取代 MigratedPreset，讓 MCP recipe_save、Discord /draw 與 Prompt Workbench 共用同一份配方。方向正確，也符合現有架構：`/api/recipes/generate`、`from-artifact`、ETag 更新、independent batch 與 recipe capture 都已存在，主要聲明已在 repo 中查證屬實。以下問題會導致執行失敗或違反專案規則：(1) 計畫把唯一完整可用的 `001` 也一併退役，與需求第三段「只保留可讀取到完整資源的」相衝突，且沒有記錄 owner 同意；(2) 單純切換 shared_style（例如取消分享一個缺資源的 style）在現有 `update_recipe`/`RecipeStore.update` 會走完整重新驗證與雜湊，資源缺失時會失敗，計畫沒有說明這條路徑；(3) AGENTS 明訂 Discord 測試不在 active scope，計畫只寫『依核准範圍』，沒有寫入新 phase 的測試範圍，也沒有 ROADMAP/PHASE 文件登錄步驟；(4) Remove 清單漏列多個只供 legacy 使用的模組、`style_presets/` 資料目錄，以及 AGENTS 與 memory 中的參照。另有數個與現況不符的小錯誤，例如 Discord 張數預設值目前是 4，不是 1。

## MAJOR (4)

### F1 — 退役 `001` 與 owner「只保留完整資源者」的指示衝突
- 問題：需求第三段要求保留可讀到完整資源的 preset，只封存缺模型的。計畫卻明確把仍可選、graph 可載入的 `001` 也一併退役，Discord 上唯一可用的畫風會因此消失。新 recipe 路徑目前不支援 Krea 2，`001` 無法轉成 shared style。計畫沒有記錄 owner 同意這個解讀。
- 證據：plans/shared-image-styles.req.md:10「只保留可讀取到完整資源的，模型有缺少的style preset就直接封存。」；plans/shared-image-styles.md:19「The fresh start applies to all legacy preset records, including `001`... Adding editable Krea 2 support is a separate change.」；style_presets/agent/workflows/001/default.api.json 為 Krea 2 graph。
- 建議：請 owner 確認需求第一段與第三段的先後順序及最終意圖。若要保留 `001`，就必須規劃它在新路徑上的去處（例如保留 legacy 路由到 Krea 2 支援完成，或把 Krea 2 recipe 支援納入範圍）。若確定一併退役，請在計畫中引用 owner 的確認紀錄。

### F2 — 只切換 shared_style（取消分享）會觸發完整重新驗證，資源缺失時無法取消分享
- 問題：現有更新流程只對『只改 archived』走免驗證的快速路徑。其他差異一律走 `_prepare_image(measure=True)`，會雜湊所有模型並重新綁定資源。`RecipeStore.update` 在非 prepared_image 時，也要求 archived 以外的欄位完全相同。計畫說明『Explicitly turning it off… removes the style from Discord』，但沒有說明 shared_style 這種 metadata 變更要如何通過這兩道檢查。結果是：一個資源已缺失、在 Workbench 顯示 unavailable 的 style 無法取消分享（會回 recipe_resource_mismatch）；即使資源都在，每次切換也要完整雜湊所有模型，這與計畫『Avoid hashing every model on browse』的精神不一致。
- 證據：backend/app/api/prompt_recipes.py:309-327（archive_only 只排除 `archived`，其餘走 `_prepare_image(..., measure=True)`）；backend/app/services/prompt_recipes.py:231-244（非 ready 時要求 `model_dump(exclude={"archived"})` 相等，否則回 recipe_kind_unsupported）。
- 建議：在 Saved style contract 增量中明確規定：把 `shared_style` 與 `archived` 一樣列為 metadata-only 欄位，API 與 store 兩處的比較都排除它；並為『取消分享缺資源的 style』寫一個業務規則測試。

### F3 — 新 phase 的測試範圍與 roadmap 登錄未定，和 AGENTS 的測試政策衝突
- 問題：AGENTS 明列各 phase 的測試範圍，並寫明 Discord 測試不在 active scope 內。這個計畫自稱 successor phase，又要修改 Bot 的 discovery、提交與錯誤辨識（含 409）這些業務規則，卻只寫『Use the approved test scope before adding any Bot test』，沒有指出由誰、在哪裡核准。執行者在不違規的前提下無法為 Bot 加測試，Bot 的新規則等於沒有離線驗證。計畫也沒有把新 phase 寫入 ROADMAP、建立 PHASE 文件，或更新 CURRENT（目前 active phase 仍是 Phase 8，其 First check 尚未完成）。
- 證據：AGENTS.md「Worker, Discord and unrelated launcher tests stay outside the active scope.」；plans/shared-image-styles.md:81、:112「Use the approved test scope before adding any Bot test.」；docs/CURRENT.md:66-70 Phase 8 First check pending；docs/roadmap/ROADMAP.md:29 Phase close 規則。
- 建議：新增一個明確步驟：計畫核准後，把新 phase 寫入 ROADMAP（並在 decisions/roadmap.md 記錄這次順序變更），建立含 Verification 小節的 PHASE 文件，並在 AGENTS『What tests to keep』加入這個 phase 允許的 Backend/MCP/Workbench/Discord 業務測試範圍。也要寫明它與尚未完成的 Phase 8 之間的順序關係。

### F4 — Remove 清單不完整，漏列 legacy 專用模組、資料目錄與文件參照
- 問題：Phase rules 要求 Remove 欄位點名要刪除或凍結的程式碼、工具與文件。計畫只點名 `style_presets.py` router、`main.py` 註冊、compose/replay 分支、Bot profile 與 Workbench replay。實際上，以下項目在 router 與 replay 移除後只剩 legacy 用途，計畫都沒列出：`backend/app/core/style_presets.py`、`backend/app/schemas/style_presets.py`、`backend/app/services/style_preset_workflows.py`、`RecipeStore.list_migrated_presets`/`style_preset_for_recipe`、`frontend/src/types/api.ts` 的 preset 型別，以及整個 `style_presets/` 目錄（presets、human/*.md、preservation_manifests、index.json、README）。AGENTS 的 Repository layout 仍列出 `style_presets/`，memory 檔 `mcp-resource-style-expectation.md` 的 Evidence 連到 `style_presets/README.md#compose-and-replay`，退役後都會變成錯誤參照。
- 證據：Grep：backend/app/api/prompt_recipes.py:20,47,50 與 backend/app/services/prompt_recipes.py:22,63,198 引用 legacy 模組；frontend/src/types/api.ts:787 `kind: "preset"`；Glob style_presets/** 共 62 個檔案；docs/memory/mcp-resource-style-expectation.md:33；plans/shared-image-styles.md:26、:98。
- 建議：在 Remove 與增量 4 列出完整清單：要移除或封存的模組、資料目錄、型別與測試；要更新的 AGENTS 版面表、memory 檔與 `docs/mcp.md` 參照。也要寫明 `style_presets/` 中哪些檔案移到 recovery copy、哪些直接刪除。

## MINOR (5)

### F5 — Discord 張數預設值的現況描述錯誤，等於夾帶了一項行為變更
- 問題：計畫寫『Keep the current local image count control (1–8) with a default of one』，但現行 modal 的預設是 4 張，parse_count 的預設也是 4。改成 1 是行為變更，不是沿用現況。
- 證據：discord-bot/bot/views.py:57 `default="4"`；discord-bot/bot/validation.py:18 `parse_count(raw, *, default: int = 4)`；plans/shared-image-styles.md:45。
- 建議：改寫為明確的變更（預設由 4 改為 1）並說明理由，或保留預設 4。

### F6 — 單張 Discord draw 如何覆寫 seed 沒有說清楚
- 問題：`_prepare_image` 直接採用 recipe 的 seed_policy（可能是 fixed），而 Discord 路徑要求隨機 seed。計畫只說明多張時用 independent batch，沒有說明 count=1 時是走 independent batch（size 1），還是在 single 路徑覆寫 seed_mode；也沒有說明 RecipeJobSource 的 sampling 要如何反映覆寫。實作者可能沿用 fixed seed，導致同一 style 每次 Discord 出圖都相同。
- 證據：backend/app/api/prompt_recipes.py:136-148（seed_mode 取自 saved seed_policy）；backend/app/core/queue.py:541-547（recipe source 只允許 shared 單張）；plans/shared-image-styles.md:63、:67。
- 建議：寫明 count=1 與 count>1 都由後端強制 random seed 的單一路徑處理，並說明 source snapshot 與 capture 如何記錄實際 seed。

### F7 — 『13 個 legacy preset 已封存』與 repo 狀態不符，且沒有附證據
- 問題：計畫說 Windows inventory 顯示另外 13 個 preset 已封存，但 repo 中 14 個 preset 檔全部是 `"archived": false`。若這是 live checkout 的未匯出修改，計畫應附 inventory 證據路徑，並把『先匯出 live 變更』列為 First check 的前置步驟。
- 證據：Grep prompt_library/recipes：preset-001.json:6 等 14 個檔都是 `"archived": false`；plans/shared-image-styles.md:19。
- 建議：附上 inventory 紀錄位置（例如 docs/tasks/... evidence），並在 First check 明確寫出這個差異的比對與匯出步驟。

### F8 — `/draw` 的 execution_target 選項去留不明
- 問題：計畫說『Windows-local is the only target for shared styles』，但 `/draw` 目前有 execution_target choice 參數。計畫沒說要移除這個參數（會改變 slash command 簽章，需要重新同步），還是保留但忽略。
- 證據：discord-bot/bot/main.py:72-79、:93；plans/shared-image-styles.md:67。
- 建議：明寫移除這個參數並同步 guild 指令，或保留參數但在非 local 時回傳明確錯誤。

### F9 — 相容版加退役版兩次正式發布，成本可能高於需求
- 問題：計畫先發布保留 legacy 路由的相容版，等完整 Windows 驗收後，再另做一次 exact-revision 退役發布，Bot 也要經歷排空與 ledger 備份。owner 已說明 legacy 內容不可用、要從頭開始。若 Bot 與 Backend 在同一次切換中一起更新，有機會合併成一次發布，省下一輪核准、驗收與 rollback 演練。
- 證據：plans/shared-image-styles.md:72-74；plans/shared-image-styles.req.md:3。
- 建議：評估把 Backend、Bot 與 legacy 退役放進同一個已核准 candidate，只保留一次 rollback 演練；若維持兩階段，請說明 legacy 路由必須並存的具體原因。

## Questions for the user

- 需求第一段（拿掉 preset、從頭開始）與第三段（只保留完整資源者、缺模型的封存）的先後順序為何？完整可用的 Krea 2 `001` 要一起退役，還是要保留到 recipe 支援 Krea 2？
- Discord /draw 的張數預設要從現行的 4 改成 1 嗎？
- 這個 successor phase 要在 Phase 8 完成之後才開始，還是與 Phase 8 並行？Discord Bot 的業務測試是否核准納入這個 phase 的測試範圍？

## Verified claims

- [confirmed] project rules: AGENTS.md（含 What tests to keep） — 已讀；Discord 測試不在 active scope
- [confirmed] project rules: docs/CURRENT.md — Phase 8 in implementation，First check pending（:66-70）
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:24-29
- [confirmed] project rules: docs/roadmap/PHASE-8.md — 已讀
- [confirmed] project rules: docs/decisions/verification.md — 已讀
- [confirmed] project rules: docs/memory/mcp-resource-style-expectation.md — Evidence 連到 style_presets/README.md
- [confirmed] Discord 透過 /api/style-presets/ 列出並 compose — discord-bot/bot/api_client.py:50,60
- [confirmed] ImageRecipe/MigratedPreset 在 RecipeDocument union，kind preset 存在 — backend/app/schemas/prompt_recipes.py:63,203-212
- [confirmed] strict legacy reader 無法讀新欄位 — backend/app/core/prompt_library_models.py:39-40 extra=forbid
- [confirmed] POST /api/recipes/from-artifact、/generate、PUT with ETag 已存在 — backend/app/api/prompt_recipes.py:250,269,285-332
- [confirmed] queue.py 有原子 independent-batch enqueue，recipe source 只允許單張 — backend/app/core/queue.py:541-547,577-618
- [confirmed] recipe capture 逐 job 擷取有效 seed 與尺寸 — backend/app/services/recipe_capture.py:59-79; queue.py:1776-1779
- [confirmed] MCP recipe_save 已存在 — mcp-server/mcp_server/tools/prompt_recipes.py:56
- [confirmed] Workbench 檔案 PromptWorkbench/RecipeToolbar/GenerationPanel/promptLibraryApi 存在且有 replay — GenerationPanel.tsx:188-191,325; PromptWorkbench.tsx:771
- [incorrect] Discord 目前張數 1–8，預設 1 — views.py:57 default="4"; validation.py:18 default=4
- [confirmed] Bot 不把 409 視為已確認的 pre-admission 拒絕 — api_client.py:14-19
- [not_found] 另外 13 個 legacy preset 已封存 — repo 中 14 個 preset-*.json 都是 archived:false；可能只存在於 live checkout
- [confirmed] 001 為 Krea 2 graph — style_presets/agent/workflows/001/default.api.json:17,36
- [confirmed] style_presets router 註冊於 main.py — backend/app/main.py:211,228
- [incorrect] 取消分享可簡單完成 — api/prompt_recipes.py:309-327 與 services/prompt_recipes.py:231-244 只對 archived 走快速路徑

_No BLOCKER, but the reviewer did not approve._
