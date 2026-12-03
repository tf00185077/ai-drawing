# p2-07 resource-bound workflow selection — independent kickoff

Verdict: CLEAR
Reviewed: 2026-12-03 · [QA AID-241](/AID/issues/AID-241)
Fixed spec/product source: **`cc0bf96640d13e208cf0eed5537d5b7b6bd94dbe`**
Checkout baseline: **`6a0f6453b9af47b917da12c7aeb5b25501cb5fb7`**, canonical main.
Producer: [AID-217](/AID/issues/AID-217). Kickoff only; no product qualification.

## Owner alignment and source

My reading, recorded before opening the repository task (the assignment already
included it inline): CTY expects an agent to find/register/reuse resources and get
an image without translating resource IDs into filenames or hand-selecting graphs.
The active Phase 2 and settled continuation sequence make Backend-owned binding
through ordinary generation the next bounded increment; defaults and real-flow
qualification follow. Difference: none material. This task advances that goal;
it does not finish the phase or establish compatibility/image quality.

Read the attributed 2026-11-27/2026-12-03 owner requests separately from inherited
rules/operator reports; task, current Phase 2, verification decision, resource
decision/topic, MCP, team/QA instructions and relevant memory. The new task has no
manifest or implementation yet. Read actual preceding acceptance and independent
[p2-06 PASS](../p2-06-mcp-resource-records/review.md): candidate
`57a17555c50286eb34a26536c6c7c29c0b654991`, accepted integration
`694fe7af32be442fd6de8dbeae0f14906e5814c1`. That PASS does not qualify p2-07.

Baseline differs from fixed source only in CURRENT/INDEX/PROGRESS/ROADMAP execution
linkage. Product, task, prior review and REGISTRY are identical. The ROADMAP delta
is one execution-link sentence; Phase 2 scope/exit and Thresholds are unchanged.
Only this report is changed by QA; no task/ROADMAP or owner-library skill edit.

## D1–D4 assessment

| Item | Independent assessment of implementability and required proof |
|---|---|
| D1 / P1 | Testable and bounded. Existing integer `DownloadedResource` IDs, canonical role/status columns and typed `project_resource` family/evidence provide the authority. Both actual manifests are valid, nondeprecated txt2img/sdxl/text. `default` has one checkpoint loader; `default_lora` adds one model+CLIP `LoraLoader`. Actual queue/compiler probes preserve explicit checkpoint/ordered LoRA locators and distinct strengths. Registered MCP → real Backend/SQLite → real queue/compiler capture remains required delivery proof for the new resolver. |
| D2 / P1 | Testable. Closed strict IDs/0–1 entries/finite strengths, raw-selector conflicts and local/template/single/shared constraints can be checked before submit. Resolve only the chosen stored paths under configured role roots, refusing missing/outside/escaping/ambiguous targets. Fixed 422/404/409 codes and hints fit Backend `detail` and the common MCP envelope. Counters must prove no admission, provider/download/repair/resource write or ComfyUI effects. |
| D3 / P1 | Testable without another authority. Existing queue params/status/failure records can retain detached canonical snapshots; successful `recording.save` already writes canonical artifact `metadata_json` transactionally. Gallery artifact detail exposes that JSON. A fresh-session probe preserved nested metadata after caller mutation, and legacy metadata remained null. Delivery must establish Backend derivation, exact binding equality across responses/status/recording and isolation from row/response mutation; the generic metadata probe does not establish those new behaviors. |
| D4 / P2 | Testable. Optional selection leaves legacy branches intact. Independent 34-name/risk expectations and actual discovery passed, as did registered template/custom omitted/empty/ordered LoRA forwarding. Retain seed/default/revision/queue-full/status/wait/read/reuse/SDK/content/interruption guards. Resource triggers/recommendations must not alter prompt or sampling in this increment. |

## Implementation constraints already required by the task

- Use the sole `WORKFLOW_FAMILIES`/typed projection; malformed typed metadata must
  not fall back to legacy notes, filename inference or legacy recipe family enums.
  Retained `sha256_verified` is nullable stat-bound evidence, never a fresh rehash.
- `_split_dirs` supplies configured roots, but existing inventories are not an
  exact-ID resolver: checkpoint listing deduplicates basenames; `lora_catalog`
  scans files and may hash duplicates. A targeted stored-path/locator check must
  preserve supported root and `AI-Drawing/<run>/<file>` forms without that scan.
  Inspect all configured candidates for that locator; never substitute a namesake.
- Manifest labels alone do not establish loader capacity/wiring. Inspect the
  selected graph too, including model+CLIP LoRA inputs. Missing/invalid/deprecated
  manifest, wrong family/capability or unsuitable loader graph must yield fixed
  `no_matching_workflow` before enqueue; no arbitrary template fallback.
- Current template inference checks legacy `lora`, and `submit` shallow-copies
  general params. Set the selected template/checkpoint and explicit `loras`
  (including `[]`), and detach binding/selector structures at admission and read
  boundaries. Preserve existing queue execution and ordinary seed semantics.
- Current Generate schemas ignore unknown extra fields, and the MCP adapter
  omits some falsey raw values. Validate new selection/conflicts before those
  values disappear; reject selection on custom/worker and character/style paths.
  Backend shape errors need the specified fixed envelope, rather than default
  validation output echoing submitted values. Existing parent/queue-full contracts
  remain separate. Common MCP projection accepts structured code/message/hint;
  new resource errors must use fixed text, excluding raw notes/transport bodies.
- Derive a closed provenance snapshot, not the whole public/internal resource
  record. Do not expose source evidence, held keys, signed locators or auth.
  Resolution performs no acquire/download/retry or repair. Cancellation/recovery
  stay on the existing job ID; this task promises no restart durability.

These are implementation obligations, not additional scope or demonstrated
product defects. No owner decision or redesign is needed for CLEAR.

## Actual bounded checks

`R` is canonical checkout; `S` is `PAPERCLIP_RUN_SCRATCH_DIR`. Private
`run-kickoff.py` launches existing Backend Python 3.11.15 or MCP Python 3.10.20
with PATH, TMPDIR, isolated AI_DRAWING_TEST_ROOT and disabled plugin autoload/
bytecode only. It invokes unchanged `tools/offline_pytest.py` with `-I -S -B`,
then `test_support.activate()` before app imports. Pytest uses absolute selectors,
`-c "$R/pytest.ini" -p pytest_asyncio.plugin -p no:cacheprovider -q --tb=short`,
scratch basetemp/log, and a 60-second process limit. No dependency changes.

Actual invocations (each listed selector once; no full suites/REGISTRY):

```bash
python3 "$S/run-kickoff.py" "$R" backend \
 backend/tests/test_workflow.py::test_load_template_default_lora_has_loraloader \
 backend/tests/test_workflow.py::test_apply_params_replaces_lora_in_default_lora \
 backend/tests/test_workflow.py::test_apply_params_explicit_empty_loras_remove_all_template_loaders \
 backend/tests/test_workflow.py::test_apply_params_rejects_more_loras_than_template_loaders \
 backend/tests/test_queue.py::test_process_pending_keeps_explicit_checkpoint_over_available_resources \
 backend/tests/test_resource_records.py::test_exact_phase2_mapping_orm \
 backend/tests/test_revision_context.py::test_canonical_storage_requires_version_and_preserves_other_metadata \
 backend/tests/test_workflow_manifest.py::test_load_real_manifests_all_valid \
 backend/tests/test_recording.py::test_save_creates_record_with_minimal_params
python3 "$S/run-kickoff.py" "$R" mcp \
 mcp-server/tests/test_tool_catalog.py::test_catalog_risks_match_approved_intent_policy \
 mcp-server/tests/test_tool_catalog.py::test_discovered_risks_match_approved_intent_policy \
 mcp-server/tests/test_intent_boundary.py::test_generate_preserves_omitted_empty_ordered_loras_and_graph_defaults
```

Results: Backend **23 passed / 0 skipped / 0 failed** (0.24 s); MCP **8 / 0 / 0**
(0.30 s), exits 0. Backend emitted its existing Pydantic config deprecation.
Guards blocked only Python's macOS system-version plist fallback read; unchanged
network/filesystem guards stayed active. No key file or production state used.

Additional private `probe-interfaces.py`, same guarded Backend interpreter and
60-second limit: **3 interface cases passed**, exit 0. Two real queue/compiler
submissions captured synthetic `submit_prompt`, with actual default/default_lora
graphs, exact checkpoint and zero/one LoRA (0.6 model/0.4 CLIP). Third used real
recording/SQLite, a fresh Session and Gallery serializer for nested metadata
snapshot/legacy-null checks. Placeholder metadata was explicitly probe-only;
no new resource-selection schema/resolver or binding validation was simulated.
No ComfyUI execution/history/output fetch, PNG creation or image read occurred.

`git diff --exit-code cc0bf96640d13e208cf0eed5537d5b7b6bd94dbe HEAD -- .`
with only the four named linkage paths excluded exited 0 before this report;
`git diff` on ROADMAP confirmed the execution-only change. No remote publication
or deployment was performed by QA. Scratch helpers/logs/receipts stay outside Git.

## Limits and handoff

Offline: **31 existing tests + 3 interface probes**, not new-feature qualification.
Running product service: not probed/restarted. Real generation: none. Artifact
retrieval: no live/file/PNG retrieval; only synthetic SQLite/Gallery metadata.
Windows, delivery full suites/REGISTRY/sensitivity and Phase 2 real flows: not run.
Producer reads this actual CLEAR before Coding/exact-candidate delivery QA;
no product acceptance, phase exit or artistic judgment is implied.

Rejections remain p2-07 **0**, p2-06 **0**, p2-05 **1**, p2-04 **0**, p2-02a **1**,
historical p2-02/p2-03 **9/2**, across cards/runs. Further same-class findings after
rejection two return AMBIGUITY to Producer. The unchanged ROADMAP stop is verbatim:

> At 3 review rejections of one task, Producer pauses that task and asks CTY with options (narrow the requirement, change the design, or continue) before another correction;
