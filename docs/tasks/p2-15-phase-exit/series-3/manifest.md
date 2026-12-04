# Series 3 · Coding manifest

2026-12-04 · sentence1 delivery from [AID-292](/AID/issues/AID-292). **Sentence1 VALID, pending independent review.** Original D1 remains **1/3** and D2 pending; finished cards do not imply series PASS.

Published execution source **`ca638f3ad1c426669248f0935190d434537611ee`**; accepted executable product/test/launch **`bfc8c0c14de09616d146ee158304573f22fb4e1d`**, equal outside docs at both boundaries. This candidate changes only `series-3/run-1.md`, `run-1.json` and this manifest. The exact candidate SHA is recorded on the producing card and in its uploaded candidate work product; no push. Generic worktree/test guidance is superseded by this task's explicit canonical-main, evidence-only limits.

| Done when | Coding result / check / level | Evidence, layer, real boundary |
|---|---|---|
| D1 — three consecutive fixed sentences, zero manual fixes | **1/3**, sentence1 VALID / manual / P1 | [run-1.md](run-1.md), [run-1.json](run-1.json), [original PNG](/api/attachments/d0129efb-d6ff-414b-a18a-6dc8c20aa7f0/content), [full raw proof](/api/attachments/7d0cecec-81a3-4ff5-8d53-7cd1fd2beb18/content). Real unchanged client → official SDK → registered MCP → Backend → Civitai/ComfyUI/filesystem/Gallery. No mocks. Two full new verified downloads94/95, one image4471/artifact3886, 18 counted calls, zero interventions. Sentences2/3 not executed here. |
| D2 — CTY has seen all three images | **PENDING** / owner-demo / P1 | Producer owns all-three-image handoff and actual CTY receipt/aesthetics. Card attachment alone is not receipt. |

Verification commands in this execution used the recovered exact client, complete UTF8 request files and new per-invocation output directories:

```sh
REPO=/Users/tf00185088/Desktop/tim-project/tim-paperclip/projects/ai-drawing
(cd "$PAPERCLIP_RUN_SCRATCH_DIR/recovered/client" && shasum -a 256 -c SHA256SUMS)
# all five members OK
"$REPO/mcp-server/.venv/bin/python" "$PAPERCLIP_RUN_SCRATCH_DIR/recovered/client/client.py" --repo "$REPO" --mode send --input "$PAPERCLIP_RUN_SCRATCH_DIR/<call>.request.json" --out "$PAPERCLIP_RUN_SCRATCH_DIR/<call>"
# actual runs from canonical repository; 5 preflight + 18 counted, full list in run-1
python3 "$PAPERCLIP_RUN_SCRATCH_DIR/audit_flow.py"
# all current requests/envelopes/wire correlate; 1 generation, 2 acquisitions, 3 bounded timeouts, 0 interventions; PNG retrieved and byte/hash equal
```

The representative send command substitutes each retained invocation name from run-1; the unchanged client performs the actual send. The read-only OpenAPI fetch occurred only before counting. Resource files were fully read and hashed as evidence, never shell-downloaded. Source equality used `git diff --exit-code bfc8c0c14de09616d146ee158304573f22fb4e1d -- . ':(exclude)docs/**'` at both boundaries. Source, request and package verification scripts/results remain in raw proof.

**Offline tests/build not run or added**: valid sentence3 alone runs final Mac suites/build once. Retained accepted baseline remains Backend660 pass; MCP334 pass/1skip/3 existing `resource_register` failures; frontend27pass/buildpass. No new test result is claimed by this run. No code, workflow, dependency, schema or topic behavior changed.

Limits/adverse observations: incomplete preflight dependency health observation; three same-ID wait timeouts; initial candidate LoRA declined for empty triggers. After the counted end, reporting had dummy-signed-URL scan false positives, an oversized raw upload refusal, and an archive self-index error; full details and preserved/superseded attachment links are in run-1. All final 414 indexed members and both final uploaded contents verified. No product/client/runtime repair, relaunch, repeated generation or source deviation occurred.

Carry **2 rejections / 2 aborts / 1 historical product fix attempt / 0 failed blocker fixes**; client/redirect corrections attempt1 PASS. Sentence1 evidence alone adds no QA verdict or counter reset. Next owner: [AID-293](/AID/issues/AID-293) inspects actual result and handles only sentence2 in a new execution. Independent [QA AID-295](/AID/issues/AID-295) follows sentence3; [Producer AID-283](/AID/issues/AID-283) owns acceptance/publication/actual CTY receipt. Coding does not push.
