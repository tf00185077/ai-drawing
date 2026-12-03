# p2-09 explicit local resource registration — independent kickoff

Verdict: CLEAR
Reviewed: 2026-12-03 · [QA AID-250](/AID/issues/AID-250)
Producer: [AID-217](/AID/issues/AID-217) · prerequisite: completed [QA AID-249](/AID/issues/AID-249)
Fixed full spec/product: **`da5df5cb9c9e2c54c4893292ab7f7627a4b6cc1f`**.
Observed canonical main: **`fd648c9b014ef5633b81d36379290c6e934714d9`**.

## Independent reading and comparison

My reading: the owner's Phase 2 requires identifying an explicitly selected unknown
local checkpoint/LoRA by measured hash and reusing it through one Backend resource
ID, with safe provider metadata and existing generation/defaults. Large-file work
needs durable tracking, truthful errors/retries and preserved model bytes. Ordinary
in-boundary design belongs to Producer; budget, removals, real qualification and
CTY's aesthetic judgment remain separate. Recorded this reading before opening
repository task.md; the supplied native plan already contained its complete text,
so this is an independent interpretation, not a claim of blinded review.

Difference: none material. Read the complete initial plan, task, attributed owner
requests, settled verification/resource-authority decisions, current roadmap,
resource topic, relevant memory, actual p2-08 manifest/PASS/acceptance and p2-04
acceptance. No p2-09 manifest exists: this is kickoff, not delivery. No reserved
owner choice or demonstrated interface/scope contradiction requires AMBIGUITY.

`git diff --name-status da5df5cb9c9e2c54c4893292ab7f7627a4b6cc1f HEAD`
lists only CURRENT, INDEX, PROGRESS and ROADMAP coordination changes. Fixed-source
comparison of Backend/MCP/frontend, this task, p2-08 and REGISTRY exits 0.
Accepted integration `76dae173dcb41ee62c41803cfba46c01f3e3771f` to fixed source
also compares unchanged for Backend/MCP/frontend/scripts/tools/pytest.ini, actual
p2-08 review and REGISTRY. Prior qualification retains its original attribution;
it does not qualify registration. No source restoration or publication performed.

## Actual interfaces and implementation obligations

| Boundary | Assessment against the complete task |
|---|---|
| Admission/loader | `resource_generation._locator` resolves one requested root-relative locator and refuses other-root namesakes without scanning/hashing the library. Registration adds its stricter absolute-path, safetensors, final-symlink, regular-file/size and descriptor/path stability checks. Request admission cannot call an existing full-file adoption hash. Both schemas must preserve fixed safe pre-effect errors; the resources router's current generic `invalid_resource_query` and MCP generic validation need explicit registration handling. |
| Provider | `DiscoveryOperation._check_url` currently rejects by-hash; base `get_json` reads the whole response without a byte cap. The task expressly permits the narrow metadata transport extension, with response/redirect/retry bounds and one 20-second sub-budget within 900 seconds. `choose_file` chooses primary/first and requires known size/download URL, so it cannot select this registration file. Measure full SHA, uniquely match within the bounded provider files, retain safety/availability/scan/type gates and distinguish unknown declared size from measured size. |
| Identity/proof | `DownloadedResource` is the existing integer authority; `publish_metadata`, `assert_identity`, `MeasuredEvidence` and `project_resource` already support truthful measured verification independently of download history. Installed/available status is usable by resource-ID generation. Registration must preserve known identity/notes, reject duplicate/conflicting/other-path installed rows and publish row plus terminal job only after final stability/owner checks. No download job, downloaded-byte count or acquisition timestamp may be invented as proof. |
| Claims/owner | `DownloadClaim`/`DownloadComponent` require a pre-existing resource ID; `DownloadJob` is download-specific. Unknown registration cannot reuse these unchanged or create a provisional model row that survives provider failure. The expressly allowed registration operation history and narrowly coordinated claims can cover this, using the same SQLite transaction and proven Backend ownership boundary. Both acquire and retained install must check registration conflicts before row mutation; registration must check their active claims before publication. Owner reconciliation must preserve live download ownership/history and fence stale callbacks. This needs no generalized job engine or second model registry. |
| Retry/recovery | Current download replay binds one job key; registration explicitly adds mandatory-key binding to normalized selection/admitted identity, terminal/restart replay with no hash/lookup, equivalent-call joining, conflicting-job identity and one-worker busy admission. Joining a second key must retain that key's replay association. Abandoned work becomes interrupted only after proven ownership change, without replay or resource relabeling. These are specified additions, not existing download guarantees to assume. |
| Status/wait | Current wait recognizes only `dl_` before generation/training fallback, validates download-specific resource lists/status and lacks interrupted registration handling. The task explicitly adds `reg_`, its own DB-only route/domain, nullable pending ID and terminal handling under the same 50-second whole-call budget. Completed registration returns one resource ID and no media locator/download counter. Exact closed request/job/error/stage bounds belong in the final manifest. |
| Startup/discovery | `init_db` creates registered tables and adds nullable columns; qualification must compare actual additive schema and preserve old IDs/jobs/rows. Catalog, registration, wait/tool docs and independent SDK smoke expectations currently retain 34. Update these to 35 with exactly one new mutate intent, preserving the 34 names/risks plus required-tool/content/lineage/recovery/interruption guards. No blanket guard supersession or new skip is authorized. |

The official [Civitai endpoint reference](https://github.com/civitai/civitai-developer-docs/blob/main/site/reference/model-versions.md#get-a-model-version-by-file-hash),
checked during this review, documents public GET by-hash, the version response
shape and 404 for unmatched/unpublished files. This verifies the reference only;
no live metadata lookup, owner key read or owner model was used.

## D1–D4 consistency

| Item | Kickoff assessment |
|---|---|
| D1 / P1 | Registered MCP → actual HTTP/SQLite/background/status/wait → sole resource ID → existing compiler/defaults is a coherent observable boundary. Unsupported families may register truthfully and retain no_matching_workflow as specified. |
| D2 / P1 | Strict admission, complete measured hash/stability, public metadata/actual held-value protection and untouched rows/bytes on failure are finite observable requirements. No arbitrary credential recognizer or absent-feature fault catalog is needed. |
| D3 / P1 | Replay/join/busy, download overlap, restart ownership, stale callbacks and DB-only reads are compatible with one bounded registration operation and existing Backend authority. Isolated process/transaction evidence is required at delivery; it is not established here. |
| D4 / P2 | The intentional 34→35 discovery extension preserves prior intent risks and actual clients. Existing acquire/read/reuse/generate/defaults/multipart/cancel behavior and old-state compatibility remain meaningful regression checks. |

## Bounded checks actually run

`R` = canonical checkout; `S` = this run's PAPERCLIP_RUN_SCRATCH_DIR.
Scratch-only Python 3.11.15 venv: unchanged Backend/MCP requirements, mcp 1.30.0
and pytest-timeout. Actual FastAPI 0.133.1, Starlette 1.0.1, SQLAlchemy 2.1.9,
HTTPX 0.29.0, Pydantic 2.14.4, pytest 9.2.0, pytest-asyncio 1.5.0, timeout 2.4.0.
Private run-checks.py passes an allowlisted environment to unchanged
`tools/offline_pytest.py` with `-I -S -B --script`; check-layer.py enters an empty
scratch CWD and activates unchanged test_support before app imports. Pytest uses
absolute selectors, `-c "$R/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout
--timeout=60 -p no:cacheprovider`, scratch basetemp/log and function loop scope.

```bash
python3 "$S/run-checks.py" probe
python3 "$S/run-checks.py" backend
python3 "$S/run-checks.py" mcp
```

- Probe exit 0: actual by-hash refusal before HTTP, non-null download resource
  association, exact locator/namesake refusal and 50-second wait constant.
- Backend **13 passed / 0 skipped / 0 failed**, 0.63 s, four actual modules:
  resource_records measured publication/idempotence; resource_record_reads denied
  side effects; durable_download_jobs DB-only status, repeated callback, retained
  install overlap and independent-connection claims; civitai_discovery metadata
  redirects, shared deadline and held-key rotation protection.
- MCP **9 / 0 / 0**, 0.75 s, three actual modules: complete test_download_wait
  (six cases), wait discovery, independent catalog risk and registration guards.
  Actual collected module paths and unique node IDs verified in both invocations;
  layers ran separately. No duplicate-origin/count claim or summed historical total.
- Guard receipts: 17 SQLite opens, all scratch or memory; zero external network.
  Only blocked read was Python's system-version plist fallback. No owner .env/key,
  model, SQLite or Gallery reads. Existing assertions/skips/source stay unchanged.

No full suites/frontend/build/REGISTRY/fault injection at kickoff. Reuse unchanged
p2-08's separately attributed qualification at its actual reviewed candidate
`246c7f37060c5e993a8442564cf2cb9c61ea9f30`; registration behavior remains absent.

## Disposition and limits

Producer may consume this actual CLEAR and dispatch Coding for the fixed task,
then independent exact-candidate delivery QA. No task/product/prior report/REGISTRY/
ROADMAP changes by QA; only this report. Full qualification remains due at delivery.
Offline checks: above. Running product service: not probed/deployed/restarted.
Real generation: none. Retrieval: no live provider/model/artifact or owner Gallery
retrieval; attachment delivery is coordination evidence only. Windows/runtime,
registration restart durability, Phase 2 exit and artistic acceptance are unverified.
p2-09/p2-08 each retain **0 rejected deliveries**; p2-07 1, p2-06 0, p2-05 1,
p2-04 0, p2-02a 1, historical p2-02/p2-03 9/2 persist. Third rejection stops that
task for CTY; further same-class findings after rejection two return AMBIGUITY.
No owner question or boundary/scope/order/exit/Thresholds change is proposed.
