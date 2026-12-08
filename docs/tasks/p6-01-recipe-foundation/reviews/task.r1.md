# Plan review — round 1

- Plan: `C:\Users\user\.codex\worktrees\phase-6\ai-drawing\docs\tasks\p6-01-recipe-foundation\task.md`
- Verdict: **REVISE**  ·  Confidence: **5/10**  ·  Overlap: n/a
- Next action: **ASK_USER**  ·  Cost: $1.473

## Summary

這份計劃有兩個子任務：p6-01（以 Git 追蹤的 recipe JSON store、CRUD/ETag API、draft compose）和 p6-02（從 `.meta.json` 與 `_selected_graph` 投射 recipe 表單欄位）。方向和已核准的 PHASE-6 設計一致。它依賴的程式碼大多屬實，例如 `StoredDocument`、`sha256_bytes`、`replace_json`、`validate_combination_id`、`_selected_graph`、`build_generation_forms` 和五個 meta 檔。照目前寫法執行，最可能在以下幾處失敗：(1) recipe 根目錄固定在 `config._PROJECT_ROOT`。正式環境的 release 位於 Program Files，沒有 Git，服務帳號也只有讀取權限，所以寫入會失敗。測試隔離也沒有重新導向 `_PROJECT_ROOT`，測試會寫進 checkout。(2) PUT 沒有限制 kind，image/preset 文件或 draft→image 轉換可能繞過「image 必須先驗證並 pin 資源」的前提。(3) 舊版變數模板的 compose 沒寫清楚請求形狀，也沒說要替換哪一份 render（舊的帶空格 render，還是 Backend 重新 render），轉換後無法對上舊輸出。(4) 沒有更新相關文件（AGENTS 規則要求）。(5) 驗證範圍太窄：改到 `main.py`、共用的 store/composer、`resource_generation` 和 MCP 會讀的 generation-forms，卻只跑新測試，而且所謂「affected Prompt Library business tests」其實不存在。這些都能在原方向下修正，所以判定 REVISE。

## MAJOR (6)

### F1 — 正式環境 recipe 根目錄不可寫、也不是 Git checkout
- 問題：計劃把正式環境的根目錄固定在 `config._PROJECT_ROOT / prompt_library / recipes`。但 First check 記錄的正式 Backend 從沒有 Git metadata 的 release 目錄執行，服務帳號只有讀取和執行權限。照計劃執行後，正式環境的 POST/PUT 會因權限錯誤失敗（`replace_json` 的 OSError 會直接拋出，可能變成 500），也不符合「以 Git diff/commit 管理 recipe」的需求。計劃沒有說明部署要怎麼改、錯誤要怎麼對應，也沒提這一點。
- 證據：docs/tasks/p6-00-windows-first-check/task.md:18、21-22：『Template graphs ... C:/Program Files/AI Drawing Services/release/backend/workflows』、『The deployed release has no Git metadata and the service has read and execute access to it. Recipe writes need access to a Git checkout.』；task.md:45-47『Anchor the root at config._PROJECT_ROOT / prompt_library / recipes in production』；backend/app/config.py:15 `_PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent`；prompt_library_store.py:187-188 OSError 直接 raise。
- 建議：明確寫出正式環境 recipe 目錄要放在哪個可寫入的 Git checkout（例如正式 Backend 改從 checkout 執行，或用一個明確、與 PROMPT_LIBRARY_DIR 分開的 recipe checkout 設定）。目錄不可寫時回傳穩定的錯誤碼並附恢復提示。這屬於部署決策，需要詢問使用者。

### F2 — 測試隔離沒有涵蓋 `_PROJECT_ROOT`，新測試會寫進 checkout
- 問題：測試只能靠 `test_support.activate()` 重新導向 Settings 裡的路徑（包括 `PROMPT_LIBRARY_DIR`），`_PROJECT_ROOT` 是模組常數，不受影響。計劃寫的是根目錄「在 production」固定在 `_PROJECT_ROOT`，卻沒說測試怎麼替換（dependency override、Settings 欄位或 monkeypatch）。執行者若直接用 `_PROJECT_ROOT`，`test_prompt_recipes.py` 走 API 時就會在 repo 的 `prompt_library/recipes/` 建立檔案和 `.lock`，違反測試根目錄必須在 TMPDIR 下的規則。
- 證據：backend/test_support.py:39 只導向 `PROMPT_LIBRARY_DIR` 等環境變數；backend/tests/test_test_isolation.py:11 檢查的 Settings 鍵不含任何 recipe 根目錄；AGENTS.md Verification：『The scratch test root must be below TMPDIR.』
- 建議：指定一個注入點（例如 FastAPI dependency `get_recipe_store`，測試時用 `app.dependency_overrides` 指到 `tmp_path`；或者一個預設為 `_PROJECT_ROOT/prompt_library/recipes`、由 test_support 導向的 Settings 欄位）。要寫明它和 `PROMPT_LIBRARY_DIR` 互相獨立。

### F3 — PUT 沒有限制 kind，image 可能繞過 pin 驗證就被存下
- 問題：計劃要求 image 的變更留到下一個任務，『so an image can never be saved without verifying and pinning it』，但 PUT 只定義成 `{document, expected_revision}` 加 If-Match，沒規定：(a) 拒絕 `kind=image` 的文件；(b) 拒絕把 draft 改成 image 或 preset；(c) 是否允許編輯 migrated preset 的 raw detail；(d) image 和 preset 能不能只切換 archive。不寫清楚的話，執行者很可能做出一個接受任何 kind 的 PUT，直接破壞這個前提。被拒絕時回什麼錯誤碼也沒定義。
- 證據：task.md:54-60：『PUT /api/recipes/{id} body {document, expected_revision} and If-Match ... PUT also toggles archive ... Leave image mutations for the next task so an image can never be saved without verifying and pinning it.』；PHASE-6.md:123-125：archive 透過同一個 PUT。
- 建議：明確規定：本任務的 PUT 只接受 kind 不變的 draft 完整更新。image 和 preset 只允許切換 `archived`（其他欄位必須與現有內容 byte-for-byte 相同），或者整個拒絕，並給一個穩定錯誤碼（例如 `recipe_kind_unsupported`, 409/422）。

### F4 — 舊版變數模板 compose 的請求形狀和替換來源沒定義
- 問題：計劃只寫『Flagged legacy drafts apply the existing template helpers to the frozen positive/negative render』，沒有定義 compose 的請求 body（variables map？），也沒說要對哪份字串做替換。現有 `DefaultPromptTemplateProvider` 用的是儲存的 `positive_prompt_snapshot`（舊的帶空格 render），而且只處理 positive。First check 記錄了舊 render 和 Backend 重新 render 在空格上的差異（positive 少 9 個、negative 少 14 個），要求兩份都保留。若對 Backend 重新 render 的結果做替換，輸出會和舊的 `/api/prompt-templates/apply` 不同，PHASE-6 的轉換驗證『Compare ... variable substitutions against the inventory』就過不了。
- 證據：backend/app/core/prompt_templates.py:91-98（`template=combination.positive_prompt_snapshot`，只有 positive）、55-65（`apply_variables` 會把沒提供的變數清空）；p6-00 task.md:46-49『niji基礎瑟瑟 ... compose renders the frozen atoms with nine fewer post-comma spaces ... Retain both』、55-56 的替換範例帶空格；task.md:61-65。
- 建議：定義 compose 的請求 schema（例如 `{variables: dict[str,str]}`，只有 flagged draft 能用），並明確寫出替換對象是儲存的舊 render 還是 Backend render、negative 要不要替換。再加一個測試，用 First check 的 `portrait-detail` 範例比對舊輸出。

### F5 — 沒有更新相關文件（違反 AGENTS 規則和 PHASE-6 要求）
- 問題：p6-01 新增了 `/api/recipes` 系列 API、checkout 寫入需求和 LF 規則，p6-02 在 generation-forms 新增了 `recipe` 投射，但兩個子任務的 Files 都沒列任何文件。PHASE-6 明確要求在 `docs/setup.md` 和 `docs/prompt-dashboard.md` 記錄 checkout 寫入權限，以及需要一起保存的檔案和 DB。
- 證據：AGENTS.md Conventions：『When behavior changes, update the matching topic doc.』；PHASE-6.md:94-97『Document checkout write access and the files and DB needed together in docs/setup.md and docs/prompt-dashboard.md』；task.md:25-27、72-74 的 Files 清單沒有 docs；docs/setup.md、docs/prompt-dashboard.md、docs/ARCHITECTURE.md:56 確實存在。
- 建議：p6-01 加上 `docs/prompt-dashboard.md`（recipe API、錯誤碼、ETag/If-Match）和 `docs/setup.md`（checkout 寫入權限、停機後才做 Git 操作）。p6-02 更新 `backend/workflows/README.md` 或 ARCHITECTURE 裡關於 `recipe_fields` 的說明。

### F6 — 驗證範圍太窄，而且「affected Prompt Library business tests」不存在
- 問題：p6-01 會改 `app/main.py`、共用的 `core/prompt_library_store.py` 和 `core/prompt_composer.py`，這些都是正在使用的舊路徑（Constraints 要求它們繼續可用）。p6-02 會改 `services/resource_generation.py`（現有 generate 路由用它），以及 MCP `list_resources` 會讀的 generation-forms 回應。驗證步驟卻只跑新測試和『affected Prompt Library business tests』。repo 裡找不到任何 prompt library 或 composer 測試，所以這一步等於沒做。AGENTS 規定要在 Windows 上跑適用的套件，並和未修改的 main 比較。
- 證據：Glob `backend/tests/*prompt*` 沒有結果；grep `prompt_library|PromptComposer` 在 backend/tests 只找到 test_test_isolation/test_queue/test_multi_lora；mcp-server/mcp_server/tools/generate.py:621、mcp-server/tests/test_tools.py:48 用到 generation-forms；AGENTS.md：『Compare failures with the same suite on unchanged main on Windows.』；task.md:66-68、95-96。
- 建議：每個 slice 完成後跑完整的 backend pytest（p6-02 再加 MCP 套件），結果和未修改的 main 在 Windows 上比較。另外寫明改 store/composer 後要用哪一個手動或服務檢查，確認舊的 combination 讀取和 compose 仍然可用（例如對 library 副本執行 `scan_combinations` 和 compose 一次）。

## MINOR (4)

### F7 — PHASE-6 要求的 Windows 保留名稱和檔名長度檢查被省略；migrated 前綴可能超過 128 字元上限
- 問題：PHASE-6 要求 ID 驗證包含 Windows reserved-name 和 filename length 檢查，但任務只寫 NFC 和 case-fold。`validate_combination_id` 只允許字母、數字和連字號，`con`、`nul`、`com1` 都能通過。另外 migrated ID 會加上 `combination-` 或 `preset-` 前綴，來源 ID 接近 128 字元時會超過上限，到轉換時才失敗。
- 證據：PHASE-6.md:114-116『including Windows case-insensitive, reserved-name and filename length checks』；prompt_library_models.py:17-33 只檢查 1..128 字元和字母數字連字號；task.md:51 只提 NFC/case-folded。
- 建議：在 recipe ID 驗證加上保留名稱（CON/PRN/AUX/NUL/COM1-9/LPT1-9，不分大小寫）檢查，以及 UTF-16 長度上限。在 schema 階段就確定 migrated 前綴加上來源 ID 的長度策略。

### F8 — 鎖檔和暫存檔會出現在 Git 追蹤的 recipes 目錄
- 問題：如果直接重用 `PromptLibraryStore.locked()` 和 `replace_json`，`.lock` 和 `.<name>.tmp` 會產生在 `prompt_library/recipes/` 底下。`.gitignore` 只忽略 `prompt_library/.lock`，這些檔案會出現在 git status 裡，在「stage everything for human review」時可能被一起 commit。
- 證據：prompt_library_store.py:148 `FileLock(self.root / ".lock")`、174-179 暫存檔放在同一目錄；.gitignore:89-90 只有 `prompt_library/.lock`、`prompt_library/.prompt-library.lock`；task.md:26 Files 只列 `.gitattributes`。
- 建議：把 `.gitignore` 加進 Files（忽略 `prompt_library/recipes/.lock` 和 `prompt_library/recipes/.*.tmp`），或把鎖檔放到 recipes 目錄外。

### F9 — 共用 store 的錯誤沒有對應到 recipe 錯誤碼；If-Match 缺少或格式錯誤時怎麼處理沒定義
- 問題：重用的 store 會拋出 `PromptLibraryError`，錯誤碼包括 not_found、invalid_document、unsafe_path、unstable_snapshot、lock_timeout，訊息寫的是 'Prompt Library root'。計劃只定義了三個 recipe 錯誤碼，沒說其他錯誤怎麼對應，也沒說 If-Match 缺少、是弱 ETag（W/）或 `*` 時怎麼處理。另外現有 API 都是在 body 帶 `expected_etag`，改用 header 是新的模式，前端要配合。
- 證據：prompt_library_store.py:406-412 `_as_domain_error`；prompt_library_writes.py:48-58 使用 `expected_etag` body；grep `If-Match|ETag` 在 backend/app/api 沒有結果。
- 建議：列出完整的錯誤對應表（含 `recipe_invalid`、`recipe_store_unavailable`）。If-Match 缺少時回 428 或 `recipe_revision_conflict`，並寫明只接受強 ETag。

### F10 — 部分措辭含糊："frozen" 模板、"explicit order"、`prompt_composer.py` 要改什麼
- 問題：p6-02 要求跳過 'frozen' 模板，但 manifest 和程式碼裡沒有 frozen 這個概念。p6-01 寫的 'explicit order' 沒說是用陣列位置還是 fragment 的 `order` 欄位（現有 composer 先依 `order` 再依位置排序）。Files 列了 `core/prompt_composer.py`，卻沒說要改什麼。
- 證據：grep 'frozen' 在 workflows/*.json 和 workflow*.py 都沒有結果；prompt_composer.py:207-209 用 `(order, index)` 排序；task.md:26、62、93-94。
- 建議：定義 frozen（或刪掉這個詞），寫明 compose 和現有 composer 一樣依 `(order, index)` 排序，並說明 `prompt_composer.py` 只抽出純 render 函式、不改變現有行為。

## Questions for the user

- 正式 Windows Backend 目前從沒有 Git、服務帳號只有讀取權限的 `C:/Program Files/AI Drawing Services/release` 執行。recipe JSON 要寫到哪個可寫入的 Git checkout？是讓正式 Backend 改從 Git checkout 執行，還是另外設定一個 recipe checkout 路徑？
- 舊版變數模板（3 個 flagged combinations）透過 recipe compose 做變數替換時，要逐字重現舊的 `/api/prompt-templates/apply` 輸出（用原本帶空格的 render、只處理 positive），還是接受改用 Backend 重新 render 的結果（逗號後沒有空格）？

## Verified claims

- [confirmed] project rules: AGENTS.md — 已讀；Phase 6 測試範圍、文件更新規則、驗證要和 main 比較
- [confirmed] project rules: docs/roadmap/ROADMAP.md#phase-rules 與 #phase-6 — ROADMAP.md:20-25、178-189
- [confirmed] project rules: docs/roadmap/PHASE-6.md — 已全文閱讀
- [confirmed] project rules: docs/tasks/p6-00-windows-first-check/task.md — 已讀；release 目錄沒有 Git、只有讀取權限（:21-22）
- [confirmed] project rules: docs/CURRENT.md — Phase 6 active（:17）
- [confirmed] project rules: plans/PHASE-6.req.md — 已讀；owner 決定使用 Git JSON、退役、snapshot、停機轉換
- [confirmed] StoredDocument 與安全讀取、atomic replace 可重用 — backend/app/core/prompt_library_store.py:38、155-194、204-253
- [confirmed] ETag 由目前檔案 bytes 計算（sha256_bytes） — prompt_library_store.py:56、210
- [incorrect] 會拒絕 junction/reparse point，包括已存在的 recipe 根目錄 — `_assert_safe_directory`（:347-383）只檢查根目錄底下的元件，不檢查根目錄本身；計劃把這點列為需要新增的行為，所以合理，但不是現有能力
- [confirmed] config._PROJECT_ROOT 存在 — backend/app/config.py:15
- [confirmed] validate_combination_id 提供 NFC 驗證 — prompt_library_models.py:17-33；沒有 Windows 保留名稱或 case-fold 檢查
- [confirmed] .gitattributes 存在，可加入 scoped 規則 — .gitattributes:1-4，目前只涵蓋 test fixtures
- [not_found] 測試會隔離 recipe 根目錄 — backend/test_support.py:39 只導向 PROMPT_LIBRARY_DIR 等設定，沒有處理 _PROJECT_ROOT
- [not_found] 存在 affected Prompt Library business tests — Glob backend/tests/*prompt* 沒有結果
- [confirmed] 現有模板 helper（extract/apply_variables） — backend/app/core/prompt_templates.py:39-65；provider 使用 positive_prompt_snapshot（:92）
- [confirmed] _selected_graph 決定 loader 容量和 strength — resource_generation.py:117-187；`bool(loaders) != has_lora or len(loaders) > lora_count` 會拒絕，split 模板沒有 strength_clip
- [confirmed] build_generation_forms / generation-forms 路由 — core/workflow_form.py:53-87；api/workflow_catalog.py:36-44；MCP tools/generate.py:621 也會讀取
- [confirmed] 五個 admitted 模板的 .meta.json 存在 — backend/workflows/{default,default_lora,anima,gen_txt2img_anima_lora_model_only,gen_txt2img_anima_lora_model_only_multi_lora}.meta.json
- [confirmed] 在 meta 加入 recipe_fields 不會破壞 manifest 解析 — workflow_manifest.py:64-81 parse_manifest 會忽略未知鍵；_mark_deprecated（:251-261）保留 raw 鍵
- [not_found] 'frozen' 模板概念 — grep 'frozen' 在 workflows 和 workflow*.py 沒有結果
- [not_found] 現有 API 使用 If-Match/ETag header — grep backend/app/api 沒有結果；現有寫入用 body 的 expected_etag（prompt_library_writes.py:48-58）

_No BLOCKER, but the reviewer did not approve._
