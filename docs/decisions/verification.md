# Decisions · verification and evidence

Settled 2026-11-27 ([request](../requests/2026-11-27-verification-reassessment.md)),
narrowed for Phase 2 by the 2026-12-03 execution rules in the
[ROADMAP](../roadmap/ROADMAP.md#phase-2--one-sentence-flow-resources--workflow--image-active-2026-11-26).

- **Done-when items describe product behavior** the owner uses; review mechanics are not Done-when items.
- **Source identity is the Git commit.** A reviewed SHA plus `git diff --exit-code <reviewed> <merged> -- <paths>` replaces source inventories and fingerprint lists.
- **Committed evidence is small:** at most 2 MB per task and 1 MB per file (10 MB for a phase exit). Raw logs, full suite output and source inventories stay out of Git.
- **Full suites run once,** on the final candidate. A correction checks only the rejected items and regressions in changed code.
- **Windows is the real acceptance host.** For a change on the active path, run the applicable checks on Windows and compare Windows test failures with an unchanged Windows candidate. Keep the historical macOS runs as evidence for the earlier deployment. Identify known platform-specific offline failures separately from Windows service and GPU results. [Owner direction](../requests/2026-12-08-windows-primary.md)
- **Pass means no new failures** (2026-12-04, [request](../requests/2026-12-04-test-cut.md)): compared with `main` before the change. Known failures are a recorded baseline; tests exist only for active-phase business logic and key functions.
- **Three rejections stop the task** for a CTY decision (narrow the requirement, change the design, or continue).
- **Say what was verified:** offline tests, a running service, a real generation, a retrieved artifact are different levels; never report one as another.
- **Redaction must not destroy evidence:** redact secret values and secret query parameters, not every key containing "token" (that once erased tokenizer paths).
