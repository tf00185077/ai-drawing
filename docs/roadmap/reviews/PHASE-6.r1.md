# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.744

## Summary

計劃書對需求覆蓋大致完整：recipe 定義、舊資料遷移、Workbench 進度/錯誤/縮圖、結果存為 recipe、MCP generate_from_recipe、退役重複路徑、Windows 驗收都有對應。引用的檔案、函式與端點經查證大多存在且描述正確，包括 trigger_generate、resolve_selection、queue.submit、_record_terminal_result、_ADDITIVE_COLUMNS、generation-forms、FamilyFilter 只接受 sdxl、gallery_get include_content。但預演失敗時，最可能的原因有四個。(1) 正式儲存位置從受 git 版控的 style_presets/ 與 prompt_library/combinations/ JSON 改成被 .gitignore 排除的 SQLite（*.db），這是計劃沒有點出的產品決策。(2) 遷移要「在既有 Backend maintenance 機制內 apply」，但既有 closed maintenance 模式根本不載入 Settings/DB，無法執行遷移；停寫與回滾手段也沒有定義。(3) combinations 搬進 SQLite 後，entry/category 仍留在檔案庫，跨儲存的 archive/restore、鎖與 comma-atomic 控制一致性沒有設計。(4) 固定 seed 沒有上限；GeneratedImage.seed 是 SQLite Integer，seed ≥ 2**63 會在 GPU 跑完後的 recording 階段失敗。另外 Phase 5 尚未完成（PROGRESS.md:183），本計劃已正確把它列為前置條件。整體方向正確，修正上述問題後可執行。

## MAJOR (4)

### F1 — 計劃把 combination 與 preset 的正式資料改存到 SQLite 的 PromptRecipe 表，並退
- 問題：計劃把 combination 與 preset 的正式資料改存到 SQLite 的 PromptRecipe 表，並退役原本的獨立檔案讀寫。但現有 preset 與 combination 是 repo 內受 git 版控的 JSON，DB 則被 .gitignore 排除。遷移後的編輯不再進版控，跨主機（Mac/Windows）共享、審查、歷史與備份的語意都會改變，計劃沒有點出也沒有處理。
- 證據：style_presets/agent/presets/*.json、style_presets/agent/workflows/**/*.api.json、prompt_library/combinations/*.json 都在 repo 中；.gitignore:47 `*.db`；backend/app/config.py:70 database_url 預設為 backend/auto_draw.db。計劃 §2：「Use a `PromptRecipe` row in `backend/app/db/models.py`」，以及「retire independent combination and preset reads/writes」。
- 建議：在 First check 或計劃本文明確決定正式儲存位置：(a) SQLite 並接受失去 git 版控，同時提供匯出或備份；或 (b) recipe 仍以檔案為正式儲存、DB 只作索引；或 (c) 雙寫或定期匯出。並把這項決定列入 cutover 證據與文件更新。

### F2 — 遷移的 apply 要「within the existing Backend maintenance mechanis
- 問題：遷移的 apply 要「within the existing Backend maintenance mechanism」執行，並且「legacy writes stopped during cutover」，失敗時「restore the pre-cutover DB binding」。但既有 maintenance 只是一個拒絕所有請求、不載入 Settings/DB 的 closed app，無法在其中執行遷移；停寫與「DB binding」還原的手段也沒有定義。執行者只能猜。
- 證據：backend/app/maintenance.py:1「Closed bootstrap deliberately imports no product Settings or state consumers」、:23 所有請求回 503；backend/app/main.py:3-8 AI_DRAWING_MAINTENANCE=closed 時只建 closed_app。既有遷移的先例是 backend/app/core/prompt_library_migration_control.py:29-37 的本機 CLI privilege 加 marker 與檔案鎖。
- 建議：明確指定 apply 的入口（例如仿照 comma-atomic 的本機 CLI 加 privilege、加 marker），停寫方式（例如 AI_DRAWING_MAINTENANCE=closed 停 backend 後由 CLI 直接操作 DB 與檔案），以及回滾的具體步驟（還原哪個 DB 檔、哪個設定值）。

### F3 — combination 搬進 SQLite 後，prompt entry 與 category 仍在檔案庫，以 File
- 問題：combination 搬進 SQLite 後，prompt entry 與 category 仍在檔案庫，以 FileLock 和 comma-atomic migration marker 保護。既有的 archive/restore 與 prompt_write 同時涵蓋 entry 與 combination，跨兩個儲存後沒有原子性或鎖序設計。comma-atomic 遷移控制是否也要涵蓋 DB 中的 combination 也沒有說明。計劃只寫「Check legacy template variable substitution and archive/restore before switching callers」。
- 證據：mcp-server/mcp_server/tool_catalog.py:57 prompt_write 寫入 'PUT /api/prompt-library/combinations/{combination_id}'、'POST /api/prompt-library/archive'、'POST /api/prompt-library/restore'；backend/app/core/prompt_library_store.py:146-153 locked() 使用檔案鎖；backend/app/core/prompt_library_migration_control.py。
- 建議：在 §2 定義跨儲存操作的鎖序、失敗補償與 comma-atomic 狀態對 recipe 的影響；或把 combination 留在檔案庫，recipe 只引用它的快照，以避免雙儲存一致性問題。

### F4 — 計劃把固定 seed 以十進位字串保存，測試也涵蓋 >2**53，但沒有定義上限。GeneratedImage.seed
- 問題：計劃把固定 seed 以十進位字串保存，測試也涵蓋 >2**53，但沒有定義上限。GeneratedImage.seed 是 SQLite Integer（有號 64 位元），GenerateRequest.seed 也沒有上限。使用者輸入 ≥ 2**63 的 seed 時，GPU 會跑完，然後在 recording_save 寫入時溢位，變成 recording_failed，不符合「無效設定應在送出前拒絕」。
- 證據：backend/app/db/models.py:25 `seed = Column(Integer, nullable=True)`；backend/app/core/queue.py:1328 把 job.params['seed'] 傳入 recording_save；backend/app/schemas/generate.py:103 `seed: int | None = None` 沒有範圍；queue.py:301 隨機 seed 用 `secrets.randbelow(2**63)`。
- 建議：在 recipe schema 與 /api/recipes/generate 驗證 seed 介於 0 到 2**63-1（與現有隨機範圍一致），超出範圍時回傳可行動的錯誤且不送出 job；測試加入邊界值 2**63-1 與 2**63。

## MINOR (6)

### F5 — recipe_source_json 是在「output recording 成功後、release 之前」另外寫入。但
- 問題：recipe_source_json 是在「output recording 成功後、release 之前」另外寫入。但 recording_save 是逐個 artifact 各自 commit，所以這是一個獨立的第二次寫入。若它失敗，影像已在 Gallery，但 job 該算成功還是失敗、Workbench 要顯示什麼，都沒有規定。
- 證據：backend/app/core/recording.py:146-164 每個 artifact 在 recording_save 內各自 commit；backend/app/core/queue.py:1314-1351 迴圈中每個 artifact 開新的 SessionLocal；queue.py:1706-1724 只有 _save_job_outputs 例外會轉成 recording_failed。
- 建議：把 recipe_source_json 作為 recording_save 的參數，與 GeneratedArtifact 同一個交易寫入；或明確規定第二次寫入失敗時 job 仍為 completed，且結果標示為不可存為 recipe（recipe_source_unavailable）。

### F6 — recipe 保存的是「exact workflow template ID」，但 resolver 要求模板的 LoR
- 問題：recipe 保存的是「exact workflow template ID」，但 resolver 要求模板的 LoRA loader 有無必須與所選 LoRA 數量一致（default vs default_lora）。使用者在 Workbench 增減 LoRA 後，已選的模板可能失效。generation-forms 也沒有表達 LoRA 容量，計劃沒有說 UI 要依 LoRA 數量過濾模板。
- 證據：backend/app/services/resource_generation.py:126 `if bool(loaders) != has_lora or len(loaders) > lora_count: raise ValueError()`；:221 依 template 精確比對；backend/app/core/workflow_form.py:53-87 forms 沒有 LoRA 容量欄位。
- 建議：在 §4 規定表單依 LoRA 數量只列出可接受的模板，或在 generation-forms 投射每個模板支援的 LoRA 數量範圍，並在 LoRA 數量改變時提示重新選模板。

### F7 — POST /api/recipes 同時承擔「建立完整 recipe 文件」與「{id, title, source_a
- 問題：POST /api/recipes 同時承擔「建立完整 recipe 文件」與「{id, title, source_artifact_id} 從結果存檔」兩種 body，計劃沒有定義判別方式。recipe ID 由客戶端提供時的格式與 NFC 規則，也只在遷移段提到。
- 證據：計劃 §2「`POST /api/recipes` creates one」與 §3「Support `POST /api/recipes` with `{id, title, source_artifact_id}`」。
- 建議：改用封閉的判別式 union，或另開 `POST /api/recipes/from-artifact`；並統一定義 ID 的格式、正規化與衝突錯誤碼。

### F8 — 退役獨立讀寫時，既有 MCP 工具 style_preset_save/get/compose/test、prompt_
- 問題：退役獨立讀寫時，既有 MCP 工具 style_preset_save/get/compose/test、prompt_write、prompt_compose，以及 discord-bot 的 preset 呼叫都依賴這些端點。計劃只說要「Inventory ... before removal」，沒有明確列出 tool_catalog.py、對應 FastMCP 註冊測試與 docs/mcp.md 要同步更新或保留。
- 證據：mcp-server/mcp_server/tool_catalog.py:52-58；tool_catalog.py:3-5「Tests compare it against FastMCP registration」；discord-bot/bot/api_client.py:50,60 呼叫 /api/style-presets/ 與 /compose。
- 建議：在 Remove 步驟列出每個受影響工具與 Discord 呼叫的處置（保留為 recipe-backed 相容層或移除），並同步 catalog 測試與 docs/mcp.md。

### F9 — 遷移的冪等重跑、ID 衝突、來源變更、NFC 正規化、未解析項目保留等規則，只放在「cutover evidence」，
- 問題：遷移的冪等重跑、ID 衝突、來源變更、NFC 正規化、未解析項目保留等規則，只放在「cutover evidence」，沒有自動化測試。這是有資料遺失風險的單次操作。
- 證據：計劃 Remove and verify：「Put data conversion checks in the cutover evidence」；§2 列出多條遷移規則。
- 建議：為 prompt_recipe_migration 加入以 fixture 副本為基礎的業務測試：重跑不覆蓋後續編輯、衝突必須回報、來源變更必須回報、dry-run 不寫入。

### F10 — 「recipe」一詞在 repo 中已有其他意義：GeneratedImage 的 CIV-E recipe_json 
- 問題：「recipe」一詞在 repo 中已有其他意義：GeneratedImage 的 CIV-E recipe_json 等欄位、LoRA 訓練 recipe。新增 GeneratedArtifact.recipe_source_json 與 PromptRecipe，容易讓實作者混用欄位或誤改既有 provenance。
- 證據：backend/app/db/models.py:36-47 GeneratedImage.recipe_*；backend/app/db/database.py:31-40,53-55；backend/app/services/lora_training_recipe.py。
- 建議：在計劃中明確區分（例如命名為 prompt_recipe_source_json），並註明不得重用 GeneratedImage.recipe_* 欄位。

## Questions for the user

- 目前 style preset 與 prompt combination 都是 repo 內受 git 版控的 JSON。改為以 SQLite（被 .gitignore 排除）為正式儲存後，這些資料的編輯將不再進入版控。你接受這個改變嗎？還是希望 recipe 仍以檔案為正式儲存，或定期匯出到 repo？
- 使用者輸入的固定 seed 是否可以限制在 0 到 2**63-1（與現有隨機 seed 範圍一致）？

## Verified claims

- [confirmed] api/generate.py::trigger_generate 可抽出共用的模板 admission — backend/app/api/generate.py:134-192
- [confirmed] services/resource_generation.py::resolve_selection 存在且為 exact-ID binder — backend/app/services/resource_generation.py:193-251
- [confirmed] core/queue.py::submit 存在 — backend/app/core/queue.py:517
- [confirmed] core/queue.py::_record_terminal_result 存在，在 release 前執行 — backend/app/core/queue.py:1637-1641, 1644
- [confirmed] GeneratedArtifact 存在、有 workflow_json 與 metadata_json — backend/app/db/models.py:51-72
- [confirmed] 既有的 additive SQLite column pattern — backend/app/db/database.py:20-85 _ADDITIVE_COLUMNS / init_db（目前沒有 generated_artifacts 項目，需新增）
- [confirmed] ResourceSelection 有 apply_trigger_words / apply_recommended_parameters — backend/app/schemas/resource_selection.py:26-30
- [confirmed] GenerateRequest / GenerateResponse 可重用 — backend/app/schemas/generate.py:62, 144
- [confirmed] PromptLibraryStore.scan_combinations 存在 — backend/app/core/prompt_library_store.py:127
- [confirmed] PromptFragment 在 core/prompt_library_models.py — backend/app/core/prompt_library_models.py:111
- [confirmed] GET /api/workflow-catalog/generation-forms 在 api/workflow_catalog.py — backend/app/api/workflow_catalog.py:36-44；core/workflow_form.py:53
- [confirmed] 新增 .meta.json 欄位不會破壞既有 manifest 驗證 — backend/app/core/workflow_manifest.py:64-81 parse_manifest 只讀取已知鍵
- [confirmed] GET /api/resources 的 family filter 只接受 sdxl，並有分頁 — backend/app/api/resources.py:51 FamilyFilter=Literal['sdxl']；:67-68 limit/offset
- [confirmed] Anima 模板固定 text encoder 與 VAE — backend/app/services/resource_generation.py:228-239；validate_resource_mode 禁止 text_encoder/vae（:42）
- [confirmed] GET /api/generate/job/{job_id} 完成後回傳 artifact id — backend/app/api/generate.py:624, 711-716
- [confirmed] GET /api/gallery/artifacts/{artifact_id} 提供 artifact_url — backend/app/api/gallery.py:51, 86；schemas/gallery.py:80
- [confirmed] MCP 有 wait_for_job、gallery_get(include_content) 與 catalog — mcp-server/mcp_server/tool_catalog.py:42, 49；tools/intents.py:95-111
- [not_found] mcp-server/mcp_server/tools/prompt_recipes.py（新檔） — 目前不存在，屬於計劃新增，合理
- [incorrect] 既有 Backend maintenance 機制可用來執行遷移 apply — backend/app/maintenance.py 只是拒絕所有請求的 closed app，不載入 Settings/DB
- [confirmed] 前端檔案 PromptWorkbench/CombinationToolbar/GenerationPanel/promptLibraryApi/types/api.ts — frontend/src/components/prompt-library/*、frontend/src/types/api.ts
- [confirmed] services/style_preset_workflows.py 存在 — Glob backend/app/services/style_preset_workflows.py
- [confirmed] 測試參照檔都存在 — backend/tests/test_resource_generation.py、test_resource_defaults.py、test_queue_completion.py、mcp-server/tests/test_resource_generation.py、frontend/src/pages/Generate.test.tsx
- [confirmed] 文件 docs/mcp.md、docs/prompt-dashboard.md、style_presets/README.md 與 Windows 指示存在 — Glob 結果；docs/requests/2026-12-08-windows-primary.md
- [confirmed] Phase 5 exit 為前置條件 — docs/PROGRESS.md:183 Phase 5–6 仍為 remaining roadmap；docs/roadmap/PHASE-5.md:238 Exit and demo

_No BLOCKER, but the reviewer did not approve._
