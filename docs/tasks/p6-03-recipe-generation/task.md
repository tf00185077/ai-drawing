# Phase 6 generation and Gallery tasks

> Use superpowers:subagent-driven-development. Apply the
> [phase design](../../roadmap/PHASE-6.md#3-generate-and-save-a-successful-result)
> and consume the [foundation](../p6-01-recipe-foundation/task.md).

## p6-03 — Image preparation, resource pins and admission

Files: `services/{file_digest_cache,resource_generation,prompt_recipes}.py`,
`schemas/prompt_recipes.py`, `api/{generate,prompt_recipes}.py` under
`backend/app/`. Preserve the ordinary generation route.

- [ ] Add business tests for missing selection, unknown verification with a
  matching measured file, cold submit without reading model bytes, reused
  ID with a new hash, fixed seed `9223372036854775807` and out-of-range seed.
  Use real temporary files and the existing SQLite queue fixture. Test errors
  before submission and exercise the full ready save path for the measured case.
- [ ] Reuse exact compatible template, loader path, split components, family
  and local training ownership checks. Connect a recipe-only verifier receiving
  the selected DB row and exact resolved path before OS-native loader spelling.
  A ready image create or update verifies against the registered digest in a
  synchronous route or worker thread before the recipe file lock. Only accept
  measurements whose file identity is unchanged around the read, before
  persisting the digest cache. POST accepts a ready image document and the
  Backend writes ordered pins. PUT allows a complete draft to become an image
  under the same ID, revision and ETag. PUT uses `rebind_resources: true` for
  a deliberate rebind. Other image updates preserve existing pins.
- [ ] Add a cache-only digest lookup. For generate, use verified current typed
  file identity or an unchanged persistent cache hit. Do not stream files in
  the recipe submit path, including for managed LoRAs. Replace the early
  `sha256_verified` gate and streaming locator check for recipe-mode LoRAs.
  Retain training provenance, provider, role, recorded digest and native
  Windows locator spelling. Compare saved or
  draft-expected hashes against the selected IDs and locators. Return
  `recipe_resource_unmeasured` for an identity without evidence or cache and
  `recipe_resource_mismatch` for a missing, changed or mismatched resource.
  Keep the ordinary resolver's managed LoRA verification.
- [ ] Factor the normal `GenerateRequest` preparation from
  `api/generate.py::trigger_generate`. The recipe route
  `POST /api/recipes/generate` accepts the closed union `{recipe_id}` or
  `{draft}`, builds the same queue params with explicit local batch 1 settings,
  compiled prompts, false trigger/recommendation flags and deliberate seed
  policy. Reject unsupported controls before admission, including explicit
  CLIP strength for model-only Anima. Use `recipe_invalid_seed` for invalid
  types other than strict ASCII decimal strings and values outside
  `0..9223372036854775807`. Verify the maximum through queue and recording. Return current
  `GenerateResponse` and carry a detached typed source snapshot with the
  prepared job. The snapshot holds frozen fragments and prompts, template,
  ordered actual IDs, hashes and applicable strengths, plus saved recipe ID
  and revision when present. Ineligible drafts and archived recipes explain
  what to change.
- [ ] Run focused business tests and ordinary exact-ID regressions against
  the Windows baseline. Check the workbench's future save and generate
  contract in OpenAPI using an isolated host.

## p6-04 — Canonical recording and save from result

Files: `backend/app/core/{queue,recording}.py`,
`backend/app/{api,schemas}/gallery.py`, `backend/app/{api,services,schemas}/prompt_recipes.py`.

- [ ] Add focused tests for saving from the persisted source after an
  editor change and rejecting an ineligible artifact. Use the current real
  queue fixture with PNG bytes and a preview output. Add one paired write
  failure case when existing recording tests cannot catch it.
- [ ] Accept the internal snapshot in `core/queue.py::submit` and detach it
  from the caller. Require one saved PNG from the compiled `SaveImage`
  node with `type=output` on terminal success and validate the decoded PNG.
  Skip previews for recipe
  jobs. Use the graph for effective KSampler values and latent size. Use
  a typed recording payload with effective seed as a decimal string.
  Write it via a dedicated argument under `prompt_recipe_source` in the
  same transaction as the Gallery image and artifact. Reject that key on
  generic metadata inputs. Return `recording_failed` on a paired write failure.
- [ ] Use one eligibility reader for the artifact detail projection and
  `POST /api/recipes/from-artifact`. Set `ArtifactDetail.can_save_as_recipe`
  from that reader. Strip the private key from artifact
  detail metadata and retain other values. The API reads
  `{id, title, source_artifact_id}`, creates the image recipe from the
  recorded settings and pinned IDs/hashes, and remembers the artifact ID.
  Use the actual seed as fixed. Reject unsupported sources with
  `recipe_source_unavailable`. Current bindings are checked when the saved
  result is generated again.
- [ ] Verify old jobs and metadata, including the fixed Windows Phase 4
  video and linked-still retrieval because shared capture/retrieval changes.
  Verify a recipe through the normal Windows generation path using isolated
  recipe/DB state before deploying the conversion.
