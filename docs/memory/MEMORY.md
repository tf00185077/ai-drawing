# Project Memory

- [Explicit LoRA list](explicit-lora-list-semantics.md) — before building or forwarding a `loras` list, or treating a submit as accepted.
- [Model family loaders](model-family-loader-compatibility.md) — before matching models, LoRAs and workflows, or adding a base-model family.
- [Resource-ID loader resolution](resource-id-loader-resolution.md) — before turning a selected resource row into a ComfyUI locator.
- [Registered MCP validation boundary](registered-mcp-validation-boundary.md) — before specifying errors for resource selectors or extending the `generate` schema.
- [Owner expectation for MCP actions](mcp-resource-style-expectation.md) — before handling resource acquisition, generation from resources, or saving a shareable style preset.
- [Compute target and resource scope](compute-target-and-resource-scope.md) — before judging where a job or training ran, or what models a worker has.
- [Video frames and FILM](video-frame-and-film-rules.md) — before touching image-to-video or interpolation.
- [Media identities and locators](gallery-artifact-identity-and-locators.md) — before assuming a completed image has an artifact ID or usable path/URL.
- [Gallery resource provenance](gallery-resource-provenance.md) — before checking all selected LoRAs in a Gallery result.
- [Gallery seed precision](gallery-seed-precision.md) — when reading or showing seeds.
- [Gallery routing](gallery-document-asset-routing.md) — before changing the Vite proxy.
- [Worker PowerShell control](worker-powershell-control.md) — before running, updating or redeploying the Windows worker.
- [Worker tests off Windows](windows-worker-offline-test-limits.md) — before exercising worker process creation on macOS or Linux.
- [Discord bot config and ledger](discord-bot-config-and-ledger.md) — before starting or reconfiguring the Discord bot.
- [Paperclip question cards](native-interaction-card-lineage.md) — before asking CTY several questions in Paperclip.
- [Windows release follows main](windows-release-follows-main.md) — before deploying with one confirmation or checking the active Windows release.
