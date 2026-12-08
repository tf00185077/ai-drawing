# Plan review — round 2

- Plan: `E:\tim-project\ai-drawing\docs\roadmap\PHASE-5.md`
- Verdict: **APPROVE**  ·  Confidence: **7/10**  ·  Overlap: new
- Next action: **PASS**  ·  Cost: $0.544

## Summary

第 2 輪審查。計畫目標仍是 Roadmap Phase 5：在 Windows RTX 4070 Ti 本機訓練一個具名 LoRA，由 Backend 收錄為 resource record，再由 agent 經 MCP 用名稱查到資源 ID、生成圖片並取回 Gallery 原圖，整條鏈要連續成功 3 次且不做人工修正。上一輪的 F1～F6 都已在修訂版中具體處理。第 2.2 節列出 `local_training` origin 的 Literal 擴充、`ResourceRecord.training_job_id`、`local-training:<job_id>` source string、診斷豁免和 docstring 更新。第 2.3 節新增 `lora_resource_id`、`resource_admission_status` 兩個欄位，收錄與 `status=completed` 在同一筆 `BEGIN IMMEDIATE` 交易內完成，並沿用 `resource_admission` lock，失敗時對應 `resource_admission_failed`。第 2.4 節定義了限定範圍的啟動 recovery 條件，並明確延後訓練中途的 orphan 處理。第 4 節把 process-tree 清理列為必做項目，另外補了 Remove 小節。我比對 repo 後，計畫的新主張都能在程式中找到對應：現行 worker 在發佈成功後才寫入 completed（lora_trainer.py:1742-1760），所以把收錄插在這之間不會讓 `wait_for_job` 先看到終態；`LoraTrainingJob` 和 `DownloadedResource` 在同一個 SQLite DB，可以同交易寫入；`init_db()` 在 `ensure_worker()` 之前執行（main.py:46-51），所以 worker 內的啟動 recovery 時點成立；`wait_for_job` 與 `lora_train_job_status` 共用 `_STATUS_SUCCESS_FIELDS`（wait_for_job.py:17,173）。剩下的只是 MINOR 等級的細節缺漏：收錄列的 `resource_type` 和 `status` 沒有指定、`resolve_selection` 新增的驗證要求沒有對應測試、recovery 的邊界情況要寫清楚。我判定可以執行。前置條件不變：PHASE-4.5.md:5 的狀態仍是「Implementation and exit runs are pending」，要等 Phase 4.5 exit 完成後才能開始第 1 節。

## MINOR (3)

### N1 — 收錄列的 resource_type、status、local_path 沒有指定
- 位置：PHASE-5.md 第 2.2 節
- 問題：第 2.2 節列出了 provider、origin、名稱、雜湊、base label 和 trigger，但沒有寫明 `DownloadedResource` 收錄列的 `resource_type`、`status` 和 `local_path` 要填什麼。`resolve_selection` 的 bind 要求 `resource_type=='lora'`、`status` 為 installed 或 available，且 `local_path` 要能從 `comfyui_loras_dir` 推出 loader locator。如果實作者填了別的值（例如 status='registered' 或寫入 staging 路徑），第 3 節的生成會直接失敗並回傳 `resource_unavailable`。
- 證據：resource_generation.py:206、:213、:242；models.py:365、:369、:378（status 預設為 'planned'）
- 建議：在第 2.2 節寫明：`resource_type='lora'`、`status='installed'`，`local_path` 用已發佈的 `COMFYUI_LORA_DIR/AI-Drawing/<run>/<name>.safetensors` 絕對路徑；並加一個測試，確認新收錄的列可以直接通過 `resolve_selection` 的 bind。

### N2 — `resolve_selection` 新增的驗證要求沒有對應測試
- 位置：PHASE-5.md 第 3.1 節、第 4 節
- 問題：第 3.1 節要求 local-training provider 必須有 verified published file identity，但現在 `resolve_selection` 不檢查 `sha256_verified`。這是新的拒絕規則，第 4 節的候選測試卻沒有列「未驗證的 local-training 列會被拒絕，legacy 列不受影響」。另外，measured_evidence 會記錄 inode 和 mtime。發佈用的是 hard link，staging、artifacts 和 target 可能共用同一個 inode，計畫沒有說明驗證要以 target 路徑實際量測的結果為準。
- 證據：resource_generation.py:218 只把 `sha256_verified` 寫進 binding，不據此拒絕；schemas/resources.py:25-30 MeasuredEvidence 含 inode、mtime_ns；lora_delivery.py:221 os.link
- 建議：在第 4 節補兩個測試：(a) 未驗證或雜湊不符的 local-training LoRA 被拒絕；(b) legacy 和 Civitai 列的選擇行為不變。並在第 2.2 節寫明 measured_evidence 以已發佈的 target 路徑量測。

### N3 — 啟動 recovery 遇到「已 pending 但尚未發佈」的 job 時，處理方式要寫清楚
- 位置：PHASE-5.md 第 2.3、2.4 節
- 問題：第 2.3 節規定在發佈「之前」就寫入 `resource_admission_status=pending`、`stage=registering`。如果 Backend 在發佈完成前重啟，第 2.4 節的 recovery 會因為找不到已發佈檔案而「surface an actionable failure」，但沒有說最後寫成哪個 status、stage 和 error_code。這會影響 dataset 能否重新使用，因為狀態若停在 running，`duplicate_folder` 檢查會擋住同一個 dataset。另外，「new Phase 5 jobs」怎麼識別沒有明說，推測是看 `resource_admission_status` 是否為 non-null。在這個窗口內呼叫 `cancel_job` 會因為 `_running` 已經清空而回 `job_not_cancellable`，這也應該在文件中註明。
- 證據：lora_trainer.py:1699-1701 在發佈前就把 `_running` 設為 None；:2275 `job_not_cancellable`；lora_trainer.py:460-462 duplicate_folder（上一輪已查證）
- 建議：在第 2.4 節寫明：缺少證明時，job 轉為 `status=failed`、`stage=resource_admission_failed`（或另立一個 error_code），讓 dataset 可以釋放；Phase 5 job 一律以 `resource_admission_status IS NOT NULL` 判定；並為「pending 且未發佈」的情況各補一個測試。

## Prior findings

- F1: resolved — 第 2.2 節已明確寫出：擴充 origin 和 metadata_origin 的 Literal、新增 `ResourceRecord.training_job_id`、source string 用 `local-training:<job_id>`、local-training 列略過 Civitai 診斷、更新 resource_records 的 docstring。
- F2: resolved — 第 2.3 節新增獨立的 `resource_admission_status` 和 `lora_resource_id`，收錄與 completed 在同一筆交易寫入；失敗時對應 failed/resource_admission_failed/lora_resource_admission_failed；第 2.5 節同步更新 `_STATUS_SUCCESS_FIELDS` 和 `wait_for_job`。
- F3: resolved — 第 2.4 節定義了 eligible 的 status/stage/admission 組合、需要的證明、在 worker 啟動時執行，以及每次啟動只嘗試一次；訓練中途的 orphan 處理已在 Reviewer decisions 明確延後。邊界情況的細節另列為 N3。
- F4: resolved — 第 4 節改為必做：Windows 啟動路徑必須掌握並終止該 job 的所有子行程，之後才能釋放 dataset lock 或讓下一個 job 開始。
- F5: resolved — 第 1.1 節要求記錄 base resource row 的 ID 和 label，並比對檔案與 SHA-256；第 2.1 節規定 base label 取自該列；第 2.3 節使用 `resource_admission` lock。
- F6: resolved — 已補上 Remove 小節；Anima 改用 name 加 base_model 篩選，不依賴 model_family，FamilyFilter 不擴充也能運作。

## Verified claims

- [confirmed] `ResourceMetadata.origin`、`ResourceRecord.metadata_origin` 是封閉的 Literal，需要擴充才能寫入 `local_training`；`ResourceRecord.source_url` 允許 null — schemas/resources.py:35、:108 Literal['civitai_provider','legacy_notes','phase4_profile']；:90 `source_url: str | None`
- [confirmed] `ResourceMetadata` 有可存放 typed provenance 的位置 — schemas/resources.py:41 `source_evidence: dict[str, JsonValue]`；計畫說「typed, allowlisted provenance」，實作時要決定放在這裡還是新增欄位
- [confirmed] 發佈成功後才把 job 標為 completed，收錄可以插在兩者之間 — lora_trainer.py:1733-1740 寫入 stage=registering；:1743 呼叫 `_register_output_lora`；:1751-1760 寫入 completed
- [confirmed] 發佈失敗時沿用 `registration_failed` stage — lora_trainer.py:1746-1748
- [confirmed] `LoraTrainingJob` 與 `DownloadedResource` 在同一個 DB，可以在一筆交易中寫入 — models.py:308 lora_training_jobs、:354 downloaded_resources，兩者都使用 database.py:15 的同一個 SessionLocal/engine
- [confirmed] lifespan 先初始化 SQLite，再啟動 trainer worker — main.py:46 `init_db()`；:51 `lora_trainer.ensure_worker()`；worker 由 `_worker_loop` 執行（lora_trainer.py:1512）
- [confirmed] `_STATUS_SUCCESS_FIELDS` 由 `wait_for_job` 的訓練分支共用 — mcp tools/wait_for_job.py:17 import、:173 使用；lora_train.py:96 定義
- [confirmed] `LoraTrainJobStatusResponse` 位於 backend/app/schemas/lora_train.py — schemas/lora_train.py:847
- [confirmed] `resource_registration.py`、`docs/decisions/verification.md` 存在 — Glob 找到 backend/app/services/resource_registration.py、docs/decisions/verification.md
- [confirmed] `resource_admission` 是共用的 lock — resource_records.py:26 `resource_admission = RLock()`；:30 `bounded_resource_admission`
- [confirmed] `resolve_selection` 的 bind 會檢查 resource_type、status 和 path_available — resource_generation.py:206 要求 `resource_type` 在 roles 內、`status in {'installed','available'}`；:213 要求 path_available；:242 LoRA locator 取自 `comfyui_loras_dir`
- [confirmed] `cancel_job` 只對 Popen 呼叫 terminate() — lora_trainer.py:2256；計畫第 4 節已改為必須清理整個 process tree
- [confirmed] `DownloadedResource` 有 provider 欄位，可以在分頁前用 provider 篩選 — models.py:366 `provider = Column(String(64), nullable=True, index=True)`；resource_name 沒有 unique 限制（:364），所以計畫要求消歧義是合理的
- [incorrect] Phase 4.5 exit 已記錄 — PHASE-4.5.md:5 寫的是「Baseline recorded. Implementation and exit runs are pending.」；計畫已把它列為前置條件，所以不構成計畫錯誤
