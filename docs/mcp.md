# MCP server

A stdio MCP server for agents. Most tools call the Backend; `comfyui_admin` calls
the configured ComfyUI directly and `deliver_to_discord` calls the bot. The tool
list, arguments and risk labels live in `mcp-server/mcp_server/tool_catalog.py`
and the client's discovered schemas; this page keeps how to use them.

## Install and connect

```bash
cd mcp-server && uv sync        # Python 3.10+; or: python -m pip install -e .
```

Set the client's stdio `command` to the absolute path to
`scripts/run-mcp-server.sh`, with an empty `args` list (Windows:
`scripts\run-mcp-server.bat`). The Unix script is tracked as executable and
selects `mcp-server` relative to itself, so the client can start it directly
from any working directory. `uv` must be on the client's `PATH`. Reload the
client after changes.

Configuration comes only from the process environment (not `.env`), in
`mcp_server/config.py`: `MCP_BACKEND_API_URL` (default `http://127.0.0.1:8001`;
use `8000` without Docker), `MCP_COMFYUI_API_URL` (direct admin only),
`MCP_GALLERY_DIR` (host Gallery path; always set it), `MCP_DISCORD_OPERATOR_URL`,
`MCP_DISCORD_OPERATOR_TOKEN`.

For the configured Mac deployment, set `MCP_BACKEND_API_URL=http://127.0.0.1:8001`
and `MCP_GALLERY_DIR=/Volumes/AI-Drawing-16T/ai-drawing/gallery` in the client's
server environment. Use the Backend's effective Gallery root for other deployments.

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
| `health` | read | Backend, Backend-local ComfyUI and worker reachability |
| `list_workers` | read | the configured worker, configuration separate from observation |
| `civitai_source_info` | read | inspect source image metadata (to be removed in p2-14) |
| `civitai_search` | read | one page of public model search |
| `civitai_inspect` | read | inspect one version; returns the acquire `source_url` |
| `civitai_resource_acquire` | mutate | start a download job for a model/LoRA |
| `civitai_resource_status` | read | acquisition status (to be removed in p2-14) |
| `resource_records` | read | registered resources: list/filter/page or one `resource_id` |
| `resource_register` | mutate | register a local file by hash (frozen p2-09 WIP, unreviewed) |
| `generate` | mutate | `mode=template` or `custom_workflow` image submission |
| `job_status` | read | generation job status, no wait |
| `wait_for_job` | read | bounded wait for generation, training or download jobs |
| `cancel_job` | mutate | cancel a queued generation |
| `list_resources` | read | Backend-host model files and generation forms |
| `deliver_to_discord` | mutate | post a completed job to an allowlisted channel |
| `gallery_search` | read | filter/paginate images |
| `gallery_get` | read | one image or artifact; optional PNG bytes |
| `gallery_rerun` | mutate | replay recorded parameters; no revision lineage |
| `comfyui_admin` | admin | restart, free_memory or install_node on the configured ComfyUI |
| `style_preset_save` | mutate | save from fields or from a successful job |
| `style_preset_get` | read | list presets or read one |
| `style_preset_compose` | read | build generation fields without submitting |
| `style_preset_test` | mutate | replay a saved graph verbatim |
| `prompt_search` | read | prompt library catalog/category/query |
| `prompt_write` | mutate | save, archive or restore |
| `prompt_compose` | read | pure composition; never saves |
| `caption_image` | mutate | caption via the configured LLM |
| `lora_training_decision_preflight` | read | training readiness; starts nothing |
| `lora_train_start` | mutate | start training with the preflight recipe |
| `lora_train_job_status` | read | training status |
| `lora_train_logs` | read | bounded training logs |
| `lora_train_cancel` | mutate | cancel training |
| `lora_dataset_list` | read | list datasets |
| `lora_dataset_inspect` | read | inspect a dataset |
| `lora_train_smoke_test` | mutate | one smoke generation after training |
<!-- MCP-CATALOG:END -->

## The one-sentence flow

`civitai_search` → `civitai_inspect` → `civitai_resource_acquire(source=...)` →
`wait_for_job(dl_...)` → `resource_records` → `generate(mode="template",
resource_selection={checkpoint_id, loras:[{resource_id, strength_model, strength_clip}]})`
→ `wait_for_job` → `gallery_get(artifact_id=..., include_content=true)`.

To reuse a registered model, find it with `resource_records` and pass its ID to
`generate`; do not download again. Rules for defaults and resource generation are in
[Civitai](civitai.md#generating-from-resource-ids).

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
- **Compose, then save.** `prompt_compose` never saves; save with
  `prompt_write(action=save)` using the returned fragment arrays and the current
  revision/ETag.
- **Health is reachability only.** It does not prove the loaded Backend version,
  worker model/node parity or that a generation will work.
- **PNG bytes.** `gallery_get(artifact_id, include_content=true)` returns one static
  PNG up to 2 MiB / 2048 px a side; the MCP server must see the host Gallery.

## Changing the tool list

Add the intent and risk to `tool_catalog.py`; `server.py` registers it. Update this
catalog block (checked by `test_tool_catalog.py`) and the smoke driver's expected
tool list ([memory](memory/mcp-discovery-runtime-consumers.md)). Tests call the real
registered wrappers and mock only transport or services below them.

```bash
AI_DRAWING_TEST_ROOT="$TMPDIR/ai-drawing-mcp-tests" python -m pytest -c pytest.ini mcp-server/tests -q --timeout=60
```

Real-run driver: `scripts/mcp_smoke_mac.py` (`prepare` then `run`, new output folder
each time).
