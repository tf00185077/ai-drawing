# p2-06 registered resource reads/reuse — independent kickoff

Verdict: **CLEAR**
Reviewed: 2026-12-03 · [QA AID-238](/AID/issues/AID-238)
Fixed reviewed source: **`95b3e7215ec1b837171ca90a79f853476a669fb0`**
Repository: `tf00185077/ai-drawing` · Producer: [AID-217](/AID/issues/AID-217)

## Owner alignment

My reading from the attributed owner requests and active milestone: resume useful
Phase 2 work from Git-managed main, keep one Backend resource authority, let agents
find registered models and reuse verified bytes, and retain typed metadata and
actual held-secret protection. Routine in-boundary choices are delegated; the
three-rejection stop and CTY's image judgment remain. The direct CTY quotations,
inherited versioned rules and Hermes installation reports retain separate attribution.

Difference: none material. The complete [task](task.md) supplies the next bounded
agent-facing increment after search/inspect and durable acquisition. One read
intent exposes existing rows; explicit acquire/wait supplies byte verification
and durable operation history. Unknown-local identification, generation resource-ID
binding/defaults, workflow selection, aggregate budget, removals and real flows
remain required later work. This clears the specification, not software or Phase 2.

Read the actual p2-05 [acceptance](../p2-05-civitai-discovery/acceptance.md) and
[review 2 PASS](../p2-05-civitai-discovery/review.md): corrected candidate
`3156d87bc8a0b7c14765d4c25ecff4bc0b217d4d`, integration
`b45b2d6b0bd3628a1a0554beb2137e04ade6be29`, one rejection retained. Also read
p2-04 acceptance, resource identity/verification decisions, topic docs and both
continuation requests. p2-06 has no manifest or implementation delivery yet.

## Interface and acceptance assessment

- **D1:** Existing `GET /api/resources` provides SQL exact filters, typed-metadata
  validity, count before paging and ascending IDs; detail uses the same
  `ResourceRecord`. Defaults/bounds and filter names match the task. MCP's explicit
  200-character text limit is a bounded input contract; preserve Backend case rules
  and case-insensitive SHA matching. No new API, schema or registry is needed.
- **D2:** Canonical model/version source is accepted by existing acquisition.
  `start_acquisition` matches the retained row, verifies existing bytes and admits
  a completed durable job without opening a provider body. The registered reuse
  probe below confirms that composition. Existing file selection and identity
  conflicts remain authoritative; a source URL does not add arbitrary-file/path
  selection or guarantee reuse of every legacy/nonselected provider file.
- **D3:** Projection performs bounded path/stat checks and compares saved evidence;
  it does not rehash model bodies. Installed status, path availability and retained
  verification remain distinct. Typed allowlists, rebuilt source URLs, fixed
  diagnostics and hidden notes/source evidence already supply the required output.
  Preserve truthful nulls and actual held-value filtering, without a recognizer.
  Mixed detail/list selectors need MCP rejection because the existing detail route
  does not enforce that combination. Unset optional paging avoids implicit detail
  selectors. Strict IDs/bounds/unknowns must fail before HTTP; fixed Backend 422/404
  and transport errors fit the common envelope without an empty-success fallback.
- **D4:** `list_resources` remains generation availability plus workflow forms.
  Current catalog/registration has 33 intents. Authorized discovery is exactly 34
  after adding `resource_records=read`, preserving every prior name/risk. Count
  expectations exist in `test_tool_catalog.py`, `test_wait_for_job.py` and the real
  SDK session in `scripts/mcp_smoke_mac.py:120`. The task explicitly covers these
  consumers and retained content/envelope/lineage/recovery/interruption checks.

No demonstrated API/usability conflict requires AMBIGUITY. Recommendation: implement
the specified thin GET adapter and registered boundary tests, then obtain separate
exact-candidate delivery QA. Do not infer workflow compatibility from family or
fresh verification from a read. No task, product or owner-library skill was edited.

## Actual independent checks

Clean canonical main initially matched the fixed SHA. During review Producer added
only CURRENT/INDEX/PROGRESS linkage at
`55e65e8cb71f8cfa1b7e0d783659973e42084f3d`; those edits are preserved.
`git diff --exit-code <fixed-sha> HEAD -- backend mcp-server scripts tools
docs/tasks/p2-06-mcp-resource-records/task.md docs/decisions/verification-scope.md
docs/roadmap/ROADMAP.md` exited **0** before report creation.

Disposable Python **3.11.15** venv under `PAPERCLIP_RUN_SCRATCH_DIR` (`S`):
`uv venv --python 3.11 "$S/venv"`; `uv pip install --python "$S/venv/bin/python"`
with Backend/MCP requirements plus SQLAlchemy 2.1.9, HTTPX 0.29.0, MCP 1.30.0,
pytest 9.2.0, pytest-asyncio 1.5.0 and pytest-timeout 2.4.0.

Both invocations used an allowlisted child environment, separate scratch state,
`TMPDIR="$S"`, `AI_DRAWING_TEST_ROOT="$S/<label>-state"`, disabled plugin autoload,
and `$S/venv/bin/python -I -S -B "$REPO/tools/offline_pytest.py" --script
"$S/kickoff_check.py" "$REPO" [optional-selector]`. The private wrapper calls
unchanged `test_support.activate()` before imports, changes to empty scratch CWD,
then `pytest.main`: explicit repo `pytest.ini`, asyncio/timeout plugins,
`--timeout=60`, no cache, scratch basetemp/log, `-q --tb=short` and absolute selectors.

1. Existing-contract invocation: **63 passed / 0 skipped / 0 failed**, 2.22 s,
   exit 0. Selectors: Backend `test_resource_record_reads.py`,
   `test_resource_record_allowlist.py`, `test_resource_record_held_secrets.py`,
   `test_durable_download_jobs.py::test_verified_legacy_installed_resource_records_measured_job_size`;
   MCP `test_tool_catalog.py` and `test_download_wait.py`.
2. Private scratch `test_existing_reuse.py`: **1 passed / 0 skipped / 0 failed**,
   1.22 s, exit 0. Seeded installed local bytes using existing fixtures; real
   Backend detail returned canonical source; registered MCP acquire used the real
   HTTP adapter/route; registered wait read the real SQLite-backed job route.
   Asserted one resource, one completed job, same ID, verified SHA/size, unchanged
   bytes and no pending worker. Synthetic provider metadata GETs only; opening a
   model body fails the probe. This checks existing composition, not the absent
   `resource_records` tool. Helpers/output remain outside Git.

Offline guards were unchanged: no network, owner key or production state used.
The guard denied a macOS system-version plist read during Python sysconfig's
fallback; tests still passed. Only existing deprecation/config warnings occurred.

## Limits and handoff

No full suites, REGISTRY rerun/fault injection, frontend build or new-tool execution
was required/performed at kickoff. Running product service: not probed/deployed.
Real generation: none. Artifact retrieval: local synthetic fixture bytes only;
no live provider/model/Gallery retrieval. Windows: not run. Delivery QA must test
D1–D4 through the new registered tool and own final-candidate full qualification.

p2-06 remains **0 rejected deliveries**; p2-05 **1**, p2-04 **0**, p2-02a **1**,
historical p2-02/p2-03 **9/2**. Third rejection stops for CTY before another
correction; further same-class findings after rejection two return AMBIGUITY.
ROADMAP Thresholds remain verbatim. Completion of this card is the kickoff verdict;
Producer reads it before creating separate Coding and delivery-QA cards.
