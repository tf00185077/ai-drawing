# p2-08 automatic resource defaults — renewed independent kickoff

Verdict: CLEAR
Reviewed: 2026-12-03 · [QA AID-247](/AID/issues/AID-247)
Fixed amended spec/product source: **`504764742a1fe7531374cc99d71b10fc5e49f3b0`**.
Checkout baseline: **`0ac0f9565518e0aca3bf667d60c42d58c2e8bee4`**, canonical main.
Producer: [AID-217](/AID/issues/AID-217). Renewed specification/interface review only.

## Owner alignment and original outcome

My independent reading of CTY's attributed direction and active Phase 2: ordinary
resource-ID generation should apply selected records' public triggers and usable
recommendations, preserve caller control and record actual application under
Backend authority. The amended complete task advances that goal within the current
stack. The supplied assignment already included the task; this is not a blind
pre-spec reading. Routine bounded choices are delegated; remaining Phase 2 scope,
three real zero-fix flows and CTY's artistic judgment remain separate obligations.

Read the actual completed [AID-246 AMBIGUITY comment](/AID/issues/AID-246#comment-59eb8a10-69ce-4b34-803b-b823a55c4232).
Its original **AMBIGUITY A1** report remains unchanged in report-only commit
**`3e761121e6a7ca509d9e14f406f5346218cb1b80`**:
[exact original source](https://github.com/tf00185077/ai-drawing/blob/3e761121e6a7ca509d9e14f406f5346218cb1b80/docs/tasks/p2-08-resource-defaults/kickoff-review.md)
and [retained native attachment](/api/attachments/29f2ad02-b088-4d22-88bb-17a99870d307/content).
Confirmed that attachment exists and the pre-write current report equals the Git
original byte-for-byte. Completion did not constitute CLEAR; A1 was a spec
contradiction, not a production defect or rejected delivery.

Read the complete amended task, owner requests of 2026-11-26/27 and 2026-12-03,
verification decision, active roadmap/Thresholds, p2-07 acceptance/actual review 2,
resource/MCP contracts and relevant selector/validation/collection memory.
No p2-08 manifest exists; no implemented defaults or delivered candidate is reviewed.

## Exact comparisons

Initial checkout clean; local HEAD, origin/main and live `git ls-remote origin
refs/heads/main` all matched the baseline. Amended-source-to-baseline changes only
CURRENT/INDEX/PROGRESS and ROADMAP execution references. Original-report-to-amended
task diff changes only A1's validation wording and its new memory reference.
Done when plus Delivery compare byte-identical to original fixed spec
`0cb3a3a5292ae8e4a1baebb39d31dc53b858cca7`; Thresholds also compare byte-identical.

These actual commands exited 0 (`A` = amended SHA, `B` = baseline,
`O` = original report SHA above):

```bash
git diff --exit-code "$O" "$B" -- backend mcp-server frontend tools pytest.ini \
 docs/tasks/REGISTRY.md docs/tasks/p2-07-resource-workflow-selection \
 docs/tasks/p2-08-resource-defaults/kickoff-review.md
git diff --exit-code "$A" "$B" -- docs/tasks docs/requests docs/decisions \
 docs/resource-records.md docs/mcp.md docs/api-contract.md
```

Thus product, tests, preceding QA/REGISTRY and first report are unchanged; the
second comparison includes the entire amended task. No worktree/reset/stash,
session/history restore, task/Threshold/library/config/product edit or push.

## A1 resolution and complete-task assessment

The first Scope bullet now explicitly preserves Backend domain
`invalid_resource_selection` and registered MCP schema `request_validation_failed`,
with a safe fixed hint and zero HTTP/admission effects. Actual
`ResourceGenerationRoute`, `ResourceSelectionError`, registered `call_tool` and
`_validation_result` implement these separate boundaries. Both current selectors
are strict closed schemas. The unchanged registered guard requires its existing
code and rejects malformed values/unknown nested keys before HTTP. This no longer
contradicts retained-guard compatibility or D4. No guard weakening or code unification
is needed. New boolean controls must still reject null/coercions in both layers.

No further material mismatch demonstrated after reviewing the whole amended task:

- D1 is bounded to the selected Backend projection, deterministic metadata-only
  trigger composition and six existing graph inputs. The existing exact-ID resolver,
  default/default_lora graphs and compiler provide the necessary extension points.
- D2 specifies explicit non-null caller precedence, independent dimensions,
  false controls, workflow-default/seed behavior and per-field normalized agreement.
  Existing pure helpers pass unknown labels through; implementation must add the
  bounded recommendation eligibility check while preserving explicit caller strings.
  Scheduler suffix/explicit candidates must participate together. No live-node query.
- D3 extends the existing Backend-owned detached binding/recording/read path with
  one nullable closed application schema, documented exactly in the manifest.
  Applied values, source IDs/accepted source_field and fixed skips are bounded;
  absent metadata cannot become inferred defaults or raw provenance. Old snapshots,
  mutation isolation and actual held-secret filtering remain test obligations.
- D4 explicitly supersedes only pending-default expectations. Exact loaders,
  empty LoRAs, 34 names/risks, legacy/custom/multipart/cancel/seed/revision/wait/
  reuse/SDK/recovery guards remain. Delivery still requires real registered-to-route/
  SQLite/queue/compiler/recording evidence and independent exact-candidate QA.

## Bounded A1 checks and attributed starting evidence

`R` = canonical checkout; `S` = this run's PAPERCLIP_RUN_SCRATCH_DIR.
Fresh scratch Python 3.11.15 venv installed both unchanged requirements files,
`mcp==1.30.0` and pytest-timeout; no project dependency changes.
Private run-check.py supplies an allowlisted environment and separate explicit
TMPDIR/test root per run, disables bytecode/plugin autoload, invokes unchanged
`python -I -S -B "$R/tools/offline_pytest.py" --script <scratch/check.py>`.
check.py activates unchanged test_support before app imports, uses absolute
selectors, `-c "$R/pytest.ini" -p pytest_asyncio.plugin -p pytest_timeout
--timeout=60 -p no:cacheprovider`, scratch basetemp/log, function asyncio fixture
scope, `-q --tb=short`; hook verifies actual module origin and unique case count.

```bash
python3 "$S/run-check.py" backend-a1 \
 backend/tests/test_resource_generation.py::test_backend_closed_shapes_safe_pre_admission 11
python3 "$S/run-check.py" mcp-a1-fixed \
 mcp-server/tests/test_resource_generation.py::test_registered_selection_schema_is_strict_and_never_echoes_bad_values 5
```

Backend: **11 passed / 0 skipped / 0 failed**, 0.51 s, exit 0; real FastAPI/isolated
SQLite, fixed private domain errors and zero queued/resource/provider/ComfyUI effects.
Separate actual registered MCP: **5 / 0 / 0**, 0.42 s, exit 0; fixed private schema
errors, HTTP client forbidden. Both include unknown selector keys; distinct modules.
One initial MCP precollection error: repository CWD caused a denied .env read;
corrected only scratch CWD to an empty scratch directory before retry. No .env was
read. Backend guard also denied filelock's two relative cleanup paths; tests passed.
Other denied reads were Python's system-version plist fallback. Receipts show only
scratch/memory SQLite; no owner key/state access. Helpers/logs remain outside Git.

Original AID-246's **22 Backend passes, 9 MCP passes and 4 interface probes** remain
attributed solely to original fixed `0cb3a3a5292ae8e4a1baebb39d31dc53b858cca7` and
its preserved report/limits. Their unchanged source supports reuse; they were not
rerun or added to today's counts. No new-feature qualification follows from them.

## Limits and disposition

Offline macOS specification/current-boundary review only. No full suites, frontend/
build, REGISTRY invocation or fault catalog for absent implementation. Running
product service: not probed/restarted/deployed. Real generation: none. Artifact
retrieval: none this run; prior synthetic recording/Gallery checks stay attributed.
No live provider/model/owner Gallery, Windows, phase-exit or artistic claim.

**CLEAR permits Producer to dispatch the amended task to Coding**, followed by
separate exact-candidate delivery QA. It does not accept software or Phase 2.
p2-08 **0 rejected deliveries**; p2-07 **1**, p2-06 **0**, p2-05 **1**, p2-04 **0**,
p2-02a **1**, historical p2-02/p2-03 **9/2** persist. Third same-task rejection stops
for CTY before another correction; further same-class findings after rejection
two return AMBIGUITY for Producer redesign. Cards/runs never reset these counts.
