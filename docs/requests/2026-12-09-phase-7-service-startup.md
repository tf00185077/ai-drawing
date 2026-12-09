# Phase 7 for service startup and job resources

2026-12-09 · CTY, Codex chat. English translation of the owner direction.

> Write a plan to change what blocks the production services from starting.
> Models and data are added and deleted repeatedly. Missing resources should
> be reported when a job needs them. Startup should check whether the paths
> are usable and whether ComfyUI, the Backend and the MCP server can run.
> Startup should not require a particular workflow or model to be runnable.
>
> Send the plan to Claude for review and list it in the roadmap as Phase 7.
> After the plan is listed, I want to initialize E: and move the ComfyUI
> service there first to free space on C: and D:.

## Intent

The installed Windows supervisor opens named Anima components and FILM weights
before launching its children. Windows-local ComfyUI and Backend must remain
startable as the resource inventory changes. The existing MCP server must
expose usable service status and report job-specific failures through its
normal intents. The owner handles the E: storage migration before Phase 7
implementation. See the [Phase 7 plan](../roadmap/PHASE-7.md).

## Decisions after review round 1

After the E: migration, Phase 7 may use the current Windows service and the
administrator-approved deployment procedure while Phase 6.5 installation and
verification are pending. The fixed negative acceptance case is an Anima
text-to-image request with its main model missing.
