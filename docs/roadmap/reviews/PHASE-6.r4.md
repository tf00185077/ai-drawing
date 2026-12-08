# Plan review — round 4

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **APPROVE**  ·  Confidence: **8/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.229

## Summary

這是第 4 輪複審，沒有新的 BLOCKER、MAJOR 或 MINOR，建議照計劃執行。需求檔（plans/PHASE-6.req.md:9、:13-14）確定正式的 recipe 存成 Git 追蹤的 JSON，計劃也沿用這個方向：每個 recipe 一個檔，ETag 由檔案位元組取 sha256_bytes，先寫到 staging 目錄再整個改名發佈，鎖序寫得很清楚，DB 只多一個可為空的出處欄位。上一輪的三個 MINOR 都已補進計劃。(G1) 第 110-113 行規定 cutover 後透過舊 API 新建與查詢項目時，用同一套前綴加 SHA-256 推導 recipe ID，並保留原始 ID、保留前綴、檢查撞名；第 300 行也加了「用舊 ID 建立 combination 後讀回」的業務測試。(G2) 第 151-154 行規定 Windows 改名被擋時保留已驗證的 staging 目錄，回報路徑與下一步，等占用的檔案關掉後用同一個 digest 重跑 apply，並在沿用 staging 前重新驗證。(G3) 第 168-170 行規定 preset recipe 引用 style_presets/human/ 的筆記，並把筆記裡的參照與現有 catalog_path 改指正式的 recipe 檔；第 296 行也會在 cutover 時更新 style_presets/README.md。這輪新出現的程式碼引用我都查過，全部存在：validate_combination_id、recording.save、get_sampling_params_from_workflow、_selected_graph、DefaultPromptTemplateProvider，以及 GeneratedImage.recipe_* 欄位。要注意的是，template 描述的涵蓋範圍和舊資料轉換的保真度，計劃本身就列為待確認，要靠 Windows 上的 First check 回答；task spec 必須照它的結果調整。

## Prior findings

- G1: resolved — 第 110-113 行：cutover 後舊 API 新建與查詢都用同一套推導（前綴加 SHA-256），保留原始 ID，保留前綴並檢查撞名。第 300 行加了業務測試：用舊 ID 建立 legacy combination 後讀回。
- G2: resolved — 第 151-154 行：Windows 擋住改名時，保留已驗證的 staging 目錄，回報路徑與下一步；釋放占用的檔案後，用同一個 digest 重跑 apply，並在沿用前重新驗證。
- G3: resolved — 第 168-170 行：preset recipe 引用 style_presets/human/ 的筆記，筆記參照與 catalog_path 改指正式的 recipe 檔。第 296 行：cutover 時更新 style_presets/README.md。

## Verified claims

- [confirmed] validate_combination_id 可以拿來做 NFC 正規化與 ID 驗證 — backend/app/core/prompt_library_models.py:17
- [confirmed] PromptLibraryStore.scan_combinations 存在 — backend/app/core/prompt_library_store.py:127
- [confirmed] core/recording.py::save 是同一個交易的寫入點 — backend/app/core/recording.py:69
- [confirmed] core/workflow.py::get_sampling_params_from_workflow 存在 — backend/app/core/workflow.py:16
- [confirmed] services/resource_generation.py::_selected_graph 負責 LoRA 與 graph 的相容規則 — backend/app/services/resource_generation.py:104 def _selected_graph(template, lora_count, family)
- [confirmed] core/prompt_templates.py::DefaultPromptTemplateProvider 存在 — backend/app/core/prompt_templates.py:68
- [confirmed] GeneratedImage 已有歷史 recipe_* 欄位，必須和新欄位分開 — backend/app/db/models.py:37-47（recipe_json、recipe_sha256、recipe_workflow_json 等）
- [confirmed] 前幾輪查過的 PromptLibraryStore.locked、replace_json、sha256_bytes、CommaAtomicMigrationControl、AI_DRAWING_MAINTENANCE=closed、Gallery、generate 路由、resources family filter、MCP 與前端檔案 — 沿用第 3 輪的查證結果（prompt_library_store.py:146-210、prompt_library_migration_control.py:125-157、main.py:3-5、gallery.py:172、generate.py:624、resources.py:51 等）；這輪計劃沒有改動這些引用
