---
name: runtime-source-contract-verification
description: "Verify the loaded Backend contract separately from the checkout before relying on revision lineage or another newly deployed behavior."
metadata:
  type: project
  curated_on: "2026-12-04"
---

## Context

The host Backend is a long-running Python process. Its cwd can point at the current repository while its imported code still implements an older contract. MCP health checks reachability, not loaded-source identity. Repository revision support does not prove that the service persists revision annotations.

## Why

An agent can send valid current-source revision context to a reachable older Backend and receive null context in submission, status and Gallery responses. That cannot establish traceable revision lineage.

## How to apply

Follow [host Backend relaunch guidance](../setup.md#relaunching-an-existing-host-backend) for process, queue and data-path checks. Identify the launch source by Git SHA, then check the live `/openapi.json` and a persisted generation round trip before claiming the deployed contract. Do not infer the loaded commit from health, process cwd or a later checkout hash.

## Evidence

- [Revision schemas](../../backend/app/schemas/generate.py): `RevisionContextRequest`, `RevisionContext` and `GenerateRequest.revision_context`.
- [MCP health](../../mcp-server/mcp_server/tools/health.py): Backend/dependency reachability reads.
- [Verification decision](../decisions/verification.md): source identity is the Git commit.
