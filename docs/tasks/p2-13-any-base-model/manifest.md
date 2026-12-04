# p2-13 delivery

2026-12-04 · Coding [AID-272](/AID/issues/AID-272). Independent QA is
[AID-273](/AID/issues/AID-273); Producer acceptance is
[AID-274](/AID/issues/AID-274). This is candidate/evidence delivery.

Exact final product: `8562b4f3bfe95ed3fe06c1c57e17b6e1180851f6`.
Generic selection: `4c9a3ae3ff46cd237b2315401e573bf0622f4788`.
Separate family addition: `cd8bca9246ebba3a4f31500fab3145397763cbf8`.
Test expectation correction: `e81931a090b9ac1fdec133e91d9ec426736c239d`.
Pre-task main: `5a2fb95b4b8960cd6d1e42f81c6165f4cfccb640`; dispatch-only
successor `617deb5e` changes no product/test configuration.

| Item | Result | Check / level | Evidence and boundary |
|---|---|---|---|
| D1: real non-SDXL Civitai checkpoint + LoRA through MCP to Gallery; zero fixes | MET | manual / P1 | [evidence.json](evidence.json), uploaded PNG/raw calls below. Real executable registered stdio MCP → local Backend/ComfyUI → persisted Gallery → retrieved PNG bytes. Eight measured calls, one submission, zero fixes/timeouts/resubmissions; no mocks. |
| D2: family-addition commit changes only mapping/workflows | MET | commit inspection / P1 | `git show cd8bca92 -- backend/app/services/resource_records.py` adds only `'anima':'anima'` to `WORKFLOW_FAMILIES`; `git diff-tree --no-commit-id --name-only -r cd8bca92` lists only that file. Existing Anima templates needed no edit. No per-family generation branch. |
| D3: unsupported base returns no_matching_workflow with supported list | MET | test / P1 | `test_resource_generation.py::test_unsupported_family_returns_supported_workflows_before_admission`: unmapped Flux and mapped SD 1.5 without a template both return the stable MCP error and `supported_families=['sdxl']` in an SDXL-only fixture; neither queues nor writes. Real registered MCP/routes/SQLite; HTTP transport and model files synthetic; no ComfyUI execution. |
| D4: existing SDXL generation works; no new failures vs pre-task main | MET | test / P1 | Full Backend run: 671 pass, one obsolete Anima-unsupported expectation; corrected expectation passes all 15 affected cases. Final role correction passes all 120 existing generation/default cases, including SDXL zero/single/multiple LoRAs and D3. MCP: 345 pass/1 skip/the same 3 established baseline failures. Frontend: 27 pass/build pass. Exact commands and correction boundaries below. |

## Change

Resource-ID generation selects valid, non-deprecated text-only txt2img manifests
for the mapped resource family and requested LoRA count. It validates actual
checkpoint or split-loader wiring, grows LoRA chains in selection order without
a count cap, and uses the first matching template by ID. Explicit templates must
match. No match reports the supported families through the MCP error envelope.

The selected graph determines configured checkpoint vs diffusion-model roots.
Exact stored resource paths and fixed encoder/VAE locators must resolve without
missing, escaping or ambiguous files. Split-package `diffusion_model` rows can
serve as `checkpoint_id` for UNET graphs. Checkpoint-loader graphs still require
checkpoint rows. Trigger/default precedence and complete persisted bindings remain.
Public resource/discovery/binding fields accept mapped family/template names so
future mapping rows do not need per-family response-schema edits.

## Real proof

The executable `scripts/run-mcp-server.sh` was invoked directly with empty args,
from outside the repository, with the configured Backend `http://127.0.0.1:8001`
and Gallery `/Volumes/AI-Drawing-16T/ai-drawing/gallery`.

- Base resource **86**: official Anima model `2458426`, version `2945208`, file
  `2824391`, `anima-base-v1.0.safetensors`; family `anima`, role `diffusion_model`.
- LoRA resource **88**: Niji Sweet Spot model `2554999`, version `2983243`, file
  `2862708`, `AnimaNEWNSS8.safetensors`; family `anima`, trigger `@sw33t`.
- MCP confirms both installed, available, exact Civitai identities and
  `sha256_verified=true`. Full hashes and paths are in [evidence.json](evidence.json).
- Workflow `gen_txt2img_anima_lora_model_only`: UNET `1`, encoder `2`
  (`qwen_3_06b_base.safetensors`, type `qwen_image`), VAE `3`
  (`qwen_image_vae.safetensors`), LoRA `10`, sampler `7`.
- Actual LoRA model strength **0.7**. Requested CLIP strength **0.2** is preserved
  in provenance; `LoraLoaderModelOnly` applies no CLIP strength and does not patch
  CLIP. Both text encoders still connect directly to node `2`.
- Seed `2026120413`, 12 steps, CFG 4, Euler/simple, 512×512, batch 1. Trigger and
  recommended-default controls true; the selected records have no recommended
  parameters, so applied/skipped parameter lists are empty. The positive prompt
  starts with `@sw33t` and requests a blue cup and white daisies beside a window.
- Job **`d6e62a95-1459-4345-9cf1-c359f476c353`**; Gallery image **4467**;
  canonical artifact **3882**. Job/Gallery bindings and stored graph match.
- Retrieved PNG: **376,250 bytes**, **512×512**, SHA-256
  **`f4c7ff3a10fea6adecec5d3899ca2e232cc1d08ee5a8abe37bae75da5da6d5de`**.
  Base64 decoding, byte count/hash, PNG verification/full decode and dimensions
  passed. Both uploaded PNG and raw archive were downloaded and byte-compared.

The measured session made two `resource_records`, one `list_resources`, one
`generate`, one `wait_for_job`, one `job_status` and two `gallery_get` calls:
**8 calls / 47.97 seconds / 0 manual fixes**. No source edit, host repair or
outside-MCP workaround occurred during it. Technical proof only; CTY owns image
judgment. This does not count toward p2-15.

## Preparation and loaded source

Preparation is separate from that completed proof. Four legacy-version inspections
returned `civitai_restricted`; safe MCP search/inspection selected accessible
versions instead. One preparatory `generate` on the initial candidate rejected an
installed split-package base before admission because its role was `diffusion_model`.
The generic role correction in the final product fixed that check; no job was
submitted by the rejected call. Failed blocker-fix attempts: 0; task rejections: 0.

MCP acquisition `dl_bd587d8d103e412892576a018c8d2613` downloaded/verified all three
Anima package files (resources 85/86/87). LoRA acquisition
`dl_a330767fe4ed4ae28b4ddd2f17adbf27` verified/adopted existing bytes as resource 88.
No DB edits, local registration or manual file repair were used. The graph uses
its already installed encoder/VAE, validated in their configured roots and used
by the completed generation. No training/component readiness beyond this graph
is claimed. Existing filename-based package routing placed resource 85's encoder
in diffusion storage; that separate issue is backlogged, without changing/deleting
its file or record.

Before each authorized host relaunch, generation/training/ComfyUI queues were idle.
The same captured private environment, `.env`, database and all resolved data/model
paths were preserved. SQLite backup comparison found all 22 tables, schemas and
existing row values unchanged after startup. Download-owner lock preserved.
Final Backend PID **24058** launched product **8562b4f3** from canonical `backend/`;
live OpenAPI and the persisted MCP generation/Gallery round trip verify loaded
behavior. Backend health alone was not used as source identity.

## Verification

All runs used macOS, isolated scratch roots under `PAPERCLIP_SCRATCH_DIR`/`TMPDIR`
and per-test timeout 60 seconds. Raw full output is attached. Full suites ran once
at the end of the initial executable candidate `cd8bca92`; subsequent corrections
checked only the affected items/regressions. No repeated full suite is claimed.

```sh
AI_DRAWING_TEST_ROOT="$PAPERCLIP_SCRATCH_DIR/backend-suite" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60
# 671 passed, 1 failed: test_exact_phase2_mapping_orm[anima-None]; 53.08s
AI_DRAWING_TEST_ROOT="$PAPERCLIP_SCRATCH_DIR/mcp-suite" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60
# 345 passed, 1 skipped, 3 baseline failures; 3.30s
cd frontend && npm test && npm run build
# 27 passed; build passed
```

The only new full-suite failure encoded the superseded rule that Anima must be
unsupported. That exact node passed on an untouched archive of pre-task main
(`5a2fb95b`, isolated `mapping-baseline`, `-c <archive>/pytest.ini`): **1 pass**.
Updating that existing expectation is a task-spec-required deviation; it was not
removed. `test_exact_phase2_mapping_orm` then passed **15/15** (0.14s), isolated
`mapping-correction`. The final diffusion-role correction ran
`backend/tests/test_resource_generation.py backend/tests/test_resource_defaults.py`
with the same interpreter/config/timeout and isolated `role-regression`:
**120 passed** (38.76s). No executable change followed that check or the real proof.

D3 first failed with missing `supported_families` on pre-change source; after
implementation it passed. An initial affected regression run exposed an omitted
MCP `re` import; it was corrected before the generic commit. The 11 affected error
cases then passed. This was offline implementation work, outside the measured flow.

Current MCP failure nodes are `test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
for `[None-resource_register]`, `[http-resource_register]`, and
`[connection-resource_register]`, all at the existing `assert requests` assertion.
These are the exact pinned pre-task failures. Reused measured p2-12 baseline:
Backend 671 pass; MCP 345 pass/1 skip/same 3 failures; frontend 27 pass/build pass.
`git diff --exit-code 4fabe470 5a2fb95b -- backend/app backend/workflows backend/tests
mcp-server frontend pytest.ini conftest.py tools/offline_pytest.py` returned 0,
establishing unchanged pre-task verification inputs. No unrelated repair or
deleted-suite restoration was performed. Existing Pydantic, React Router and
Browserslist warnings remain.

## Durable delivery and limits

- [Retrieved PNG](http://127.0.0.1:3100/api/attachments/bae02f12-8dfc-4aba-8e8b-4aedd043cf31/content) — work product `58e2e44c-7ec6-4f84-9b8f-40bf0005523c`.
- [Raw MCP calls, drivers, source/runtime checks and suite logs](http://127.0.0.1:3100/api/attachments/5c6b6608-6f70-416e-976f-0be77477e389/content) — work product `18e5021f-289e-473c-b42f-9262d6af8475`.
- [Pinned pre-task mapping-node comparison](http://127.0.0.1:3100/api/attachments/c38034e9-eebd-48ff-9bdf-ca07286843a3/content) — work product `0f684d43-0657-4dac-99f4-50d926c3d8ab`.
- [used.md](used.md) records all 23 actual calls/services for p2-14.

Canonical main was explicitly required, overriding the generic worktree rule.
Unrelated work and the download lock are preserved. No push, product acceptance,
worker/Windows work or p2-12 rerun occurred. Committed evidence is below 2 MB/task
and 1 MB/file; raw drivers/logs and private configuration/backups are excluded.
Only Anima was added. The existing SDXL-only resource-list family filter and the
package-routing observation each have one backlog line. Independent QA owns the
verdict; Producer owns acceptance/publication. Completing this Coding card releases
that native delivery chain without accepting the product.
