# civitai-to-template reference

Reference for [SKILL.md](SKILL.md). Explain codes to the owner in the owner's
language; quote the code itself unchanged.

## Reading image metadata

Prefer `generation_data` and `items` from image-page acquisition. When
acquisition cannot expand a valid image URL or returns only family details,
the image page's generation data and resource cards can supply the prompt and
exact model versions. If the page is inaccessible from chat and an authorized
local Backend runtime is available, its read-only
[`resolve_image_page(image_id)`](../../../backend/app/services/civitai_resource_acquire.py)
uses the configured Civitai provider and returns `generation_data` and
`resources` without admitting downloads. Use the Backend's configured
credential file path through its normal provider. Keep key contents and
authorization headers out of tool arguments, file edits and reports.

The normalized `generation_data` from both routes drops the embedded ComfyUI
workflow (`comfy` / `workflow` in the page's raw metadata) without listing it in
`unapplied`. Read the workflow from the image page's own workflow view or from
the downloaded original image when the owner can provide it. Take from it:
each LoRA loader's `strength_model` and `strength_clip`, every sampler node's
steps, CFG, denoise and seed, the first latent size, and any upscale between
samplers. Two sampler nodes joined by an upscale are a second pass.

## Acquire errors

Codes come in `error.code` of the acquire call, of an `items[]` entry, or of a
failed download job read with `wait_for_job`.

| Code | Tell the owner | Next step |
|---|---|---|
| `civitai_family_unsupported` | The source uses a family with no matching workflow. Acquisition stopped before starting jobs. | Extract published style candidates if available. Path B requires a request for a preview and explicit consent at C1. |
| `unauthorized` | Civitai refused the request (HTTP 401/403): the API key is missing or expired, or the model needs sign-in, early access or a purchase. | Owner checks the key file and account access. Never ask for or show the key. |
| `civitai_byte_limit_exceeded` | The file is larger than the per-file cap (`CIVITAI_DOWNLOAD_MAX_BYTES`, default 40 GiB) or the stream exceeded the published size. | Do not retry; the owner decides whether to raise the cap. |
| `virus_scan_not_clean` | Civitai's virus/pickle scan did not pass, so the file is refused for safety. | No override. Pick another version or model. |
| `civitai_unsafe_format` | The checkpoint or LoRA is not `.safetensors` (pickle formats can run code), so it is refused. | No override. Pick a `.safetensors` version. |
| `civitai_insufficient_space` | The model disk would drop below the free-space floor (`CIVITAI_DOWNLOAD_FREE_SPACE_FLOOR_BYTES`, default 20 GiB). | Owner frees space; then acquire again explicitly. |
| `civitai_image_resources_unavailable` | Civitai did not return this image's resource list (its undocumented route changed or was blocked). The system does not guess. | Owner opens the image page, follows each resource card to its model page and gives those links; acquire each. |
| `civitai_image_has_no_resources` | The creator published no resource list for this image. | Find the models with `civitai_search` / `civitai_inspect` and ask the owner which to use. |
| `locator_is_not_a_model` | A post page was given, or the running deployment does not expand image links. | Use an individual image page for a post. For a valid image page on an older deployment, resolve the exact model version cards or report what is inaccessible. |
| `civitai_timeout` | Civitai stalled or the download ran past its deadline (900 s plus the file size at 5 MiB/s, so only a very slow link hits it). Files were kept. | Read the same job first; then acquire again explicitly, which reuses verified files. |
| `download_interrupted` | The Backend restarted during the download; files were kept, nothing resumes. | Acquire again explicitly (it reuses verified files). |
| other (`not_found`, `civitai_api_error`, `civitai_file_changed`, `civitai_download_failed`, ...) | Quote the `message` and `hint`. | Follow the hint; read the same job before any new request. |

## Template choice

`list_resources()` returns `generation_forms`. Choose the first item that meets
all of these:

- `model_family` equals the checkpoint's `model_family` from `resource_records`
  (`sdxl` for SDXL 1.0/0.9, SDXL Turbo, Lightning, Hyper, LCM and Distilled, Illustrious, Pony, NoobAI; `anima` for Anima; `krea2` for Krea 2 and Krea 2 Turbo).
- `recipe` is not null (only recipe-capable txt2img templates can be drafts).
- LoRA capacity: with no LoRAs, `recipe.max_loras` is `0`; with N LoRAs,
  `recipe.min_loras` is between 1 and N (`max_loras: null` means the chain grows).
- If `recipe.fixed_components` is not empty (split loaders), the listed text
  encoder and VAE must exist in `list_resources` `text_encoders` / `vaes`.

Today that is usually `default` (SDXL, no LoRA), `default_lora` (SDXL with
LoRAs), `anima` and `gen_txt2img_anima_lora_model_only*` (Anima), or
`krea2_turbo` and `gen_txt2img_krea2_turbo_lora_model_only` (Krea 2 Turbo).
Anima and Krea use model-only LoRAs. For Krea, use the `diffusion_model`
record as `checkpoint_id`. Trust the live forms over this list.
`sampler_name` and `scheduler`
must be in that template's `recipe.fields[*].options`; the Backend refuses
others with `recipe_incompatible_template`.

`generation_data.sampler_name` is already mapped from A1111 labels
("DPM++ 2M Karras" → `dpmpp_2m` + `karras`; newer "DPM++ 2M" with
"Schedule type: Karras" gives the same). An unknown schedule type stays in
`unapplied`. An unknown label passes through
unchanged and will usually not be in the options: use the template default and
say so.

## Draft

The `draft` argument of `generate_from_recipe` is the Backend's
`ImageRecipeInputs` (`backend/app/schemas/prompt_recipes.py`). Unknown keys are
rejected.

| Key | Rule |
|---|---|
| `positive`, `negative` | Lists of `{"kind":"literal","snapshot":<atom>,"weight":1.0,"order":<int>}`. One comma-free, non-blank atom per fragment. Fragments render by `order`, ties keep list order. |
| `positive_prompt`, `negative_prompt` | Optional; the Backend renders the prompt from the fragments. |
| `template` | A generation form `id` (see above). |
| `resource_selection` | `{checkpoint_id, loras:[{resource_id, strength_model, strength_clip?}]}`. Strengths 0–2. `apply_trigger_words` / `apply_recommended_parameters` can only be `false`: recipes never add trigger words for you, so they must be fragments. |
| `resource_hashes` | `[{resource_id, sha256}]` in selection order (checkpoint, then LoRAs), from `resource_records` `sha256`. Empty list = the Backend pins the registered hashes. A wrong or reordered list fails with `recipe_resource_mismatch`. |
| `sampling` | `seed_policy:"fixed"`, `seed` (decimal string, 0 – 9223372036854775807; a larger published seed is refused, so state a fixed seed instead), `sampler_name`, `scheduler`, `steps` 1–150, `cfg` 1–30, `denoise` 0–1, `width`/`height` 256–2048. A random seed cannot be saved. |
| `replaceable_snapshots` | Exact `snapshot` strings of the replaceable subject fragments. Use for the style preview or Adapt. Omit for plain reproduction. |

Example (SDXL, one LoRA, Adapt step with a new character):

```json
{
  "positive": [
    {"kind": "literal", "snapshot": "masterpiece", "weight": 1.0, "order": 10},
    {"kind": "literal", "snapshot": "mksks style", "weight": 1.0, "order": 20},
    {"kind": "literal", "snapshot": "1boy", "weight": 1.0, "order": 30},
    {"kind": "literal", "snapshot": "(silver hair:1.1)", "weight": 1.0, "order": 30},
    {"kind": "literal", "snapshot": "watercolor", "weight": 1.0, "order": 40}
  ],
  "negative": [
    {"kind": "literal", "snapshot": "lowres", "weight": 1.0, "order": 10},
    {"kind": "literal", "snapshot": "bad anatomy", "weight": 1.0, "order": 20}
  ],
  "template": "default_lora",
  "resource_selection": {
    "checkpoint_id": 12,
    "loras": [{"resource_id": 34, "strength_model": 0.8, "strength_clip": 0.8}]
  },
  "resource_hashes": [
    {"resource_id": 12, "sha256": "<64 lowercase hex from resource_records>"},
    {"resource_id": 34, "sha256": "<64 lowercase hex from resource_records>"}
  ],
  "sampling": {
    "seed_policy": "fixed", "seed": "1234567890",
    "sampler_name": "dpmpp_2m", "scheduler": "karras",
    "steps": 30, "cfg": 6.0, "denoise": 1.0, "width": 832, "height": 1216
  },
  "replaceable_snapshots": ["1boy", "(silver hair:1.1)"]
}
```

For a model-only template, LoRA entries carry only `resource_id` and
`strength_model`.

## Recipe errors

| Code | Meaning | Next step |
|---|---|---|
| `recipe_incompatible_template` | Template does not fit the resources, LoRA count, sampler/scheduler or CLIP strength. | Re-check the template choice above. |
| `recipe_incomplete` | No positive fragments, or the saved recipe is not an image recipe. | Add fragments / pick an image recipe. |
| `recipe_resource_mismatch` / `recipe_resource_unmeasured` | A pinned file is missing, changed, or has no SHA-256 evidence. | Follow the hint; do not download again without the owner. |
| `recipe_source_unavailable` | The artifact was not a fixed-seed recipe generation. | Regenerate through `generate_from_recipe(draft=...)`. |
| `recipe_id_conflict` | The template ID exists. | Ask for another ID. |
| `recipe_has_no_replaceable_part` | No character part left in the saved recipe. | See SKILL.md section 5. |
| `recipe_not_found`, `recipe_archived` | Wrong ID or archived. | Ask the owner; restore in the Workbench. |
