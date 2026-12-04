# p2-15b · Producer acceptance

2026-12-04 · [Producer AID-283](/AID/issues/AID-283) · **ACCEPTED**.
This accepts the bounded checkpoint correction, not the Phase 2 exit.

- [x] The same legitimate checkpoint version/file completed through registered
  MCP, with its full body/hash verified and available, preserving download
  protections and without repair during the verification flow. Check: real
  acquisition (P1). [Coding evidence](manifest.md), [independent QA PASS](review.md).

Accepted product/test/Backend launch source:
**`bfc8c0c14de09616d146ee158304573f22fb4e1d`**; Coding report
**`7c12ce9ca82ec57dd256b43765f8485285d534b1`**, QA
**`525bc44edd30547546cc4d8bad3fa5ac3e06e708`**. Producer inspected the exact
diff: only the observed `b2-large.civitai.com` joins the existing hostname set,
with one meaningful regression and the matching Civitai topic update. All other
URL, credential, redirect and download protections remain. The released-source
same-file reproduction identifies the rejected host; the lost historical signed
Location is not reconstructed.

## Independently checked evidence

Producer downloaded and hash-verified the original [Coding archive](/api/attachments/f92f1ae9-ea54-46d1-baed-de62e2470e34/content)
(836,101 bytes; SHA-256 `569b3545437ba3be61a9ed56a67e55ed9dcdd0275dd8ddb418077418d3de092f`)
and [QA archive](/api/attachments/8ddea2f3-9ad8-4390-abfd-4931f30517ff/content)
(1,203,462 bytes; SHA-256 `067d5979c8548960fc4bd9c492e10f6c6b9389571738a2e99d132e5ee4300e46`).
All **285 Coding / 95 QA indexed members** match. QA's retained manifest equals
the committed Coding report; reports and working product equal their exact Git
sources. Both reusable client sources match the accepted attachment.

Producer correlated **15 Coding + 4 QA** complete requests, SDK envelopes and
wire results: one acquisition, zero generation, four timeout envelopes continuing
the same job. Job **`dl_26d7971b2afc4900982f0a38a8202d62`** completed resource
**92**, model/version/file **1214846/1716055/1617984**, at **12:12:38 UTC**:
**6,938,040,682 bytes**, `download_verified`, `resume_used=false`, SHA-256
**`10a207c7cc89cd354a544044c13f7f0b218c75609623ff54534a24c75c1b9af2`**.
The persisted resource is installed/available/hash-verified. Coding's and QA's
separate full physical-file read proofs agree; Producer did not reread the 6.94 GB
file. Original failed job **`dl_e31dc9abe74d4f808c007e0d0e3e8a96`** retains its
complete zero-byte failure envelope. LoRA 93 and original evidence remain intact.

Retained launch source and persisted acquisition agree: one idle-queue relaunch,
PID **67063**, ready **12:05:58 UTC**, before admission at **12:06:19 UTC**.
Startup schema/row digests match; the subsequent bounded database changes and
QA's historical-reconstruction limit remain as [reviewed](review.md).

## Verification limits and continuation

Inspected retained final-source Mac results: Backend **660 passed**; MCP **334
passed / 1 skipped / 3 reproduced baseline failures**; frontend **27 passed /
build passed**. Coding and independent QA each passed **77 affected tests**;
the baseline-validator negative control failed as expected. No new failures.
Producer ran no project MCP calls, generation, downloads, service changes,
suites/build or new tests. This accepts acquisition and retained source/runtime
proof, with no image, fresh loaded-service claim or aesthetic judgment.

Carry **2 task rejections / 2 aborted executions / 1 product fix attempt /
0 failed blocker fixes**. Redirect correction attempt 1 passes; client correction
attempt 1 remains PASSED. Original p2-15 **D1 NOT MET / D2 PENDING**; both earlier
series remain rejected. [Series 3](../p2-15-phase-exit/series-3/task.md) restarts
all three fixed sentences in new sessions against this accepted product. Resource
92 and every previously downloaded file are existing inventory, never a new
series download. The next task rejection reaches three and requires CTY's native
options/recommendation decision before another correction or restart. No Phase 3.
