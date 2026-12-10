# Shared image styles Windows rehearsal

The isolated candidate used the Phase 9 authoring changes based on
`c953cfe351c805513b09dbde58891ec32bc6a242`, with Backend on loopback port
18001 and Windows RTX 4070 Ti CUDA ComfyUI on 18188. Edge opened Workbench
on 15173 against the same Backend. Fresh MCP stdio used the registered
command and arguments with isolated source and endpoints. The local
production installation remains on `75418e7818b8`.

## Offline checks

| Check | Windows result |
| --- | --- |
| Focused Backend recipe, queue and LoRA tests | 68 passed |
| Full Backend suite | 642 passed, 150 failed, 1 skipped |
| Unchanged `c953cfe` Backend under the same sandbox | 645 passed, the same 150 failed case IDs, 1 skipped |
| Full MCP suite | 338 passed, 2 skipped |
| Frontend | 33 passed, TypeScript and production build passed |
| Discord shared draw | 5 passed |

## Running candidate and Gallery originals

An old image recipe opened with `shared_style=false`, the ready catalog
started empty, and the retired endpoint returned 404. MCP generated a draft,
opened canonical artifact `8`, and saved `p9-isolated-teaware-shared` revision
1 with sharing enabled. The next catalog read included it. A stale draw was
refused with `recipe_revision_conflict` before admission.

| Run | Job ID | Canonical Gallery originals |
| --- | --- | --- |
| MCP draft for shared save | `53850f28-3e9e-425c-898e-d0e33cbd70ed` | `8` |
| Backend two-image draw from shared revision 1 | `e2a1295f-a0f0-4f9d-b6fd-2e25e011212f` | `9` and `10`, 576 × 448, seeds `1266125764` and `2433475528` |
| Backend single draw from Workbench-authored style | `24b8d4f1-cbfc-40d5-b777-fa95901f2dab` | `13`, 640 × 512, seed `2660663493` |
| Backend draw with a retained weighted character fragment | `25b62bef-82b7-4e2f-b4f6-b5969617af9a` | `14`, 576 × 448 |

MCP returned canonical PNG bytes inline. The batch held one public job ID
and captured the effective prompt, blank negative, width, height, actual seed,
resource pins and source revision for each original. The saved recipe bytes
and ETag remained the same across the draw. The latest candidate also rejected
width 577 before admission and preserved the weighted, replaceable teapot
fragment in the valid draw. A rehearsal helper submitted one additional
isolated draw while loading a verifier. Its job was followed by ID and was
never resubmitted. This rehearsal does not count toward the formal series.

In the running Workbench, refresh and the shared filter showed the MCP save.
Workbench updated it in place to revision 2 and created
`p9-isolated-workbench-style` revision 1 through the editor. Fresh ready reads
returned both revisions. No restart occurred during that save and authoring
flow.

## Retirement and recovery

The verified local recovery archive is under `.ai-drawing/phase9-legacy-recovery/`.
Its SHA-256 is
`4e86908e322e509a08d567d5c7a21e19698cb5ce5c294e564a61313c391d94cf`.
It contains the separate live and authoring trees, 14 legacy recipes from each,
and the exclusive `style_001.json` graph. The owner explicitly approved
removal of the 76 backed-up authoring files. The candidate retains ten
ordinary draft and image recipe files. The archive was verified against
original bytes and reopened before removal.

Cold recovery tested a separate scratch Backend on 18002 after restoring a
database backup and 15 byte-identical recipe files. HTTP reads verified the
pre-field `p8-smoke-teaware` and the two shared styles with their exact ETags,
revisions and sharing states. The ready catalog returned the restored shared
styles. The current recipe store also read byte copies of the three image
recipes from a fresh scratch root.
The Backend draw checks used the same API contract as the Bot. Native Discord
picker, `/result`, paired service cutover and production rollback remain pending.
The Phase 9 formal series is 0/3.
