# Workflow impact of the deferred suite issues

2026-12-03 · Source/evidence review only, canonical `main` at `c4b92934`.
[CTY's boundary](../../requests/2026-12-03-defer-unplanned-repairs.md): an unplanned
repair needs evidence that the entire agreed work cannot proceed and the smallest
necessary scope. All nine failures reproduce on pre-fix source in
[triage](../p2-11a-suite-gate-triage/manifest.md); that alone does not meet the exception.

| Finding | Observed effect on the agreed workflow | Disposition |
|---|---|---|
| Migration table-set assertion (1) | Exact expected tables differ after frozen registration tables load. The real baseline's startup preserved old values/files; no startup failure was observed. The fixture failure is not evidence that generation cannot proceed. | Defer assertion reconciliation; preserve all value/file/no-network checks. |
| Registration worker fixtures (2) | Tests invoke a synchronous worker inside an event loop; production starts a thread in `backend/app/services/resource_registration.py`. The real baseline did not call the frozen explicit `resource_register` tool. This does not certify that tool. | Defer fixture repair; no whole-flow failure demonstrated. |
| Registered MCP fixtures (3) | Invalid enum/relative-path fixtures fail before HTTP. Actual acquisition registers resources through the download path; explicit local registration was not needed in the real baseline. | Defer valid-fixture/envelope reconciliation; keep strict validation. |
| Smoke CLI interruption (3) | Triage proves post-SIGINT audit traffic in `scripts/mcp_smoke_mac.py`. The baseline used direct SDK tool calls, and p2-15 requires fresh agent MCP runs, not this legacy smoke CLI. Normal agreed-flow blockage is not demonstrated; the interruption defect remains real. | Defer the stop repair; do not raise counts, skip tests or claim interruption safety. |

The [real baseline](../p2-10-real-run-baseline/used.md) completed generation and
retrieved Gallery `4464` / artifact `3879`. The later redirect candidate's
[initial MCP download](../p2-11a-civitai-delivery-host/manifest.md) completed as
`download_verified` for resource `84`. These are recorded runs, not fresh service
checks or proof that every later Phase 2 run will succeed.

## Workflow progress and acceptance

The nine failures prevent p2-11a acceptance under its explicit D3 full-suite gate;
that gate is still unmet and no publishing is authorized. They have not established
that all agreed work is technically impossible. No unplanned repair is justified
under CTY's conditional exception on the available evidence.

The next already-agreed fix is p2-11b: direct MCP startup and the existing deployment
confirmation from p2-10 rows 1–5. Git still records `scripts/run-mcp-server.sh` as
mode `100644`, matching the observed direct-execution failure. Its code scope can
remain limited to that planned entrypoint fix; confirmation of unchanged deployment
needs no runtime-management feature. No p2-11b implementation or real rerun was
performed here.

The current p2-11 card says to run a then b; CURRENT had placed b after a's
acceptance. The revised plan therefore asks only whether planned p2-11b work may
proceed while a's acceptance/publication stays held. It proposes no suite-gate
waiver, p2-12 start, or revival of the nine-repair package. Until that continuation
decision, existing executor/QA blockers remain in place.
