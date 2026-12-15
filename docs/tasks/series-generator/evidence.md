# Workbench Series Generator on Windows

Candidate checked on 2026-12-15 against `8b04cdc`. The Windows host used its RTX 4070 Ti, a separate CUDA ComfyUI process, private SQLite databases, separate Gallery and recipe directories and a loopback test Backend. Production services, recipes and catalog initialization were left alone. Test workbooks and images are outside Git.

## First check

The owner export was 2,037,831 bytes across 35 ZIP members. The requested sheet resolved through workbook relationships. All 70,906 data rows had usable text in A–E. The observed action and outfit filters returned 174 rows, then zero with the two further filters in the [plan](../../../plans/series-generator.md#what-the-source-establishes). The isolated API staged the workbook in about four seconds and activated it in about ten milliseconds. In a race between two staged workbooks only one activation succeeded. Reopening the database retained the winner and the import lock. All nine selection modes were exercised.

In the ordinary queue, a dropped submission reply left no durable prompt ID. An interruption after the file write left a PNG without Gallery linkage. These checks used injected failures. The baseline generation used three manually composed drafts, each with one action and the same outfit, through the local recipe API and worker. All three 832 × 1216 PNGs were retrieved and decoded. Elapsed times were 19.03, 14.11 and 14.09 seconds. The baseline required three manual compositions, with no repair after submission. It is excluded from the series runs.

## Browser and GPU

A headless browser opened the built Workbench on the isolated Backend, imported a neutral example workbook, added a local row and submitted three series. The shared preset was a copy of `civitai-121263055-idol-stage-approx`. The private preset was a separate private copy with the same model and settings. The browser reopened history after submission.

| Run | Choice | Frozen entry IDs in order | Retrieved originals | Manual fixes |
| --- | --- | --- | --- | --- |
| 1 | Fixed navy outfit and varied actions, shared | 7, 4, 1 | 3 | 0 |
| 2 | Fixed reading action and varied outfits, private | 5, 4, 6 | 3 | 0 |
| 3 | Explicit order including local entry 10, shared | 3, 10, 8 | 3 | 0 |

Only one series image was outstanding at a time. The three runs finished in order, with nine distinct job IDs, Gallery image IDs, artifact IDs and original paths. Each original decoded at 832 × 1216. The checks compared positive and negative prompts, the stored sampling settings, seed `692008468258873`, checkpoint 115, the loader locator, digest and source preset ETag. Each ComfyUI history entry carried its attempt marker. A separate SQLite backup and copy of the Gallery and recipes passed integrity and foreign key checks. The restored copy contained the local addition, activation marker and all nine original links with matching PNG digests.

## Recovery and release rehearsal

After the browser runs, a separate one-image GPU check used the hardened client with a caller-assigned ComfyUI UUID. Two concurrent starts with the same key created one run. The experiment discarded the acknowledgement after the real server accepted the request, verified that the UUID was visible in the running queue, then cleared in-memory queue state. The persisted intent recovered one canonical original from history with the same ID. No repeat submission was needed. This simulated loss of process state without interrupting production.

On the isolated copy, managed compatibility mode blocked writing a new positional recipe. With positional writes enabled, Gallery save, listing both formats, reloading the recipe, replacing just the subject and previewing the retained E with a new E all succeeded. Offline checks covered the other interruption points, including a published file with lost history, changed originals, late results, confirmed failure, ordinary queue coexistence and frozen retries.

The Windows launcher suite passed 31 tests. Scratch SQLite rehearsals compared the six tables and four explicit indexes, refused partial definitions and row drift, and retained catalog, Gallery and publishing records on predecessor startup. A confirmed child that exits before the open receipt still requires idle checks before rollback. These rehearsals did not upgrade the installed launcher or activate a release.

The managed trial used a fresh restore with one additional pending row. It served health, refused series admission and drained without creating a tenth attempt. A separate Git rehearsal exported legacy and position-marked recipes, applied the patch to a second checkout, carried changes forward and verified both readers against the original bytes.

## Offline comparison

| Windows check | Candidate | Unchanged main |
| --- | --- | --- |
| Backend | 819 passed, 82 failed, 1 skipped | 789 passed, 82 failed, 1 skipped |
| Frontend | 54 passed, typecheck and build passed | 43 passed, build passed |
| Focused release launcher | 31 passed | 31 passed |

The final Backend failure IDs matched the baseline exactly. Three Civitai cases covered symlink privileges, a changed partial download and Windows FIFO support. The other 79 were resource tests invoking an offline child interpreter. The Windows environment lacked a dedicated MCP virtual environment and used the available Python 3.11 interpreter. An earlier candidate run also failed the Windows trainer descendant-exit check. That failure did not recur on two full reruns. The project introduced no changes to those tests.

## Remaining scope

Visual quality is for CTY to judge. Production requires the [managed release procedure](../../setup.md#series-generator-release), compatible rollback readers and a separate first import. The real browser runs used neutral fixture rows. The owner's export was checked separately for import and selection.
