# Plan review — round 6

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.044

## Summary

目標推論自需求檔：把提示組合與 style preset 統一成一份 Git 追蹤的 JSON recipe，Workbench 可以編輯、生成、把結果存成 recipe，agent 用 `generate_from_recipe` 依 ID 生成。計劃的方向對：Backend 擁有 recipe，重用既有 resolver、queue 與 Gallery。計劃引用的檔案、函式與端點大致都存在且正確。主要問題有三個。第一，舊資料只有 5 個 combination 和 14 個 preset，而且已經在 Git 裡，計劃卻為它們設計了很重的遷移機制：staging 目錄整體 rename、plan-hash、三層鎖順序、可重入 apply、雙模式 ETag、hash 衍生 ID、草稿協調。這比需求重得多。第二，Remove 段落實際上保留了所有舊 API 與 MCP 契約，再接到 recipe 上，專案會變大而不是變小。這違反 phase rule，也和需求「Retire duplicate paths after migration」衝突。第三，新增的 `sha256_verified is True` 硬性條件，在目前的 `project_resource` 實作下，可能對 Phase 5 自訓 LoRA 或從 Mac 遷移來的 base model 回傳 None，進而擋住 exit；First check 也沒有檢查這一點。另外，CURRENT 顯示目前進行中的是 Phase 4.5，本計劃要等 Phase 5 exit 後才能執行，計劃已用 Depends on 標明。

## MAJOR (3)

### F1 — 遷移機制和資料規模、需求不成比例。舊資料只有 5 個 combination 和 14 個 preset，全部已經在 G
- 問題：遷移機制和資料規模、需求不成比例。舊資料只有 5 個 combination 和 14 個 preset，全部已經在 Git 裡。計劃卻設計了一大套機制：dry-run/apply --plan-hash、同 volume 的 staging 目錄整體 rename、Windows rename 失敗時保留 stage、可重入 apply 且保留使用者後續編輯、三層鎖順序與重複 root 去重、_legacy-import.json 映射，以及雙模式 ETag（遷移前後的 bytes 相同時沿用來源 SHA）。每一項都會變成要實作、要驗收的 cutover check，提高無法完成或出 bug 的風險。
- 證據：計劃 §2 第 4-5、7 點（line 121-159, 172-178）；Glob：prompt_library/combinations/*.json 共 5 個、style_presets/agent/presets/*.json 共 14 個；.gitignore:89-96 顯示這些資料由 Git 追蹤
- 建議：改成一次性轉換：先停 Backend，執行 converter 直接寫出 prompt_library/recipes/*.json，人工審 git diff 後 commit；回滾用 git revert。拿掉 staging rename、plan-hash、重複 apply 保留編輯，以及遷移前後的雙模式 ETag（cutover 本來就要求停機，沒有開著的舊編輯器需要相容）。

### F2 — Remove 段落沒有讓專案變小。計劃保留所有舊 API 與 MCP 契約，再接到 recipe 上，另外新增 reci
- 問題：Remove 段落沒有讓專案變小。計劃保留所有舊 API 與 MCP 契約，再接到 recipe 上，另外新增 recipe service、migration service、CLI 和 adapter。哪些檔案、端點會刪除也沒有具體列出，寫 task spec 的人只能猜。這和 phase rule、需求都衝突。
- 證據：ROADMAP.md:22「*Remove* names the code, tools or docs the phase deletes or freezes, so each phase leaves the project smaller」；需求「Retire duplicate paths after migration」；計劃 line 286-292「Preserve `style_preset_get`, `style_preset_save`, `style_preset_compose`, `style_preset_test`, `prompt_write`, `prompt_compose` ... on the existing API contracts」，以及 line 160-171 把 api/prompt_library.py、api/style_presets.py 改接 recipe
- 建議：明確列出要刪除或凍結的模組、端點、MCP 路由與前端元件（例如 combination PUT/archive 寫入路徑、core/style_presets.py 的獨立目錄 provider、CombinationToolbar 的重複存檔）。只保留確實有呼叫者的意圖（例如 Discord 用到的 compose），其餘交給 CTY 決定是否退役（見 questions）。

### F3 — 計劃新增硬性條件：存檔、rebind、submit 時都要求 `sha256_verified is True`。但目前
- 問題：計劃新增硬性條件：存檔、rebind、submit 時都要求 `sha256_verified is True`。但目前只有 metadata snapshot 帶 verification，而且 size、mtime、inode 全部相符時才會是 True，否則為 None。Phase 5 自訓並註冊的 LoRA，或從 Mac 遷移來的 checkpoint，不一定有這份 snapshot。First check 也沒有記錄所選 base 和 LoRA 的 sha256_verified 狀態。現有 resolver 並不要求驗證，所以這個條件可能直接擋住 exit 的三次真實執行。
- 證據：backend/app/services/resource_records.py:278-282；resource_generation.py:218 只回傳值、不檢查；計劃 line 207「Require `sha256_verified is True` on ready save, rebind and submit」；計劃 line 44-50 的 First check 沒有這一項
- 建議：在 First check 記錄 Phase 5 LoRA 與其 base 的 `sha256_verified` 實際值，以及 None 時的修復路徑（例如 resource_register 重新驗證）。或者把規則改成「與已存的 sha256 相符即可」，不要求 verified 一定為 True。

## MINOR (5)

### F4 — 同一個 collection 裡有兩種內容語意。遷移來的 draft 保留 entry 編輯自動傳播（live），rea
- 問題：同一個 collection 裡有兩種內容語意。遷移來的 draft 保留 entry 編輯自動傳播（live），ready recipe 卻凍結在存檔時的 snapshot。另外還要處理跨 root 寫入中斷後的 draft 協調。這增加了實作與鎖的複雜度，CTY 也可能對「改 entry 會不會改到 recipe」感到困惑。
- 證據：計劃 line 103-104「Updating a library entry affects a recipe only after the user updates that recipe」，對照 line 179-188 保留 draft 傳播與協調；core/prompt_library_writes.py:722-769
- 建議：請 CTY 決定是否統一成 snapshot 語意（見 questions）。若統一，可移除跨 root 的草稿協調。

### F5 — Backend 測試清單裡有一項實質上是遷移正確性測試：舊的加權組合與舊 profile 遷移後產生相同的有效輸入。這和
- 問題：Backend 測試清單裡有一項實質上是遷移正確性測試：舊的加權組合與舊 profile 遷移後產生相同的有效輸入。這和計劃自己在 F9 引用的規則不一致。
- 證據：AGENTS.md「Do not add tests for schemas, documentation, migrations, cross-layer parity」；計劃 line 298-299「a migrated weighted composition and legacy profile yielding their previous effective inputs」，對照 line 324-325
- 建議：把這項改成 recipe compose 規則本身的測試（加權順序與 profile 優先序），不要經過遷移；遷移結果留在 cutover evidence。

### F6 — 新增 `GeneratedArtifact.prompt_recipe_source_json` 欄位需要做 SQLit
- 問題：新增 `GeneratedArtifact.prompt_recipe_source_json` 欄位需要做 SQLite additive migration。現有 resource_binding 已經用 artifact metadata 的保留 key 寫入，可以沿用同一模式，不必改 schema。
- 證據：core/recording.py:118-126 的 resource_binding 保留 key；計劃 line 226-233
- 建議：改用 metadata_json 的保留 key（例如 `prompt_recipe_source`），並沿用 recording.save 現有的保留 key 防護；Gallery 只投影 `can_save_as_recipe`。

### F7 — `backend/app/api/prompt_templates.py` 存在，但不在改接清單中。「Verify Di
- 問題：`backend/app/api/prompt_templates.py` 存在，但不在改接清單中。「Verify Discord's existing preset list/compose calls」也沒有具體步驟，而 AGENTS 把 Discord 測試列在目前範圍之外。
- 證據：Glob：backend/app/api/prompt_templates.py；計劃 line 160-161, 293
- 建議：把 api/prompt_templates.py 列入改接或刪除清單；把 Discord 驗證定義為一次直接 API 呼叫或手動檢查，並寫入 cutover evidence。

### F8 — 計劃假設 `PROMPT_LIBRARY_DIR` 可能指向 checkout 外部，因此設計了跨 root 鎖與 sy
- 問題：計劃假設 `PROMPT_LIBRARY_DIR` 可能指向 checkout 外部，因此設計了跨 root 鎖與 symlink/reparse 檢查。但沒有先確認 Windows 部署的實際值。如果它就是預設的 checkout 內 prompt_library，大部分跨 root 邏輯都不需要。
- 證據：config.py:160 預設 prompt_library_dir=_project_root_path('prompt_library')；計劃 line 77-83, 139-143, 181-182
- 建議：First check 已要求記錄實際路徑，應明定：若為預設路徑，task spec 不實作跨 root 分支。

## Questions for the user

- 遷移後，舊的 MCP 工具（style_preset_save、style_preset_test、prompt_write 的 combination 寫入）與 /api/style-presets、/api/prompt-library/combinations 寫入端點，要保留相容還是直接退役？只保留 Discord 實際用到的 preset 列表與 compose 可以嗎？
- 遷移來的 prompt-only 草稿，是否也改成和 recipe 一樣的凍結 snapshot 語意（改 entry 不會自動改到草稿）？
- 既然 recipe JSON 由 Git 追蹤，是否接受「停機 → 一次性轉換 → 人工審 git diff → commit，回滾用 git revert」作為唯一的遷移方式，不另外做 staging 與可重入 apply？

## Verified claims

- [confirmed] project rules: AGENTS.md（Verification、What tests to keep） — AGENTS.md 已讀
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules 與 Phase 6 條目 — ROADMAP.md:20-25, 178-189
- [confirmed] project rules: docs/CURRENT.md（目前進行 Phase 4.5，Phase 5 在其後） — CURRENT.md:14-15；ROADMAP.md:16-18
- [confirmed] project rules: docs/memory/MEMORY.md、gallery-seed-precision.md、gallery-artifact-identity-and-locators.md — 已讀；計劃有處理 seed 無損與 artifact 可能缺失
- [confirmed] PromptLibraryStore.scan_combinations / locked / replace_json、sha256_bytes — backend/app/core/prompt_library_store.py:56,60,127,147,155
- [confirmed] validate_combination_id、PromptFragment — backend/app/core/prompt_library_models.py:17,111
- [confirmed] CommaAtomicMigrationControl.locked(privilege) — backend/app/core/prompt_library_migration_control.py:151-168
- [confirmed] AI_DRAWING_MAINTENANCE=closed — backend/app/main.py:3-5
- [confirmed] trigger_generate、GenerateRequest、GenerateResponse、queue.submit、_record_terminal_result、recording.save、get_sampling_params_from_workflow — api/generate.py:135；schemas/generate.py:62,144；core/queue.py:517,1644；core/recording.py:69；core/workflow.py:16
- [confirmed] resolve_selection、_selected_graph（無 loader 則必須 0 個 LoRA；可擴充 loader 鏈） — services/resource_generation.py:104-174,193
- [confirmed] resolver 回傳的 binding 帶 sha256_verified — resource_generation.py:218；但 resolver 本身不要求它為 True
- [confirmed] sha256_verified 何時為 True — resource_records.py:278-282：需要 metadata snapshot 的 verification，且 size、mtime、inode 都相符，否則為 None
- [confirmed] GET /api/resources 的 family filter 只接受 sdxl — backend/app/api/resources.py:51 FamilyFilter=Literal['sdxl']
- [confirmed] GET /api/gallery/artifacts/{artifact_id}、artifact_url — api/gallery.py:172；schemas/gallery.py:80,104
- [confirmed] GET /api/workflow-catalog/generation-forms — api/workflow_catalog.py:36
- [confirmed] GeneratedImage.recipe_* 歷史欄位、GeneratedArtifact 尚無 recipe 欄位 — backend/app/db/models.py:37-47,51-72
- [confirmed] 現有 resource_binding 以保留 key 寫入 artifact metadata — core/recording.py:118-122
- [confirmed] config 的 project root 與 prompt_library_dir — backend/app/config.py:15,160
- [confirmed] 舊資料規模 — Glob：prompt_library/combinations 有 5 個檔、style_presets/agent/presets 有 14 個 preset，全部在 checkout 內
- [confirmed] backend/scripts/migrate_comma_atomic_prompts.py 前例 — Glob 找到該檔
- [confirmed] prompt_library_writes 的 entry→combination 傳播 — core/prompt_library_writes.py:722-769 _propagate_entry
- [confirmed] MCP 工具 style_preset_get/save/compose/test、prompt_write/compose/search、gallery_get — mcp-server/mcp_server/tool_catalog.py:49-58
- [confirmed] 前端 PromptWorkbench/CombinationToolbar/GenerationPanel/promptLibraryApi.ts/types/api.ts/Generate.test.tsx — Glob 全部找到
- [confirmed] 測試前例 test_resource_generation/test_resource_defaults/test_queue_completion 與 MCP test_resource_generation — Glob 全部找到
- [confirmed] PHASE-5.md#exit-and-demo 錨點 — docs/roadmap/PHASE-5.md:238

_No BLOCKER, but the reviewer did not approve._
