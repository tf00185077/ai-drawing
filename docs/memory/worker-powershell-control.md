---
name: worker-powershell-control
description: "Worker PowerShell output is UTF-8 text only, records vanish on restart, and there are no update routes."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

stdout/stderr return as strict UTF-8 text. Command records live only in worker memory. Updates and restarts are ordinary scripts sent through the command routes; no managed update route exists (Phase 3 adds authentication, Phase 3.5 Mac-driven updates).

## Why

Binary output is corrupted, old command IDs disappear after a restart, and agents look for update endpoints that do not exist.

## How to apply

Base64-encode binary data in scripts. Read a command's result before the worker restarts. Update the worker by submitting scripts.

## Evidence

- [PowerShell control](../../worker/windows/powershell_control.py).
- [Windows worker](../windows-worker.md).
