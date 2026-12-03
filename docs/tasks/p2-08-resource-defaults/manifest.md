# p2-08 resource defaults — Coding delivery

2026-12-03 · [Coding AID-248](/AID/issues/AID-248) → [QA AID-249](/AID/issues/AID-249).
Released clean canonical main: **`39d15c1cf9494cfb4f53f67085ab30ba0833e0f9`**.
Actual [AID-247 CLEAR](/AID/issues/AID-247#comment-70f7fe9e-df33-4fb6-aa49-5d8a7d047088)
and complete amended task read before implementation. Code/tests/topic-docs commit:
**`2942f98fbee1cb803fa831f72453b14ef9d131e0`**. The final candidate adds only this
manifest; its actual immutable full SHA, including this file, is delivered on the
Coding card. This is an unaccepted local candidate, without product push.

## Change and Done when evidence

Strict true-default controls share the Backend/MCP selector contract and preserve
explicit false. The existing resolver retains the selected public projections,
derives bounded defaults once, and passes scalar overrides plus one typed closed
application through the existing binding/queue/compiler/recording/read path.
No graph, registry, table, dependency or generation path was added. Shared source
provenance enum was named without changing its accepted values; sampler eligibility
is derived from the existing alias table, leaving permissive caller handling intact.

`B` below is `backend/tests/test_resource_defaults.py`; `R` is canonical repo root.

| Item | Check / level | Guarding tests | Real boundary / synthetic parts |
|---|---|---|---|
| D1 | test / P1 | B::test_registered_defaults_reach_real_graph_and_canonical_fresh_reads (checkpoint-only and LoRA) | Actual registered MCP → pipe HTTP transport → FastAPI/SQLite → queue/compiler → submitted positive CLIP/KSampler/latent/loaders; synthetic model files, ComfyUI/PNG only. |
| D2 | test / P1 | B false-controls, workflow/seed modes, caller-overrides, per-field agreement, strict-controls, invalid-explicit-values, caller-provenance and projection tests; mcp-server/tests/test_resource_default_controls.py; retained strict resource guards | Actual routes/admission/effect counters and compiled graph; missing/null/filtered values, exact held key/encoded form and transport filtering. No provider, acquire/download, resource write, model read/hash or inventory. |
| D3 | test / P1 | B::test_registered_defaults_reach_real_graph_and_canonical_fresh_reads; B::test_projection_is_only_metadata_authority_in_saved_and_failed_application; B::test_queue_detaches_nested_application_and_caller_parameters; B old-artifact/closed-schema tests | Actual queue/failure/canonical recorder, fresh SQLite Session and registered Gallery/status reads; mutations of rows/selectors/nested responses/params cannot change application or graph. Old absent/null application reads. |
| D4 | test / P2 | Retained resource-generation, generate-api, queue, recording, revision, resource read/reuse, catalog, legacy LoRA forwarding, wait/content/SDK/recovery/interruption tests below | Real registered and SDK boundaries with synthetic transport/storage/output; unchanged schema-error, multipart 422 and exact cancellation guards. No full qualification claim. |

## Exact finite public application schema

`resource_binding` remains version 1; `application` is optional nullable metadata.
Every application object/nested object is closed; all members below are required
when application is present. New admissions always derive a non-null application.
No caller application/binding, including null, is accepted in resource mode.

```text
application = {
  apply_trigger_words: strict boolean,
  apply_recommended_parameters: strict boolean,
  trigger_words: [{resource_id: positive strict integer, word: PublicName}] (0..64),
  parameters: [{parameter: OutputField, value: ValueForField,
                sources: [{resource_id: positive strict integer,
                           source_field: SourceField}] (1..4)}] (0..6),
  skipped: [{parameter: SkipField, resource_id: positive strict integer,
             reason: SkipReason}] (0..32)
}
OutputField = sampler_name | scheduler | steps | cfg | width | height
SkipField = OutputField | trigger_words | clip_skip
SkipReason = disabled | workflow_defaults | caller_override | conflict |
             unsupported_value | unsupported_parameter
PublicName = string <=200 characters, without U+0000..001F/007F..009F controls
SourceField = sampler | scheduler | steps | cfg | width | height | clip_skip |
  (version.meta. or file.metadata.) +
  (sampler | scheduler | steps | cfg | cfgScale | width | height | clip_skip | clipSkip)
```

`parameters` has unique output fields. Numeric values reject bools/strings:
steps strict integer 1–150, cfg finite number 1–30, width/height strict integers
256–2048. Sampler values are exactly `ddim`, `ddpm`, `dpm_2`, `dpm_2_ancestral`,
`dpm_adaptive`, `dpm_fast`, `dpmpp_2m`, `dpmpp_2m_sde`, `dpmpp_2s_ancestral`,
`dpmpp_3m_sde`, `dpmpp_sde`, `euler`, `euler_ancestral`, `heun`, `lcm`, `lms`,
`uni_pc`; schedulers exactly `normal`, `karras`, `exponential`, `sgm_uniform`.
Sources/skips are emitted uniquely. Trigger metadata deduplicates exact strings
checkpoint-first, retaining first source ID; original prompt bytes remain intact.
Both flags default true. Parameter skips prioritize explicit caller override,
disabled flag, workflow defaults, unsupported parameter; remaining unsupported
labels/conflicting usable candidates get their fixed reasons. A recognized suffix
contributes its own scheduler candidate even when its sampler is unsupported.
Missing/invalid/filtered metadata invents neither candidates nor skips. Caller and
workflow fallback values are absent from applied parameters. `clip_skip` is metadata.
See [exact schema and examples](../../resource-records.md#exact-application-snapshot),
[HTTP contract](../../api-contract.md) and [MCP](../../mcp.md).

## Actual focused commands and results

`S=$PAPERCLIP_RUN_SCRATCH_DIR`. Fresh scratch Python 3.11.15 venv installed unchanged
Backend/MCP requirements, `mcp==1.30.0` and pytest-timeout. Actual FastAPI 0.133.1,
Starlette 1.0.1, SQLAlchemy 2.1.9, HTTPX 0.29.0, Pydantic 2.14.4, pytest 9.2.0,
pytest-asyncio 1.5.0 and pytest-timeout 2.4.0; no project dependency/config edits.
Private run-check.py passes an allowlisted environment, isolated TMPDIR/test root,
scratch interpreter, no bytecode/plugin autoload, and invokes unchanged
`python -I -S -B "$R/tools/offline_pytest.py" --script <scratch/check.py>`.
check.py activates test_support before imports, uses empty scratch CWD, absolute
selectors and `-c "$R/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout
--timeout=60 -p no:cacheprovider --basetemp <scratch> -o log_file=<scratch>
-o asyncio_default_fixture_loop_scope=function -q --tb=short`. Its collection hook
checks every actual module origin and unique node ID. Same-basename layers ran
separately. Native runs use the same isolation/options with scratch source-root
`.pth` for retained loopback/SDK/child fixtures; revision export flows Backend→MCP.

```bash
python3 "$S/run-check.py" affected-backend backend/tests/test_resource_defaults.py \
 backend/tests/test_resource_generation.py backend/tests/test_generate_api.py \
 backend/tests/test_queue.py backend/tests/test_recording.py \
 backend/tests/test_argus_mlx_queue.py::test_argus_queue_cancel_removes_staged_upload \
 backend/tests/test_fixed_video_api.py::test_wan_multipart_stages_reference_and_driver_and_rejects_spoofed_content \
 backend/tests/test_fixed_video_api.py::test_fixed_video_multipart_rejects_invalid_4n_plus_1_before_staging
python3 "$S/run-check.py" affected-mcp mcp-server/tests/test_resource_default_controls.py \
 mcp-server/tests/test_resource_generation.py mcp-server/tests/test_tool_catalog.py \
 mcp-server/tests/test_intent_boundary.py::test_generate_preserves_omitted_empty_ordered_loras_and_graph_defaults
python3 "$S/run-native.py" compatibility-backend-native backend/tests/test_revision_context.py \
 backend/tests/test_mcp_resource_records.py::test_registered_list_detail_projection_and_page_parity \
 backend/tests/test_mcp_resource_records.py::test_registered_read_acquire_wait_reuses_same_verified_resource \
 backend/tests/test_mcp_resource_records.py::test_reads_do_not_write_hash_scan_acquire_or_leak_held_values
python3 "$S/run-native.py" compatibility-mcp-native mcp-server/tests/test_revision_context.py \
 mcp-server/tests/test_wait_for_job.py mcp-server/tests/test_gallery_content.py \
 mcp-server/tests/test_smoke_driver.py mcp-server/tests/test_smoke_interruption.py
```

Affected Backend: **181 passed / 0 skipped / 0 failed**, 36.00 s (42 new, 77 retained
resource cases). Separate affected MCP: **43 / 0 / 0**, 0.29 s. After description-only
edits, catalog-only **14 / 0 / 0**, 0.22 s (overlaps, not added). Native compatibility
Backend: **40 / 0 / 0**, 2.17 s. Native MCP: **143 / 0 / 0**, 57.45 s.

Red checks first demonstrated absent application/defaults and rejected false flags.
Only retained pending-default expectations failed (2 of 77); updates are below.
Draft tests corrected their invalid-sampling error-layer assumption and used the
actual standard encoded held key, without changing filtering. Initial guard setup
denied an out-of-label scratch helper; corrected scratch placement. Extra guarded
compatibility attempts hit intended child/loopback denials (Backend 39 passes/1
runner failure; MCP 122 passes/1 missing-export skip/20 setup errors); native runs
resolve those fixture requirements without product/test changes. Guard receipts
show only scratch/memory SQLite and a denied macOS system-version plist fallback.
Existing Starlette/AnyIO and class-based Pydantic config deprecations remain.

## Deviations, limits and handoff

Only `test_registered_ids_compile_exact_loaders_and_record_detached_binding`'s two
parameterizations change: expect additive application, `DO NOT APPEND, explicit cup`
as positive text, and remove that public trigger from the held-secret exclusion.
Explicit steps/CFG/seed, loaders/strengths, detachment, canonical persistence and
actual held-secret exclusions remain. No other existing assertion changed; no new
skip/quarantine, REGISTRY edit or blanket supersession. Task/CLEAR/Thresholds and
prior reports unchanged. No new architecture or abandoned implementation framework.

Offline macOS tests only. Running product service: not probed/restarted/deployed.
Real generation: none. Retrieval: synthetic PNG/SDK plus isolated canonical
recording/Gallery metadata; no live provider/model/owner Gallery retrieval. Windows,
runtime node availability, restart durability, Phase 2 exit and artistic judgment
are unverified. QA owns the one final-candidate full Backend/MCP/frontend/build and
complete active-REGISTRY qualification; Coding did not run those or a fault catalog.
p2-08 remains **0 rejections**; other counts and third-rejection CTY gate persist.
No publication/acceptance or management/library mutation is claimed.
