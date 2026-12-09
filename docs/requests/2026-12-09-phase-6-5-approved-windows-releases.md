# Phase 6.5 for approved Windows releases

2026-12-09 · CTY, Codex chat. English translation of the owner direction.

> Can the registered Windows startup service automatically switch to the
> latest version that I approve each time? Does every new version have to be
> registered again?
>
> Open Phase 6.5 and write the plan for this requirement. This phase was
> outside the original roadmap, so record the intent for creating it. Send
> the finished plan to Claude for review.

> Approve releases in the Codex chat.

## Intent

Phase 4.5 moved the production Backend from an interactive process to a
Windows startup service. Phase 5 and Phase 6 switch procedures write files
under Program Files, so the operator must approve elevation as well as approve
the release. CTY wants the existing startup service to follow the version he
approves, with deployment and verification handled after approval. Keeping
registration stable and preparing narrowly delegated deployment authority
once makes that recurring workflow possible.

CTY gives the version approval in the Codex chat that presents the exact
revision. Codex then submits the approved revision on the Windows host.

## Direct Windows switching

After the managed Phase 6 release passed the technical exit, CTY chose direct
switching through the existing production service in response to the proposed
isolated trial. English translation of the owner direction:

> Switch directly. An isolated environment is unnecessary.

After the restart check, CTY authorized continuing implementation for the
existing production service. Verify Git access and directory permissions
during the one-time installation. Defer functional testing and GPU use
while CTY is using the computer.

See the [Phase 6.5 plan](../roadmap/PHASE-6.5.md) and the
[roadmap decision](../decisions/roadmap.md#direction).
