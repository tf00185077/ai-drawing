---
name: backend-startup-additive-schema
description: "Inspect the whole database schema delta when relaunching current Backend source against an older SQLite database."
metadata:
  type: project
  curated_on: "2026-12-04"
---

## Context

Backend `init_db` registers the ORM models, calls `Base.metadata.create_all` and adds missing nullable columns from `_ADDITIVE_COLUMNS`. Startup can therefore change an older database's schema outside the feature being exercised.

## Why

Reading equal values through the old column list does not establish that the schema stayed unchanged. Normal startup can add tables or columns without changing those selected values.

## How to apply

Follow [host Backend relaunch and backup guidance](../setup.md#relaunching-an-existing-host-backend). When checking database preservation, inspect the table/column delta as well as existing values and account for `init_db`'s additive changes. Keep schema-change claims separate from row-value claims; do not restart or edit data merely to correct a report.

## Evidence

- [Database startup](../../backend/app/db/database.py): `init_db`, `_ADDITIVE_COLUMNS` and `Base.metadata.create_all`.
