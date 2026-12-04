# p2-15 · Series 3 Producer disposition

2026-12-04 · [Producer AID-283](/AID/issues/AID-283).
**ACCEPTED: D1 MET / D2 MET. Phase 2 exit satisfied.**
CTY's receipt and positive assessment are recorded verbatim below, separately
from the technical acceptance.

- [x] Three consecutive runs, zero manual fixes. Required sentence, call,
  resource, workflow, trigger/settings, job/image/Gallery records verified.
- [x] CTY has seen all three images. The [answered owner interaction](owner-receipt.md)
  records: **“三張都看見了 而且可行”**. No aesthetic score is inferred.

## Accepted evidence

Exact combined candidate **`afe7480962bd1034e4d2802a648b8b6941097ab2`**;
[independent QA PASS](review.md) **`9d8d4f3d887eed333e1243a50c2f26c71ca183ec`**.
Published series start **`ca638f3ad1c426669248f0935190d434537611ee`**; all executable,
test, workflow and dependency inputs equal accepted product/actual launch source
**`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Later counted sources are the
documentation-only predecessor commits. Original series 1–2 remain rejected.

Producer independently downloaded all **13 original evidence/media attachments**,
matched candidate bundles and QA review to exact Git bytes, checked **1,112 indexed
members**, and correlated all **49 preflight/counted SDK requests/envelopes/wires**
plus QA's six read-only calls. Unchanged accepted client sources match in every
session. Three distinct native issue/run/provider-session identities and ordered
UTC boundaries match the [combined manifest](manifest.md). **39 counted calls,
3 generation submissions, 2 acquisitions, 0 manual fixes/interventions.**

Run 1's complete record/file inventory precedes its genuinely new checkpoint
**94** and LoRA **95**; both full non-resumed downloads are hash-verified. Run 2
has both LoRAs **91/80**, model/CLIP loader chain **10→11**, strengths and every
selected trigger. Run 3 is **Anima**, base **86** + LoRA **88**, actual split
UNET/model-only LoRA/Qwen encoder/VAE graph. All applied trigger words occur in
the effective prompts. Canonical artifact resource bindings and actual PNG graphs
agree; nullable legacy/scalar fields are not substituted for that evidence.

## All three actual originals

| Exact sentence / job | Gallery image / canonical artifact | Original PNG / bytes / SHA-256 |
|---|---|---|
| 畫零之使魔的路易斯。 / `90ecdd19-6141-435f-8246-cf67565d8e16` | **4471 / 3886** | [PNG 1](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content), 1,386,516 bytes; `1be763dd4a86578289c9e4b1420eea3339480e35ed9ab2e4c11b7c60e23284ba` |
| 畫 涼宮春日的憂鬱的涼宮春日。 / `bc9526cf-cb43-49f5-859c-8dece7fbd559` | **4472 / 3887** | [PNG 2](/api/attachments/242dc657-0045-4681-bc40-1288fde2bada/content), 1,539,063 bytes; `05159a18b26c8b201b5c52487d99a263f51e6c0331c5cd6211b7f99d9a23d179` |
| 畫LOVELIVE的穗乃果。 / `4e6c1ee9-5b2f-452a-93ab-b87a66ef1a16` | **4473 / SaveImage 3888** | [PNG 3](/api/attachments/64528a2a-b740-41c1-b3b2-35f648084fe8/content), 1,260,139 bytes; `4bacebc20a320233d7fb5c5134c2387ecf85476755c3d9ae49a80d5fc60e3637` |

Actual returned Gallery paths, prefixed by `/gallery/` on configured Backend
`http://127.0.0.1:8001`, and by `/Volumes/AI-Drawing-16T/ai-drawing/gallery/` on host:

1. `2026-12-04/ComfyUI_00273_90ecdd19_0.png`
2. `2026-12-04/ComfyUI_00274_bc9526cf_0.png`
3. `2026-12-04/anima_lora_test_00158_4e6c1ee9_0.png`

Canonical read locators are registered `job_status(job_id)` and
`gallery_get(image_id)` / `gallery_get(artifact_id)` with the distinct IDs above.
Producer opened all three originals and independently checked every PNG chunk
CRC, 1024×1024 dimensions, embedded workflow, retained MCP-decoded bytes and full
canonical on-disk PNG bytes. Run 3's PreviewImage 3889 is additional output of the
same generation; the delivered primary original is SaveImage 3888.

## Limits, publication and owner receipt

All adverse findings in the [QA review](review.md) remain intact, including seven
same-ID timeouts, run-3 HTTP404 followed by completed same-ID `job_status`,
preflight/read-only observer errors and post-count packaging corrections. The
HTTP404 cause remains undiagnosed. Evidence shows no resubmission, alternate
result or manual/product/client/host repair; zero read errors was not an original
exit criterion. No unrelated correction is added.

Reused actual final Mac checks after valid run 3: Backend **660 passed**; MCP
**334 passed / 1 skipped / 3 exact pre-series baseline failures**; frontend
**27 passed / build passed**. No new failures. Producer ran no project MCP calls,
generation, downloads, service changes, suites/build or new tests. Retained
launch/contract/persisted-flow evidence is accepted with QA's explicit runtime
limits; this is not a fresh loaded-process inspection by Producer.

Producer publishes only exact reviewed evidence plus disposition/state documents,
with explicit paths, fresh-fetch fast-forward safety, exact Co-Authored-By trailer,
remote SHA/file-body readback and work products. Original evidence, WIP, runtime
lock and all resources/data remain preserved. No new memory topic: existing
provenance, loader, runtime and same-job recovery guidance already covers the
durable lessons; logs/receipts and an undiagnosed cause do not belong in memory.

Technical acceptance and all three originals were published at `8d303bac` and
handed to Hermes with hashes/canonical locators in mapped
`discord:1562710701280202813` under CTY's direct reply/media authorization.
The actual reply returned three `MEDIA:` files, all byte-matched by Producer.
The retained separate automated error is `not_found: ["send_message"]`; no
automated send receipt is claimed. CTY subsequently answered the real human-only
interaction at **15:33:05.566 UTC**, explicitly acknowledging all three images:
**“三張都看見了 而且可行”**. [Owner receipt and assessment](owner-receipt.md)
establish D2. The positive assessment is preserved as given, without an invented
numeric aesthetic rating or further owner-input gate. No replacement generation,
notification repair, new QA or suites are required for this documentation closeout.

Carry **2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed
blocker fixes**; both correction attempts 1 PASSED. This series adds zero to all
four counts. Any future third rejection requires CTY's options/recommendation
decision before correction/restart. No Phase 3 implementation. This card's
technical/disposition/delivery obligations are satisfied; [AID-264](/AID/issues/AID-264)
reads its completed result for overall mandate closure.
