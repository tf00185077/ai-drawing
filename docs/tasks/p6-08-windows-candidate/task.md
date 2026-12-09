# Phase 6 Windows candidate

On 2026-12-09 in Asia/Taipei, an isolated NTFS Git checkout at `5b8d6bb2`
ran a separate Backend with a SQLite backup, a copied external Prompt Library,
and the local RTX 4070 Ti ComfyUI. The worker URL was empty. The production
Backend stayed on Phase 5. This check precedes the human-reviewed cutover and
the three-run exit series.

## Offline checks

The integrated targeted Backend run passed 48 recipe, preset and Phase 4
recording checks. Windows MCP reported 359 passed and two skipped. Frontend
testing reported 32 passed, and Vite build and the TypeScript check passed.

The initial full Windows Backend run reported 671 passed, one skipped and 83
failed. Its failures shared the 82 unchanged-main failures and one
Windows trainer descendant-cancellation timing failure. The extra case
passed on its own and on the full rerun, which reported 672 passed, one
skipped and the same 82 failed test IDs as unchanged `main`. That baseline predates that cancellation
test. The existing suite failures cover Windows subprocess setup, symlinks,
FIFOs and file locking.

## Running service and conversion

The converter rehearsal on copied sources produced 5 drafts and 13 migrated
presets, with 28 profiles and 29 replay sidecars accounted for. The 18 recipe
files used UTF-8 LF. Source, note and graph bytes were unchanged. The converter
refused an unfinished migration state, malformed data, a junction input and
existing destination JSON.

The candidate served the 18 migrated records. Composing `digital-painting-a`
with the `warm-pastel` profile and explicit steps and CFG returned the same
generation payload through the migrated recipe and its legacy endpoint.

## Real generation and original retrieval

| Flow | Completed job | Candidate artifact | Verification |
| --- | --- | ---: | --- |
| MCP `generate_from_recipe` | `838f7cf2-3f2c-44d6-9d14-a965064f82e5` | 3955 | Registered MCP returned the canonical 512 × 512 PNG, 525,640 bytes. |
| Workbench generation | `d944260f-c20f-400d-ba77-ccf251599138` | 3956 | The Workbench showed the thumbnail and original link and saved `phase6-workbench-result`. |
| Migrated preset replay | `ae2a9d1a-4604-420a-adb9-6de17aab06b1` | 3958 | Retrieved the original and matched the recorded graph to the `warm-pastel` sidecar. |

The MCP generation selected base 86 and trained LoRA 97 at model strength
0.8. The canonical artifact recorded the visible `hnkblue` trigger, the
ordered selection, sampler settings and fixed seed `61209`. Its PNG SHA-256
is `bf428c408cacda041a7bdf7f5bfe3fcffbea3ff5156d0d2b8df9c5ce438069b2`.
After the recipe changed from revision 1 to 2, saving that image produced
`phase6-saved-original` with original prompts, bindings and sampler settings.
Public Gallery metadata retained the resource binding and omitted the
internal recipe source. The Workbench loaded that saved result and submitted
its own job before saving its canonical output as a separate recipe.
The candidate also refused a changed LoRA pin before queueing and enforced
the archive gate. Follow-on offline checks covered malformed templates,
preserved Workbench pins, edits made during a save, and preset compose options.

## Fixed video regression

The separate candidate job `f1f91220-5528-4724-a96f-12e576af8de4`
linked the canonical still 3955 to MP4 3957. Both originals were retrieved.
The video retained 512 × 512, 49 frames and 16 FPS, and the retrieved still
matched the prior MCP PNG bytes.

## Production gate

The next production milestone is the stop, convert, reviewed Git diff and
cutover sequence. The managed Backend needs an NTFS Git checkout for its
recipe-directory write ACL. The source checkout on E: uses exFAT.
The formal Phase 6 exit series follows the production cutover.
