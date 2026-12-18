# Gallery retouch

Retouch runs on the Windows host without text prompts. Use **Retouch** in a
Gallery image's detail view, **Retouch selection** for checked images across
pages, and **Automatic retouch** for eligible publishing folders. Gallery
continues to show the original. Retouch status and approval are separate
filters. Owner controls require a loopback browser and Backend.

## A single image

1. Choose the Gallery original, current working copy or a saved version.
   Repeated previews and saves use that source. Choose a previous result as
   the source only when another pass is intentional. Check the source size.
2. Start with a preset. Use fit, zoom, pan, the comparison divider and the
   original button to inspect edges. The immediate browser approximation
   covers basic color. Select a region and request a test crop to run the
   Backend pipeline with up to 32 source pixels of context on each side.
   ComfyUI runs when the AI blend is positive. Global color statistics,
   model context, lighting and edge effects can differ in a crop. Inspect
   the finished version at 100% before publishing.
3. Undo, redo or reset a group while editing. Drafts persist on the host.
   Undo history is local to the open editor. An outdated draft revision
   cannot replace another tab's changes. When a working file changes,
   reopen it and check the mask before saving.
4. **Save version** records a private full render. **Save preset** stores a
   portable set of controls. Editing a preset creates a new revision. An
   earlier revision remains usable. **Export** downloads a completed file.
   **Use for publishing** explicitly selects one matching version. Before
   approval this can bind to the next matching approval when publishing
   folders are enabled. Withdrawal removes that choice. **Follow automatic
   preset** clears the manual choice.

### Controls and limits

The starter publishing preset uses the 4096-pixel long edge, 85% of the
native anime 4× result, 15% bicubic, chroma 111%, sharpening radius 2,
sigma 0.65 and amount 6%. The other starters cover faithful, light,
standard, HD, strong, soft, vivid, cinematic and restoration treatments.
Set AI to zero to bypass ComfyUI. Local segmentation, depth and face
features can still run independently if selected.

- Use original dimensions, a scale factor, long edge, short edge or custom
  fit, crop or pad. 2K, 4K and 8K mean 2048, 4096 and 8192 pixels. For a
  portrait of 832 × 1216, 4K produces 2803 × 4096. Select additional long
  edges for separate versions. Only the primary is selected by a combined
  save and pin. Choose PNG, JPEG or WebP. JPEG uses the configured matte.
- Inputs must be single PNG, JPEG or WebP images up to 70 million pixels.
  Output is bounded to 8192² pixels and 12288 on either edge. This release
  does not offer 16K. Large sources use overlapping 4× passes and a bounded
  composite. Each tile runs sequentially.
- Restoration, line weight, sharpening, halo restraint, luminance, chroma,
  selective color, reference matching, light, finish and style controls
  use local image processing. Motion and defocus corrections estimate mild
  blur. Check highlights, fine text, grain and hard edges. Lost details
  cannot be recovered reliably.
- Use a white-on-black mask, brush or eraser to restrict edits. The foreground
  mask option lets a hand-corrected selection define the subject itself
  for cutout and background replacement. Inspect hair, ornaments, fingers
  and transparent edges. A painted mask belongs to one source. For a
  reusable preset choose automatic regions or color selection instead.
- Supplied background plates, color references and RGB .cube LUTs are
  stored by digest. Asset uploads accept up to 96 MiB per image or 16 MiB
  per LUT. LUT grids have 2 to 65 samples per axis. Keep referenced assets
  with the private store. Face detection can miss a face or protect an
  unrelated region. Depth and relighting approximate relative geometry
  and diffuse illumination. No prompt-driven fill, pose correction,
  generated backgrounds or style redraw is part of this workflow.

## Batches and publishing

Check the image set, source and intended sizes. Preview a representative
sample and choose save-only or an explicit publishing selection. Multi-image
pinning skips unapproved images. A working-source run uses the original
for an unapproved image. If another tab changes a pin, approval or selected
source while you review a batch, refresh before submitting the selection.
Pause and cancel operate on waiting jobs. An
accepted GPU request is allowed to settle. Retry acts on confirmed failures
and keeps completed versions.

Automatic folder processing starts disabled. After activating publishing
folders, review the proposed preset revision, existing work, extra files,
estimated additional bytes and ready batches. Existing ready batches need
explicit adoption. A per-batch override or opt-out takes precedence over
the shared policy. Resolve hand-edited copies explicitly. A valid manual
pin wins. A missing or corrupt completed delivery gets one automatic
repair. If that repair fails, Publishing shows the skipped image and
keeps the remaining images in order. A pending repair holds the ready
head. A batch with no remaining images cannot publish.
Saving a version, choosing a pin or enabling preparation never marks a
batch ready. The ordinary publisher still needs the owner's **Mark ready**
and the existing scheduled or authorized claim.

See [publishing folders](publishing-folders.md) for reconciliation, capture
and archive recovery and [publishing](publishing.md) for lease and failure
rules. Capture preserves the ordered source and delivered identities. A
later working edit cannot change the captured files.

## Local editor API

Use the following routes under `/api/retouch`. Read `/controls` for the
current keys, labels, defaults, bounds and required capabilities. Keep a
stable request ID until an accepted run is recovered. Use only host-issued
asset IDs, version IDs and source URLs.

| Request | Owner operation |
| --- | --- |
| `GET /state?image_id=…` | Read a draft, presets, source and working digests, available models, versions and the pin token. Omit the ID for recent manual jobs. |
| `POST /drafts/{image_id}` | Save the selected source, digest and settings at an expected draft revision. |
| `POST /presets` | Create a portable preset or revise an existing ID at its latest revision. |
| `POST /assets?kind=…` | Store raw bytes for a mask, reference, background or LUT. |
| `POST /images/{image_id}/mask` | Estimate a foreground mask for the selected source. |
| `POST /selection` | Freeze the per-image source and publishing choices for a batch. |
| `POST /runs` | Admit an idempotent render, preview or manual batch. Combined save and pin requires the frozen selection. |
| `GET /runs/{run_id}` | Inspect job status, dimensions, errors and verified output links. |
| `POST /runs/{run_id}/{action}` | Pause, resume, cancel outstanding items or retry confirmed failures. |
| `POST /images/{image_id}/pin` | Select a completed version with the current pin token. A null job ID clears the choice. |

## Installation and recovery

Use the additive Windows migration `gallery-retouch-v1`. The release lock
includes NumPy, OpenCV and CPU ONNX Runtime. Keep the following verified
weights beside the configured ComfyUI model directories. Do not download
weights from a render request.

| Relative path under the models directory | Use |
| --- | --- |
| `upscale_models/RealESRGAN_x4plus_anime_6B.pth` | ComfyUI anime upscaling |
| [`retouch/u2netp.onnx`](https://github.com/danielgatis/rembg/releases/download/v0.0.0/u2netp.onnx) | Foreground estimation |
| [`retouch/depth-anything-v2-small.onnx`](https://huggingface.co/onnx-community/depth-anything-v2-small/resolve/4472b7362082ad9968fee890ca0f1e5aca36b93d/onnx/model.onnx) | Relative depth, depth blur and directional light |
| [`retouch/lbpcascade_animeface.xml`](https://raw.githubusercontent.com/nagadomi/lbpcascade_animeface/master/lbpcascade_animeface.xml) | Anime face protection |
| OpenCV bundled frontal-face cascade | Portrait face protection |

The Backend checks exact digests in [the renderer](../backend/app/services/retouch_render.py).
Missing or changed dependencies block affected jobs. Keep `.retouch` beside
the Gallery directory, outside watched and served directories. Back it up
with SQLite. It holds source snapshots, assets, cached bases and output
versions. No user files are pruned by the worker. Allow space for the 4×
passes, additional sizes, uploaded copies and archives.

The generation consumer shares its slot with regular jobs and Series.
A ComfyUI attempt marker survives lost acknowledgements. The history watcher
skips these internal prompts. After interruption inspect the recorded
attempt before retrying. An uncertain job is checked against the existing
queue and history without resubmission. Reopening generation resumes the
pending work. Before rolling back to a reader that cannot enforce delivery
choices, keep publishing and automation closed as described in
[unified releases](unified-releases.md).

## Windows acceptance

On the local RTX 4070 Ti, portrait, landscape, square and transparent
fixtures completed 2K, 4K and 8K graph checks. Three consecutive isolated
Backend runs used a real crop and full GPU pass, a color-only edit reusing
the base, a pinned cover, two manually prepared versions and seven automatic
versions. Each run retrieved and checked all ten captured deliveries.
One multiscale request produced three PNGs at 2048, 4096 and 8192 pixels
from a single CUDA pass on a square source. It took about 24 seconds
through completion of all three versions on this host. A separate offline
restart rehearsal interrupted a 60-image batch after ComfyUI's simulated
acceptance of item 24. It recovered the same prompt, completed the 60 items,
a single edit, a crop preview and six competing Series items with no duplicate
submissions. A separate 25-file rehearsal verified the pinned cover, eight cache hits,
sixteen new jobs, a failed item holding the head, one retry and archive
recovery after a late cover edit. These checks exercised private capture.
External upload limits, live Patreon publication and owner visual approval
remain separate.
