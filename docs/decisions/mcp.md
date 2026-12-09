# Decisions · MCP

Settled decisions about the agent-facing tools. How to use them: [MCP](../mcp.md).

- Every tool returns one envelope: `{ok, data}` or `{ok: false, error: {code, message, hint}}` · agents learn one shape · owner
- One tool per intent, each with exactly one risk label (`read`, `mutate`, `admin`) · a smaller surface is easier to choose from · owner
- `generate` has only `template` and `custom_workflow` modes. The fixed Windows video flow has one `image_to_video` tool. Legacy Wan keyframe, custom video and Civitai generate-like have no public MCP tool · one intent per call · owner
- Backend operations without MCP are covered directly. Add a tool only for a defined user intent · tool discovery serves agent tasks · [owner 2026-12-08](../requests/2026-12-08-phase-4-5.md)
- `wait_for_job` answers within 50 seconds and returns `timeout` for the agent to call again · the tool must answer before the client gives up; the client's real limit is unverified · owner
- Long work (downloads, training, generation) is a Backend job followed by ID; reads never resubmit · MCP calls are short · owner
- Worker discovery keeps configuration separate from current observation; a failed Backend read is an error, never an empty worker list · agents must not infer "no worker" from a failed read · Producer, delegated
- `prompt_compose` resolves supplied fragments. `prompt_write` saves, archives and restores categories and entries · one intent per tool · Producer, delegated
- `generate_from_recipe` submits a saved image recipe by ID. Recipe editing and preset replay use the Workbench or Backend API · one named generation intent for agents · [Phase 6](../roadmap/PHASE-6.md)
- Gallery retrieval returns bounded PNG bytes through `gallery_get` so agents can see results without host file access · Producer, delegated
- LoRA tools are redesigned in Phase 5; Civitai tools were replaced in Phase 2 (old ones removed in p2-14) · avoid doing the work twice · owner
