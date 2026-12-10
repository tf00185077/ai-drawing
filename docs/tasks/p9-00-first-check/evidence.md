# Phase 9 Windows First check

CTY confirmed Phase 8 acceptance at 3/3 and authorized Phase 9 development
before the local production cutover. The local service and registered MCP
binding use Phase 7 `75418e7818b8`. The isolated Windows Backend used Phase 8
source `44adebe811261fcec8c4f95526e74c92c30047a2` on loopback port 18001.

## Saved recipe and discovery

The First check used the registered MCP command with isolated endpoint and
source settings. It submitted fixed-seed SDXL draft job
`d0f62168-3af4-41db-9837-04b9f6d9e9f2` on RTX 4070 Ti CUDA with checkpoint
resource `2` and an explicit empty LoRA list. MCP returned the canonical
`SaveImage` artifact `7` inline as a 513,608-byte 640 × 512 PNG, SHA-256
`cbb510b11ba151aeb558a5eca44dc8e5313e1baddde5517b24823cc402927ff1`.
`recipe_save` wrote `p9-first-check-shared-image-style` revision 1.

- Edge opened the isolated Workbench on port 15173. Its refreshed dropdown
  opened the exact saved ID and showed the watercolor teapot prompt,
  negative prompt, Euler/normal sampling, seed 1012312809 and 640 × 512 size.
- The same running Backend's legacy Discord discovery endpoint returned only
  preset `001`. The saved image recipe was absent from that response.
- The live production checkout held 24 recipe files. All matched the authoring
  checkout and recorded export byte-for-byte. Its 14 preset records included
  13 archived entries and one active entry, `001`.

## Baseline and limits

The MCP generation, original retrieval and save required zero manual fixes
and no repeat submission. The wait extension reused the original job ID. The
first observed gap was shared discovery in the legacy catalog. Native Discord
picker and comparator draw require an authorized test channel. The API read
does not establish a Discord interaction or a real comparator draw. See the
[Windows First check](../../../plans/shared-image-styles.md#windows-first-check)
for the remaining checks before production acceptance.
