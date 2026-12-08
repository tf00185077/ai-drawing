# Plan review — round 1

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-5.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.087

## Summary

計畫的目標是 Roadmap Phase 5：在 Windows RTX 4070 Ti 本機訓練一個具名 LoRA，由 Backend 收錄為 resource record，再由 agent 經 MCP 以名稱查到資源 ID 並生成圖片，整條鏈要連續成功 3 次且不做任何人工修正。範圍、相依關係和 owner 的兩項指示（Windows 本機、MCP 依使用者意圖開放）都有涵蓋。我比對了 repo，計畫引用的檔案、函式和 MCP 工具名稱都確實存在。主要風險在第 2 節「收錄資源」寫得太抽象，與現有程式有幾處實際衝突：(1) `ResourceMetadata.origin`、`ResourceRecord.metadata_origin` 都是封閉的 Literal，而且 `ResourceRecord` 設了 extra='forbid'，計畫沒有寫要擴充這些型別，也沒有寫訓練 job ID 要放在公開投影的哪個欄位；(2) `LoraTrainingJob.registration_status` 現在的意思是「檔案已發佈」，發佈失敗時 job 會直接變成 failed，計畫新增的「registration outcome / 收錄 pending 或 failed」沒有說用哪個欄位、job 何時進入終態，agent 用 `wait_for_job` 等到終態時可能還拿不到 resource_id；(3) 計畫說啟動時要接續處理已發佈的結果，但現在 trainer 啟動時完全沒有 reconcile 機制，殘留的 running 列還會擋住同一個 dataset 再次訓練。這些都改得了，不需要換方向，所以判定 REVISE。另外 Phase 4.5 的狀態目前還是「Implementation and exit runs are pending」，計畫要等它完成才能開始執行。

## MAJOR (3)

### F1 — 第 2.2 節說要存「local-training provider/origin」，並讓「public project
- 問題：第 2.2 節說要存「local-training provider/origin」，並讓「public projection exposes the job ID」，但沒有寫出必要的 schema 變更。現有型別是封閉的：寫入新的 origin 時，`normalize_metadata` 會丟出 ValidationError；如果改成沿用 `civitai_provider`，資料來源就錯了。而且 `ResourceRecord` 沒有可以放 job ID 的欄位。另外 `project_resource` 會對所有非 Civitai 的列永久加上三個 `missing_provider_identity` 診斷，MCP `resource_records` 的 docstring 也還在叫 agent 把 source_url 傳給 civitai_resource_acquire，agent 看到訓練出來的 LoRA 會被誤導。
- 證據：schemas/resources.py:35 `origin: Literal['civitai_provider','legacy_notes','phase4_profile']`；:85 `ResourceRecord(TypedMetadata)` extra='forbid'；:108 metadata_origin Literal；resource_records.py:264-269 對 model_id/version_id/civitai_file_id 為 None 時加 missing_provider_identity；mcp tools/resource_records.py:31-32
- 建議：在第 2.2 節明確列出：擴充 `ResourceMetadata.origin` 與 `ResourceRecord.metadata_origin` 的 Literal（例如 'local_training'）；在 `ResourceRecord` 新增一個 nullable 欄位（例如 `training_job_id`），並同步更新 MCP 的回應和文件；決定 local-training 列在 `project_resource` 中是否跳過 provider identity 診斷；更新 resource_records 的 docstring。每項都要附一個 focused test。

### F2 — 資源收錄結果與 job 終態的關係沒有定義。現有 `registration_status` 的意思是「檔案已發佈」，發
- 問題：資源收錄結果與 job 終態的關係沒有定義。現有 `registration_status` 的意思是「檔案已發佈」，發佈失敗時 job 會變成 status=failed、stage=registration_failed。計畫要「Keep successful training and pending/failed resource admission distinguishable」並對外提供「registration outcome」，卻沒有說：用新欄位還是沿用 `registration_status`；收錄失敗時 job 是 completed 還是 failed；收錄要在 status 變成 completed 之前還是之後完成。如果 job 先變成 completed、收錄還在 pending，agent 用 `wait_for_job` 等到終態時就拿不到 resource_id。Exit 條件又禁止重試，這個時序缺口會直接讓連續 3 次的計數失敗。
- 證據：lora_trainer.py:1461-1465（registration_status='registered' 表示已發佈）、:1745-1749（發佈失敗時 job 標為 failed）、:1751-1760（completed 寫入）；PHASE-5.md 第 2.3、2.4 節
- 建議：明確規定：新增獨立欄位（例如 `resource_admission_status`，加上 `resource_id`）；收錄在同一個 worker 路徑、而且在 status=completed 之前完成，或者在 completed 時保證 resource_id 已經寫入；收錄失敗對應哪個 status、stage 和 error_code；同步更新 `_STATUS_SUCCESS_FIELDS`（mcp lora_train.py:96）和 `wait_for_job` 的終態判定。

### F3 — 計畫寫「The trainer worker can resume an owned, published result
- 問題：計畫寫「The trainer worker can resume an owned, published result on startup once per eligible job」，但現在完全沒有 trainer 啟動 reconcile 機制，這是一個全新的機制，卻沒有定義哪些 job 算 eligible（例如 status=failed 且 stage=registration_failed？還是 stage=registering 但 status 還是 running？）。另外，Backend 在訓練中途重啟時，殘留的 queued/running 列不會被處理，`duplicate_folder` 檢查會擋住同一個 dataset 再次訓練，而 Exit 要用同一個 dataset 跑 3 次，就得靠人工修正。
- 證據：main.py:42-54 lifespan 只呼叫 `lora_trainer.ensure_worker()`；lora_trainer.py:460-462 查到 queued/running 列就丟 duplicate_folder；grep 'interrupted|reconcile' 在 lora_trainer.py 只找到 smoke reconcile（:2155）
- 建議：列出啟動 reconcile 的具體規則：哪些 status/stage 組合會接續收錄、哪些會標為 interrupted 並釋放 dataset；在 lifespan 的什麼時點執行（例如在 ensure_worker 之前）；每條規則各寫一個測試。如果判斷這不屬於 Phase 5 範圍，就把這句話刪掉，改成明確延後。

## MINOR (3)

### F4 — Windows 取消流程被寫成條件式修正（「If the live case leaves a child」），但 tr
- 問題：Windows 取消流程被寫成條件式修正（「If the live case leaves a child」），但 trainer 是經 `accelerate launch` 啟動的，`Popen.terminate()` 在 Windows 上只會結束父行程，子行程幾乎一定會留下來。worker 看到父行程結束後會標記 cancelled 並釋放 dataset lock 和 `_running`，下一個排隊的 job 可能在 GPU 還被占用時就開始，造成 OOM。
- 證據：lora_trainer.py:1143-1170（accelerate launcher）、:2256 terminate()、:1703-1714 標記 cancelled、:1795-1799 釋放 dataset lock
- 建議：直接把 process-tree 清理（例如 CREATE_NEW_PROCESS_GROUP 加 job object 或 taskkill /T，只限該 job 的 PID 樹）列為預期工作，並在「同一 GPU 上不得啟動下一個 job」的條件下驗證。

### F5 — 第 3.2 節的生成需要一個 checkpoint_id 對應到 trainer 實際用的 base 檔，但第 1 節 
- 問題：第 3.2 節的生成需要一個 checkpoint_id 對應到 trainer 實際用的 base 檔，但第 1 節 first check 沒有要求確認這個 base 檔已有 resource record（status 為 installed/available，路徑落在 comfyui_checkpoints_dir 之下）。LoRA 的 base label 從哪裡取（例如 base checkpoint 記錄的 base_model）也沒寫清楚。另外，收錄寫入時應該沿用 `resource_admission` / `bounded_resource_admission` 與 Civitai acquire 互斥，計畫只提到 download_jobs 的 BEGIN IMMEDIATE。
- 證據：resource_generation.py:199-227 bind 需要 DownloadedResource 列；resource_records.py:26-45 resource_admission RLock；lora_trainer.py:1473-1476 recipe.component_identities 有 sha256 可供比對
- 建議：在 1.1 加一條：記錄 base checkpoint 的 resource_id，並確認它的 sha256 與 recipe component identity 一致；在 2.1/2.2 寫明 base label 取自該 checkpoint 的記錄，收錄時要在 resource_admission lock 內執行。

### F6 — Roadmap 規則要求每個 phase 都要寫明 Remove 欄位，但計畫沒有獨立的 Remove 段落，相關內容散
- 問題：Roadmap 規則要求每個 phase 都要寫明 Remove 欄位，但計畫沒有獨立的 Remove 段落，相關內容散落在第 3.3、4 節，`lora_train_smoke_test` 的退役也是條件式。另外，Backend 和 MCP 的 `model_family` 篩選只接受 'sdxl'，如果選 Anima，agent 就無法用 family 篩選（用名稱篩選仍可以運作）。
- 證據：ROADMAP.md:22 'Every phase states Role, Depends on, Scope, Remove, Unknowns...'；api/resources.py:51 和 mcp tools/resource_records.py:12 都是 `Literal['sdxl']`
- 建議：補一個 Remove 小節，列出預計移除或凍結的工具與 trainer 路徑，以及判定條件；如果選 Anima，順帶擴充 FamilyFilter。

## Questions for the user

- 訓練完成但資源收錄失敗時，對外應該呈現什麼？(a) job 維持 failed（沿用現在發佈失敗的語義），還是 (b) job 是 completed、另外用一個欄位標示收錄失敗？這會影響 agent 和 wait_for_job 怎麼判斷成功。
- Backend 在訓練中途重啟後，殘留的 running job 要自動標成 interrupted 並釋放 dataset，還是保留給人工診斷？Exit 要求零人工修正，這需要先決定。

## Verified claims

- [confirmed] `lora_trainer._register_output_lora`, `smoke_test_job`, `_serialize_job`, `cancel_job` 存在於 backend/app/services/lora_trainer.py — lora_trainer.py:1438, 2278, 374, 2220
- [confirmed] `lora_delivery.publish_final` 以 no-clobber 方式發佈，staging 到 target 使用 hard link — lora_delivery.py:192-227，os.link(stage,target) 在 :221，marker registration.json 在 :200
- [confirmed] `cancel_job` 對 Popen 呼叫 terminate() — lora_trainer.py:2256；trainer 經 accelerate launch 啟動（lora_trainer.py:1143-1170），Windows 上 terminate 只會結束父行程
- [confirmed] `WORKFLOW_FAMILIES` 對映已存在，並包含 SDXL 1.0 與 Anima — resource_records.py:48
- [confirmed] `DownloadedResource`、`ResourceMetadata`、`publish_metadata`、`measured_evidence` 位於指定檔案 — models.py:354、schemas/resources.py:33、resource_records.py:177/188
- [incorrect] 可以存放 local-training provider/origin — schemas/resources.py:35 origin: Literal['civitai_provider','legacy_notes','phase4_profile']；:108 metadata_origin 同一組 Literal；:85 ResourceRecord extra='forbid'，沒有 job ID 欄位。不改 schema 就無法寫入新 origin
- [confirmed] `source_url` 是必填的內部欄位 — models.py:367 source_url nullable=False
- [confirmed] `LoraTrainingJob` 可用 database.py 的 additive SQLite 欄位機制加欄位 — database.py:18、:84 ALTER TABLE ADD COLUMN
- [confirmed] `download_jobs.py` 有序列化 claim 的交易先例 — download_jobs.py:4、:87 BEGIN IMMEDIATE
- [confirmed] `resource_records` 的 list filter 可擴充名稱篩選（Backend + MCP） — api/resources.py:66-91 有 allowed 白名單、先 SQL 篩選再分頁；mcp tools/resource_records.py:15-54
- [confirmed] `resolve_selection` 位於 resource_generation.py，MCP `generate` 位於 intents.py — resource_generation.py:193；tool_catalog.py:39 generate → mcp_server.tools.intents
- [confirmed] `resolve_selection` 不會因 diagnostics 拒絕資源，也不要求 sha256_verified — resource_generation.py:199-218 只檢查 status、path_available 和 family；verified 只寫入 binding
- [confirmed] MCP 工具 lora_dataset_inspect、lora_training_decision_preflight、lora_train_start/job_status/logs/cancel/smoke_test、wait_for_job、gallery_get、resource_records 存在 — tool_catalog.py:42-67
- [confirmed] `lora_train_smoke_test` 接受 execution_target="local" — mcp tools/lora_train.py:646-670
- [confirmed] 設定 `COMFYUI_LORA_DIR`、`COMFYUI_LORAS_DIR`、`LORA_TRAIN_LOGS_DIR`、`NVIDIA_WORKER_URL` 存在 — backend/app/config.py:77-79、112、171、258-261（comfyui_lora_dir 未設定時取 loras_dir 的第一個路徑）
- [not_found] trainer worker 啟動時可以接續處理已發佈的結果（resume on startup） — main.py:42-54 lifespan 只呼叫 ensure_worker；lora_trainer.py 沒有啟動 reconcile，也沒有處理殘留 running 列（grep interrupted/reconcile 只找到 smoke reconcile :2155）
- [confirmed] 測試檔 backend/tests/test_resource_records.py、test_resource_generation.py、test_resource_defaults.py、mcp-server/tests/test_resource_generation.py 存在 — Glob 全數找到
- [confirmed] 連結錨點 lora-training.md#status、windows-local-migration.md#accept-the-windows-image-flow、AGENTS.md#verification 存在 — lora-training.md:7、windows-local-migration.md:70、AGENTS.md:38
- [incorrect] Phase 4.5 exit 已記錄 — PHASE-4.5.md:5 寫的是 'Baseline recorded. Implementation and exit runs are pending.'，計畫本身也把它列為前置條件

_No BLOCKER, but the reviewer did not approve._
