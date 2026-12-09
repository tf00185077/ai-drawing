# Plan review — round 1

- Plan: `C:\Users\user\.codex\worktrees\phase-7\ai-drawing\plans\phase-7-implementation.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.797

## Summary

目標推定：依 PHASE-7.md 與 First check 證據，讓 Windows 服務啟動只檢查核心路徑（移除 ffprobe、trainer、tokenizer、video-staging、film-work、hardlink_dirs 等啟動閘門），並讓各操作自行回報缺失資源與修復提示。計畫方向正確，任務切分也大致對應 First check 實際看到的缺口（Anima UNET 缺失、Civitai 先讀 body 才失敗、訓練前置條件回 unexpected_error、AnimeGen 上傳回 500、FILM 沒有 hint）。主要問題有三個。(1) P7-03 與 P7-04 要求的「固定 per-code 修復提示」實際到不了 Agent：Backend `lora_public.failure()` 只按群組取 hint，MCP `lora_public.status()` 與 `lora_train._backend_error()` 會把 hint 換成通用文字，計畫沒有列出這些修改點，驗證也只測 Backend。(2) P7-04 打算拒絕「non-file」的 tokenizer 輸入，可能讓目前用目錄形式（sd-scripts `configs/t5_old`）設定的訓練失效。(3) 三次計數 exit run 寫在 production binding 完成之前，是在 scratch 還是正式服務上跑並不清楚。另有路徑錯誤、P7-01 執行順序、Remove 段落缺漏與部分機制過度等小問題。

## MAJOR (3)

### F1 — P7-04 的「fixed per-code hints」與 P7-03 LoRA 的「fixed repair hin
- 問題：P7-04 的「fixed per-code hints」與 P7-03 LoRA 的「fixed repair hint」沒有點出真正要改的地方。依現有程式，這些 hint 到不了 Backend 狀態，也到不了 MCP Agent。
- 證據：backend/app/services/lora_public.py:21-31,74 的 hint 只按群組（registration/preparation/execution）取值；mcp-server/mcp_server/lora_public.py:103-107 把 job 失敗 hint 一律改成 'check the safe failure code and job state...'；mcp-server/mcp_server/tools/lora_train.py:436-437 的 admission 錯誤 hint 來自 _http_error_copy(status_code)，不讀 Backend detail.hint。計畫只寫『Admit ... into the existing closed Backend and MCP training error vocabularies. Use fixed per-code hints』，驗證只有 Backend 測試。
- 建議：明確列出修改點：Backend lora_public 增加 per-code hint 覆寫；MCP lora_public.status 與 lora_train._backend_error 對白名單 code 使用固定 per-code hint（或白名單透傳 Backend 的固定 hint）。驗收時至少一次透過 MCP 看到該 hint，或在計畫中說明 MCP 只回 code 即已足夠。

### F2 — P7-04 要求『reject unreadable or non-file Qwen, VAE and tokeniz
- 問題：P7-04 要求『reject unreadable or non-file Qwen, VAE and tokenizer inputs』。T5 tokenizer 在 sd-scripts 的預設是目錄 configs/t5_old，現行或配方設定很可能指向目錄，加上 is_file 檢查會讓原本可用的 Anima 訓練在 admission 被拒。另外 unreadable/non-file 不屬於 First check 觀察到的缺口（觀察到的只有 missing）。
- 證據：backend/app/config.py:186 註解『空值使用 sd-scripts bundled configs/t5_old』；First check 的 required_files 檢查的是 configs\t5_old\tokenizer.json（evidence.md:58），表示 tokenizer 是目錄內的檔案；現行 _validate_runtime_path 只檢查 exists()（lora_trainer.py:891）；PHASE-7.md 寫『Only open the corresponding task for a demonstrated gap』。
- 建議：tokenizer 允許目錄（或依 sd-scripts 實際接受的形式驗證）；把新增檢查限縮為 First check 證實的缺失情境，主要修正改成把三個既有 code 加入 vocabulary 並給 hint。

### F3 — 『Windows candidate verification and exit』把三次計數 run 寫成『On the
- 問題：『Windows candidate verification and exit』把三次計數 run 寫成『On the candidate ... Run three consecutive production-representative Windows runs』，下一點才是『Complete the approved production binding』。執行者可能在 scratch 或 production 切換前就計數。但 Phase 7 要求 exit 在核准後、用已註冊服務與實際服務帳號執行。
- 證據：plans/phase-7-implementation.md:181-192；PHASE-7.md『Real Windows service checks. After exact-revision approval, verify the same registered services...』與 Exit『Each run observes the three services』。
- 建議：明確排序：先在 scratch 做 candidate 煙霧測試（不計數），CTY 核准並完成 production binding 後，再在已註冊服務上跑三次計數 run、empty-inventory/hot-add demo、Civitai 傳輸與 reboot 檢查。

## MINOR (8)

### F4 — P7-01 排在最前面，但其中 scratch candidate readiness、candidate Git tr
- 問題：P7-01 排在最前面，但其中 scratch candidate readiness、candidate Git tree、匯出配方、核准前提示等步驟都依賴 P7-02 到 P7-05 完成後的 candidate commit。依序執行的 agent 可能在 candidate 還不存在時就開始做。
- 證據：plans/phase-7-implementation.md:56-81『The corrected candidate ... must both reach readiness』『include them in the candidate Git tree』。
- 建議：把 P7-01 拆成『現在可做』（docs/setup.md 記錄陣列、rehearsal manifest、incumbent 負向檢查）與『candidate 完成後』兩段，並標明依賴關係。

### F5 — 檔案路徑寫錯：fixed_video_workflows 位在 core，不在 services。
- 問題：檔案路徑寫錯：fixed_video_workflows 位在 core，不在 services。
- 證據：計畫 P7-05『backend/app/services/fixed_video_workflows.py』；實際為 backend/app/core/fixed_video_workflows.py:148。
- 建議：更正路徑。

### F6 — P7-05 的 video_staging_unavailable 例外如果繼承 ValueError，會被三個 han
- 問題：P7-05 的 video_staging_unavailable 例外如果繼承 ValueError，會被三個 handler 的 except (ValueError, ValidationError) 接成 422。計畫也沒點名三個 multipart handler，且 stage_upload 的 mkdir 在 try 外。
- 證據：generate.py:370-373、446-449、492-495；fixed_video_workflows.py:154。
- 建議：指定專用例外型別（不繼承 ValueError），列出 animegen-i2v、minimax-h3-i2v、wan22-animate 三個 handler，並涵蓋 mkdir 與 open('xb') 兩種失敗。

### F7 — Civitai 的固定 storage hint 不能用 download_error()，因為它的 hint 寫死。另
- 問題：Civitai 的固定 storage hint 不能用 download_error()，因為它的 hint 寫死。另外 probe 檔建立在 ComfyUI 會掃描的 ModelPublication 類別目錄中，如果程序中途崩潰，殘留的 probe 名稱可能被當成模型列出，或累積下來。
- 證據：civitai_download_policy.py:10-11 hint 固定；Backend hardlink 目錄為 Publication\checkpoints 等（evidence.md:60）。
- 建議：直接建構帶固定 hint 的 CivitaiProviderError；probe 用非模型副檔名或隱藏前綴，並說明殘留時的處理方式（不刪除非自己建立的檔案）。

### F8 — LoRA 端沒有網路傳輸成本（證據顯示只複製 184 bytes），staging 也已在 finally 清除。為它建
- 問題：LoRA 端沒有網路傳輸成本（證據顯示只複製 184 bytes），staging 也已在 finally 清除。為它建立共用的 publication_storage 模組和 probe 屬於多餘機制；在 os.link 的 OSError 加上固定 hint 就能達到相同修復效果。
- 證據：lora_delivery.py:222-233 會清除 staging；evidence.md『Trained LoRA publication』列；PHASE-7.md『add a bounded destination check only in the affected operation』。
- 建議：Civitai 的 probe 內嵌在 civitai_safe_download；LoRA 只改錯誤分類與 hint，不新增模組，省下一個檔案和一層抽象。

### F9 — Phase rules 要求每個 phase 寫明 Remove，PHASE-7.md 也有 Remove 段（移除重複
- 問題：Phase rules 要求每個 phase 寫明 Remove，PHASE-7.md 也有 Remove 段（移除重複 preflight 與被取代的測試）。計畫沒有任何 Remove 步驟，也沒說明哪些項目經確認不需要移除。
- 證據：ROADMAP.md:26『Remove names the code, tools or docs the phase deletes』；PHASE-7.md『Remove duplicate preflight checks ... Remove superseded tests』。
- 建議：加一小段 Remove：列出 manifest 移除的項目（機器本地），並說明是否有重複 preflight 或測試要刪除；沒有的話明確寫『無』。

### F10 — 啟動閘門移除了 base Python310 python.exe，但 P7-04 只驗證 venv python.ex
- 問題：啟動閘門移除了 base Python310 python.exe，但 P7-04 只驗證 venv python.exe 是否存在。base interpreter 遺失時，venv python 仍存在卻無法執行，job 會被接受，之後以 kohya_failed 失敗。另外計畫說『same absolute or PATH resolution as launch』與實際 launch 的解析方式不符。
- 證據：evidence.md:58 required_files 含 Python310\python.exe；lora_trainer.py:1152-1154 用 Path.resolve()，不是 PATH。
- 建議：說明是否接受這個殘餘風險，或以既有 capability probe 失敗作為 trainer_python_missing 的判斷依據；同時修正解析方式的描述。

### F11 — P7-02 改變了生成失敗 hint，但沒列出要更新哪份文件。計畫寫『raw anima submission』，Fir
- 問題：P7-02 改變了生成失敗 hint，但沒列出要更新哪份文件。計畫寫『raw anima submission』，First check 用的卻是 template 模式；class_type 回退讀的是 job.params['workflow']，template job 的圖在 workflow_json。P7-01 的 MCP rebind 寫成條件式，但 P7-04 一定會改 MCP vocabulary。
- 證據：AGENTS.md『When behavior changes, update the matching topic doc』；queue.py:1171、1191；計畫:78『if its MCP training vocabulary changes』。
- 建議：補上文件更新項目；regression 用 template=anima 路徑，或說明兩者都經過同一個 handler；把 MCP rebind 改成必做。

## Questions for the user

- 正式環境的 LORA_ANIMA_T5_TOKENIZER_PATH（或配方的 model.anima.t5_tokenizer_path）目前設定的是目錄（configs/t5_old）還是 tokenizer.json 檔案？
- 訓練與 LoRA 發佈的修復提示是否必須經 MCP 呈現給 Agent（需要改 MCP 投影），還是 Backend 直接 API 回報即可？

## Verified claims

- [confirmed] project rules: AGENTS.md（含 What tests to keep） — 已讀 AGENTS.md：每個修正行為或新規則一個測試；不為 schema/docs/parity 加測試；行為改變要更新 topic doc
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules — ROADMAP.md:24-29，Remove/First check/Exit 3 次連續真實執行、零手動修正
- [confirmed] project rules: docs/roadmap/PHASE-7.md — 已讀全文，包含 Remove 段、Implementation sequence、Verification/Exit/Demo
- [confirmed] project rules: docs/CURRENT.md — Phase 7 started；legacy binding；Phase 6.5 pending
- [confirmed] project rules: docs/decisions/verification.md — Full suites run once on final candidate；Windows failure 比對；分層回報
- [confirmed] project rules: docs/tasks/p7-00-windows-first-check/evidence.md — 儲存陣列 before/after 表、12 個 operation probes、offline baseline c4ef4f5
- [confirmed] project rules: plans/PHASE-7.req.md（owner 原話） — 已讀；未另讀 PHASE-6.5.md 與 OPERATING-POLICY.md 全文，僅依 AGENTS 摘要
- [confirmed] backend/tests/test_queue_failure.py、test_durable_download_jobs.py、test_lora_delivery.py 存在 — Glob 命中三個檔案
- [confirmed] queue.py 有既有 ComfyUIError handler，wait_for_job 會顯示 failure_hint — queue.py:1186-1206 呼叫 _record_failure(job,e,structured)，沒有 hint；_record_failure 支援 failure_hint（queue.py:395,469）；generate.py:672-673 傳出；mcp wait_for_job.py:56 讀取 failure_hint
- [incorrect] ComfyUIError handler 只有一個 — queue.py:801 的 _fail_saved_workflow_submit 是第二個 handler；structure_node_errors 用 job.params.get('workflow')，template job 的完整圖存在 workflow_json（queue.py:1171）
- [incorrect] backend/app/services/fixed_video_workflows.py — 實際位置是 backend/app/core/fixed_video_workflows.py:148 stage_upload
- [not_found] backend/app/services/publication_storage.py（新檔） — Glob 沒有結果，屬於計畫新增的檔案
- [confirmed] civitai_safe_download.safe_download 在 preflight 後 mkdir，再呼叫 transport.get — civitai_safe_download.py:368-381；os.link 在 :319
- [confirmed] Civitai 失敗可帶自訂 hint 到 durable job — civitai_resource_acquire.py:633 從 diagnostics 取 code/message/hint；但 download_error() 的 hint 是寫死的（civitai_download_policy.py:10-11）
- [confirmed] lora_delivery.publish_final 先 copy 再 link，並以 lora_registration_failed 失敗 — lora_delivery.py:222-233；lora_trainer.py:1480-1481 把 OSError 映射成 lora_registration_failed
- [confirmed] 只有 Civitai 與 LoRA 兩處 hard-link 發佈 — Grep os.link( 只命中 civitai_safe_download.py:319 與 lora_delivery.py:228
- [confirmed] anima_qwen3_missing / anima_vae_missing / anima_t5_tokenizer_path_missing 已由 resolver 拋出，但不在 closed vocabulary — lora_trainer.py:924-942 拋出；lora_public.py:9-19 _GROUPS 沒有這些 code，failure() 回退成 unexpected_error（:71）；MCP 端 Grep 也沒有
- [incorrect] LoRA 失敗 hint 可以按 code 固定 — backend lora_public.py:21-31 _HINTS 以群組為鍵；mcp lora_public.py:103-107 改寫成通用 hint；mcp tools/lora_train.py:436-437 admission 錯誤 hint 來自 _http_error_copy(status)
- [incorrect] SD_SCRIPTS_PYTHON 在 launch 時用『absolute 或 PATH』解析 — select_accelerate_launcher 用 Path(configured).expanduser().resolve()（lora_trainer.py:1152-1154），不是 PATH；只有 inspect_trainer_capability 以 subprocess 傳原值（:1276）
- [confirmed] AnimeGen 等 multipart handler 會清理 staged 並把 ValueError 對應成 422 — generate.py:344-381、384-457、460-499 三個 handler；stage_upload 的 mkdir 在 try 外（fixed_video_workflows.py:154）
- [confirmed] FILM 失敗經 _run_recording_stage 成為 recording_failed/film_interpolation — queue.py:1302-1313、177-183；film_postprocess.py:77-78 work_root.mkdir/mkdtemp
- [confirmed] docs/setup.md、docs/civitai.md、docs/lora-training.md、p6-09 evidence 存在 — Glob 命中
- [confirmed] 啟動閘門只在 scripts/windows-release 的 launcher，manifest 是機器本地檔 — Grep required_files 只命中 scripts/windows-release/service_runtime.py、release_trial.py 與 docs

_No BLOCKER, but the reviewer did not approve._
