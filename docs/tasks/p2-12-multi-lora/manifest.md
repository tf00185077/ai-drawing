# p2-12 delivery

2026-12-04 · Coding delivery for AID-267; independent QA AID-269 and Producer
acceptance AID-270 are downstream. This document makes no product acceptance claim.

Exact product candidate: `4fabe4703c15a4396494dcf5e04da8a81e1e4864`.
Implementation commit: `8fc874751e6bb3529c52b9afea34e6f1f32eb911`; its successor
only corrects the registered MCP tool description. Both remain local, unpublished.
Pre-task comparison: `39748c045229b1b45dacfe60ef8f6df9f4a29a36`.

| Item | Result | Check / level | Evidence and boundary |
|---|---|---|---|
| D1: real checkpoint + two LoRAs, Gallery triggers, zero fixes | MET | manual / P1 | [evidence.json](evidence.json); job `b4d35d3d-197d-4cf0-9a0a-dee178c61a9e`, image `4466`, artifact `3881`. Real registered stdio MCP → local Backend/ComfyUI → Gallery → PNG bytes. No mocks. |
| D2: one offline test checks two-LoRA graph and record | MET | test / P1 | `backend/tests/test_resource_defaults.py::test_two_resource_loras_chain_in_selection_order_and_persist_full_application`. Registered MCP, routes, SQLite, queue, compiler and recording are real; HTTP transport, model files and ComfyUI execution/output bytes are synthetic. |
| D3: no fixed LoRA-count cap | MET | code check / P1 | Backend/MCP selectors and binding lists have no upper bound. Aggregate triggers, recommendation sources and skipped defaults have no count cap. Resource graph grows one loader per selected entry; unrelated per-resource/parameter bounds remain. QA owns independent inspection. |
| D4: no new test failures against pre-task main | MET | test / P1 | Backend 671 pass; MCP 345 pass, 1 skip, 3 failures; those exact three nodes fail identically in a pinned pre-task source archive. Frontend 27 pass; build pass. Raw output is attached to the Coding card. |

## Changes

Resource-ID generation validates the existing SDXL base template, extends its
model/CLIP chain in selection order, then uses the existing parameter compiler to
fill each loader's locator and strengths. The sampler and both text encoders use
the chain tail. Zero/single-LoRA, exact path resolution, explicit-empty/omitted
semantics, parameter precedence and trigger deduplication retain their existing
behavior. Family expansion remains p2-13.

The new business test selects two resources in reverse ID order, checks independent
strengths and the complete chain, 65 trigger words, six scheduler recommendation
sources, explicit overrides and skipped recommendations. Fresh job/Gallery reads
and SQLite assert the persisted binding, prompt and full graph. It failed at the
old registered MCP limit before the implementation, then passed. One initial
fixture-only failure (missing mandatory `source_url`) was corrected before that
valid red run. The obsolete two-entry rejection case was removed from
`BAD_SHAPES` together with its count restriction; no deleted suite was revived.

## Real proof

The configured executable `scripts/run-mcp-server.sh` was invoked directly with
empty args from outside the repository, using Backend `http://127.0.0.1:8001`
and Gallery `/Volumes/AI-Drawing-16T/ai-drawing/gallery`.

MCP confirmed checkpoint 83 and LoRAs 82/80 all have recorded `base_model=Illustrious`,
`model_family=sdxl`, available paths, and both LoRAs have trigger words. Resource
84 was inspected but has no triggers and was not selected. Resource 80's legacy
record had no triggers: `civitai_inspect(version_id=1843039)` and accepted
`civitai_resource_acquire` refreshed it through MCP, verifying/reusing the existing
file; acquisition job `dl_d5e984a0f4424813be5034e42e6e9fd6` completed as
`already_installed`. No new download or p2-09 registration was needed. Its public
`sha256_verified` remains null; no stronger canonical flag is claimed.

The measured session made eight calls: three `resource_records`, one `generate`,
one `wait_for_job`, one `job_status`, artifact `gallery_get(include_content=true)`
and image `gallery_get`. One submission, zero timeouts, zero manual fixes, zero
outside-MCP repairs, zero source edits during the completed proof; 8.17 seconds.
Failed blocker-fix attempts: 0. Task rejections: 0.

- Template `default_lora`; checkpoint node `4`; LoRA nodes `10` → `11`.
- Resource 82 strengths model/CLIP `0.6/0.4`; resource 80 `0.7/0.5`.
- Resource 82 triggers: `louise` and
  `black cape, white shirt, black skirt, black_thighhighs, pentacle`.
- Resource 80 trigger: `ArsMJStyle, Watercolor`.
- Both trigger sets precede the caller prompt in the graph and Gallery record.
- Applied sampling: seed `20261204`, 4 steps, CFG 7, Euler/normal, 512×512,
  batch 1. Both trigger/recommendation controls true. These records have no
  recommended parameters, so application parameters/skips are empty; explicit
  sampling is preserved in the stored graph and Gallery fields.
- PNG retrieved through MCP: 439,066 bytes; decoded and structurally verified,
  512×512, SHA-256
  `66b63b0ae474c10010920e183eb06a44406483ff7fa143f16a663b2982205c10`.

The four-step image is visibly distorted. This proves technical generation,
recording and retrieval; it makes no image-quality or aesthetic acceptance claim.
No tuning/rerun was performed. This run does not count toward p2-15.

The canonical Gallery **artifact** record contains the complete ordered LoRA list
and strengths in `resource_binding` plus the full graph. The image-level legacy
scalar `lora` still shows only `WatercolorMJ7Illustrious.safetensors` (the last
loader); its prompt includes both trigger sets. D1 uses the canonical artifact
record for the complete list, rather than treating that scalar as the list.

## Loaded source and data preservation

Before the measured session, generation/training/ComfyUI queues were idle. The
existing host Backend PID `49855` was gracefully replaced by PID `78694` from
canonical `backend/`, using the same interpreter environment, private `.env`,
database, Gallery and resolved data/model paths. A private SQLite backup was made;
all 22 tables, columns and existing row values matched after startup. The download
owner lock was preserved and reacquired by the replacement service.

Backend launch SHA was `8fc87475`; `git diff --exit-code 8fc87475 4fabe470 --
backend/app backend/workflows` passed. The final candidate's Backend bytes are
therefore exactly those launched. Fresh MCP loaded `4fabe470`. Live OpenAPI has
uncapped selection/binding arrays, and the persisted two-LoRA round trip verifies
the loaded behavior. Health alone was not used as source proof. Runtime details
are in the attachment; private environment, credentials and DB backup are excluded.

## Verification commands and results

Run on macOS using separate scratch roots under `PAPERCLIP_SCRATCH_DIR` (also
`TMPDIR`). Full suites ran once on the executable implementation; the only later
source change was the MCP description, followed by the affected regression test.
No executable behavior changed after the full-suite runs.

```sh
AI_DRAWING_TEST_ROOT="$PAPERCLIP_SCRATCH_DIR/backend-suite" backend/.venv/bin/python -m pytest -c pytest.ini backend/tests -q --timeout=60
# 671 passed, 1 existing Pydantic deprecation warning; 51.92s
AI_DRAWING_TEST_ROOT="$PAPERCLIP_SCRATCH_DIR/mcp-suite" mcp-server/.venv/bin/python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60
# 345 passed, 1 skipped, 3 failed; 3.47s
cd frontend && npm test && npm run build
# 27 tests / 4 files passed; production build passed
```

Existing frontend warnings concern React Router future flags and old Browserslist
data. Existing Backend warning concerns class-based Pydantic config. None was
changed within this task.

The three MCP failures are
`test_intent_boundary.py::test_catalog_registered_success_failure_envelope`
for `[None-resource_register]`, `[http-resource_register]`, and
`[connection-resource_register]`. All fail at the existing `assert requests`
assertion. Only those three nodes were run against an untouched `git archive
39748c045229b1b45dacfe60ef8f6df9f4a29a36`, with the same MCP interpreter,
`-c <archive>/pytest.ini`, isolated `mcp-baseline` root, `-q --timeout=60`:
**3 failed identically in 0.28s**. No historical failure count was assumed.

Targeted red/green and description regression commands use the Backend interpreter,
`-c pytest.ini -q --timeout=60` and the D2 node above, with separate `red-tests`,
`green-tests`, and `description-regression` scratch roots. Results: expected
`request_validation_failed` red, then 1 pass in 1.06s and 1 pass in 1.04s.

## Durable attachments

- [Retrieved PNG](http://127.0.0.1:3100/api/attachments/df7a2b31-8b15-4f1a-a1b7-db2590a10cb7/content) — artifact work product `bc1486b2-405c-4a66-a7df-5f9b2779e7b7`.
- [Raw calls, exact drivers and logs](http://127.0.0.1:3100/api/attachments/2d7a2adf-2531-4822-8602-76a5c1f75c15/content) — artifact work product `9933fe6b-dc21-4fda-a894-0b67f72c8c60`.

## Limits and handoff

Canonical main was used as explicitly required, overriding the generic worktree
instruction. No architecture/interface expansion, unrelated fixes or family changes.
AID-266 memory commit and the download lock were preserved. No push occurred.
The candidate changes about 39 non-test code lines; committed task evidence is
well below 2 MB/task and 1 MB/file. Raw calls, drivers and logs remain attachments.

QA AID-269 reviews the exact product candidate and actual checklist; Producer
AID-270 then decides acceptance/publication. Closing this Coding delivery only
releases that native dependency chain.
