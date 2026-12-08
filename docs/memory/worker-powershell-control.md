---
name: worker-powershell-control
description: "Worker PowerShell output is UTF-8 text only, records vanish on restart, and there are no update routes."
metadata:
  type: project
  curated_on: "2026-12-07"
---

## Context

On the retained LAN worker, stdout/stderr return as strict UTF-8 text. Command records live only in worker memory. Updates and restarts use the existing command routes. The permanent Windows-local deployment keeps that worker paused.

## Why

Binary output is corrupted, old command IDs disappear after a restart, and agents look for update endpoints that do not exist.

## How to apply

Apply this guidance only when operating the separate LAN worker. On that service, Base64-encode binary data in scripts and read a command's result before a restart. Use the [Windows-local setup](../windows-local-migration.md) for the active host.

## Evidence

- [PowerShell control](../../worker/windows/powershell_control.py).
- [Windows worker](../windows-worker.md).
