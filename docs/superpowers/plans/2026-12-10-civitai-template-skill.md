# Civitai-to-template skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** One owner sentence ("turn this Civitai page into a reusable template") drives acquire → reproduce → adapt → save, with the agent asking only for the owner's decisions.

**Architecture:** A skill (`.agents/skills/civitai-to-template/SKILL.md`, pointed to from `.claude/skills/`) is the ordered playbook over MCP tools. The Backend adds: the source image's generation data on image-page acquisition, a family gate before any download, a keep/replace split on image recipes that survives Workbench saves, and character substitution on recipe generation. MCP exposes draft-recipe generation and a new `recipe_save` tool.

**Tech Stack:** Python 3.11, FastAPI, Pydantic v2, FastMCP (`mcp==1.26.0`), pytest.

**Spec:** [docs/superpowers/specs/2026-12-10-civitai-template-skill-design.md](../specs/2026-12-10-civitai-template-skill-design.md)

## Global Constraints

- Documentation is English only; update the matching topic doc when behavior changes (`docs/civitai.md`, `docs/mcp.md`).
- Keep `mcp-server/mcp_server/tool_catalog.py`, server registration and the catalog block in `docs/mcp.md` aligned.
- Keys stay in `CIVITAI_API_KEY_FILE`; never in prompts, logs, MCP results or commits.
- Every existing download gate stays: SHA-256, size, `.safetensors`, clean virus scan, no overwrite, 40 GiB per file.
- The undocumented `image.getGenerationData` route fails closed with a stable code; never guess.
- Supported family = `workflow_family(base_model)` in `backend/app/services/resource_records.py` is not `None` (today `sdxl 1.0`, `illustrious`, `pony`, `noobai` → `sdxl`; `anima` → `anima`). This plan does not add families.
- Tests: one per new business rule; no tests for schemas, docs, skill text or catalog parity.
- Exit: 3 consecutive real Windows runs through MCP with zero manual fixes, supported families only. Owner confirmations and Adapt iterations are not manual fixes.
- Run commands from the repository root with the verification environment in `AGENTS.md`; `PY` below is a Python with backend + MCP requirements, `mcp==1.26.0` and `pytest-timeout`.

## Review Focus

1. A published prompt with weighted groups that contain commas, e.g. `(red hair, twintails:1.2)`, must become comma-free atoms (`(red hair:1.2)`, `(twintails:1.2)`) instead of failing recipe validation — Task 3 `test_prompt_atoms_split_weighted_groups`.
2. Published settings outside recipe limits (size outside 256–2048, steps > 150, CFG outside 1–30) and unknown keys (`Clip skip`, `Hires upscale`, `ADetailer model`) are reported under `unapplied`, never sent — Task 3 `test_generation_data_normalizes_and_reports_unapplied`.
3. Civitai's key spellings vary (`cfgScale` / `CFG scale`, `Size` as `"832x1216"`) — same test as 2.
4. Reusing a template whose replaceable words were all edited away in the Workbench must fail with `recipe_has_no_replaceable_part`, not silently append the character — Task 5 `test_character_without_remaining_replaceable_part_is_refused`.
5. An image page mixing a supported LoRA with an unsupported checkpoint starts **no** job without consent — Task 4 `test_image_page_with_unsupported_family_starts_no_job`.

---

### Task 1: Commit the accepted baseline

**Files:** the uncommitted changes from 2026-12-10: `backend/app/services/civitai_acquisition.py`, `backend/app/services/civitai_resource_acquire.py`, `backend/app/services/civitai_download_policy.py`, `backend/app/api/civitai_easy.py`, `backend/app/config.py`, `mcp-server/mcp_server/tools/civitai.py`, `backend/tests/test_civitai_image_acquisition.py`, `backend/tests/test_civitai_download_bounds.py`, `docs/civitai.md`, `docs/mcp.md`, `docs/decisions/civitai.md`, the spec and this plan. Never add `backend/auto_draw.db.download-owner.lock`.

- [ ] **Step 1:** Run `PY -m pytest -c pytest.ini backend/tests/test_civitai_image_acquisition.py backend/tests/test_civitai_download_bounds.py -q --timeout=60`. Expected: only `test_civitai_download_bounds.py` failures that also fail on unchanged `main` (2 known).
- [ ] **Step 2: Commit**

```bash
git add <files above>
git commit -m "Acquire every resource of a Civitai image page; accept civitai.red; tolerate sizeKB float noise; 40 GiB cap"
```

### Task 2: Phase 8 entry and First check

**Files:**
- Modify: `docs/roadmap/ROADMAP.md` (add `### Phase 8 — Civitai-to-template skill` after Phase 7)
- Create: `docs/roadmap/PHASE-8.md`
- Create: `docs/tasks/p8-00-first-check/evidence.md`
- Modify: `docs/CURRENT.md` (one paragraph: Phase 8 active)

- [ ] **Step 1:** Write the ROADMAP entry with the phase-rule fields. Role: agent workflow. Depends on: Phase 7 stack, Task 1 baseline. Scope: the spec's Changes section. Remove: the image-page refusal advice in `docs/mcp.md` "one-sentence flow" (replaced by the skill) and the `locator_is_not_a_model` hint for images. Unknowns, riskiest first: whether published generation data reproduces the source image on our templates; which unapplied settings break the match; whether agents follow the playbook order. Exit and Demo as in Global Constraints.
- [ ] **Step 2 (hand run, no code):** On the Windows host, through MCP only, pick 3 Civitai image pages of supported families whose generation data is published (at least one Pony or Illustrious). For each: `civitai_resource_acquire`, `wait_for_job`, then `generate(mode="template", resource_selection=..., prompt=..., seed=..., ...)` with the published settings, `wait_for_job`, `gallery_get`. Record in `evidence.md`: page, published keys, applied keys, owner verdict (matches / differs), the published setting the owner or agent blames for a difference, and every manual fix (the baseline count).
- [ ] **Step 3: Gate.** If any page differs because of a setting the templates cannot apply (expected: clip skip), stop and report to the owner with the evidence; that setting gets its own short task spec before Task 3 continues. Otherwise continue.
- [ ] **Step 4: Commit** `docs: Phase 8 entry and first check evidence`.

### Task 3: Source generation data on image-page acquisition

**Files:**
- Create: `backend/app/services/civitai_generation_data.py`
- Modify: `backend/app/services/civitai_resource_acquire.py` (`resolve_image_resources` → `resolve_image_page`; `_acquire_image` response)
- Test: `backend/tests/test_civitai_generation_data.py`, extend `backend/tests/test_civitai_image_acquisition.py`

**Interfaces:**
- Produces: `split_prompt_atoms(prompt: str) -> list[str]`; `normalize_generation_data(meta: dict | None) -> dict | None` returning `{"prompt": str, "negative_prompt": str, "positive_atoms": list[str], "negative_atoms": list[str], "seed": str | None, "sampler_name": str | None, "scheduler": str | None, "steps": int | None, "cfg": float | None, "width": int | None, "height": int | None, "unapplied": dict[str, Any]}`; `resolve_image_page(image_id: int, *, transport=None) -> dict` with keys `resources` (today's item shape plus `"base_model": str | None` from the tRPC item's `baseModel`, used by Task 4) and `generation_data` (normalized or `None`).
- The image acquisition response gains `"generation_data"` and `"generation_data_status": "published" | "not_published"`.

- [ ] **Step 1: Write the failing tests**

```python
def test_prompt_atoms_split_weighted_groups():
    assert split_prompt_atoms("masterpiece, (red hair, twintails:1.2), BREAK, smile") == [
        "masterpiece", "(red hair:1.2)", "(twintails:1.2)", "smile"]

def test_generation_data_normalizes_and_reports_unapplied():
    data = normalize_generation_data({"prompt": "a, b", "negativePrompt": "c", "seed": 12, "sampler": "DPM++ 2M Karras",
        "steps": 200, "CFG scale": 6, "Size": "832x1216", "Clip skip": 2, "Hires upscale": 1.5})
    assert data["seed"] == "12" and data["sampler_name"] == "dpmpp_2m" and data["scheduler"] == "karras"
    assert (data["width"], data["height"], data["cfg"]) == (832, 1216, 6.0)
    assert data["steps"] is None and data["unapplied"] == {"steps": 200, "Clip skip": 2, "Hires upscale": 1.5}
    assert normalize_generation_data(None) is None
```

Extend the image-page test: the tRPC fixture returns `"meta": {"prompt": "x"}` and the response has `generation_data_status == "published"`; a fixture with `"meta": None` gives `"not_published"`.

- [ ] **Step 2:** Run `PY -m pytest -c pytest.ini backend/tests/test_civitai_generation_data.py -q`. Expected: FAIL, module missing.
- [ ] **Step 3:** Implement in `civitai_generation_data.py`. Splitting: split on top-level commas (bracket depth 0); drop `BREAK` and empty atoms; a weighted group `(x, y:w)` distributes its weight to each inner atom; strip whitespace. Normalizing: sampler via `split_sampler_scheduler` from `app.services.civitai_sampling`; recipe limits from `RecipeSampling` (`width`/`height` 256–2048, `steps` 1–150, `cfg` 1–30) — an out-of-range value becomes `None` and moves to `unapplied` under its normalized name; every meta key not consumed goes to `unapplied` unchanged; seed as decimal string (recipes use `FixedSeed`).
- [ ] **Step 4:** Rename `resolve_image_resources` to `resolve_image_page`, return the resources and `normalize_generation_data(payload["result"]["data"]["json"].get("meta"))`; add both response keys in `_acquire_image`.
- [ ] **Step 5:** Run the two test files. Expected: PASS.
- [ ] **Step 6:** Add one line to `docs/civitai.md` (image page bullet): the response carries normalized generation data or `not_published`. Commit `Return a Civitai image's generation data on image-page acquisition`.

### Task 4: Family gate before any download

**Files:**
- Modify: `backend/app/services/civitai_resource_acquire.py`, `backend/app/api/civitai_easy.py`
- Test: extend `backend/tests/test_civitai_image_acquisition.py`

**Interfaces:**
- Produces: `start_acquisition(..., allow_unsupported_family: bool = False)`; `AcquireRequest.allow_unsupported_family: bool = False`; error code `civitai_family_unsupported` (HTTP 422) whose `detail.details.resources` is a list of `{"model_version_id": int, "model_name": str | None, "model_type": str | None, "base_model": str | None}`.
- Only Checkpoint and LoRA-like types (`checkpoint`, `lora`, `locon`, `dora`, `lycoris`) are gated.

- [ ] **Step 1: Write the failing tests**

```python
def test_image_page_with_unsupported_family_starts_no_job(boundary, monkeypatch):
    # tRPC lists LoRA 21 (baseModel "Illustrious") and checkpoint 99 (baseModel "Krea 2 Turbo")
    response = post_image_page(b)                     # no consent
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "civitai_family_unsupported"
    assert [r["model_version_id"] for r in response.json()["detail"]["details"]["resources"]] == [99]
    assert not b.pending and no_download_rows()

def test_consent_acquires_unsupported_family(boundary, monkeypatch):
    response = post_image_page(b, allow_unsupported_family=True)
    assert response.status_code == 202 and b.pending
```

Single model path: `acquire_http` with the fixture version's `baseModel` set to `"Krea 2"` returns 422 `civitai_family_unsupported`; existing tests keep `baseModel="Illustrious"`.

- [ ] **Step 2:** Run; expected FAIL (202 instead of 422).
- [ ] **Step 3:** In `_acquire_image`, before any `start_acquisition`, collect gated resources whose `workflow_family(item["base_model"])` is `None` (`base_model` comes from Task 3); raise unless consent. In `start_acquisition`, after `resolve_version_metadata`, apply the same rule to `version["baseModel"]`. Copy `details` into the HTTP error in `_acquire_error`.
- [ ] **Step 4:** Run the file. Expected: PASS.
- [ ] **Step 5:** Add the gate to `docs/civitai.md` Downloads. Commit `Refuse unsupported model families before download unless consented`.

### Task 5: Keep/replace split and character reuse on image recipes

**Files:**
- Modify: `backend/app/schemas/prompt_recipes.py` (`ImageRecipeInputs`, `SavedRecipeSubmit`), `backend/app/api/prompt_recipes.py` (`generate_from_recipe`, `PUT /{recipe_id}`)
- Test: `backend/tests/test_recipe_character_slot.py`

**Interfaces:**
- Produces: `ImageRecipeInputs.replaceable_snapshots: list[str] | None = None` (exact `PromptFragment.snapshot` texts of positive fragments that are the character part); `SavedRecipeSubmit.character: str | None = None`; error code `recipe_has_no_replaceable_part`.
- Rule: generating a saved recipe with `character` removes positive fragments whose snapshot is in `replaceable_snapshots` and inserts `split_prompt_atoms(character)` as literal fragments at the first removed position; everything else (seed, settings, resources, kept fragments) is unchanged.
- Rule: `PUT` of an image recipe whose body omits `replaceable_snapshots` keeps the stored value, filtered to snapshots still present in the new positive fragments (the Workbench rebuilds documents and does not know this field).

- [ ] **Step 1: Write the failing tests**

```python
def test_character_replaces_only_the_replaceable_fragments(...):
    # recipe positive: ["masterpiece", "amionstyle", "1girl", "red hair"], replaceable ["1girl", "red hair"]
    submitted = generate(recipe_id, character="1boy, (silver hair:1.1)")
    assert positive_snapshots(submitted) == ["masterpiece", "amionstyle", "1boy", "(silver hair:1.1)"]
    assert submitted_seed(submitted) == recipe_seed

def test_workbench_put_keeps_the_split(...):
    put(recipe_without_field_with_positive(["masterpiece", "amionstyle", "1girl"]))
    assert read(recipe_id)["replaceable_snapshots"] == ["1girl"]

def test_character_without_remaining_replaceable_part_is_refused(...):
    put(recipe_without_field_with_positive(["masterpiece", "amionstyle"]))
    assert generate(recipe_id, character="1boy").json()["detail"]["code"] == "recipe_has_no_replaceable_part"
```

Use the existing recipe test fixtures (`backend/tests/` recipe tests) for a stored image recipe and a captured submission.

- [ ] **Step 2:** Run; expected FAIL.
- [ ] **Step 3:** Implement the two rules; `split_prompt_atoms` comes from Task 3.
- [ ] **Step 4:** Run the file and the existing recipe tests. Expected: PASS, no new failures.
- [ ] **Step 5:** Document the split and reuse in the recipe topic doc (`docs/prompt-dashboard.md`). Commit `Keep a recipe's replaceable character part and substitute it on generation`.

### Task 6: MCP tools

**Files:**
- Modify: `mcp-server/mcp_server/tools/prompt_recipes.py`, `mcp-server/mcp_server/tools/civitai.py`, `mcp-server/mcp_server/tool_catalog.py`, `docs/mcp.md`
- Test: `backend/tests/test_download_mcp_integration.py`-style bridge test in `backend/tests/test_recipe_mcp_flow.py`

**Interfaces:**
- Consumes: Task 4 `allow_unsupported_family`, Task 5 `character`, Backend `POST /api/recipes/generate` (`{"recipe_id"}` or `{"draft": ImageRecipeInputs}`) and `POST /api/recipes/from-artifact` (`{"id", "title", "source_artifact_id"}`).
- Produces: `generate_from_recipe(recipe_id: str | None = None, draft: dict | None = None, character: str | None = None)` — exactly one of `recipe_id` / `draft`; `character` only with `recipe_id`. `recipe_save(source_artifact_id: int, recipe_id: str, title: str)` (risk `mutate`, endpoint `POST /api/recipes/from-artifact`) returning the saved recipe's `id` and `revision`. `civitai_resource_acquire(source, idempotency_key=None, allow_unsupported_family=False)`.

- [ ] **Step 1: Write the failing test** `test_draft_generation_then_save_returns_a_reusable_recipe`: through the registered MCP tools, `generate_from_recipe(draft=...)` with a fixed seed → complete the job with the existing synthetic ComfyUI fixture → `recipe_save(source_artifact_id=..., recipe_id="tpl-a", title="A")` → `ok is True` and the stored recipe has the draft's prompt, resources and `replaceable_snapshots`.
- [ ] **Step 2:** Run; expected FAIL (unknown argument / unknown tool).
- [ ] **Step 3:** Implement the adapters (envelope style of `tools/civitai.py`), add the `recipe_save` catalog entry, update the `docs/mcp.md` table and the one-sentence flow (point to the skill for Civitai templates). Tool count becomes 31.
- [ ] **Step 4:** Run the new test and `PY -m pytest -c pytest.ini mcp-server/tests -q --timeout=60`. Expected: PASS.
- [ ] **Step 5:** Commit `Expose draft recipe generation and recipe_save through MCP`.

### Task 7: The skill

**Files:**
- Create: `.agents/skills/civitai-to-template/SKILL.md`
- Create: `.claude/skills/civitai-to-template/SKILL.md` (frontmatter copied; body: "Read and follow `.agents/skills/civitai-to-template/SKILL.md`.")

- [ ] **Step 1:** Write `SKILL.md` with frontmatter `name: civitai-to-template` and a description that triggers on Civitai page links plus "template / 模板 / reusable / 複用", and on "use template X with character Y". Body sections, in this order:
  1. **Acquire.** `civitai_resource_acquire(source)`. On `civitai_family_unsupported`: show the listed resources, explain path B, ask before retrying with `allow_unsupported_family=true`. `wait_for_job` each `job_id` (same ID on `timeout`, never resubmit). Name the error codes and their owner-facing explanation: `unauthorized`, `civitai_byte_limit_exceeded`, `virus_scan_not_clean`, `civitai_unsafe_format`, `civitai_insufficient_space`, `civitai_image_resources_unavailable`, `civitai_image_has_no_resources`.
  2. **Reproduce.** Build a draft from `generation_data` (positive/negative atoms, fixed seed, sampler, scheduler, steps, CFG, size) and the acquired resource IDs (`resource_records`), template from `list_resources` forms for the family; `generate_from_recipe(draft=...)`; `wait_for_job`; `gallery_get(include_content=true)`. Tell the owner every `unapplied` key. If `not_published`: use the LoRA trigger words and recommended settings, say the result is approximate. Ask: does it match?
  3. **Adapt.** Ask for the character. Propose the split as a table: keep (trigger words from `trainedWords`, style keywords, quality tags) vs replace (character, scene), each word with its reason. Never drop a trigger word without the owner's explicit yes. Generate with the confirmed split (same seed); iterate until the owner is satisfied.
  4. **Save.** Ask for template name and title; `recipe_save(source_artifact_id=<accepted image>, ...)`; report the recipe ID.
  5. **Reuse.** "use template X with character Y" → `generate_from_recipe(recipe_id=X, character=Y)` → wait → retrieve.
  6. **Path B (unsupported family, owner consented).** Install missing nodes only via `comfyui_admin` (ComfyUI Manager registry, never a Git URL); adapt a published example graph after reading it; `generate(mode="custom_workflow")`; stop at an image the owner accepts; templates cannot be saved for this family yet — say so.
  7. **Rules.** The `docs/mcp.md` "Rules agents get wrong" list, condensed.
- [ ] **Step 2:** Commit `Add the civitai-to-template skill for Codex and Claude Code`.

### Task 8: Verification and exit runs

- [ ] **Step 1:** Run the full verification block in `AGENTS.md`. Expected: no failures beyond those on unchanged `main` (record both counts).
- [ ] **Step 2:** Release through the approved Phase 6.5 path so the Windows service runs this revision (owner approval of the exact revision required).
- [ ] **Step 3:** Three consecutive real runs on the Windows host, each a fresh agent session in Codex or Claude Code given only one sentence and a supported-family Civitai image page: skill runs acquire → reproduce → adapt → save → reuse once. Record manual fixes per run in `docs/tasks/p8-01-exit/evidence.md`; restart the count on any manual fix.
- [ ] **Step 4:** Update `docs/CURRENT.md` and the ROADMAP Phase 8 result; commit `docs: Phase 8 exit evidence`.
