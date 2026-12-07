# Phase 3 First check preparation

This is the hand-run preparation brief, not an implementation specification.
The [roadmap](../../roadmap/ROADMAP.md) requires the real Windows First check
before implementation task specifications. No product changes are authorized by
this brief. The [new mandate](../../requests/2026-12-07-complete-phase-3.md)
opens Phase 3; Phase 2 remains complete with its historical counts intact.

## Preparation on the Mac

Use the canonical `main` checkout and today's worker program against Mac
ComfyUI on loopback. Preserve the running Backend, private configuration,
resource record, models, outputs, Gallery records, runtime lock and retained
stash. Use run-owned scratch for temporary processes/configuration. Inspect
Paperclip workspace runtime controls before starting services; the mandate has
no realized execution workspace at intake.

Attempt one real generation and original image retrieval through the local
worker using existing interfaces. Record exact source, selected resources,
prompt/job identifiers, returned image hash, actual machine and manual fixes.
If preparation fails, report the concrete blocker without changing product
code. Mac success is preparation only, never Windows acceptance.

Inventory the checkpoint, LoRAs and workflow-dependent model files for the
fixed Phase 2 sentences, including Anima's encoder and VAE. Identify available
SHA-256 records and uncovered files. Backend resource availability does not
establish worker inventory. Prepare the existing PowerShell route and a
Mac-to-worker transfer procedure for the hand run; no owner hand-copy.

## Windows hand run, once access is available

The first Windows check is one Phase 2 sentence's real resource-ID generation
through today's explicit `execution_target=worker`, with needed models sent
from the Mac through today's PowerShell control. Record every manual fix,
original image retrieval, job/Gallery IDs and machine evidence. Inspect any
submitted job ID after a timeout before considering a resubmission. Deployment
before the run is separate from manual fixes during the run.

Only then derive bounded implementation specifications from the observed
baseline. Keep each task within one day/about 300 changed non-test lines,
with checklist-only independent QA and separate Producer acceptance. The
published Phase 3 exit, including real Windows startup, three consecutive
sentences, an in-run model transfer, stopped-worker and >90% GPU checks,
remains outstanding until actually demonstrated. Phase 3.5 remains deferred.

## Evidence handoff

Deliver a concise `manifest.md` in this directory for Mac preparation, pinned
to exact source/evidence commits, with actual outcomes and limitations. QA
reviews that evidence on its own card; Producer records preparation acceptance
separately. Do not store receipts or running logs in project memory.
