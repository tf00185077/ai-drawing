# p2-11 · Fix blockers

Phase 2 · [roadmap](../../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26) · execution rules apply.

## Task

Remove each manual fix recorded in [p2-10](../p2-10-real-run-baseline/task.md) `manual-fixes.md` with the smallest product change that lets that step run through MCP alone.

## Do

- One fix per row of `manual-fixes.md`. Split into p2-11a, p2-11b… if there are several.
- If a row is "a model already on disk cannot be used", fix only that case (reuse when the file's hash matches); do not revive p2-09's general registration design.
- Add one test per fixed behavior.

## Baseline rows and handling

| Rows in p2-10 | Handling |
|---|---|
| 6–8: blocked redirect, manual download, acquisition retry | [p2-11a](../p2-11a-civitai-delivery-host/task.md): one fix for their shared download-host blocker; prove a new network download through MCP. |
| 2: non-executable MCP entrypoint | [p2-11b](../p2-11b-mcp-entrypoint/task.md): direct startup without the private `bash` workaround. |
| 1, 3–5: path setup, old Backend source/stop and data preservation | Deployment was corrected during the baseline. [p2-11b](../p2-11b-mcp-entrypoint/task.md) verifies a fresh configured MCP flow needs none of these host operations; add no runtime-management feature or tests for unchanged code. |

Run p2-11a then p2-11b, each with independent checklist delivery QA. Do not
rewrite the historical eight rows or count existing-file adoption as a new download.

Status 2026-12-04: **accepted** after fresh independent [QA PASS](review.md)
at `b2041ca7` and separate [Producer acceptance](acceptance.md), using recorded
evidence without a rerun. Both fixes have zero-fix real MCP evidence (p2-11a
resource `84`; p2-11b Gallery `4465`). The historical nine failures predate the
fixes; no result is asserted for today's reduced suite. The owner's
[no-new-failures rule](../../requests/2026-12-04-test-cut.md) supersedes the
[gate proposal](gate-proposal.md). Continue to p2-12.

## Do not

- Fix anything not in `manual-fixes.md`. Put other findings in the [backlog](../BACKLOG.md).
- Refactor, rename or add tests to code the run did not trip on.

## Done when

- [x] For each row: a real rerun of that step through MCP with zero manual fixes (job/Gallery ID or tool output as evidence). [QA D1](review.md#checklist).
- [x] One test per fix; no new test failures compared with `main` before the fix. [QA D2](review.md#checklist).

## Limit

One working day and about 300 non-test lines per fix. The same blocker failing after two fix attempts stops for a CTY decision.
