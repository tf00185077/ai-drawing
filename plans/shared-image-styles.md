# Shared Image Styles Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan. Draft task specs after the Windows First check. Use checkbox steps in those specs.

**Goal.** Save a style once through MCP or Prompt Workbench and use that exact image recipe from Workbench and Discord `/draw` without restarting or registering anything by hand.

**Architecture.** FastAPI owns the single versioned `kind: "image"` document, asset binding and generation job. MCP and Workbench write that document through existing recipe APIs. Discord reads the same document and submits temporary overrides through the Backend's saved-recipe generation path.

**Tech stack.** Existing FastAPI and SQLite Backend, Git-checkout recipe files, Python MCP and Discord Bot, React/Vite Workbench, Windows-local CUDA ComfyUI.

**Spec.** The owner request is in [requirements](shared-image-styles.req.md). The phase proposal and product design are included below for review together.

## Motivation and purpose

Phase 8 provides draft generation and `recipe_save`, which writes a reusable `ImageRecipe`. Workbench can open this recipe. Discord currently lists `MigratedPreset` records via `/api/style-presets/` and composes them via `/api/style-presets/{id}/compose`. This split means a style can be saved successfully yet remain absent from Discord. The legacy format also uses profile and workflow references that do not match the recipe form and verified resource binding used by Workbench.

The owner wants to start a fresh shared style library. A style saved by an agent should carry its full generation settings into both interfaces. Workbench should be able to author a new style or make a durable edit to the same saved style. Discord should start with the recipe settings and apply edits to one draw. One ID and revision should identify the recipe used to create the result.

The Windows live inventory found `001` selectable with every required file visible to its Krea 2 graph. The earlier cleanup kept `001` active and archived the 13 incomplete entries. The later fresh-start request says to take the legacy preset resources out. The retirement scope includes `001`. Preserve its original graph and recipe bytes in the recovery copy. Build and demonstrate new styles on recipe-capable workflows. Editable Krea 2 support is separate. [Windows live inventory](#windows-inventory-before-the-plan) · [Fresh-start request](shared-image-styles.req.md#current-request)

## Proposed successor phase

- **Role.** Close the MCP save, Discord draw and Prompt Workbench authoring loop for shared image styles.
- **Depends on.** Complete Phase 8 acceptance first, including its own First check and exit. The [owner acceptance record](../docs/PROGRESS.md#phase-8-owner-acceptance) records the result and permission to implement against an isolated Windows candidate before the local cutover. Use the existing Windows stack and Phase 6.5 approved release intake.
- **Scope.** Mark an image recipe as a shared style through normal MCP or Workbench saves. Read current saved settings in Discord and Workbench. Apply Discord edits per job. Create, modify, archive and restore styles through Workbench. Demonstrate Gallery readback and retire the legacy preset path.
- **Remove.** Remove the legacy schema and catalog branch, `/api/style-presets/` and its compose route, Workbench's migrated-preset compose/replay and Discord's profile selection path after the replacement passes on Windows. Move legacy recipe data and the `style_presets/` tree to a frozen recovery copy outside the active roots. Retire only named workflow files exclusively used by those records. Keep ordinary image recipes, prompt drafts, shared generation workflows, models, Gallery and the delivery ledger. The [retirement inventory](#legacy-retirement-inventory) names the code, data and references to remove or freeze.
- **Unknowns.** Actual production Backend, Bot and registered MCP revisions and bindings. Availability and timing of a saved style in a real Discord interaction. Effective modal dimensions, count, seed handling and canonical capture for a resource-bound batch. References to legacy profiles and workflow sidecars in the live checkout and release handoff.
- **First check.** Hand-run the baseline below before writing task specs. Record the starting manual-fix count.
- **Exit.** Three consecutive Windows-local runs of the fixed acceptance flow below with zero manual fixes and canonical Gallery original retrieval. Show a passing closed loop and a tested retirement/rollback on the approved candidates.
- **Demo.** After cutover, the fresh Discord library is empty until the first shared save. CTY asks the agent to save a new style, chooses it from a fresh `/draw` invocation and edits a prompt and dimensions, receives the result through the existing `/result` command, then edits the same style in Workbench and creates a second style through the UI. The next draw sees the saved revision and the newly authored style.

## Product contract

### One style record

Use `shared_style: bool = false` on the stored `ImageRecipe` and its summary. It is a designation on a normal image recipe. Existing image recipes have a false default and retain their IDs. Save with `shared_style=true` when the owner asks to save a style for reuse. All eligible styles appear to users already permitted to invoke `/draw` in the configured guild. The Workbench sharing control should make that audience clear.

- MCP extends `recipe_save(source_artifact_id, recipe_id, title, shared_style=False)` and its existing `POST /api/recipes/from-artifact` payload with this boolean. A successful explicitly shared save returns the recipe ID, revision and sharing state after the atomic write. Use the existing exact resource acquisition and recipe draft generation tools if a request starts with model resources. Save the canonical artifact and its ordered resource IDs, LoRA strengths, hashes, template, prompt fragments, replaceable part and sampling. Missing or unsupported resource combinations return the existing actionable error. Reuse the existing artifact eligibility rules and report any agent-only workflow step before doing it.
- Workbench lists and loads all recipes through its normal catalog. Add a shared-style filter and a sharing control on image recipe creation and editing. A user can create an image style from the editor with a complete recipe form or from an eligible result, then reload and edit the same ID. Save via existing create/update/from-artifact APIs, with current revision and ETag on update. Edits that omit the new field retain the stored value. Existing character-slot preservation remains in effect.
- Extend both the API's `archive_only` comparison in `backend/app/api/prompt_recipes.py` and the matching `RecipeStore.update` comparison in `backend/app/services/prompt_recipes.py` to recognize pure changes to `archived` and `shared_style`. Hold ID and revision/ETag requirements and increment the revision normally. Toggling either field alone preserves resource pins and does not rebind or hash files. Unsharing or archiving always works when a model is missing. Sharing or restoring an incomplete record marks its intended state, and readiness keeps it out of Discord until the resource is restored. An edit to content or resource selection uses the normal validation path. Workbench still opens archived entries for management.
- `GET /api/recipes?shared_styles=true` returns summaries of currently shared, unarchived, ready image recipes from the same store. Normal Workbench listing retains its existing records. An optional `include_style_readiness=true` projection attaches the same readiness result to shared records for Workbench management. Factor the form checks from `_prepare_image` around `build_generation_forms` and a single ComfyUI capability snapshot per request. Reuse `resolve_selection` with the recipe's `verify_resource_hash(measure=False)` callback, eligible resource rows in `installed` or `available` status, configured-root checks, loader visibility and fixed components from that snapshot. Browse uses recorded or cached byte evidence. Missing rows, pins, roots or loader files use `recipe_resource_mismatch`. Absent cache/measurement evidence uses `recipe_resource_unmeasured`. Missing or incompatible forms use `recipe_incompatible_template`. Workbench shows the common code and hint while Discord filters that record out. Submit reruns existing verification against the latest state. An unavailable inventory returns a recoverable error distinct from an empty library.
- Reads are fresh. Opening `/draw` or refreshing the Workbench style picker reads the Backend again. A successful API write becomes visible on the next fresh read from the running Backend, Bot and Workbench. Existing open dialogs may require refresh. No duplicate recipe, local Bot manifest, manual file copy, restart or deploy belongs to routine saves or edits.

### A Discord draw uses the selected style revision

Fetch the typed summary per invocation and current image recipe detail when selected. Paginate the Discord select at 25 options with stable title/ID ordering. Map short per-view option keys to canonical recipe IDs. Initialize positive and negative prompts and dimensions from the selected recipe. Keep the current image count control (1–8, default 4) and the established `/draw` then `/result` job flow. Remove the `execution_target` option from the image `/draw` signature, since the recipe path is Windows-local, and resync its guild definition during the one-time Bot update. Fixed video commands keep their existing signatures. Reject an overlong saved prompt with an actionable message before opening the modal. Acknowledge interactions within Discord's interaction window, deferring when possible and keeping the modal itself as an initial response.

An empty ready-style list gets an ephemeral message directing the caller to save a shared style through the agent or Workbench. Create a select only when it has options. A failed catalog or model-inventory read gets a separate temporary-unavailability message.

Add an explicit server-side draw branch to `POST /api/recipes/generate`:

```json
{
  "recipe_id": "night-ink",
  "draw_overrides": {
    "expected_revision": 2,
    "positive_prompt": "watercolor, a rider",
    "negative_prompt": "",
    "width": 768,
    "height": 1152,
    "count": 2
  }
}
```

Use a strict `SharedStyleDrawSubmit(recipe_id, draw_overrides)` as a third request variant with required `draw_overrides`. The draw variant excludes `character` and `draft`. Accept only the displayed positive and negative prompt, dimensions and count, plus the selected revision. Dimensions keep the existing Discord 256–2048 limits and must pass the recipe workflow's size rules. Preserve original fragments when the corresponding rendered prompt is unchanged. Treat a blank negative field as intentionally empty. Use the recipe prompt fragment parser for edited text, and record the effective prompt. Retain any marked character fragments still present in the effective positive lane. Keep template, ordered model/LoRA pins and strengths, sampler, scheduler, steps, CFG and denoise from the saved revision. The Discord path keeps its random-seed behavior. The ordinary MCP saved-recipe path keeps the stored seed policy, optional character replacement and one-image behavior.

The Backend rereads the document on submit and rejects unshared, archived, missing, stale or incompatible recipes before job admission. A stale revision returns `recipe_revision_conflict` and a reopen hint so no newer revision is applied silently. A pin or loader failure results in an actionable error before queueing. The Bot preserves Backend error codes and recognizes documented pre-admission rejections for this branch, including 409 results. Transport or ambiguous errors retain existing admission semantics. An accepted request returns the existing job ID and captures the effective settings and source recipe ID/revision. Per-draw edits leave the saved revision and defaults unchanged.

For all Discord draws, construct an effective request and initial recipe-source snapshot with `seed_policy: "random"` and no seed before binding. Validate and bind one local single-image request through the existing resource-ID path. For count 1, enqueue that single request with the existing server-allocated random seed. For counts 2–8 use a narrowly scoped Backend-only adapter for the existing atomic independent-batch enqueue in `backend/app/core/queue.py`. Each child gets detached verified bindings, one image, an independent random seed and its own recipe-source snapshot. Existing effective capture records the actual compiled seed as a fixed decimal string for each saved original. Retain one public job ID and canonical PNG capture per completed child. Preserve the current single-image guard for ordinary callers. The public recipe request does not accept raw graph, model overrides, execution-target overrides or an internal batch bypass.

### One-time transition and legacy retirement

Use one coordinated production activation after isolated Windows rehearsal. The old Bot calls only the legacy routes, and normal release activation switches Backend code separately from the Bot, MCP binding and Workbench build. The operator drains the old Bot and shared-style clients before the Backend swap and opens the new client set together. Confirm the exact combination in rehearsal.

| Set | Backend | Bot | Registered MCP | Workbench |
| --- | --- | --- | --- | --- |
| Incumbent | Record its exact active release | Current legacy picker | Current installed registration and a fresh stdio session | Current served frontend build and API target |
| Candidate | Shared recipe API with legacy data retired | New shared picker and draw contract | Candidate `recipe_save` and tool catalog bound to the candidate Backend | Candidate frontend build served against the same Backend |
| Recovery after new-format image recipe writes | Reuse the shared candidate source with the latest exported data. If a code defect prevents recovery, prepare a fix-forward revision based on that source. | New Bot against the shared APIs | Shared-capable binding paired to the recovery Backend | Shared-capable frontend paired to the recovery Backend |

1. Record the incumbent set. Export live recipes with the Phase 6.5 export path before proposing a release and commit the live recipe changes or their deliberate retirement in the exact candidate. Inventory active/archived records, named graphs and replay sidecars. The export patch covers recipes. The release handoff separately carries forward `backend/workflows/`. Capture `style_presets/agent/workflows/` and all other old data separately. Back up exact legacy bytes with paths and digests outside active roots. A handoff conflict holds the candidate and preserves the incumbent.
2. The implementer rehearses the full replacement against one isolated Windows candidate store, then restores its exported pre-field and shared recipes into an isolated copy of the same candidate source and verifies both can be read. Stage retirement in the same candidate as the new Backend routes so strict recipe scans never encounter retired documents. Review the source and fallback sets, workflow and recipe inventories, and exact Git revision for production approval. Prefer the single cutover because the owner chose a fresh library and the interim legacy library is unnecessary once the replacement passes on Windows.
3. Drain the incumbent Bot and pause client submissions and recipe writes while switching. Back up the Bot ledger and adjacent checkpoint as a verified pair, test the binding change on an isolated copy, and preserve attempts, receipts and holds. Activate the exact approved Backend using the existing service registration. The held-release probe uses reads only. The launcher confirms the Backend and opens its admission before the remaining client steps. Keep the clients paused independently while checking the catalog, Gallery and client API targets. Serve the matching Workbench build, rebind the registered MCP to the candidate source and verify it in a fresh stdio session, and start the same Bot app in UTF-8 and verify the resynced guild command. Resume operator-driven writes and a real draw after pairing, then reopen routine use. Future writes leave these processes and bindings active.
4. A failed unconfirmed Backend trial uses the existing automatic predecessor rollback. If the Backend is already confirmed and pairing fails before new-format image recipe writes, leave the clients paused and use the rehearsed exact-revision recovery via the approved release intake to restore the incumbent pairing. Once the candidate writes any image recipe, its file contains `shared_style` even when the value is false. Export the latest live recipes into a new exact approved recovery revision based on the shared candidate source, align the three clients and use the normal release intake. The incumbent's strict reader rejects the new field. Preserve the latest ledger history on every rebind. Keep clients paused until pairing and recovery checks pass. The retirement backup can restore the legacy data if an explicitly approved recovery calls for it.

### Legacy retirement inventory

- **Backend.** Remove `backend/app/api/style_presets.py` and its registration in `backend/app/main.py`, `backend/app/core/style_presets.py`, `backend/app/schemas/style_presets.py`, `backend/app/services/style_preset_workflows.py`, and exclusive `MigratedPreset`, `RecipeReplayRequest`, `list_migrated_presets`, `style_preset_for_recipe`, compose/replay branches and imports. Keep the draft and image compose paths. Remove the obsolete `COPY style_presets` from `backend/Dockerfile`. Remove the legacy-only `backend/tests/test_recipe_presets.py` and the legacy-specific cases/imports in `backend/tests/test_prompt_recipes.py`, `backend/tests/test_queue.py` and `backend/tests/test_multi_lora.py`. Preserve unrelated recipe, queue and multi-LoRA tests.
- **Clients.** Remove Bot legacy compose, profile picker and API calls. Remove exclusive Workbench replay UI, preset branch and preset types from `frontend/src/types/api.ts`. Preserve `/result`, fixed-video and operator delivery.
- **Data.** Copy the entire existing `style_presets/` tree, including human notes, documentation, manifests, index and graph sidecars, plus all `kind: "preset"` records and exclusive named workflow files such as `style_001.json`, into recovery before removing their active copies. Git history retains tracked versions. The verified recovery copy also covers live and untracked bytes. Keep any named graph still referenced by an image recipe or other supported caller. Keep historic Phase 6 evidence in place.
- **Docs.** Repair current references in `README.md`, `AGENTS.md`, the router and recipe-data lists in `docs/ARCHITECTURE.md`, `backend/workflows/README.md`, `docs/prompt-dashboard.md`, `docs/setup.md`, `discord-bot/README.md` and the MCP style expectation memory. Mark old preset routes as retired in `docs/mcp-windows-audit.md` and `docs/backend-windows-audit.md`, and link those entries to historic Phase 6 evidence.

## Global constraints

- Follow [AGENTS](../AGENTS.md), [phase rules](../docs/roadmap/ROADMAP.md#phase-rules), [operating policy](../docs/OPERATING-POLICY.md), and the [verification decisions](../docs/decisions/verification.md). Keep Phase 3 and 3.5 paused.
- The active Windows service checkout owns live recipe files. Use exact-revision release approval for changes to running code. The owner requests a plan and Claude review in this turn. Execution and service activation are separate actions.
- Keep Discord fixed-video and operator delivery behavior, Gallery jobs and originals, prompt drafts and normal image recipes. The first shared release retains the existing Discord `/result` flow. Run any actual result message only in an explicitly authorized channel.
- After CTY adopts this proposed successor and scope, add it to `docs/roadmap/ROADMAP.md` and record the scope/order in `docs/decisions/roadmap.md`. Create `docs/roadmap/PHASE-9.md` with the adopted verification scope. Update `docs/CURRENT.md` only when the phase becomes active after Phase 8. Update `AGENTS.md#what-tests-to-keep` to include the approved shared-style business rules for Backend, MCP, Workbench and Discord. That narrow addition covers Discord selection, confirmed rejection and forwarding of overrides for shared styles. The existing unrelated Discord tests stay outside the phase.
- One focused test per changed business rule under the adopted scope. Keep schema, doc, migration, parity and harness tests outside the scope. Use the Windows test policy, compare existing failures against unchanged `main` and test normal Discord and Workbench entry points in live acceptance.

## Windows First check

Before task specs, compare the live catalog with the authoring checkout. Record the archive states and named workflows plus the pre-release recipe export described above. Hand-run the smallest current paths on Windows with one supported recipe-capable workflow and exact installed checkpoint/LoRA resources. Record Backend, Bot, MCP and Workbench identity and API target. If the production binding lacks `recipe_save`, record that block and use the registered MCP, Workbench and an authorized trial Bot against the same Windows-isolated Phase 8 Backend and store. If the trial Bot is unavailable, record the live same-store discovery step as blocked and the legacy API filter as static evidence. A comparison between two different recipe stores cannot establish the live discovery gap.

1. Generate a fixed-seed draft through MCP, wait on its job ID, retrieve its `SaveImage` PNG, and save it through `recipe_save`. Open the exact ID in the real Workbench UI and inspect its saved inputs. Invoke the normal Discord picker and record that the new image recipe is absent.
2. On the incumbent native Bot, inspect the existing modal defaults and the old save-to-draw mapping. With the owner's authorized test channel, use the loadable `001` as the legacy comparator. Record its named graph, sidecar and the effective prompt, dimensions, count and seed behavior from a real draw. Apply no temporary file or schema changes to make a missing path appear green.
3. Record the baseline manual-fix count, complete and blocked steps, output/job IDs, original retrieval, and first observed failure per step. Record the inventory and compatibility/ledger concerns before writing task specs. Fix only blockers or requirements evidenced here. Existing Phase 8 exit criteria stay in Phase 8.

## Implementation increments

These are candidate work slices. Write runnable task specs after the First check confirms what must change.

1. **Saved style contract.** In `backend/app/schemas/prompt_recipes.py`, `backend/app/services/prompt_recipes.py` and `backend/app/api/prompt_recipes.py`, add the persisted opt-in, fresh availability listing and create/update/capture preservation. In `mcp-server/mcp_server/tools/prompt_recipes.py`, expose the optional save argument and result. Update `tool_catalog.py` and `docs/mcp.md` where the tool contract or catalog changes. Update `.agents/skills/civitai-to-template/SKILL.md` to use the explicit shared-save intent and name where that style is available. Prove shared save and immediate discovery with ordered hashes unchanged.
2. **Draw and result path.** In `backend/app/api/prompt_recipes.py` and its schema, add the typed draw request and reuse exact preparation. In `backend/app/core/queue.py` and, if required, `backend/app/services/recipe_capture.py`, scope independent batch admission and preserve per-child canonical capture. In `discord-bot/bot/api_client.py`, `main.py` and `views.py`, add fresh paged discovery, revision-aware prefill and submit, and stable user-facing recovery from stale and unavailable recipes. Preserve the existing result job path. Prove a real changed-size, changed-prompt draw and a count of two under one job.
3. **Workbench authoring.** In `frontend/src/components/prompt-library/PromptWorkbench.tsx`, `RecipeToolbar.tsx`, `GenerationPanel.tsx`, `promptLibraryApi.ts` and the recipe types, reuse current picker, editor, create, update and save-from-result actions. Add shared intent and filtering, resource feedback and refresh. Keep character slots and resource pins on edits and eligible save-from-result. Prove that UI create and edit change the next Discord selection without any process restart.
4. **Windows cutover and retirement.** Verify the staged candidates and paired rollback sequence above. Apply the complete retirement inventory after its callers are covered by the shared path. Keep Phase 6 conversion history as recovery evidence. Keep the original data and binaries recoverable and repeat the shared flow on the retirement candidate.

## Review focus and verification

Use the first check to choose focused tests for these business rules. Bind test fixtures to isolated Windows scratch data as described in AGENTS.

| Rule | Evidence |
|---|---|
| Explicit style save appears on the next fresh read. Normal or archived recipes stay out of Discord | Backend save and discovery check with one canonical record, then actual Workbench and Discord discovery |
| Discord edits apply to the accepted draw only | Verify the effective prompt, dimensions and count in the queue request and Gallery metadata, then read back the unchanged saved JSON and revision |
| Stale, archived, unshared or missing-resource selection fails before any job | Confirm stable error and healthy Bot admission on next command. Verify a resource can be restored without a restart |
| A missing model cannot block cancellation of sharing | Unshare an unavailable style with a valid ETag, confirm the new revision and unchanged resource pins, and confirm the style is no longer shared |
| Batch keeps one public job ID and original per child | A two-image run records exact pins, effective seeds and source revision. The existing single-image MCP flow still generates. |
| Workbench adds and edits the same style | Workbench's normal UI creates a second style and updates the first. Discord reads each change on the next open. |

Run selected Backend, MCP, Workbench and Discord checks for the new behavior in their owning slice after the scope update above. Run applicable suites and the frontend build once on the final Windows candidate per [verification decisions](../docs/decisions/verification.md). Record existing Windows baseline failures separately.

For each of three consecutive real runs use a fresh style ID, a prepared supported workflow with verified resources, and a valid native Backend, GPU, MCP, Workbench and Discord binding. Fix the fixture and authorized channel before the series:

1. Give the agent a saved-style request. Use only registered MCP tools for acquisition if needed, draft generation, same-ID waits, canonical retrieval and shared save. Record the ID and revision.
2. Load that recipe in the Workbench. Open a fresh `/draw` in the test guild, choose the same ID, change the prompt and size, and submit. The series includes a count-of-two case. Retrieve via `/result` and verify canonical original bytes, recorded revisions, effective sizes and unchanged saved defaults.
3. Edit the style in Workbench, save, and reopen `/draw` to verify the new saved settings. Create a second style through Workbench and verify both clients can load it and the Bot can generate from it. Record unchanged Backend, ComfyUI, Bot, MCP and frontend process or served-build identity across all routine activity. No configuration edits or deployment are needed per style.

These are designed client interactions. Any out-of-contract API or file workaround, unintended retry, manual resource repair, process restart or duplicate submit between request and result counts as a manual fix and resets the series. A same-ID status read is part of the normal path. Report offline checks, live services, GPU generation and artifact retrieval separately, with exact source revisions and small redacted receipts.

## Windows inventory before the plan

Read-only checks on 2026-12-10 Asia/Taipei against the running Windows Backend, then on approved revision `75418e7818b8`:

| Probe | Observed result |
| --- | --- |
| `GET /api/style-presets/` | `["001"]` |
| `GET /api/recipes` filtered to `kind=preset` | The live checkout had 14 records. Only `preset-001` was unarchived. |
| Composed all 30 legacy profiles and compared effective loaders with ComfyUI `/object_info` | The single `001` profile had all referenced files. Every one of the other 29 profiles lacked a file. Examples include `anima_baseV10.safetensors`, `aMixIllustrious_aMix.safetensors` and `sdxlUnstableDiffusers_nihilmania.safetensors`. |
| `GET /api/workflow-catalog/generation-forms` | `style_001` has no recipe-capable form. |

These are live observations. The authoring checkout's archived flags can lag until the recipe export. The inventory tests files and catalog visibility. It does not count toward either phase's First check or generation series.
