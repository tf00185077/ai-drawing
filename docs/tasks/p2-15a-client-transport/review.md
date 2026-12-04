# p2-15a independent client transport review

Verdict: **PASS**
Review round: 1 · correction attempt 1 · 2026-12-04 · [QA AID-285](/AID/issues/AID-285)

| Done when | Level / check | Result |
|---|---|---|
| D1 — complete long Unicode ingestion and complete real read-only registered-MCP response; original generation unsent | P1 / manual byte/hash comparison and retained real MCP read | **PASS**. QA recovered the exact client, independently repeated file/pipe ingestion offline, and inspected complete retained request/wire/response bytes. |

## Exact reviewed evidence and client

Reviewed candidate/evidence commit:
**`c330f915b4376f4c236588e8298941c882b14f5f`**, pinned by
[Coding AID-284](/AID/issues/AID-284)'s completion comment. Execution source:
`2d2312c8a5c86fe5d7c6c795f47ee4eeba7de1a1`.
The uploaded manifest matches its exact committed bytes.

- [Reusable client ZIP](/api/attachments/bb614124-1d32-43e6-8c2b-aed7680ca884/content):
  **9,398 bytes**, SHA-256
  `2894eb22f491610dee8e7ca25118067fd7115b937642a2bcf12248546ad7abf0`.
  Exact `client.py`: **5,849 bytes**, SHA-256
  `a617b4a9aac70e18c0f34eca35311ae76e0d54b4558b6a417e89af9f61dcfdc3`.
  Exact `wire_tap.py`: **888 bytes**, SHA-256
  `431b7fb61ed9cabd50f36066d58f9988c4d1648e88ce7f0cb391d1be6535da5b`.
- [Coding byte/wire evidence](/api/attachments/a6a6b737-729c-4ece-8377-594bfb3f0318/content):
  **449,018 bytes**, SHA-256
  `51375ee28693fcc80967a7066b0f6c28826837339967226f3cb1bd2ee9a442eb`.
  All **86** inventoried member lengths/hashes passed independent comparison.
- [Original failure archive](/api/attachments/57601e13-ec5e-4af9-ad41-e6a028a757a0/content):
  **142,944 bytes**, SHA-256
  `6b2087a3004f439c56c22bf188f9399208a70e21aa443419e8f90f76eb1f81a4`.
  Its files match the original records embedded in Coding's evidence.

QA downloaded the durable client into fresh run-owned scratch; its source and
inputs match Coding's executed recovered copies. The ZIP includes hashes and
authenticated recovery/file/pipe launch instructions. No old scratch path is
needed. Source inspection confirms one shared EOF/file ingestion function,
official Python MCP SDK, fresh discovery, complete records, a 75-second SDK
read bound, one call without submission retries, and `timeout_seconds <= 50`
for same-job waits. Those waits were not exercised.

## Independent checks and results

QA ran `qa_manual_review.py` in scratch with the following recovered-client
commands, using `mcp-server/.venv/bin/python` and a new output directory for
each invocation:

| Command/check | Result |
|---|---|
| `client.py --mode dry-run --input original-intended.json --out <new>` | Exit 0; all **1,535** bytes and parsed fields preserved; SDK not started, zero requests. |
| Same original input through subprocess stdin pipe with `--input -` | Exit 0; identical bytes/fields; SDK not started, zero requests. |
| `client.py --mode dry-run --input long-unicode-request.json --out <new>` | Exit 0; all **48,533** UTF-8 bytes and parsed fields preserved; zero requests. |
| Same Unicode input through subprocess stdin pipe with `--input -` | Exit 0; identical bytes/fields; zero requests. |
| Independent original/archive/source hashes and complete JSON-RPC argument/result comparisons | Final scratch audit exit 0. |

Original intended-input SHA-256:
`aef527ca5e8346d8f197d12939f928a9c1a4140cfb384b02bcaed6e0699d51cd`.
It is an ASCII request reconstructed in series 1 from the actual invocation,
not recovered PTY bytes. It remained unsent in Coding's fresh records and all
QA dry runs. Unicode-input SHA-256:
`44d0f7a5557542342f1ee21da4edea7285c3bd0e3a15bb894d3ed1035043bb05`.

The sufficient real-boundary evidence is Coding run
**`255d2455-cfb1-4833-9c36-bcf2a76b6b32`**, at
**10:48:03.461448–10:48:03.496988 UTC**. QA independently parsed its entire
raw sent/received JSON-RPC streams and correlated response IDs. Discovery
contains **33** tools and advertises `prompt_compose` as `Risk: read`.
Exactly one tool call was sent: that composition with only literal positive
and negative fragments, no combination ID or save input. The registered
launcher is unchanged; server stderr records the Backend composition HTTP 200.

Complete canonical UTF-8 arguments match input and wire: **48,357 bytes**,
SHA-256 `16d22b7b305764f56564561221e0d97c0971cfab4c28229c8d01c959e96ab9be`.
The entire wire result equals `response.json` and the recorded SDK call result.
The **290,919-byte** response file has SHA-256
`08ea33d3056f8d81917a64afbcd23bb121acc3d1598915a74872273d4a0e36ee`.
Its text and structured envelopes agree, `ok=true`, `isError=false`;
all **48,167 positive bytes** and **49 negative bytes** match the input in
returned fragments, prompts and generation fields, including CJK, Hangul,
emoji and combining accents. `saved_combination=null`, with no warnings.
The recorded file ingestion, call and response required no terminal-input repair.
**QA made zero project MCP calls**; this is independent inspection of a real
retained read plus newly executed offline ingestion, not a fresh QA live read.

## Scope, findings and limits

No blocking defects found in this criterion. QA inspected the execution
commands from both correction runs, including the interrupted
`465d2769-ca38-4a85-a641-0c901725f1e8` run. They show scratch-client/evidence
work and read-only composition, with no generation/resource-acquisition calls,
product/test edits, service restart or configuration intervention. Historical
downloads inside the original archive belong to series 1, not this correction.
The interrupted run's raw scratch was lost; its earlier read and pre-SDK
wrong-interpreter failure survive in telemetry and are not the D1 proof.

QA ran `git diff --exit-code 5f2d9efbc6e21f0e26f7b09096339ba8675996c8
c330f915b4376f4c236588e8298941c882b14f5f -- . ':(exclude)docs/**'`
and the candidate-to-worktree product comparison: both exit 0. The candidate
changes only this task's manifest. The runtime lock hash matches Coding's
before-record and QA's before/after readings; unrelated WIP is preserved.
No model/Gallery changes or image retrieval occurred in this correction or QA.
These conclusions cover inspected source and execution records, not an
independent whole-host event audit.

No full suites/build, new tests, product mutation or unrelated registry gate
was run, as explicitly excluded by this task. QA's first scratch audit stopped
on SDK discovery's additional optional null fields; the corrected comparison
preserves every schema field, and final audit passed. The initial script/output
is retained. This was an inspection-script correction, not a transport failure.

The precise original OS/PTY cause remains **unproved**; no product defect is
established. No fresh loaded-Backend source identity, job-wait/cancellation
execution, generation, new image, owner receipt or aesthetics is certified.
The historical series-1 image **4470 / artifact 3885** remains historical;
this transport preflight is not an exit run. The original p2-15 **D1 remains
NOT MET / D2 PENDING**.

## Evidence and disposition

[QA raw output, exact inputs, archives and independent audit](/api/attachments/1dc115fa-37c1-4a79-b965-22c78f85ea36/content),
artifact work product **`b8f3c493-2516-4e74-83d1-85257d3c496a`** on this review
card: **1,592,076 bytes**, SHA-256
`b8f7a0a578811ca9e56f0846c3602b2d07d4787bdec19320e8f720d95ff0be53`.
Known-secret scans passed; raw output stays outside Git. Only this review is
committed locally; no push.

Carry unchanged **1 p2-15 task rejection, 1 aborted execution, 0 product fix
attempts / 0 failed blocker fixes**. Correction attempt 1 passes its bounded
criterion and adds no rejection. [Producer AID-283](/AID/issues/AID-283) owns
separate acceptance and dispatch of all three fixed sentences again, in order
and in new sessions, including genuinely new checkpoint/LoRA downloads in
sentence 1. QA starts no sentence. This review card is complete with PASS;
any later client/evidence change requires a new review.
