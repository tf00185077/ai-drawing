# Civitai: credentials, discovery, downloads and resource records

How the Backend talks to Civitai and keeps model records. Exact fields, limits and
error codes are in the code and in the running Backend's `/openapi.json`; this page
keeps the rules and the reasons that the code does not explain.

## Credentials

- Keep the key file in private storage outside the checkout. Set
  `CIVITAI_API_KEY_FILE` in the private Backend settings to the absolute path
  readable by the Backend process. Use a Windows host path for the native
  deployment and the mounted path inside the container for Compose.
- The key value is never committed, logged, put in task text, evidence, URLs,
  shell arguments or MCP results. Report only "present/readable" and the outcome.
- A nonblank file setting wins over the older `CIVITAI_AUTHORIZATION`; a broken
  configured file fails (`civitai_credentials_unavailable`) and never falls back.
- The key travels only as an `Authorization` header to canonical `https://civitai.com`.
  It is stripped on any origin change (CDN hops such as `b2.civitai.com`, and
  redirects back). Cookies are never stored or replayed. Why: an implicit cookie jar
  once could replay a credential to the CDN even with `Authorization` removed.
- Observed on 2026-11-26: a login-required LoRA returned 401 anonymously and
  307 → CDN 200 with the free key. Early Access files and sustained rate limits
  are not verified.
- Launcher `setup`/`reconfigure` rebuild `.env` from a fixed key list and drop
  custom settings such as `CIVITAI_API_KEY_FILE`; re-add them afterwards.

Code: `backend/app/services/civitai_provider.py`.

## Discovery (search and inspect)

- `civitai_search` / `civitai_inspect` are reads: no database row, job or file.
- Safe content by default; NSFW only with `include_nsfw=true`. A selected version's
  safety is separate from the model's aggregate NSFW level (a safe version can sit
  under a model with a high aggregate level; see the [backlog](tasks/BACKLOG.md)).
- One search call returns one provider page; it never follows `nextPage` or invents
  a total. Unknown ratings, sizes or recommendations stay `null`. Example-image
  settings are not recommendations.
- Inspect returns a rebuilt `source_url` to pass to `civitai_resource_acquire`.

Code: `backend/app/services/civitai_discovery.py`.

## Downloads

- Provider requests allow only `civitai.com`, `www.civitai.com`, `b2.civitai.com`,
  the observed large-checkpoint host `b2-large.civitai.com`,
  and the observed delivery host
  `civitai-delivery-worker-prod.5ac0637cfd0766c97916cefa3764fbdf.r2.cloudflarestorage.com`.
  HTTPS, default port, no userinfo and at most five redirects still apply; other
  R2/CDN hosts remain blocked. Cross-origin hops strip credentials as above.
- Download is a durable Backend job (`dl_<32 hex>`), followed with `wait_for_job`,
  because a checkpoint (about 6.5 GB for SDXL) cannot finish inside one MCP call.
- Checkpoints and LoRAs: `.safetensors` only, never a pickle fallback. Size and
  SHA-256 are verified before an atomic publish that never overwrites an existing file.
- Civitai Krea 2 checkpoints supply the UNET weight. The acquisition installs
  the selected file in `diffusion_models` and records it as `diffusion_model`.
  Install the workflow's fixed encoder and VAE separately.
- A published `sizeKB` whose byte value misses an integer only by float noise
  (at most 0.001 byte, seen on large checkpoints) is snapped to that byte; any
  real fraction is still refused. The download must still match it exactly.
- Limits: `CIVITAI_DOWNLOAD_MAX_BYTES` (default 40 GiB per file) and
  `CIVITAI_DOWNLOAD_FREE_SPACE_FLOOR_BYTES` (default 20 GiB free on the destination).
  The floor is observed, not reserved; there is no total disk budget.
- Each file's download has an absolute deadline of 900 s plus its published size
  at a 5 MiB/s floor (about 41 min more for a 13 GB checkpoint, 2.3 h more at the
  40 GiB cap); per-connect and per-read timeouts still apply. Missing it fails the
  job with `civitai_timeout`.
- Optional `idempotency_key` replays the same job; a changed selection under the same
  key fails with `download_idempotency_conflict`.
- One Backend process only. On startup, unfinished jobs become `failed` /
  `download_interrupted`; files are kept, nothing resumes automatically. Acquire
  again explicitly. A matching filename never proves an interrupted job finished.
- Acquiring an already installed, verified file reuses the same resource ID without
  downloading it again.
- New downloads and retries write to the first configured `COMFYUI_*_DIR`
  directory for the component's role. On the Windows service these directories
  are under `E:\AI-Drawing-Service\ModelPublication`. A stored path can identify
  an existing file inside any current directory for that role. Missing or
  out-of-scope paths, including old macOS `/Volumes/...` paths on Windows,
  cannot select a download destination. The queued job reports the new path
  under the same resource ID. The file becomes installed only after its size
  and SHA-256 are verified.
- Page links from `civitai.red` (Civitai's mature-content site) are accepted and
  canonicalized to `civitai.com`; requests never go to `civitai.red`.
- An image page (`/images/<id>`) acquires every resource the image lists: one
  ordinary acquisition per model version, each with its own job and the dedupe
  above, so only missing files download. One failing resource is reported on its
  own item and does not stop the others. Post pages are still refused. The
  response also carries the image's normalized generation data
  (`generation_data_status: published`) or `not_published` when the creator
  published none.
- Family gate: Checkpoint and LoRA-like types (`checkpoint`, `lora`, `locon`,
  `dora`, `lycoris`) whose base model has no workflow family (see
  `workflow_family`) are refused before any download with HTTP 422
  `civitai_family_unsupported`; `detail.details.resources` lists each
  `{model_version_id, model_name, model_type, base_model}`. A missing base model
  counts as unsupported. On an image page the check covers every listed resource
  first, so one unsupported checkpoint starts no job at all. Other types are never
  gated. Repeat the request with `allow_unsupported_family: true` only after the
  owner agrees; the flag applies to every resource of that request.
- The resource list comes from the site's undocumented
  `api/trpc/image.getGenerationData` route, because the public image API returns
  `meta: null` and no `modelVersionIds` for many images (observed 2026-12-10 on
  image 151680824, with and without a key). A shape change fails closed with
  `civitai_image_resources_unavailable`.

Code: `backend/app/services/civitai_resource_acquire.py`, `civitai_safe_download.py`,
`download_jobs.py`, `civitai_download_policy.py`.

For a new transfer the download worker checks whether it can write and create
a hard link in the selected publication directory before it requests the file.
If the destination is unavailable, the job reports `civitai_download_failed`
with a repair hint. Check the same job and fix the directory's permissions or
use a supported NTFS destination before deciding whether to start a new job.

## Resource record

- The `downloaded_resources` row is the only model registry; its integer ID is the
  `resource_id`. Do not add a second registry, filename identity store or sidecar.
  The old local identity ledger and source aliases are to be removed (p2-14).
- Public fields are a typed allowlist (fixed shapes, closed sets, length limits).
  The system never scans free text to recognise credential-looking content. Why:
  that approach produced nine review rejections without a real leak.
- Secrets in scope are only values the system holds: the key, signed download URLs
  and their query strings, and auth headers/cookies. Credential-looking text inside
  public Civitai metadata is not a held secret.
- Base model labels map to a workflow family through one data table
  (`WORKFLOW_FAMILIES` in `resource_records.py`). No family is excluded in advance;
  a label with no mapping or template returns `no_matching_workflow`.
  SDXL variants (0.9, Turbo, Lightning, Hyper, LCM, Distilled) share the SDXL
  architecture and map to `sdxl`; their few-step sampling comes from the
  published generation data or the version's recommended settings.
  Krea 2 Turbo checkpoints and LoRAs labeled Krea 2 share the `krea2` workflow
  family. The included templates default to Turbo sampling. Families
  without a text-to-image template (Flux, SD 1.5, SD 3.x, Qwen, video models)
  stay unmapped until a template is added.
- Never invent model identity from an alias, image ID, recipe hash, filename or a
  missing provider field.
- Licenses are recorded but not filtered: use is personal and non-commercial.

Code: `backend/app/services/resource_records.py`, `backend/app/api/resources.py`.

## Generating from resource IDs

- `generate(mode="template", resource_selection={checkpoint_id, loras:[...]})`
  resolves exact rows before queueing; it never downloads or repairs a resource.
- Resource-ID selections accept any number of LoRAs. Selection uses the mapped
  resource family and valid txt2img/text-only manifests, checks actual loader
  wiring and LoRA capacity, then chooses the first matching template by ID.
  An explicit template must match those same requirements. Missing mapping or
  template returns `no_matching_workflow` with `details.supported_families`.
- LoRA chains grow in selection order with each entry's own strengths. An empty
  list selects a graph without LoRAs. Checkpoint graphs patch model and CLIP;
  split-loader graphs use model-only LoRAs and leave CLIP unchanged, even when
  the binding records a requested CLIP strength. Aggregate trigger and
  recommendation provenance records every selected entry without a count cap.
- Defaults applied from the record (each can be turned off with
  `apply_trigger_words=false` / `apply_recommended_parameters=false`):
  trigger words (checkpoint first, then LoRAs, duplicates removed) go before the
  prompt; recommended sampler/scheduler/steps/CFG/width/height fill only fields the
  caller left empty. An explicit caller value always wins. Conflicting
  recommendations between resources apply none.
- The job records what was applied in `resource_binding.application`.
- Exact-ID resolution uses the row's stored path against configured roots and
  refuses missing, escaping or ambiguous paths; see
  [resource-ID loader resolution](memory/resource-id-loader-resolution.md).
  The graph's loader determines checkpoint vs diffusion-model roots.
  A `diffusion_model` row is a valid `checkpoint_id` for a UNET
  graph; checkpoint-loader graphs still require a checkpoint row. Fixed
  text encoder/VAE locators are checked in their configured roots as well.
  Future families need a `WORKFLOW_FAMILIES` mapping row and a manifest/graph
  using the supported checkpoint or split-loader topology, without a new
  generation branch. Availability does not prove artistic compatibility.

Code: `backend/app/services/resource_generation.py`, `resource_defaults.py`.

## Retained Phase 2 surface

Search, inspect, acquisition, durable download status and resource records are the
Civitai flow. Recipe import/build/run, variants, variation sets, generate-like,
source-image preview, the local identity ledger and source-alias operations have
been removed. Gallery keeps ordinary workflow replay and JSON/CSV exports; recipe
replay/export is retired. Historical database tables, provenance columns and all
existing records/files remain untouched. Use `resource_records` for installed
resources and `wait_for_job`/`job_status` for download progress.
