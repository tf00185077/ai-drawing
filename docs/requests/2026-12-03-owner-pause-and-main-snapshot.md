# Owner pause and current-main snapshot

2026-12-03 · Source: CTY in AI Drawing project Discord `1562710701280202813`.
Coordination: [Producer AID-217](/AID/issues/AID-217).

## Owner request

Verbatim:

> 將現在專案本機內容整理後發佈到main。我再看看roadmap跟現在實作範圍要怎麼調整。先把公司pause。

Explicit continuation after a tool-approval timeout:

> 繼續整理並發布到 main

English meaning: pause the company first, organize and publish the current local
project to `main`, then let CTY review the roadmap and implementation scope.
The continuation authorizes snapshot publication, not company resumption.

## Operator application

AI Drawing was paused through its native company operation. Its active Coding run
was cancelled and fresh live-run reads returned zero. Existing tasks,
prerequisites, role settings, attachments and rejection histories remain; no card
was marked done or accepted as part of this operation. The owner direction was
recorded on the native Producer card and read back before continuing publication.

The starting local and published `main` was
`941de8b1f7956883fae0931930d179dd5a1f43f2`. This snapshot preserves the stopped
p2-09 source and tests plus the necessary status documents. It is an explicit
owner-authorized **unreviewed snapshot**, not ordinary accepted-product publication
and not a new p2-09 acceptance. Normal independent QA and Producer acceptance are
not retroactively waived. Further execution awaits CTY's direction.

The existing roadmap, task specification, kickoff CLEAR, acceptance reports and
REGISTRY are preserved unchanged. CTY has not yet supplied a revised roadmap or
implementation boundary; this publication supplies no substitute decision.

## Scope available for owner review

| Area | Status in this snapshot |
| --- | --- |
| Civitai discovery, durable downloads, registered reads/reuse, resource-ID workflow binding and automatic trigger/parameter defaults | Previously accepted through p2-08; see [CURRENT](../CURRENT.md#accepted-source) and the linked acceptance reports. |
| Explicit local resource registration, p2-09 | Interrupted implementation preserved; kickoff CLEAR only, no final Coding delivery or independent delivery-QA verdict. |
| Aggregate download budget, coherent Civitai replacements/removals and real Phase 2 qualification | Still outstanding under the unchanged [roadmap](../roadmap/ROADMAP.md). |
| Product deployment, real image generation and artistic acceptance for the recent increments | Not established by this publication. |

The p2-09 work in progress adds selected-file registration request/status schemas,
`reg_` operation/key/claim tables, a read-only hashing/registration service, bounded
provider metadata lookup and resource routes. It also connects download ownership
and install conflicts, adds `resource_register` and registration-aware wait handling,
and updates the discovery consumers and tests. The source catalog now declares
35 intents; the independently accepted p2-08 baseline remains 34. This description
identifies code present for inspection, not verified completion of those behaviors.

Primary implementation entrypoints:

- [Registration schema](../../backend/app/schemas/resource_registration.py)
- [Registration service](../../backend/app/services/resource_registration.py)
- [Metadata lookup](../../backend/app/services/registration_metadata.py)
- [Resource routes](../../backend/app/api/resources.py)
- [MCP registration intent](../../mcp-server/mcp_server/tools/resource_register.py)
- [Backend draft tests](../../backend/tests/test_resource_registration.py)
- [MCP draft tests](../../mcp-server/tests/test_resource_registration.py)

[The complete p2-09 task](../tasks/p2-09-local-resource-registration/task.md) remains
the specification, not a claim that this interrupted snapshot satisfies D1–D4.
[QA AID-252](/AID/issues/AID-252) has not reviewed a final delivered candidate.
No final implementation manifest, delivery PASS or acceptance is manufactured.

## Publication verification and limits

Snapshot verification checks Python syntax parsing for the 19 preserved changed
Python files, Git whitespace, staged source/document scope, added-content credential
patterns, local document links, unchanged roadmap/task/acceptance/REGISTRY bytes,
and final remote commit/tree readback. These checks are not feature tests.

No new product feature/full suites, frontend build, REGISTRY qualification, service
deployment/probe/restart, real generation, provider/model download, owner Gallery
retrieval or Windows test is performed for snapshot publication. Previous p2-08
results stay attributed to their reviewed candidate; they do not qualify p2-09.
Private configuration, credentials, databases, models, Gallery files, caches, raw
logs and temporary runner artifacts are not part of this source publication.
