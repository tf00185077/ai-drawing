# Phase 6.6 Windows First check

2026-12-17 · implementation checkout `042fd3d` · isolated hand runs before the
[implementation plan](../../superpowers/plans/2026-12-17-unified-windows-releases.md).

## Read-only baseline

`-Current` reported `0dbf530`, managed and open. Backend and ComfyUI ran as
LocalService on loopback 8001 and 8188. Port 5173 was occupied, 8765 had no
listener. The installed release folder grants the Backend SID read access.
The ordinary user could read the status mirror. Neither list access nor status
proves permission to update protected settings. Codex points into the authoring
checkout. Python 3.11.7 loaded MCP 1.28.1 and Pillow 11.2.1, differing from
the MCP lock. Process counts changed between snapshots. Two Bot Python
processes do not prove two ledger owners. Keep private profile data off Git.

## Rehearsals

- Scratch read-only Git exports of `75418e7` and `042fd3d` took 4.632 seconds
  including process probes. The old stdio connection still listed 30 tools
  after switching the selector. A fresh process listed 33. Both advertised
  the same SDK version. The existing project Skill resolved. The Patreon
  project Skill was absent. The user Skill and templates differ. Direct MCP
  delivery and ComfyUI administration bypass normal Backend admission.
- Synthetic Discord ledger and checkpoint, 2.047 seconds including setup.
  The existing owner lock worked. Source, config and working directory changes
  prevented reopening. A manual forward and reverse change on a copy retained
  the same receipts, uncertain send hold and original bytes. Intermediate
  unpaired writes failed validation. Held mode registered eight local commands
  but skipped login. Simulated connection failure released ownership.
- Nine scratch recovery cases in 5.665 seconds used the existing monitor,
  journal, SQLite copies and separate restart processes. Children, Git staging
  and GPU activity were simulated. Termination before confirmation reopened
  the predecessor. Death between confirmation and opening reopened the new
  release on boot. A failed opening with a busy queue could reboot into the
  candidate. Compatible recovery preserved both SQLite rows but selected an
  older recipe. Persist each decision and reconcile live mutable data before
  switching in either direction.

## Limits and interventions

Manual setup, read-only elevated inventory, one historical path correction,
two manual ledger binding changes and a sandbox-denied SQLite backup followed
by a focused reproduction and an elevated isolated rerun. No clean exit claimed.
No live switch, private ledger copy, remote login, message, generation, claim
or publishing action. Actual ACLs for new exports, live Codex resolution,
Discord gateway readiness, writable production paths, reboot and recovery
still need attended checks. Keep the existing task paused.
