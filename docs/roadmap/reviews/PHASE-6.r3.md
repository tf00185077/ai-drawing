# Plan review — round 3

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.606

## Summary

第 3 輪複審。owner 在需求檔把正式儲存從 SQLite 改為「以 Git 追蹤的 JSON」（plans/PHASE-6.req.md:9, 13-14）。計劃也整份改成這個方向：每個 recipe 一個 UTF-8 JSON 檔，放在 checkout 的 prompt_library/recipes/；用 sha256_bytes 對檔案位元組取 ETag；以 staging 目錄整批改名的方式發佈；DB 只負責 resource ID、工作狀態與 Gallery 出處，並只新增一個可為空的欄位。上一輪的 N1 到 N3 因此都已解決或不再適用：(N1) ETag 明定由檔案位元組取 sha256_bytes，舊的投射在位元組仍與匯入對照表一致時保留原 SHA，所以舊 ETag 能繼續寫入。(N2) 鎖序寫明為 CommaAtomicMigrationControl.locked(privilege)，再來是 entry store 的 PromptLibraryStore.locked()，最後是 recipe root 的 PromptLibraryStore.locked()，兩個 root 相同時只取一次。(N3) 不再搬遷 DB，也不再切換 DATABASE_URL。主要引用都查證存在。另外確認 PromptLibraryStore 只列舉 combinations、positive、negative 這幾個子目錄，所以就算 recipes/ 放在預設的 prompt_library/ 底下，也不會被誤當成 entry 掃進來。本輪只有三個 MINOR：cutover 後透過舊 API 新建的 combination 或 preset，計劃沒有規定 ID 怎麼對應；Windows 上目錄改名發佈失敗時沒有處理指引；human notes 與 catalog_path 指標在退役後的去向沒有交代。這些都可以在 task spec 補上，不阻擋執行。

## MINOR (3)

### G1 — cutover 後透過舊 API 新建的 combination 或 preset，ID 對應規則沒有定義
- 位置：§2 第 3 項「Derive migrated IDs from a source-kind prefix and SHA-256 of the normalized source ID」，以及「Remove and verify」第 1 項保留 prompt_write、style_preset_save
- 問題：計劃只定義了「遷移時」舊 ID 對應到 recipe ID 的方式（加前綴後取 sha256），對照表 _legacy-import.json 也只涵蓋遷移當下的項目。但 cutover 後，prompt_write 和 compose 的 save_as 仍然可以用使用者自訂的 ID 建立新 combination，style_preset_save 也能建立新 preset。這些新項目該寫成哪個 recipe ID、舊 ID 之後要怎麼查回來、會不會和使用者自建的 recipe ID 撞名，計劃都沒寫。執行者如果自創一套規則，舊 API 讀取時可能就找不到剛建立的項目。
- 證據：mcp-server/mcp_server/tools/prompt_library.py:45-46 的 combination 寫入路徑是 prompt-library/combinations/{id}；:88 prompt_library_compose 有 save_as；backend/app/core/prompt_library_writes.py:280 save_combination。
- 建議：在 task spec 寫明：舊 API 新建項目時一律用同一個決定性規則（source-kind 前綴加 sha256(NFC 正規化 ID)）推導 recipe ID，查詢時也用同一規則計算，不依賴 import map。推導出的 ID 和使用者自建 ID 撞名時回 recipe_id_conflict。另外加一個業務測試：用舊 API 新建 combination 後立即讀回。

### G2 — Windows 上整目錄改名發佈可能被開啟中的檔案控制代碼擋下，計劃沒有處理指引
- 位置：§2 第 5 項「Publish by renaming the complete staging directory to an absent `recipes/` under the lock」
- 問題：在 Windows 上，只要 staging 目錄裡有檔案被其他程式開著（防毒、索引服務、IDE、Git GUI），目錄改名就可能因權限被拒或檔案共用違規而失敗。計劃只寫了目的地已有內容時要 fail closed，沒有說改名本身失敗時要怎麼重試、staging 目錄要保留還是清掉、操作者下一步該做什麼。
- 證據：計劃 §2 第 5 項只寫了「Fail closed on a populated destination without a valid import map」。
- 建議：在 CLI 規格寫明：改名失敗時保留完整的 staging 目錄，回報明確錯誤與下一步（例如關掉占用檔案的程式後重跑 apply）；有限次重試；而且不要在 staging 目錄還存在時自動重新產生內容。

### G3 — preset 退役後，human notes 與 catalog_path 指標的去向沒有交代
- 位置：Constraints「Preserve ... human notes」；「Remove and verify」第 1 項 retire independent ... preset reads/writes
- 問題：限制條件要求保留 human notes，但遷移與退役步驟都沒有說 style_presets/human/*.md 是留在原地，還是要由 preset 變體引用。另外，目前 preset 的投射文字會把 agent 指向 style_presets/agent/presets/{id}.json。退役之後這個路徑會過時，agent 會被導去讀已經不再是正式來源的檔案。
- 證據：backend/app/core/style_presets.py:273 輸出 catalog_path: style_presets/agent/presets/{preset.id}.json；:672-675 註明人類筆記在 style_presets/human/；Glob 找到 style_presets/human/ 有 13 份筆記加上 _template.md。
- 建議：在 task spec 寫明：human/ 留在原地並由 preset 變體引用（或者其他明確做法）；把 catalog_path 改指 recipe 檔案，或移除這個指標；同時更新 style_presets/README.md。

## Prior findings

- N1: resolved — §2 第 3 項規定由目前的檔案位元組透過 sha256_bytes 取 ETag。第 7 項規定舊投射在遷移後位元組仍與對照表一致時保留原 SHA 與 revision，有變更後才改用目前檔案的 SHA。第 8 項（Remove and verify）加了「revision 一致但 ETag 過期」的測試。
- N2: resolved — §2 第 5 項寫明 CLI 的鎖序：CommaAtomicMigrationControl.locked(privilege)，再來是 entry store 的 locked()，最後是 recipe root 的 locked()，相同 root 只取一次。第 7 項寫明一般操作先取 entry 鎖、再取 recipe 鎖。
- N3: resolved — owner 改用 Git JSON，不再搬遷 DB，也不再切換 DATABASE_URL，這項疑慮已不適用。

## Verified claims

- [confirmed] owner 改選以 Git 追蹤的 JSON 作為正式儲存 — plans/PHASE-6.req.md:9、:13-14
- [confirmed] config.py 有專案根目錄，prompt_library_dir 預設為 checkout 下的 prompt_library — backend/app/config.py:15 _PROJECT_ROOT、:160 prompt_library_dir、:255
- [confirmed] PromptLibraryStore 提供 locked()、replace_json（原子寫入）與 sha256_bytes ETag — backend/app/core/prompt_library_store.py:146-153、:155-194（tempfile + fsync + os.replace，LF 結尾）、:210
- [confirmed] 把 recipes/ 放在 prompt_library 底下不會被既有的掃描誤讀 — prompt_library_store.py:113、:132 只列舉 positive、negative、combinations 子目錄（glob *.json，不遞迴）
- [confirmed] CommaAtomicMigrationControl.locked(privilege) 與 guard_ordinary_operation — backend/app/core/prompt_library_migration_control.py:125、:151-157
- [confirmed] AI_DRAWING_MAINTENANCE=closed 模式 — backend/app/main.py:3-5
- [confirmed] .gitattributes 存在，可以加範圍限定的規則；.gitignore 目前沒有 recipes 相關規則 — Glob .gitattributes；.gitignore:89-96 只有 prompt_library 的鎖檔與 comma-atomic 項目
- [confirmed] resolver 提供已驗證的 resource SHA-256 — backend/app/services/resource_generation.py:218 回傳 sha256 與 sha256_verified；db/models.py:372 DownloadedResource.sha256
- [confirmed] core/queue.py::_record_terminal_result 與 submit — backend/app/core/queue.py:517、:1644
- [confirmed] GeneratedArtifact 與新增可為空欄位的 SQLite 做法 — backend/app/db/models.py:51；backend/app/db/database.py:18、:84 ALTER TABLE ADD COLUMN
- [confirmed] GET /api/gallery/artifacts/{artifact_id} 提供 artifact_url；GET /api/generate/job/{job_id} — backend/app/api/gallery.py:172、:86；backend/app/schemas/gallery.py:80；backend/app/api/generate.py:624
- [confirmed] 資源的 family 篩選目前只接受 sdxl — backend/app/api/resources.py:51 FamilyFilter=Literal['sdxl']
- [confirmed] GET /api/workflow-catalog/generation-forms、workflow_form.py、workflow_manifest.py — backend/app/api/workflow_catalog.py:36；Glob 找到兩個 core 檔
- [confirmed] services/style_preset_workflows.py 與 preset 的目錄結構 — Glob；backend/app/core/style_presets.py:519、:672-675
- [confirmed] 前端 Workbench 相關檔案存在 — frontend/src/components/prompt-library/{PromptWorkbench,CombinationToolbar,GenerationPanel}.tsx、promptLibraryApi.ts
- [confirmed] MCP 的 tool_catalog.py、server.py 與 tools/ 目錄存在（prompt_recipes.py 為新增檔） — Glob mcp-server/mcp_server/
- [confirmed] 計劃列為先例的測試檔與遷移 CLI 存在 — Glob：backend/tests/test_resource_generation.py、test_resource_defaults.py、test_queue_completion.py、mcp-server/tests/test_resource_generation.py、frontend/src/pages/Generate.test.tsx、backend/scripts/migrate_comma_atomic_prompts.py
