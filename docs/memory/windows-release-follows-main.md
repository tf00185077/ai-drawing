---
name: windows-release-follows-main
description: "Ask the owner to confirm deploying the current main, then resolve origin/main for the Windows launcher."
metadata:
  type: project
  curated_on: "2026-12-10"
---

## Context

On 2026-12-10 the service ran `02a6019` from the unmerged
`phase-10-patreon-publishing` branch while `main` lacked all of Phase 10.
A release from `main` would have rolled back Phase 10 and its SQLite
migration. CTY merged Phase 10 into `main` and directed that releases follow
`main`. CTY confirms the deployment of the current `main` in chat. The operator
resolves its exact revision for the launcher at deployment time.

## Why

A release from a side branch leaves `main` behind production, so the next
release from `main` silently removes deployed features.
`C:\Program Files\AI Drawing Services\release-source.txt` is a leftover of
the legacy deployment and is not updated by managed releases.

## How to apply

- Merge phase branches and live recipe exports into `main` and push before
  requesting confirmation to deploy the current `main`.
- After confirmation, fetch and resolve the current `origin/main` tip. Use its
  commit and tree for staging, the launcher receipt, and rollback verification.
- Before planning a release, run `Submit-WindowsRelease.ps1 -Current` and
  confirm the active commit is an ancestor of the resolved `main` commit.
- Never read the active release from `release-source.txt`.
- PowerShell 7 for the release scripts is available at the Codex runtime
  `pwsh.exe` under `%USERPROFILE%\.cache\codex-runtimes`; the routine
  release commands run unelevated.

## Evidence

- [Windows release submission](../../scripts/windows-release/Submit-WindowsRelease.ps1).
- [Windows setup](../setup.md#windows-local-deployment).
