# Plan review — round 5

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-6.md`
- Verdict: **APPROVE**  ·  Confidence: **8/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.531

## Summary

第 5 輪是業主要求的重新獨立審查。我重新讀了需求檔、AGENTS.md、CURRENT、ROADMAP 的 Phase rules 和 Phase 6 條目、PHASE-5 的 Exit and demo，以及 verification.md，再拿 PHASE-6.md 逐項比對。結論：沒有 BLOCKER，沒有 MAJOR，也沒有需要列出的 MINOR，可以照計劃執行。需求涵蓋：需求檔（plans/PHASE-6.req.md:13-23）要求的項目都有對應。正式 recipe 存成 Git 追蹤的 JSON（PHASE-6.md:76-89）；Workbench 與 agent 共用同一個 recipe（:192-241、:276-282）；保留 combination 與 preset 的片段權重、compose 行為和逐位元組重播（:33-38、:160-171）；遷移後淘汰重複路徑，UI 只改 Workbench 生成流程（:286-296）。專案規則：ROADMAP.md:22 要求每個 phase 寫出 Role、Depends on、Scope、Remove、Unknowns、First check、Exit、Demo，計劃都有。First check（:42-70）是在寫 task spec 之前手動完成「一個 preset 加一個 combination → recipe → 實際出圖」，和 ROADMAP.md:187 一致。Exit（:329-343）要求在 Windows RTX 4070 Ti 上連續 3 次真實執行、零手動修正，agent 那段只用 MCP，和 ROADMAP.md:23-24、:188 以及 PHASE-5 的退出標準一致。測試策略是每個業務規則一個測試，不為遷移加測試，遷移檢查放進 cutover 證據（:297-327），符合 AGENTS.md 的 What tests to keep。前置條件：計劃第 20-21 行寫明依賴 Phase 5 exit 及其已安裝的 trained LoRA；CURRENT.md:14-15 顯示目前進行中的是 Phase 4.5，所以這份計劃只能在 Phase 5 正式結案後才開始 First check，計劃本身並沒有違反這個順序。仍待回答的問題：template 描述涵蓋範圍和舊資料轉換保真度這兩項未知，計劃本來就列為要靠 Windows First check 回答（:36-37、:65-70），task spec 必須依結果調整。

## Verified claims

- [confirmed] project rules: AGENTS.md（含 What tests to keep、Verification） — AGENTS.md 已讀；計劃 :297-327 的測試範圍符合「一個業務規則一個測試，不為 migration 加測試」
- [confirmed] project rules: docs/CURRENT.md — CURRENT.md:14-15 顯示目前進行中的是 Phase 4.5，Phase 5 排在它之後；計劃 :20-21 寫明依賴 Phase 5 exit
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules 與 #phase-6 — ROADMAP.md:20-25（各欄位、退出次數、Windows 驗證方式）與 :178-189（Phase 6 的 First check、Exit、Demo）；計劃的 First check :42-70 與 Exit :329-343 都對得上
- [confirmed] project rules: docs/roadmap/PHASE-5.md#exit-and-demo — PHASE-5.md:238-256；Phase 6 的 Exit 沿用同樣的「連續 3 次、零手動修正、分開記錄各層證據」標準
- [confirmed] project rules: docs/decisions/verification.md — verification.md:11-14；計劃 :317-320、:341-342 要求 Windows 套件與 main 比較，並分開記錄各層驗證
- [confirmed] validate_combination_id、scan_combinations、PromptLibraryStore.locked、replace_json、sha256_bytes 存在 — prompt_library_models.py:17；prompt_library_store.py:56、:127、:147、:155
- [confirmed] CommaAtomicMigrationControl.locked 存在 — prompt_library_migration_control.py:40、:151
- [confirmed] trigger_generate、resolve_selection、_selected_graph、queue.submit、_record_terminal_result、recording.save、get_sampling_params_from_workflow、DefaultPromptTemplateProvider 存在 — api/generate.py:135；services/resource_generation.py:104、:193；core/queue.py:517、:1644；core/recording.py:69；core/workflow.py:16；core/prompt_templates.py:68
- [confirmed] resources 的 family filter 目前只接受 sdxl — backend/app/api/resources.py:51 FamilyFilter=Annotated[Literal['sdxl'],...]
- [confirmed] 新欄位 prompt_recipe_source_json 和 can_save_as_recipe 目前不存在（屬計劃新增） — 在 backend 以 Grep 搜尋，沒有符合結果
- [confirmed] 計劃引用的前端、MCP、測試先例、style_presets 檔案存在 — Glob：PromptWorkbench.tsx、CombinationToolbar.tsx、GenerationPanel.tsx、promptLibraryApi.ts、Generate.test.tsx、mcp_server/tool_catalog.py、server.py、tools/、test_resource_defaults.py、test_queue_completion.py、mcp-server/tests/test_resource_generation.py、migrate_comma_atomic_prompts.py、style_preset_workflows.py、prompt_library_writes.py、workflow_form.py、workflow_manifest.py、workflow_catalog.py、style_presets/README.md、style_presets/human/*.md
