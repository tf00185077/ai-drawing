# p2-14 removal delivery

2026-12-04 · [Coding AID-275](/AID/issues/AID-275) →
[QA AID-276](/AID/issues/AID-276) → [Producer AID-277](/AID/issues/AID-277).

**Product/review candidate: `5f2d9efbc6e21f0e26f7b09096339ba8675996c8`.**
Canonical main, local and unpushed. Implementation is `ec2707ae`; the following
`608732b1` and `5f2d9efb` correct existing discovery-count expectations only.
Evidence documentation follows separately; it does not change executable source.
Comparison source: `53086e12e8dd503663af677db4743967174374f7`.
Release `c9a73699` has identical product/test/verification inputs; its six
intervening documentation changes are excluded from this task's counts.

## Original Done-when checklist

| Item | Result / level | Check and evidence | Layer / real boundary / mocks |
|---|---|---|---|
| D1 — deleted files/routes/tools; Civitai services below 23 | MET / P1 | Inventory below; raw `removal-inventory.json`, `source-counts.json`, `source.diff`; services **23 → 8**, registered tools **35 → 33** | Source diff, real live OpenAPI and real SDK discovery. No mocks. Database declarations unchanged. |
| D2 — frontend build; no new test failures | MET / P1 | Actual full runs and bounded count corrections below; three remaining MCP failures reproduced on exact pre-task source | Offline Backend/MCP business tests use existing filesystem/SQLite/HTTP fixtures; frontend tests/build use the real installed toolchain. No new test category or skip. |
| D3 — one real sentence-1 rerun through MCP, zero manual fixes | MET / P1 | [Retrieved PNG](http://127.0.0.1:3100/api/attachments/d08486a6-7214-49bb-9a68-bf2ce8b5b00e/content), [raw evidence](http://127.0.0.1:3100/api/attachments/e2d98416-6dbd-4ac9-826b-bda2b6db7e83/content), [used.md](used.md); **one submission, ten calls, zero product/host fixes** | Real registered stdio MCP → deployed candidate Backend → local ComfyUI → recording/Gallery → MCP PNG bytes. No mocks. Post-retrieval evidence-script correction disclosed below. |

## Removal and size

All line counts include blank/comment lines. Exact per-path counts and full diff
are attached, outside Git. `git diff --numstat c9a73699 <candidate>` reports
**46 files, +54 / −10,483**:

| Category | Added | Deleted |
|---|---:|---:|
| Non-test executable source (34 paths) | 18 | 10,266 |
| Existing tests/fixtures (9 paths) | 25 | 214 |
| Topic documentation (3 paths) | 11 | 3 |

For the deletion exception, an explicit line-sequence comparison
(`difflib.SequenceMatcher`, `autojunk=False`, per file) separates source into
**10,202 pure-deletion lines**, **64 old replacement lines**, **12 new replacement
lines**, and **6 inserted lines**. Thus added/rewritten non-test glue is **18 new
lines**, or **82 lines counting both sides of replacements plus insertions**;
both are below about 300. Git's total source deletion count is 10,266. No deletion
is hidden from the quota accounting. Implementation, checks and delivery occurred
in this working day.

Deleted files (23):

- `backend/app/api/civitai_recipes.py`.
- Under `backend/app/services/`: `civitai_easy.py`,
  `civitai_embedded_metadata.py`, `civitai_local_identity_ledger.py`,
  `civitai_recipe_compatibility.py`, `civitai_recipe_derivation.py`,
  `civitai_recipe_gallery.py`, `civitai_recipe_pipeline.py`,
  `civitai_recipe_variants.py`, `civitai_recipe_variation_sets.py`,
  `civitai_recipe_workflow_compiler.py`, `civitai_resource_install.py`,
  `civitai_resource_resolution.py`, `civitai_source_alias_backfill.py`,
  `civitai_source_alias_parent.py`, `civitai_source_alias_registry.py`.
- Under `backend/app/schemas/`: `civitai_recipe_derivation.py`,
  `civitai_recipe_variants.py`, `civitai_recipe_variation_sets.py`,
  `civitai_recipes.py`, `civitai_source_alias_backfill.py`,
  `civitai_source_aliases.py`, `generation_recipe.py`.

Deleted HTTP operations (28):

| Prefix | Deleted operations |
|---|---|
| `/api/civitai-recipes` | POST `/resource-inspect`, `/resource-select`, `/resource-install`, `/import`, `/inspect`, `/validate`, `/resolve`, `/resolve-local`, `/compatibility`, `/build`, `/run`; GET `/local-ledger` |
| `/api/civitai-recipes/source-aliases` | GET the collection; POST `/resolve`, `/resolve-explicit-version`, `/search`, `/rename`, `/archive`, `/repoint`, `/backfill-gallery` |
| `/api/civitai-recipes/variants` | POST `/generate-one` |
| `/api/civitai-recipes/variation-sets` | POST the collection; GET `/{variation_set_id}`; POST `/{variation_set_id}/cancel`; GET `/{variation_set_id}/export` |
| `/api/civitai` | GET `/source-info`; POST `/generate-like`; GET `/resources/status` |

Also removed recipe-specific Gallery replay/export branches and availability
response fields, recipe recording and audited-recipe queue admission/execution.
Ordinary Gallery reads, persisted revision/resource metadata, workflow replay,
JSON/CSV export and generation recording remain. Existing recipe data/columns
remain stored. This does not promise retired recipe replay for historical rows.

Removed registered MCP tools: **`civitai_source_info`**, **`civitai_resource_status`**.
The already-unregistered `civitai_generate_like` adapter and its tests are deleted.
The registrar remains catalog-driven; its unchanged registration loop now exposes
33 tools. Catalog, `docs/mcp.md` and real `scripts/mcp_smoke_mac.py` expectations
are coherent. The smoke client's count/required names and Gallery content check
remain independent expectations and were exercised by the real proof.
No frontend consumer of the removed feature paths existed; no frontend source
change was needed.

Retained Civitai services (8): `civitai_acquisition`, `civitai_discovery`,
`civitai_download_policy`, `civitai_provider`, `civitai_resource_acquire`,
`civitai_resource_legacy`, `civitai_safe_download`, `civitai_sampling`.
The acquisition route remains in **`api/civitai_easy.py`**, distinct from the
deleted service. Locator/redaction helpers, provider/download bounds, key secrecy,
family normalization and sampler defaults remain. Unused recipe acquisition code
was deleted around the unchanged shared locator/redaction functions. Gallery's
recipe imports were traced and disconnected before service deletion.

## Offline verification and comparison

Full suites ran once on executable removal commit `ec2707ae`, with isolated roots
below TMPDIR on macOS and pytest timeout 60 seconds. The only subsequent executable
input changes were the two existing discovery-count assertions (35 → 33), each
rerun in isolation on its correction. No repeated full suite is claimed.

```sh
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/backend-final" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60 --tb=short
# 658 passed, 1 failed, 1 warning; 50.71s
AI_DRAWING_TEST_ROOT="$PAPERCLIP_RUN_SCRATCH_DIR/mcp-final" MCP_TEST_PYTHON="$PWD/mcp-server/.venv/bin/python" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60 --tb=short
# 333 passed, 4 failed, 1 skipped; 3.39s
cd frontend && npm test
# 27 passed (4 files)
npm run build
# passed; 57 modules transformed, 553ms
```

Full-run failures and final disposition:

- Backend `test_civitai_discovery.py::test_registered_discovery_is_read_only_and_keeps_existing_intents`
  expected 35 tools. Corrected to 33; exact node **1 passed, 0.20s**.
- MCP `test_wait_for_job.py::test_discovery_is_one_read_intent_with_bounded_schema`
  expected 35 tools. Corrected to 33; exact node **1 passed, 0.23s**.
- MCP `test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
  cases `[None-resource_register]`, `[http-resource_register]`,
  `[connection-resource_register]` retain their known `assert requests` failures.
  These exact three nodes were reproduced on an immutable archive of
  **`53086e12e8dd503663af677db4743967174374f7`**: **3 failed, 0.28s**, same assertion.
  Canonical checkout was not switched or edited for comparison.

The accepted p2-13 baseline evidence is [its manifest](../p2-13-any-base-model/manifest.md#verification):
MCP **345 passed / 3 failed / 1 skipped**, frontend **27 passed / build passed**.
Its Backend full run was **671 passed / one superseded Anima expectation**;
that expectation's correction passed 15 cases and its final role correction
passed 120 affected cases. This delivery does not invent a green pre-task full
Backend run. Current Backend has no unresolved failure, and the only unresolved
MCP failures reproduce on the exact pre-task source. Deleted tests do not count
as fixes.

Existing install-only tests/parameter branches were removed with that code.
Retained provider/security/download tests now use resource detail or durable job
status instead of retired status/install endpoints; their isolated fixture seeds
no longer call the removed install selector. No new test function, schema/parity,
harness or later-phase test was added. An initial affected check had **4 failed /
94 passed** because its replacement asynchronous MCP wait used a synchronous HTTP
fixture; changing that test observation to the real Backend durable-status route
produced **98 passed, 1 warning, 1.84s** before the product commit. No retained
business implementation was changed to satisfy that fixture issue.

Pydantic deprecation, React Router and Browserslist warnings remain. No per-test
timeout occurred. No unrelated failure or frozen p2-09 code was repaired.

## Running source and preservation

Generation, training and ComfyUI queues were idle before the single controlled
Backend relaunch. Old PID `24058` stopped gracefully; new PID **3225** launched
candidate `5f2d9efb` from canonical `backend`, using its existing venv/interpreter,
private environment and resolved database/Gallery/output/model/training paths.
No ComfyUI restart, worker action, migration or direct data edit occurred.
The download-owner lock remains untracked and untouched.

The startup comparison checked **all 22 tables**, table sets, column schemas and
every preexisting row: unchanged. After the proof all preexisting rows and schemas
still matched the private prelaunch backup; only one `generated_images` row and
one `generated_artifacts` row were added. No model, dataset, output or Gallery
record was removed. Backup/environment values are excluded from evidence.

Live OpenAPI confirms all 28 retired operations absent and retained discovery,
acquisition, durable download/resource/generation/Gallery operations present.
The candidate's source remained unchanged across the MCP generation and persisted
Gallery round trip; health was used only for reachability. The worker observation
was unavailable; this establishes local execution only.

Two evidence-observer errors are disclosed: the first post-relaunch route check
omitted existing trailing slashes on generation/Gallery paths (observation
corrected, no second relaunch); after the ten product calls/PNG decoding, the
proof driver looked for image `revision_context` inside `metadata` instead of its
existing top-level field. `verify_proof.py` validates the original saved responses,
all four top-level contexts, connected graph and retrieved bytes. No product/host
fix, source edit, extra product call or repeat generation was used. Raw failed
observer output and the corrected verification are both attached.

## Real generation and retrieval

Input: **畫零之使魔的路易斯。** Successful product calls ran
**07:42:52.873–07:44:55.988 UTC**, **123.11s**, ten calls including two normal
bounded-wait timeouts continued on the same job. One generation submission;
zero manual product/host fixes; zero task rejections or failed product blocker
fixes. This technical removal proof is not a counted p2-15 run.

Reused verified resources: checkpoint **83**, version `889818` / file `798303`,
`Illustrious-XL-v0.1.safetensors`; LoRA **82**, version `1877270` / file `1776884`,
`Zero_no_Tsukaima_-_louise_-_illustrious.safetensors`.
Their full hashes and actual calls are in [used.md](used.md) and raw evidence.
Backend selected **`default_lora`**, family `sdxl`; both LoRA triggers were applied:
`louise` and `black cape, white shirt, black skirt, black_thighhighs, pentacle`.
No provider recommendations existed, so the applied-parameter list is empty.

One local image: **768×768**, 20 steps, CFG 7, Euler/normal, fixed seed **2541203**,
LoRA model/CLIP strengths **0.8/0.8**. Recorded graph confirms the chosen
checkpoint, connected LoRA model/CLIP outputs, trigger-bearing prompt and sampler
parameters. Submission, completed status, artifact and image all persist request
`AID-275-sentence-1` and brief revision equal to the candidate SHA.

- Job **`443ea4e9-2522-4a9b-9f6c-f4662833c4e7`**.
- Gallery image **4469**, canonical artifact **3884** (separate namespaces).
- Gallery path `2026-12-04/ComfyUI_00271_443ea4e9_0.png`.
- PNG **784,511 bytes**, SHA-256
  `d0dff255322ebc0527730932ab213c7541b2f50bbc719a5a950d5540eebb5d7c`.
- Retrieved through `gallery_get(artifact_id=3884, include_content=true)`, decoded,
  hash/size checked with Pillow and visually inspected. No outside-MCP image fetch.
- Image bytes match the earlier fixed-seed p2-10/p2-11b output. New job/record IDs
  establish a new completed product job, without claiming every ComfyUI node
  recomputed. No cache manipulation or extra generation. CTY judges aesthetics.

## Durable evidence and limits

- [PNG attachment](http://127.0.0.1:3100/api/attachments/d08486a6-7214-49bb-9a68-bf2ce8b5b00e/content),
  work product `aa762a80-826a-44c8-9e11-4a1cb51b2b52`.
- [Raw source/test/runtime/MCP archive](http://127.0.0.1:3100/api/attachments/e2d98416-6dbd-4ac9-826b-bda2b6db7e83/content),
  work product `dadcebbe-ae8d-4562-88d7-78dea2c2aaea`. Contains full source diff,
  exact inventories/counts, suite/correction/base logs, SDK messages and calls,
  drivers, byte/lineage checks and schema/row preservation summaries. Actual
  configured secret values were scanned before upload; environment and DB backup
  are excluded. Raw evidence is outside Git.

Canonical-main instructions override the generic separate-worktree role text.
Committed evidence stays below 2 MB/task and 1 MB/file. No push or acceptance is
claimed. Independent QA owns the candidate verdict; Producer owns bounded
correction disposition, acceptance and publication through the existing chain.
