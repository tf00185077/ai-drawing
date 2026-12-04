# p2-15a client transport · Coding delivery

2026-12-04 · [Coding AID-284](/AID/issues/AID-284) · correction attempt 1.
**D1 measured MET; independent [QA AID-285](/AID/issues/AID-285) pending.**
Candidate is the local commit containing this manifest; its full SHA is pinned
in the Coding completion comment. No push or product acceptance is claimed.

| Item | Check / level / result | Evidence | Layer / real boundary / mocks |
|---|---|---|---|
| D1 — complete Unicode ingestion and complete read-only MCP response; original generation unsent | Manual / P1 / MET by Coding | Source and evidence attachments below; `verification.json`, `operations.json`, `original-file/`, `original-pipe/`, `unicode-read/` | Recovered client → official Python MCP SDK 1.26.0 → byte observer → unchanged registered launcher/server → running Backend non-saving composition. No mocks. |

## Durable client and evidence

- [Exact reusable client ZIP](/api/attachments/bb614124-1d32-43e6-8c2b-aed7680ca884/content),
  **9,398 bytes**, SHA-256
  `2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`;
  work product `216c3a47-24e1-4c00-96f3-30902b265179`.
  Includes `client.py`, `wire_tap.py`, both inputs, `SHA256SUMS` and `README.md`
  with authenticated attachment recovery, hash checks and file/pipe launch commands.
- Exact executed `client.py`: **5,849 bytes**, SHA-256
  `a617b4a9aac70e18c0f34eca35311ae76e0d54b4558b6a417e89af9f61dcfdc3`.
  `wire_tap.py`: **888 bytes**, SHA-256
  `431b7fb61ed9cabd50f36066d58f9988c4d1648e88ce7f0cb391d1be6535da5b`.
- [Raw byte/wire verification ZIP](/api/attachments/a6a6b737-729c-4ece-8377-594bfb3f0318/content),
  **449,018 bytes**, SHA-256
  `51375ee28693fcc80967a7066b0f6c28826837339967226f3cb1bd2ee9a442eb`;
  work product `c39ab9c4-1a85-492e-b425-5d1b0f8c386e`.
  Includes complete input/wire/output, discovered schemas, commands/exit codes,
  comparison source/output, original archive, recovery notes and file hashes.
  Both attachments were downloaded back and verified; all 86 inventoried
  evidence members matched. Execution used the recovered source without edits.

## Measured result

Source was canonical `main` at released
`2d2312c8a5c86fe5d7c6c795f47ee4eeba7de1a1`. The original archive matched
`6b2087a3004f439c56c22bf188f9399208a70e21aa443419e8f90f76eb1f81a4`.
Its saved intended command is **1,535 ASCII/UTF-8 bytes**, reconstructed in
series 1 from the actual invocation; original PTY bytes are unavailable.
File and pipe ingestion preserved those bytes and every parsed field:
SHA-256 `aef527ca5e8346d8f197d12939f928a9c1a4140cfb384b02bcaed6e0699d51cd`.
Both dry runs started no SDK and sent zero requests.

The separate Unicode request is **48,533 bytes**, SHA-256
`44d0f7a5557542342f1ee21da4edea7285c3bd0e3a15bb894d3ed1035043bb05`.
Fresh discovery returned 33 tools. Exactly one tool call was sent:
`prompt_compose`, advertised `Risk: read`, with literal positive/negative
fragments and no save/combination input. It returned `ok=true`, HTTP 200, at
**10:48:03.461448–10:48:03.496988 UTC** in run
`255d2455-cfb1-4833-9c36-bcf2a76b6b32`.

The 48,357-byte canonical UTF-8 arguments matched input and captured wire:
SHA-256 `16d22b7b305764f56564561221e0d97c0971cfab4c28229c8d01c959e96ab9be`.
The entire wire result equaled the SDK response and recorded call result;
text and structured envelopes agreed. All 48,167 positive bytes and 49
negative bytes returned unchanged, including CJK, Hangul, emoji and combining
accents. The complete response file is **290,919 bytes**, SHA-256
`08ea33d3056f8d81917a64afbcd23bb121acc3d1598915a74872273d4a0e36ee`.
`saved_combination=null`; no terminal-input repair occurred in this call.

## Verification and limits

The five recorded commands (discovery, original file/pipe dry runs, Unicode
dry run and live read) exited 0. The manual byte/wire comparison also exited 0.
No harness tests or suites/build were added or run. No generation or image
retrieval occurred. SDK reads are bounded to 75 seconds; same-job waits retain
the current `timeout_seconds <= 50` input and no automatic submission retry.
No job wait or fresh loaded-Backend source identity was verified.

The earlier run ended on provider capacity before upload and its scratch was
removed. Its successful read and pre-SDK wrong-interpreter launch failure
survive only in the transcript; they do not support this delivered result.
`recovery-notes.md` discloses this loss and the fresh verification. The new
durable source was uploaded before execution. The original OS cause remains
unproved; no product defect is established.

`git diff --exit-code 5f2d9efbc6e21f0e26f7b09096339ba8675996c8 HEAD -- .
':(exclude)docs/**'` and the product worktree comparison passed. Only this
manifest is committed. The download-owner lock hash is unchanged; original
review/evidence, resources and unrelated WIP are preserved. Full logs and
scratch source stay outside Git; known-secret scans passed. No scope deviation
or abandoned product implementation; canonical main overrides the generic
worktree instruction. Existing suite failures are recorded in the original
[review](../p2-15-phase-exit/review.md), not rerun here.

Carry **1 p2-15 task rejection, 1 aborted execution, 0 product fix attempts,
0 failed blocker fixes**. This preflight is not an exit run and does not change
the series-1 verdict. QA owns D1 review; [Producer AID-283](/AID/issues/AID-283)
alone owns acceptance and all three fresh sentences after reviewed correction.
