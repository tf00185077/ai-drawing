# Project Memory

Generation and resources
- [Explicit LoRA list](explicit-lora-list-semantics.md) — before building or forwarding a `loras` list.
- [Model family loaders](model-family-loader-compatibility.md) — before matching models, LoRAs and workflows, or adding a base-model family.
- [Resource-ID loader resolution](resource-id-loader-resolution.md) — before turning a selected resource row into a ComfyUI locator.
- [Registered MCP validation boundary](registered-mcp-validation-boundary.md) — before specifying errors for resource selectors or extending the `generate` schema.
- [Compute target and resource scope](compute-target-and-resource-scope.md) — before judging where a job or training ran, or what models a worker has.
- [Revision lineage](ordinary-generation-revision-lineage.md) — before revising a result.
- [Style preset replay](style-preset-saved-graph-replay.md) — before composing, replaying or editing style presets.
- [Video frames and FILM](video-frame-and-film-rules.md) — before touching image-to-video or interpolation.
- [Anima training components](anima-training-component-readiness.md) — before an Anima LoRA run.

Gallery and frontend
- [Media identities and locators](gallery-artifact-identity-and-locators.md) — before assuming a completed image has an artifact ID or usable path/URL.
- [Gallery seed precision](gallery-seed-precision.md) — when reading or showing seeds.
- [Gallery routing](gallery-document-asset-routing.md) — before changing the Vite proxy.
- [Frontend cache isolation](frontend-shared-cache-isolation.md) — when running frontend tests in parallel checkouts.

Runtime and deployment
- [Runtime source contract](runtime-source-contract-verification.md) — before claiming the running Backend implements the current checkout.
- [Backend startup schema](backend-startup-additive-schema.md) — before relaunching current Backend source against an older database.
- [Worker PowerShell control](worker-powershell-control.md) — before running, updating or redeploying the Windows worker.
- [Worker tests off Windows](windows-worker-offline-test-limits.md) — before exercising worker process creation on macOS or Linux.
- [Discord bot config and ledger](discord-bot-config-and-ledger.md) — before starting or reconfiguring the Discord bot.

Tests and tooling
- [MCP discovery consumers](mcp-discovery-runtime-consumers.md) — before adding, replacing or removing MCP tools (p2-14 removes some).
- [Distinct pytest module collection](pytest-distinct-module-collection.md) — before combining same-basename Backend/MCP tests.
- [Paperclip question cards](native-interaction-card-lineage.md) — before asking CTY several questions in Paperclip.
