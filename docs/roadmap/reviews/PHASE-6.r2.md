# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.575

## Summary

第 2 輪複審：上一輪 10 項發現都已處理或有合理反駁。(F1) 需求檔已記錄 owner 選擇「改用 SQLite」，計劃也寫明 Git 外的備份方式與需更新的文件。(F2) 改為仿照 migrate_comma_atomic_prompts.py 的本機 CLI（dry-run／apply --plan-hash），用 SQLite Backup API 寫到副本，以 DATABASE_URL 切換，回滾時還原原本的 URL。(F3) 定義了鎖序：先取檔案鎖、再開短 SQLite 交易，SQLite 交易中不得取檔案鎖；entry 先發佈、draft 再對帳，並以 guard_ordinary_operation 做檢查。(F4) seed 限制在 0..2**63-1，超出時回 recipe_invalid_seed，並測試兩個邊界值。(F5) 改在同一個 recording.save 交易寫入；recording.py:146-167 確實是單一 commit，可行。(F6) 依 _selected_graph 規則投射 LoRA 限制。(F7) 另開 /from-artifact，並沿用 validate_combination_id。(F8) 明確保留 MCP 工具與 Discord 呼叫。(F9) AGENTS.md:67 明文「Do not add tests for ... migrations」，反駁成立。(F10) 改名為 prompt_recipe_source_json，並明說不得重用 GeneratedImage.recipe_*。新增的關鍵引用經查證都存在。剩下只有三個 MINOR 的模糊處：SQLite 下的 ETag 怎麼產生、「Prompt Library lock」指的是兩把鎖中的哪一把、DATABASE_URL 永久切換到副本後對運維的影響。這些可以在 task spec 階段補上，不阻擋執行。

## MINOR (3)

### N1 — SQLite 下 combination 的 ETag 產生方式未定義
- 位置：§2 第 6 項「Combination archive/restore and save use one SQLite revision update with existing conditional revision and ETag behavior」
- 問題：現有的 ETag 是 JSON 檔案原始位元組的 sha256，寫入時用 expected_etag 與 actual_etag 比對。combination 搬進 SQLite 後，ETag 要怎麼產生計劃沒有說，例如對正規化 JSON 序列化取 hash，或由 revision 衍生。若前後不一致，現有前端與 MCP 的 prompt_write 會遇到假的 external_change 衝突，或漏掉真正的衝突。
- 證據：backend/app/core/prompt_library_store.py:56 sha256_bytes、:42 StoredDocument.etag；backend/app/core/prompt_library_writes.py:47-58 比對 expected_etag／actual_etag。
- 建議：在 task spec 規定 recipe-backed combination 的 ETag 計算方式，例如用與 replace_json 相同的序列化結果取 sha256，讓遷移前後同一份內容得到相同的 ETag。另外加一個以舊 ETag 寫入的業務測試。

### N2 — 「Prompt Library lock」指的是哪一把鎖不明確
- 位置：§2 第 5 項「The local CLI acquires the Prompt Library lock」與第 6 項「acquire the Prompt Library file lock first」
- 問題：repo 裡有兩把不同的鎖。一把是 PromptLibraryStore.locked()，路徑是 root/.lock，一般寫入使用。另一把是 CommaAtomicMigrationControl 的鎖，放在 temp 目錄，需要 privilege。遷移 CLI 若只拿其中一把，可能與一般寫入或 comma-atomic 遷移產生競爭。
- 證據：backend/app/core/prompt_library_store.py:146-153 FileLock(self.root / '.lock')；backend/app/core/prompt_library_migration_control.py:47-51、:150-168 位於 tempdir 的 lock_path；prompt_library_writes.py:116,156,208 一般寫入使用 store.locked()。
- 建議：明確規定遷移 CLI 要依什麼順序取得哪些鎖（例如先取 migration control lock，再取 store lock），並寫明一般跨儲存操作使用 PromptLibraryStore.locked()。

### N3 — 以 DATABASE_URL 切換到副本後的長期運維影響
- 位置：§2 第 5 項「applies in one transaction to the backup copy ... Bind the candidate via DATABASE_URL」
- 問題：遷移會寫進副本 DB，再把 DATABASE_URL 永久指向它。正式 DB 因此不再是預設的 backend/auto_draw.db。依賴預設路徑的備份、啟動腳本或文件都可能指到舊 DB，造成新 recipe 沒有被備份。
- 證據：backend/app/config.py:70 database_url 預設為 backend/auto_draw.db；:238 _resolve_sqlite_url；backend/app/db/database.py:14。
- 建議：在 cutover 步驟寫明：切換後要把副本放回預設路徑，或同步更新 .env、docs/setup.md 的備份指示，以及所有引用預設 DB 路徑的地方。

## Prior findings

- F1: resolved — 需求檔記錄 owner 選擇 SQLite；計劃 §2 寫明 Git 外的備份方式，以及要在 docs/setup.md、prompt-dashboard.md 說明。
- F2: resolved — 改用本機 CLI（dry-run／apply --plan-hash）與 SQLite Backup API 寫入副本，停寫方式為 drain、stop 或 closed app，回滾為還原原本的 DATABASE_URL。剩下的運維細節見 N3。
- F3: resolved — 定義了鎖序（先檔案鎖、再 SQLite 交易，反向禁止）、entry 先發佈再對帳 draft、中斷後恢復的方式與 comma-atomic guard。鎖的指稱見 N2。
- F4: resolved — 0..9223372036854775807 的十進位字串驗證、recipe_invalid_seed，並測試 2**63-1 與 2**63。
- F5: resolved — 改在同一個 recording.save 交易寫入 prompt_recipe_source_json，寫入失敗即 recording_failed。
- F6: resolved — §4 依 _selected_graph 規則投射 LoRA 限制，選擇改變時標示並要求明確修正。
- F7: resolved — 另開 POST /api/recipes/from-artifact；generate 使用封閉的 union；統一使用 validate_combination_id 與 recipe_id_conflict。
- F8: resolved — Remove 步驟逐一列出要保留的 MCP 工具、Discord 驗證，以及 tool_catalog.py／server.py／docs/mcp.md 的對齊。
- F9: argued_away — AGENTS.md:67 明文禁止遷移測試，反駁成立。改在 cutover 檢查中於隔離副本驗證。
- F10: resolved — 改名為 prompt_recipe_source_json，並明說 GeneratedImage.recipe_* 保持獨立。

## Verified claims

- [confirmed] backend/scripts/migrate_comma_atomic_prompts.py 可作為本機 CLI 的先例 — Glob backend/scripts/migrate_comma_atomic_prompts.py
- [confirmed] validate_combination_id 提供 ID 驗證與 NFC 正規化 — backend/app/core/prompt_library_models.py:17
- [confirmed] CommaAtomicMigrationControl.guard_ordinary_operation 存在 — backend/app/core/prompt_library_migration_control.py:125-134
- [confirmed] prompt_library_writes 有 save_entry／move_entry — backend/app/core/prompt_library_writes.py:143, 195
- [confirmed] core/prompt_templates.py::DefaultPromptTemplateProvider 存在 — backend/app/core/prompt_templates.py:68
- [confirmed] core/recording.py::save 在單一交易寫入 GeneratedImage 與 GeneratedArtifact — backend/app/core/recording.py:146-167（flush 後 add artifact，單一 commit，失敗時 rollback）
- [confirmed] core/workflow.py::get_sampling_params_from_workflow 會取出 seed／sampler 等參數 — backend/app/core/workflow.py:16-21（KSampler 的 seed、steps、cfg、sampler_name、scheduler、denoise）
- [confirmed] services/resource_generation.py::_selected_graph 是 LoRA 相容規則的來源 — backend/app/services/resource_generation.py:104-132
- [confirmed] AGENTS 測試政策禁止新增遷移測試（F9 反駁） — AGENTS.md:67「Do not add tests for schemas, documentation, migrations, cross-layer parity or test harnesses.」
- [confirmed] DATABASE_URL 可切換綁定的 DB — backend/app/config.py:70, 238；backend/app/db/database.py:14
- [confirmed] owner 選擇 SQLite 為正式儲存 — plans/PHASE-6.req.md:11-12
- [confirmed] 既有的 combination ETag／revision 條件寫入行為 — backend/app/core/prompt_library_writes.py:47-58；prompt_library_store.py:42, 56
