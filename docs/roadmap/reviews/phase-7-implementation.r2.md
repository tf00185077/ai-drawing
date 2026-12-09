# Plan review — round 2

- Plan: `C:\Users\user\.codex\worktrees\phase-7\ai-drawing\plans\phase-7-implementation.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $1.038

## Summary

第 2 輪審查：上一輪 11 項 finding 都已處理。P7-01 拆成兩段：可先做的部分，以及 P7-02 到 P7-05 完成後才做的 rehearsal 與審查。計數的 exit run 明確排在 exact-revision 核准與已註冊服務驗證之後。LoRA 與 tokenizer 修復提示的 Backend 與 MCP 修改點已列出（lora_public 的 Backend/MCP 兩側，以及 tools/lora_train._backend_error）。tokenizer 保留目錄形式，First check 也證實 production 設定指向 configs/t5_old。publication_storage 模組已刪除。Remove 段、路徑、專用例外型別、Civitai 固定 hint 與非模型副檔名的 probe、文件更新項目也都補上了。對照程式碼後：CivitaiProviderError 可以自帶 hint，failed() 會經 to_dict() 寫進 diagnostics；MCP wait_for_job 的 training 分支讀 error_details.hint，所以修好 MCP lora_public.status 後 hint 就能到 Agent。剩下都是 MINOR：Backend 端沒明說要把新 code 加進 _GROUPS 的封閉詞彙；LoRA 測試寫「probe link」，實作卻沒有 probe；--version 檢查和既有 capability probe 重複；計數 run 跑在暫時的 fixture binding 上，不是最終 production binding。這些都不妨礙執行。

## MINOR (4)

### F12 — Backend 端沒明說要把新 code 納入封閉詞彙
- 位置：P7-04 第三項
- 問題：計畫只寫在 backend lora_public.py「Add fixed per-code hint overrides」，沒說要把 trainer_python_unavailable、三個 anima_* code 和 lora_publication_unavailable 加進 _GROUPS。failure() 先用 _CLASSIFICATION 判斷 code，不在其中就回退成 unexpected_error。只加 hint 的話，code 和 hint 仍會被吞掉。另外 lora_publication_unavailable 歸哪個群組（registration？）也沒寫。
- 證據：backend/app/services/lora_public.py:71「code = code if ... in _CLASSIFICATION else fallback」；計畫:165-168。
- 建議：明寫把這 5 個 code 加進 _GROUPS 的指定群組（例如 anima_* 與 trainer_python_unavailable 歸 preparation，lora_publication_unavailable 歸 registration），再加 per-code hint 覆寫。

### F13 — LoRA 測試提到 probe，但實作沒有 probe
- 位置：P7-03 第二項
- 問題：測試寫「Reject the probe link」，但 P7-03 的 LoRA 實作步驟只是重新分類 publish_final 中目的地準備與實際 link 的失敗，沒有任何 probe。執行者可能為了配合測試另外加 probe，重新引入上一輪 F8 刪掉的機制。
- 證據：計畫:126-130 對照 :141-147。
- 建議：改成「Reject the actual final hard link」，並斷言 code 是 lora_publication_unavailable。

### F14 — --version 檢查和既有 capability probe 重複
- 位置：P7-04 第二項
- 問題：admission 時 inspect_trainer_capability 已經用 configured python 跑一次有界子程序，失敗時捕捉 OSError 或非零 exit code。再加一次 --version 子程序是重複的機制，admission 也會多一次 process 啟動。
- 證據：lora_trainer.py:1268-1309；計畫:158「A bounded --version check distinguishes...」。
- 建議：改成從既有 probe 的失敗型態判斷（OSError 或非零 exit code 歸為 trainer_python_unavailable），省掉第二次子程序；如果一定要分開，就說明理由。

### F15 — 計數 run 跑在暫時的 fixture binding 上
- 位置：Windows candidate verification and exit 第二至四項
- 問題：三次計數 run 在已註冊服務上使用「temporary fixture bindings」，替換 model roots、SQLite、Gallery 等路徑，跑完再還原到最終 production binding。所以計數 run 驗證的 binding 和最終上線的不同；每次切換也都要重跑受保護 manifest 的 hash、ACL 與原子替換程序，增加操作風險和「manual fix」的認定空間。PHASE-7 的 fixture 段允許 fixture roots，但沒明說可以替換 SQLite 和 Gallery。
- 證據：計畫:205-212；PHASE-7.md Exit「Each run observes the three services」、Real Windows service checks「intended paths on E:」。
- 建議：說明一次 fixture binding 涵蓋三次 run（只重啟子程序，不重複切換 manifest），並請 CTY 確認計數 run 使用 scratch SQLite 和 Gallery 符合 exit 定義。

## Prior findings

- F1: resolved — 已列出 backend lora_public、MCP lora_public.status、tools/lora_train._backend_error，並在 scratch MCP 上各驗證一次；Backend 詞彙的細節見 F12
- F2: resolved — 改為保留兩種 tokenizer 形式，並註明 production 指向 configs/t5_old 目錄
- F3: resolved — 明寫先在 scratch rehearsal，核准後先在已註冊服務驗證，才開始計數
- F4: resolved — P7-01 註明 rehearsal 與審查排在 P7-02 到 P7-05 之後
- F5: resolved — 路徑改為 backend/app/core/fixed_video_workflows.py
- F6: resolved — 改用不繼承 ValueError 的專用例外，列出三個 handler，涵蓋 mkdir 與 exclusive open
- F7: resolved — 直接建構 CivitaiProviderError 並帶固定 hint；probe 用非模型副檔名，只清理自己建立的名稱
- F8: resolved — 已移除 publication_storage 模組，LoRA 只重新分類錯誤；測試用詞殘留見 F13
- F9: resolved — 新增 Remove 段，並說明沒有要移除的重複 preflight 或測試
- F10: resolved — 採用 resolve 路徑並加有界執行檢查，涵蓋 base Python 遺失的情況；重複機制見 F14
- F11: resolved — regression 改用 template 模式、使用 workflow_json，文件更新 docs/mcp.md，MCP rebind 改為必做

## Questions for the user

- 三次計數 exit run 是否可以在已註冊服務上使用暫時的 fixture binding（scratch SQLite、Gallery 與 fixture model roots），之後再還原 production binding？還是要求在最終 production binding 和正式資料庫上執行？

## Verified claims

- [confirmed] project rules: AGENTS.md（含 What tests to keep） — 每個修正行為或新規則一個測試；不為 schema/docs/parity 加測試；行為改變要更新 topic doc
- [confirmed] project rules: docs/roadmap/PHASE-7.md — 已重讀 Remove、Implementation sequence、Fixed fixture、Verification/Exit/Demo
- [confirmed] project rules: docs/tasks/p7-00-windows-first-check/evidence.md — 已重讀：Backend required_files 7→2、writable_dirs 移除 2 項、hardlink_dirs 8→[]（:58-60）；LORA_ANIMA_T5_TOKENIZER_PATH 指向 configs/t5_old 目錄（:69-71）
- [confirmed] project rules: plans/phase-7-implementation.req.md — 列出的規則文件與上一輪相同；CURRENT、ROADMAP phase rules、verification.md 沿用上一輪的閱讀結果
- [confirmed] Remove 段：5 個 Backend 檔案閘門、2 個 video 目錄 canary、8 個 hard-link canary — evidence.md:58-60 數量相符
- [confirmed] backend lora_public.failure() 以 _CLASSIFICATION 判斷 code，不在其中的 code 一律回退成 unexpected_error — backend/app/services/lora_public.py:9-20,71；_HINTS 以群組為鍵（:21-31）
- [confirmed] MCP lora_public.status 以通用 hint 覆寫；ERROR_CODES 沒有 anima_* 與新 code — mcp-server/mcp_server/lora_public.py:15,98-110
- [confirmed] tools/lora_train._backend_error 的 hint 來自 _http_error_copy，code 由 ERROR_CODES 白名單過濾 — mcp-server/mcp_server/tools/lora_train.py:365-366,418-443
- [confirmed] wait_for_job 的 training 分支會顯示 error_details.hint — mcp-server/mcp_server/tools/wait_for_job.py:49-52
- [confirmed] select_accelerate_launcher 使用 expanduser().resolve() — lora_trainer.py:1152-1154
- [confirmed] 既有 capability probe 會在子程序中執行 configured python，失敗時回退 — lora_trainer.py:1268-1309，捕捉 OSError/ValueError
- [confirmed] Anima 三個 resolver code 已存在 — lora_trainer.py:926,933,939
- [confirmed] LoRA 發佈的 OSError 以 getattr(exc,'code','lora_registration_failed') 映射，讓自訂 code 能傳出 — lora_trainer.py:1481,1906
- [confirmed] CivitaiProviderError 可帶自訂 hint，failed() 會把它寫進 diagnostics — civitai_provider.py:48-54；civitai_safe_download.py:219-234；download_error 的 hint 寫死（civitai_download_policy.py:10-11），所以計畫改為直接建構例外
- [confirmed] safe_download 在 preflight 後 mkdir，之後才呼叫 transport.get；發佈用 os.link — civitai_safe_download.py:368-381,319
- [confirmed] backend/app/core/fixed_video_workflows.py 以及三個 multipart handler（animegen-i2v、minimax-h3-i2v、wan22-animate） — generate.py:344,384,460；except (ValueError, ValidationError) 位於 :370,446,492
- [confirmed] film_postprocess.interpolate_video_exact 的 work_root 準備 — film_postprocess.py:70,77-78；queue.py:1295-1311 經 _run_recording_stage 呼叫
- [confirmed] queue.py 的 ComfyUIError handler 以 job.params['workflow'] 結構化 — queue.py:1186-1194；另有 _fail_saved_workflow_submit（:797-805），屬 saved-workflow 路徑，不在 First check 證實的範圍
