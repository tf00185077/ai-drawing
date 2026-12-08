# Phase 5 production verification

On 2026-12-08, the managed Windows Backend and the Phase 5 MCP server used
source revision `8766df2069f1361f8535a600d1598f927aa4a020`. The installed
Backend app matched the deployment archive byte for byte across 113 files.
The sole listener on 8001 belonged to the running `AIDrawingBackend`
LocalService process tree. The pre-deployment SQLite backup passed
`PRAGMA quick_check`. ComfyUI provided CUDA on the same RTX 4070 Ti.

## Offline checks

The release check ran 11 focused Backend tests and 86 focused MCP tests
successfully, with one MCP skip. The broader Windows baselines and frontend
build are recorded in the [first check](../p5-00-windows-first-check/task.md#offline-verification).

## Training and resource admission

The first production start returned HTTP 400 before creating a durable job or
name reservation. Four private ancestors of the LoRA publication root lacked
the Backend service SID's directory metadata access. The corrective change
granted that SID `ReadAttributes` and `Synchronize` with non-inheriting entries
scoped to those directories. The three-run series then started from zero.

The predeclared series used the owner dataset `first_test` and Anima base
resource `86`. Each training used 20 images, 768px, batch size 1, BF16,
four epochs, five repeats, 400 optimizer steps and a frozen text encoder.
The first active CUDA worker was observed on the RTX 4070 Ti and traced
through Accelerate to the managed Backend process.

| Output name | Training job | Resource ID | Original Gallery artifacts |
| --- | --- | ---: | --- |
| `hnkblue_anima_phase5_exit_01` | `ea53c723-b14b-4d38-b42a-d29265b65d9a` | 97 | 3940, 3942, 3944 |
| `hnkblue_anima_phase5_exit_02` | `d171c266-1c12-4ad4-9c28-b940d9c0e238` | 98 | 3946 |
| `hnkblue_anima_phase5_exit_03` | `c448a298-dbcc-4e87-83a2-09b9eb50bcc4` | 99 | 3948 |

The first completed status for each job supplied its resource ID. Exact-name
lookup returned that same verified resource and training job. The final and
published LoRA file hashes agreed for all three jobs. The series completed
without manual workarounds or mutation retries. Expected bounded waits polled
the existing job IDs through 39 training wait timeouts.

## Image generation

The first registered LoRA generated three images from park, greenhouse and
lantern prompts. Each subsequent LoRA generated one image from the same park
prompt and seed. The five jobs used the ordinary MCP `generate` intent with
base resource `86`, the newly admitted LoRA and the Anima template.

## Original retrieval

All five canonical SaveImage originals were retrieved through `gallery_get`.
The returned bytes matched the saved Gallery PNGs by length and SHA-256 and
decoded at 512 × 512. Gallery metadata and embedded graphs agreed on the
applied resource ID, verified LoRA hash, native loader name, strength and
trigger. The private receipt directory is
`phase-5-production-8766df2/acceptance-series-02`.

## Running trainer cancellation

Dedicated job `8ff80122-6422-4378-b9ae-5f96c8790ec6` was cancelled while the
RTX 4070 Ti reported compute PID 40924 in its managed Backend process tree.
The same job returned canonical `cancelled`. Its owned processes had exited,
the dataset lock was released and no final file, publication or resource
record existed. The run folder remains available.

## Visual assessment

The three first-run images share a blue dress and blue hair across the
different scenes. The owner dataset shows orange hair. The fixed prompts
omitted hair color to test the trigger's behavior across scenes.
A separate control kept the first LoRA, park prompt and seed and added only
`orange hair`. Gallery original 3950 showed orange hair and the blue dress.
This control is outside the three-run series. Owner assessment of character
fidelity remains pending.
