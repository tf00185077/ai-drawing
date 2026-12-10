# Phase 8 First check

**Status: PENDING — to be hand-run by the owner on the Windows host before exit runs**

The [Phase 8 plan](../../roadmap/PHASE-8.md) governs this check. It cannot run
on the development machine, which has no model disks and no configured ComfyUI.

## Procedure

On the Windows host, through MCP only, pick 3 Civitai image pages of supported
families whose generation data is published (at least one Pony or Illustrious).
For each page:

1. `civitai_resource_acquire`, then `wait_for_job`.
2. `generate(mode="template", resource_selection=..., prompt=..., seed=..., ...)`
   with the published settings, then `wait_for_job`.
3. `gallery_get`.

Record for each page: page, published keys, applied keys, owner verdict
(matches / differs), the published setting the owner or agent blames for a
difference, and every manual fix (the baseline count).

A manual fix is defined in the [phase rules](../../roadmap/ROADMAP.md#phase-rules).

## Results

| Page | Published keys | Applied keys | Owner verdict | Setting blamed for a difference | Manual fixes |
| --- | --- | --- | --- | --- | --- |
| | | | | | |
| | | | | | |
| | | | | | |

Baseline manual-fix count: _pending_

## Gate

If any page differs because of a setting the templates cannot apply (expected:
clip skip), stop and report to the owner with this evidence. That setting gets
its own short task spec before Task 3 continues. Otherwise continue.
