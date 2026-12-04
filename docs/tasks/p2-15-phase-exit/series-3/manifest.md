# Series 3 · Coding manifest

2026-12-04 · [Sentence1 AID-292](/AID/issues/AID-292) and [sentence2 AID-293](/AID/issues/AID-293). **Two VALID Coding contributions, independent series review pending.** D1 remains **2/3**; D2 actual CTY receipt/aesthetics pending. Finished cards do not imply series PASS.

Published baseline **`ca638f3ad1c426669248f0935190d434537611ee`**; accepted product/test/Backend launch **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**. Sentence1 source both boundaries ca638f3a; sentence2 both boundaries **`f99b123d894329206bf2cf6f7a70ee85b7646c1b`**, docs-only descendant, all executable/workflow/test/dependency inputs equal accepted source. Canonical `main`, no worktree. Current candidate changes only `series-3/run-2.md`, `run-2.json` and this combined manifest; predecessor `run-1.md/json` bytes preserved. Exact candidate SHA is on the producing card and uploaded candidate work product. Coding does not push.

| Done when | Coding result / check / level | Evidence, layer, real boundary |
|---|---|---|
| D1 — three consecutive fixed sentences, zero manual fixes | **2/3 contributions**, independent QA pending / manual / P1 | [run-1.md](run-1.md), [run-1.json](run-1.json): new full verified checkpoint94/LoRA95 downloads, image4471/artifact3886, 18 counted calls. [run-2.md](run-2.md), [run-2.json](run-2.json): two LoRAs91/80 through actual model/CLIP chain, every trigger applied, image4472/artifact3887, 9 counted calls. Real unchanged client → official SDK → registered MCP → Backend → Civitai/ComfyUI/Gallery. No mocks. One generation per sentence, zero product/client/runtime interventions. Local reader/source-lookup errors and bounded timeouts disclosed. Sentence3 not executed here. |
| D2 — CTY has seen all three images | **PENDING** / owner-demo / P1 | Producer owns all-three-image handoff and actual CTY receipt/aesthetics. Attachments alone are not receipt. |

Sentence1 original [PNG](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content) and [final raw proof](/api/attachments/7d0cecec-81a3-4ff5-8d53-7cd1fd2beb18/content) remain unchanged. Sentence2 [original PNG](/api/attachments/242dc657-0045-4681-bc40-1288fde2bada/content) is **1,539,063 bytes**, SHA256 **`05159a18b26c8b201b5c52487d99a263f51e6c0331c5cd6211b7f99d9a23d179`**; [raw proof](/api/attachments/0cc41fb7-1d4a-480a-a71f-37f51cf08564/content) is **6,626,745 bytes**, SHA256 **`ab12ce404cda5e9168bafdc44973e620171135e331c0b7eed9e2b26c25baab4f`**. All 218 indexed members and uploaded PNG/raw contents read back and verified. PNG decoded/opened and equals Gallery bytes; its embedded graph equals artifact graph.

Verification used the exact recovered accepted client with complete UTF8 request files and new invocation output directories:

```sh
(cd "$PAPERCLIP_RUN_SCRATCH_DIR/recovered/client" && shasum -a 256 -c SHA256SUMS)
# all five members verified, unchanged at end
"$PWD/mcp-server/.venv/bin/python" "$PAPERCLIP_RUN_SCRATCH_DIR/recovered/client/client.py" --repo "$PWD" --mode send --input "$PAPERCLIP_RUN_SCRATCH_DIR/<call>.request.json" --out "$PAPERCLIP_RUN_SCRATCH_DIR/<call>"
# sentence2: 2 preflight + 9 counted; exact invocation names/inputs/envelopes/wire in run-2/raw
python3 "$PAPERCLIP_RUN_SCRATCH_DIR/audit_flow.py"
# PASS: 11 calls correlated; 1 generation, 0 downloads, 1 same-ID bounded timeout;
# exact 2-LoRA chain/triggers, PNG CRC/embedded graph and physical bytes match
```

The per-call representative command substitutes each actual retained name in run-2. Read-only OpenAPI was fetched only before counting. Physical selected files were fully read and hash-checked as evidence; no shell download. Source equality uses `git diff --exit-code bfc8c0c14de09616d146ee158304573f22fb4e1d -- . ':(exclude)docs/**'` at both boundaries plus staged equality. Retained accepted launch/PID/cwd/listener and contract equality correlate with persisted MCP download/artifact readbacks; health alone is insufficient.

**No offline suites/build or new tests** in sentences1/2. Only a valid sentence3 runs final suites/build once. Retained accepted baseline: Backend660 passed; MCP334 passed/1 skipped/3 existing `resource_register` envelope failures; frontend27passed/build passed. No new offline result is claimed. No product, workflow, dependency, schema or topic behavior changed.

Limits/deviations: task explicitly overrides generic worktree/test guidance with canonical-main/evidence-only limits. Sentence1 packaging/health/timeouts remain in its untouched evidence. Sentence2 preserves style80 `sha256_verified=null` despite independent matching physical/Civitai hashes; wait image artifact pointer is null and legacy image LoRA scalar shows only the last loader. Full canonical artifact binding/graph and PNG graph prove both LoRAs. Local read-only scripts guessed missing evidence/template paths and image fields; read the actual existing layout/fields after exceptions, without modifying the accepted SDK client or repairing/resubmitting any product operation. Full observations in run-2/raw for independent QA. No repair approach was attempted.

Carry **2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed blocker fixes**; client/redirect correction attempts1 PASS. No new QA verdict or counter reset. Next: [AID-294](/AID/issues/AID-294) inspects actual sentence2 result, then handles only sentence3 in a new native session. [QA AID-295](/AID/issues/AID-295) owns series review; [Producer AID-283](/AID/issues/AID-283) owns acceptance/publication/actual CTY receipt. A further rejection reaches three and requires Producer's existing CTY options/recommendation interaction before correction/restart.
