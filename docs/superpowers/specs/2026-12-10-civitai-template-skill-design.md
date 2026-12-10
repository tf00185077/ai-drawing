# Civitai-to-template skill: design

Status: reviewed by a builder check; awaiting owner approval, 2026-12-10.

## Intent

The owner builds reusable image templates from Civitai pages. Today every step is
a separate instruction to the agent: acquire, wait, generate, inspect, change the
character, discuss which prompt words matter, save. The owner wants to say one
sentence, for example "turn the resources on this Civitai page into a reusable
template", and have the agent run the steps in order, stopping only where the
owner's judgment is needed.

The skill runs in **Codex** and **Claude Code**, both working in this repository
with MCP connected.

## The flow the owner described

1. **Acquire.** The owner gives a Civitai page (model or image, `civitai.com` or
   `civitai.red`). The agent acquires only the missing resources.
2. **Reproduce.** The agent generates an image that matches the source image, using
   the same resources and the source image's prompt and settings. The owner
   confirms it looks right.
3. **Adapt.** The owner names their own character. The agent splits the prompt into
   words to keep (LoRA trigger words, style keywords, quality tags) and words to
   replace (character, scene), shows that split, and asks the owner to confirm it
   before generating. The owner can iterate.
4. **Save.** When the owner is satisfied, the agent saves resources, prompt and
   settings as one reusable template, with the keep/replace split preserved so a
   later run only asks for the new character.

Every step that spends real time or disk (a large download, a generation) or needs
taste (does it match, which words to keep, is it done) is a confirmation point.

## Goals

- One sentence starts the whole flow; the agent asks for the next decision instead
  of waiting to be told the next tool.
- The order and the waiting rules in [docs/mcp.md](../../mcp.md) (wait on the same
  job ID, never resubmit, explicit LoRA lists, two ID namespaces) are followed
  without the owner restating them.
- A saved template can be reused later by name: "use template X with character Y".
- Unsupported model families are detected **before** a download, not after.

## Non-goals

- Fully automatic runs with no owner checkpoints. The taste decisions stay with
  the owner.
- Supporting every model family automatically (see Model families).
- A Backend pipeline endpoint that runs the whole flow server-side.
- Changes to Discord delivery, LoRA training, video or the remote worker.

## Anti-goals (would make this a failure even if it works)

- The agent silently drops or rewrites LoRA trigger words.
- The agent downloads many gigabytes for a model family it cannot generate.
- The agent resubmits generations or downloads after a timeout instead of waiting.
- A template that does not regenerate the confirmed image when replayed with the
  same character and seed.

## Approaches considered

1. **Skill guides the agent; two small MCP additions (chosen).** The skill is an
   ordered playbook over existing MCP tools. MCP gains the source image's
   generation data and a way to generate from and save templates. Keeps every
   owner decision point natural. Relies on the agent following the playbook.
2. **One Backend "build a template" tool.** Order is guaranteed in code, but one
   call cannot pause for the owner's prompt and likeness decisions. Rejected.
3. **Skill plus scripts calling the Backend HTTP API directly.** Duplicates the
   MCP surface and its error handling and bypasses the agent-facing contract.
   Rejected.

The owner chose approach 1.

## Model families (owner decision: A first, B as fallback)

Generation uses fixed ComfyUI graphs in `backend/workflows/`, each declaring one
`model_family` in its `.meta.json` (today: `sdxl`, `anima`, `qwen_image`,
`qwen_image_edit`, `wan`). A family needs its own graph because loaders, text
encoder, VAE and sampler settings differ.

- **A (default).** Before acquiring, the agent reads each resource's Civitai base
  model and checks that a workflow for its family exists. If yes, continue.
- **B (fallback, with owner consent).** If no workflow exists, the agent stops and
  says so, with the total download size. With the owner's yes, it acquires the
  resources, installs any missing ComfyUI nodes through `comfyui_admin`, and tries
  a graph through `generate(mode="custom_workflow")`.
- **Graph source and nodes (designer's call).** The agent adapts a published
  example graph (the model page, its creator's notes, or ComfyUI's own examples)
  or writes one; it never runs a downloaded workflow it has not read. Missing
  nodes come only from the ComfyUI Manager registry through `comfyui_admin`,
  never from an arbitrary Git URL.
- **Promotion.** When a B graph produces an image the owner accepts, the agent
  adds it to `backend/workflows/` as a new template with its `.meta.json` and
  adds the base model to `WORKFLOW_FAMILIES`, so the family becomes an A family. This is a repository change shown to the owner as a
  diff; it reaches the running Windows service only through the normal approved
  release (Phase 6.5). Until then, templates for that family cannot be saved
  (recipes require a template workflow).

## Changes

### Skill

- `.agents/skills/civitai-to-template/SKILL.md`: the playbook (Codex reads
  `.agents/skills`). `.claude/skills/civitai-to-template/SKILL.md`: a short pointer
  to the same file, so there is one source.
- Content: trigger phrases, the four steps with their tools, the confirmation
  points, the waiting and ID rules, failure handling per stable error code (for
  example `unauthorized`, `civitai_byte_limit_exceeded`, `virus_scan_not_clean`,
  `civitai_image_resources_unavailable`), and the reuse flow ("use template X with
  character Y").

### MCP and Backend

- **Source generation data.** When `civitai_resource_acquire` receives an image
  page, its response also carries the image's published generation data (prompt,
  negative prompt, seed, sampler, scheduler, steps, CFG, size) when Civitai
  provides it. The same undocumented route already used for the resource list
  returns it as `meta`. When it is absent (as for image 151680824), the response
  says so and the skill falls back to trigger words and the version's recommended
  settings, telling the owner the reproduction is approximate.
- **Family check before download, enforced in the Backend** (designer's call).
  `civitai_resource_acquire` refuses resources whose base model has no supported
  family with a stable code, listing each resource, its family and size, unless
  the call carries an explicit consent flag (path B). "Supported" means a
  `txt2img` template exists for the family, not just any `.meta.json` (the only
  `qwen_image` graph needs a pose image). Family mapping is `WORKFLOW_FAMILIES`
  in `backend/app/services/resource_records.py`.
- **Generate from a draft template.** `generate_from_recipe` accepts either a saved
  `recipe_id` or an unsaved draft (`ImageRecipeInputs`), matching the Backend's
  existing `POST /api/recipes/generate`. Generating through a draft records the
  recipe source on the artifact, which is what makes step 4 exact.
- **Save a template.** A new MCP tool saves a completed artifact as a recipe
  through the existing `POST /api/recipes/from-artifact` (fixed seed required).
  Templates are the Backend's image recipes, so they also appear in the Workbench.
- **Keep/replace split.** The recipe must record which prompt fragments are kept
  and which are the replaceable character part, so reuse only asks for the
  character. How to record it (a fragment marker, Prompt Library entries for kept
  words, or a recipe variable) is the builder's call. The Workbench only has to
  preserve it across `PUT /api/recipes/{id}` and replay; showing or editing it in
  the Workbench is out of scope (designer's call: no frontend work).
- **Reuse.** "Use template X with character Y" generates from the saved recipe with
  only the replaceable part changed. If this needs a recipe read tool or an
  override on `generate_from_recipe`, add the smallest one.

Keep `tool_catalog.py`, server registration and the catalog block in
[docs/mcp.md](../../mcp.md) aligned for every tool change.

## Owner decisions after review (2026-12-10)

- **Exit scope: supported families only.** The exit counts runs on families that
  already have a `txt2img` template (SDXL, Illustrious, Pony, NoobAI, Anima). Path B
  stays in the skill and ends at an image the owner accepts from
  `custom_workflow`; promoting a new family (for example Krea 2) is separate work.
  Image 151680824 is therefore a path-B example, not an exit run.
- **Reproduction is judged by the result.** The owner does not require any
  particular setting to be copied; the reproduced image must look the same as the
  source. The agent applies every published setting the system supports (prompt,
  negative prompt, seed, sampler, scheduler, steps, CFG, size). It names any
  published setting it could not apply (clip skip, hires fix, ADetailer,
  embeddings, VAE override, `BREAK`) so the owner knows why a result differs.
  The First check reproduces real pages of the supported families and records
  which unapplied settings actually prevent a match; only those are added to the
  templates and recipe schema in this work (clip skip is the expected candidate).

## Constraints

- Keys stay in `CIVITAI_API_KEY_FILE`; never in prompts, logs or MCP results.
- Downloads keep every existing safety gate (SHA-256, size, `.safetensors`, clean
  virus scan, no overwrite). The per-file cap is now 40 GiB.
- The resource list and generation data come from an undocumented Civitai route;
  a shape change must fail closed with a stable code, never guess.
- The repository's phase rules apply: this is new scope, so it needs a roadmap
  entry with a First check and an exit of 3 consecutive real runs with zero manual
  fixes, verified on the Windows host through MCP.
- Owner confirmations and Adapt iterations are designed steps of this flow, not
  manual fixes; a manual fix is still any workaround, retry or call outside MCP
  (designer's call). "Regenerates the confirmed image" means a replay with the same
  seed, settings and character yields the same image by eye; byte identity is not
  required.
- Baseline: the uncommitted image-page acquisition, `civitai.red` support, the
  `sizeKB` float fix and the 40 GiB cap are committed before this work starts.
- Tests: one per new business rule (generation data passthrough, family check
  before download, draft generation recording, save, keep/replace survival).
  No tests for the skill text itself.

## Left to the builder

- Tool names and response shapes for the new or extended tools.
- How the keep/replace split is stored.
- How the agent classifies prompt words (trigger words come from the version's
  `trainedWords`; style keywords are the agent's proposal for the owner to confirm).
- Where the roadmap entry sits relative to the pending Phase 6.5 verification.

## Known example

Image 151680824 lists a Krea 2 Turbo checkpoint and two Krea 2 LoRAs. Krea 2 has no
workflow today, so this page exercises path B. Its generation data is not
published, so it also exercises the approximate-reproduction fallback.
