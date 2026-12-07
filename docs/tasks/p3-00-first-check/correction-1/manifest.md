# R1 inventory evidence correction

2026-12-07 · Coding [AID-303](/AID/issues/AID-303) · evidence-correction
attempt 1 delivered for independent [QA AID-304](/AID/issues/AID-304).
Producer acceptance remains separate on [AID-302](/AID/issues/AID-302).
**R1 only; no product change or Windows acceptance.**

## Provenance and scope

- Brief/base: `f2c990d4fef73b5ffdcbc7d3c1ef25d185f4a611`.
  Original candidate: `f2202743df9c3b63125519eabe39dde1a73d7765`.
  Original independent FAIL: `8a0e638cf9bccf155b2f80883963c33dcafe8dfd`;
  its review is preserved unchanged.
- Executed source remains `0f18fde49cccaf218a3ea9aa1a7652e797f4d35f`;
  retained product/Backend launch source remains
  `bfc8c0c14de09616d146ee158304573f22fb4e1d`.
- Reused [original evidence ZIP](/api/attachments/127bec13-2a29-476f-ab36-e8c0861ea75e/content):
  8,861 bytes, SHA-256
  `4da365db22ecb3504afb0fc0dcb31aa9762a94cf8a25e4559d8ec5489efa5171`.
  Its `model-inventory.json` SHA-256 is
  `ccb006d55328a9d8586bd42f53bcddda2354d6e861190bb87ec68c09481cf0f8`.
- The exact delivery candidate is the commit containing this manifest; its full
  SHA is reported on AID-303 and in uploaded `candidate.json`. Uploaded notes
  are compared byte-for-byte with that commit; the bundle includes its patch
  and original receipts for review outside this checkout.

Only the [original manifest](../manifest.md) inventory summary/table/Anima notes,
one repeated claim in the [prepared procedure](../windows-hand-run.md), and
this handoff change. Encoder **29** and VAE **9/65/72/78** already have hashes
matching the physical observations. Their verification stamps do not validate
current stats; the resource binding omits these fixed workflow dependencies.
LoRA **80** still has a matching hash and null `metadata.verification`.
No rows, stamps or bindings were created or repaired.

## Done-when evidence

| Item | Check / level | Evidence and layer | Real boundary / mocks |
|---|---|---|---|
| D1 — correct original D3 | manual / P1 | Original ZIP inventory `files[*].resource_records` compared with corrected summary/table/dependency notes; original QA R1 supplies stamp limits. | Existing receipts and unchanged resolver source; no mocks, DB query or model rehash. |
| D2 — exact provenance and limits | manual / P1 | This manifest, full candidate SHA on AID-303, uploaded `candidate.json` and exact commit patch. | Git/document evidence; no service or generation inference. |
| D3 — notes-only delivery | manual / P1 | Explicit three-path commit, `git diff --check`, exact file diff and upload-byte checks. | Committed documents and downloaded attachments; original FAIL/product/tests/private/data unchanged; no push. |

## Verification and retained limits

The downloaded original ZIP and inventory member match the pinned byte counts
and SHA-256 values. Manual field comparison confirms all five encoder/VAE rows
name the same paths and hashes as their two physical observations. Exact diff
and whitespace checks cover only the three notes above; no tests are added or
changed and no suites are run. Existing test failures are not remeasured.

**Offline tests:** none. **Running services:** original observations retained;
no new service check or restart. **Real generation:** none. **Original image
retrieval:** none; only evidence attachments are retrieved. **Windows/transfer:**
unexecuted. D1/D2/D4/D5 remain accepted observations within Producer's original
limits; the one HTTP 422 `invalid_resource_selection` admission rejection still
has no job/prompt/Gallery/artifact/original. Zero manual fixes. Windows access
and resource-ID/worker sequencing remain unresolved on Producer's existing
cards; this correction authorizes no alternative run or implementation.

Same-task counts after delivery: **1 QA rejection / 1 delivered evidence repair
attempt / 0 failed blocker fixes**; correction attempt 1 awaits independent QA
and Producer acceptance. Phase 2 counts remain **2 rejections / 2 aborts /
1 historical product fix attempt / 0 failed blocker fixes**. No stop count is
reset and no Phase 3 exit is accepted.

No deviations from the notes-only brief and no abandoned implementation.
Canonical main, concurrent unrelated edits, private configuration, runtime
lock and retained stash are preserved. Models/data/outputs/Gallery are not
accessed or modified for this correction.
