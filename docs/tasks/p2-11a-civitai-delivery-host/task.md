# p2-11a · Civitai delivery host

Phase 2 · [p2-11](../p2-11-fix-blockers/task.md) · no kickoff; checklist-only QA.

## Task and purpose

Remove the download-host blocker behind p2-10 [manual-fix rows 6–8](../p2-10-real-run-baseline/manual-fixes.md),
so the initial MCP acquisition downloads and registers the selected file.

## Do

- Make the smallest provider redirect-policy change for the observed host
  `civitai-delivery-worker-prod.5ac0637cfd0766c97916cefa3764fbdf.r2.cloudflarestorage.com`.
- Keep the existing HTTPS, credential-forwarding, safetensors, size, free-space,
  hash-verification and no-overwrite rules; update the matching Civitai topic doc.
- Use a file not already installed for the real rerun. Preserve every existing
  model, dataset, output and Gallery record. Follow one job ID through timeouts.

## Do not

Add arbitrary CDN hosts, automatic resume/retry/cancellation, local-registration
design, refactoring or unrelated fixes. MCP entrypoint and deployment confirmation
belong to p2-11b. Other findings get one backlog line.

## Done when

- [ ] One real Civitai `.safetensors` acquisition through MCP completes its initial
  download job as `download_verified`, with registered resource ID, byte count and
  verified hash. No manual download, outside-MCP request or acquisition retry;
  `adopted_existing` does not prove this fix. Evidence links record the tool calls.
- [ ] One focused offline regression test covers the observed allowed redirect
  and existing cross-origin credential handling.
- [ ] Full Backend and MCP suites pass once on the final candidate, with per-test
  timeout 60 seconds; acceptance remains the real rerun above.

## Limit

One working day, about 300 non-test lines. Stop for CTY if the same blocker fails
after two fix attempts. Record acceptance as this ticked checklist with evidence
links; no running logs or source inventories.
