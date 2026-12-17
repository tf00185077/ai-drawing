# MCP server

A stdio MCP server for agents. Most tools call the Backend; `comfyui_admin` calls
the configured ComfyUI directly and `deliver_to_discord` calls the bot. The tool
list, arguments and risk labels live in `mcp-server/mcp_server/tool_catalog.py`
and the client's discovered schemas; this page keeps how to use them.

## Install and connect

```bash
cd mcp-server && uv sync        # Python 3.10+; or: python -m pip install -e .
```

For the existing [Windows-local deployment](setup.md#windows-local-deployment) before unified adoption, register
`scripts\run-mcp-server.bat` with Codex as a stdio server using the script's
absolute path and an empty `args` list. On macOS or Linux use the executable
`scripts/run-mcp-server.sh`. Both launchers locate `mcp-server` relative to the
script. Ensure `uv` is on the client's `PATH` and reload the client after changes.

Set these values in the MCP server's process environment in Codex. The MCP
server reads its settings from the environment. The Backend reads its own
settings from the repository `.env`.

| Setting | Windows-local value |
|---|---|
| `MCP_BACKEND_API_URL` | Effective Backend URL. The verified Windows-native deployment uses `http://127.0.0.1:8001`. |
| `MCP_COMFYUI_API_URL` | Same-host ComfyUI URL for direct administration, typically `http://127.0.0.1:8188` |
| `MCP_GALLERY_DIR` | Absolute Windows path to the same Gallery files the Backend serves |

Other deployments use their own Backend URL and the Gallery path visible to
the MCP process. The optional Discord integration uses
`MCP_DISCORD_OPERATOR_URL` and `MCP_DISCORD_OPERATOR_TOKEN`.

## Managed Windows sessions

After [unified adoption](setup.md), use the installed `release_clients.py mcp`
stdio launcher. Each process pins its commit and activation at startup.
Run `health` through the actual Codex registration. A separate CLI launch
cannot check that registration. Managed `data.release` shows the MCP
`commit` and `epoch`, the answering Backend's `loaded_commit` and
`loaded_epoch` when available, and `verified`. During attended setup compare
`data.release.client` from the actual stdio initialization with the protected
`mcp_client` setting. Each explicit `health` call records the result of
the read-only `/health` and `/api/system/release` checks for that client and activation.
The result has no time limit. A failed recheck replaces the previous result
for that client. Other clients keep separate files. The launcher checks the
name independently. An absent or malformed name cannot produce evidence.
During maintenance, dependency reads are withheld. Verification gives no
permission to submit work. A stale conversation keeps its original tags.
Use a fresh Codex session to verify the new release.

Managed Backend requests carry the startup identity. Direct administration
also needs open admission for MCP, ComfyUI and `comfy_admin`. Discord sends
need MCP, Discord and `delivery`, the operator token and an allowed destination.
Both paths register a busy marker before rechecking the release. Missing,
mismatched or failed checks close the operation. A lost response,
unverified send or Manager installation still busy at the polling deadline
returns `direct_effect_unconfirmed` with the marker name. The marker holds
drain and further calls to that direct service, including forced resends.
Never replay the action. Inspect Manager queue state and installation
history or the Bot ledger and destination receipts. Only after explicit
reconciliation and confirmation that work has ended may the operator clear
the identified `observations/effect-<uuid>.busy` file. Preserve the marker
on any uncertainty. A definitive pre-send rejection needs no reconciliation.

## Response envelope

Every tool returns `{"ok": true, "data": {...}}` or
`{"ok": false, "error": {"code", "message", "hint", "details"?}}`, in
`structuredContent` and as text. Argument validation runs before any HTTP call and
fails with `request_validation_failed`; unknown fields are rejected, not ignored.

## Tools

Each description starts with one `Risk: read|mutate|admin`. Risk describes
capability; authority comes from the [operating policy](OPERATING-POLICY.md).

<!-- MCP-CATALOG:START -->
| Tool | Risk | Intent |
|---|---|---|
| `health` | read | Backend, Backend-local ComfyUI and worker reachability, plus managed release identity |
| `list_workers` | read | the configured worker, configuration separate from observation |
| `civitai_search` | read | one page of public model search |
| `civitai_inspect` | read | inspect one version; returns the acquire `source_url` |
| `civitai_resource_acquire` | mutate | start a download job for a model/LoRA, or one per resource an image page lists (with its `generation_data`); refuses unsupported base families unless `allow_unsupported_family=true` |
| `resource_records` | read | registered resources: filter and page, including exact `resource_name`, or read one `resource_id` |
| `resource_register` | mutate | register a Civitai-known local checkpoint or LoRA by SHA-256 |
| `generate` | mutate | `mode=template` or `custom_workflow` image submission |
| `generate_from_recipe` | mutate | submit one local image from a saved recipe ID or an unsaved `draft` (exactly one); optional `character` with a recipe ID |
| `recipe_save` | mutate | save a recipe generation's canonical PNG and optionally share the style with Discord `/draw`; returns `recipe_id`, `revision`, and `shared_style` |
| `image_to_video` | mutate | animate one canonical Gallery still with the fixed local video profile |
| `job_status` | read | generation job status, no wait |
| `wait_for_job` | read | bounded wait for generation, training or download jobs |
| `cancel_job` | mutate | cancel a queued generation |
| `list_resources` | read | Backend-host model files and generation forms |
| `deliver_to_discord` | mutate | post a completed job to an allowlisted channel |
| `gallery_search` | read | filter/paginate images |
| `gallery_get` | read | one image or artifact; optional PNG bytes |
| `gallery_rerun` | mutate | replay recorded parameters; no revision lineage |
| `publishing_status` | read | Patreon settings, pool, batches and next ready batch for Codex. Per image only `prompt` and `created_at` |
| `publishing_manage` | mutate | approve/withdraw images, create and edit batches and tiers, ready/draft/retry/resolve, reorder the queue, pause/resume; IDs and text only |
| `comfyui_admin` | admin | restart, free_memory or install_node on the configured ComfyUI |
| `prompt_search` | read | discover Prompt Library categories and entries |
| `prompt_write` | mutate | save, archive or restore a Prompt Library category or entry |
| `prompt_compose` | read | resolve and compose supplied Prompt Library fragments |
| `caption_image` | mutate | caption via the configured LLM |
| `lora_training_decision_preflight` | read | training readiness; starts nothing |
| `lora_train_start` | mutate | start training with the preflight recipe |
| `lora_train_job_status` | read | training status and the admitted LoRA resource ID |
| `lora_train_logs` | read | bounded training logs |
| `lora_train_cancel` | mutate | cancel training |
| `lora_dataset_list` | read | list datasets |
| `lora_dataset_inspect` | read | inspect a dataset |
<!-- MCP-CATALOG:END -->

## The one-sentence flow

`civitai_search` → `civitai_inspect` → `civitai_resource_acquire(source=...)` →
`wait_for_job(dl_...)` → `resource_records` → `generate(mode="template",
resource_selection={checkpoint_id, loras:[{resource_id, strength_model, strength_clip}]})`
→ `wait_for_job` → `gallery_get(artifact_id=..., include_content=true)`.

To turn a Civitai image page into a reusable recipe template, follow the skill
`.agents/skills/civitai-to-template/SKILL.md`: acquire the page's resources,
generate a fixed-seed `draft` with `generate_from_recipe`, then keep it with
`recipe_save`. Later images use `generate_from_recipe(recipe_id=..., character=...)`.

To reuse a registered model, find it with `resource_records` and pass its ID to
`generate`; do not download again. Rules for defaults and resource generation are in
[Civitai](civitai.md#generating-from-resource-ids).

When ComfyUI rejects a selected model as unavailable, follow the existing job
ID. The failed job names the affected loader choice in its node diagnostics.
Use the returned hint to restore the model in the configured loader directory
or call `list_resources` and choose an available model for a new request.

## Generate from a saved recipe

Call `generate_from_recipe(recipe_id=...)` with a saved image recipe ID from
the Workbench. The Backend resolves the current revision and checks its pinned
resources before queuing. On acceptance, follow the returned `job_id` with
`wait_for_job(job_id=...)`. Retrieve the original with
`gallery_get(artifact_id=..., include_content=true)` using the completed job's
canonical PNG artifact ID. If admission fails, follow the returned recovery hint.

Pass exactly one of `recipe_id` or `draft` (the recipe inputs without ID, kind
and title). `character` is valid only with `recipe_id`; it replaces the recipe's
replaceable fragments for that image, and the saved recipe stays unchanged. A
recipe with no replaceable part fails with `recipe_has_no_replaceable_part`.
After a draft generation with a fixed seed, `recipe_save(source_artifact_id=...,
recipe_id=..., title=...)` stores its recorded prompt, resources and sampling.
Set `shared_style=true` when the user asks to share a style. Prompt Workbench
can reopen or edit the saved image recipe by ID. Discord users with access to
`/draw` can select the style on the next invocation when its resources are
available. The save response reports the ID, revision and sharing state.

## Animate a Gallery still

Call `image_to_video(source_image_artifact_id=..., motion_prompt=...)` with the
positive canonical artifact ID of a still image and a nonblank motion prompt.
The Backend selects the local Windows video profile. On acceptance the tool
returns the queued job ID. Follow it with `wait_for_job(job_id=...)` or
`job_status(job_id=...)`, then call `gallery_get(artifact_id=...)` with the final
video's canonical artifact ID. The Gallery response includes the MP4 locator
and `video_provenance` with the source artifact ID, profile, seed, execution
target and model resource IDs and hashes. `include_content=true` is reserved
for static PNG reads. A failed job read returns the Backend's recovery hint
when available.

## Rules agents get wrong

- **Wait, do not resubmit.** `wait_for_job` waits at most 50 seconds (higher values
  clamp). `timeout` means "call again with the same ID", never failure. Check an
  existing job ID before submitting again. The client's real call limit is unverified.
- **Two ID namespaces.** Image IDs and canonical artifact IDs are different; never
  pass one as the other. Revisions use `parent_artifact_id`.
- **No silent fallback.** A failed worker job is not retried locally.
- **Explicit LoRA list.** An omitted `loras` keeps the template's loaders; an explicit
  list, including `[]`, is the complete set. Never truncate it
  ([memory](memory/explicit-lora-list-semantics.md)).
- **Revise, don't rerun.** A revision is a new `generate` with `revision_context`
  (same `request_ref`, new `brief_revision`, `parent_artifact_id`). `gallery_rerun`
  replays parameters and creates no lineage.
- **Compose supplied fragments.** Pass positive and negative fragment arrays
  to `prompt_compose`. A literal fragment looks like
  `{"kind":"literal","snapshot":"a ceramic cup"}`. Save recipes in the
  Workbench. Use `prompt_write` to manage categories and entries with their
  current revision and ETag.
- **Health is reachability only.** It does not prove the loaded Backend version,
  worker model/node parity or that a generation will work.
- **PNG bytes.** `gallery_get(artifact_id, include_content=true)` returns one static
  PNG up to 2 MiB / 2048 px a side; the MCP server must see the host Gallery.

## Publishing tools

`publishing_status` identifies Codex as the scheduler. Its `next_run.batch_id`
is the first ready batch. The legacy Backend time fields do not specify
an execution time. Follow the [project Skill](../publisher/codex/patreon-publish/SKILL.md)
for publication. MCP returns the queue state plus `images`, a map of image ID to
`{prompt, created_at}` read from the Gallery; it never returns image paths, URLs or
bytes, so group images by prompt and refer to them by ID. `publishing_manage` takes an
`action` and the IDs and text it requires. Use `image_ids` for approval and
atomic withdrawal. Use `batch_id` with `append`, `set_images`, `rename`,
`set_tier` or `clear_tier`. An empty `image_ids` list with `set_images`
returns every member to the pool. `clear_tier` restores the default tier.
Use `batch_ids` for queue ordering. Both `retry` and `resolve` require a positive
`expected_attempt_id`. Read the batch's `recovery_attempt_id` from `publishing_status` first.
A published resolution requires `published=true` and the Patreon `post_url`.
With [publishing folders](publishing-folders.md), `image_ids` describes the working
selection. The separate `upload` includes the captured order, count, title, tier and
time. A null ID is a folder-only file. A captured image can still publish even
when moved or withdrawn. Check `captured_batches` for the affected sources and
`folder_error` for pending disk work. A negative resolution of a folder attempt
returns it to draft until the owner authorizes it again.
The Backend returns stable error codes and recovery hints.
[Publishing operations](publishing.md)

## Changing the tool list

Add the intent and risk to `tool_catalog.py`; `server.py` registers it. Update this
catalog block and verify tool discovery with the registered MCP server. Offline tests call
the real registered wrappers and mock only transport or services below them.
See [AGENTS.md](../AGENTS.md#verification) for test commands.

Run real-machine checks through the registered Codex MCP server against the
Windows-local Backend and Gallery. The [Phase 4 live record](tasks/p4-03-windows-local-exit/task.md)
documents the image, short video and original artifact retrieval checks.
Phase 2 evidence records calls made by the retired Mac driver.
See the [Windows audit](mcp-windows-audit.md) for per-tool checks and for product
checks that require another entry point.
