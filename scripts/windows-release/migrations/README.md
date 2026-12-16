# Windows release database definitions

Include a JSON file in this directory beside the Backend changes. Use a new
ID for each transition, for example `gallery-notes-v1`. The operator supplies
the ID to `Submit-WindowsRelease.ps1 -MigrationId` after owner approval of the
current main. Keep the filename equal to the ID plus `.json`. Use lowercase
ASCII letters, digits and hyphen-separated words starting with a letter and
ending in `-v` plus a positive version. The ID has at most 64 characters.
The launcher reads a regular non-executable Git blob up to 64 KiB.

The [selection table](series-picks-v1.json) illustrates table creation.
The following example adds an optional field and an ordinary index to an
existing table.

```json
{
  "format": 1,
  "id": "gallery-notes-v1",
  "add_columns": {"generated_images": {"note": "TEXT"}},
  "indexes": {
    "ix_generated_images_note": {"table": "generated_images", "columns": ["note"]}
  }
}
```

- Include at least one operation, with at most 128 table creations, column additions and index creations combined.
- Identifiers use a lowercase ASCII letter followed by lowercase letters, digits or underscores, up to 64 characters. Avoid SQLite keywords. The names `rowid`, `oid` and prefixes `sqlite_` and `pragma_` are reserved.
- New table definitions contain an ordered `columns` object of field names and types. Allowed types are `INTEGER`, `BOOLEAN`, `DATETIME`, `TEXT`, `JSON`, `FLOAT`, `REAL`, `BLOB` and `VARCHAR(n)` for n from 1 to 99999.
- For new tables, `required` lists non-null fields. Use an ordered `constraints` array with one key per entry. `primary_key` takes required columns, `unique` takes column names and `references` takes a local column, parent table and the parent's single primary key column. For an autoincrementing key, use `autoincrement` with one required integer field instead of a separate primary key.
- Existing tables support nullable additions without defaults. Indexes use existing columns or columns added in the same definition. Arbitrary SQL, expressions, triggers, data changes and destructive operations are outside this format.
- The Backend must independently create the same schema on startup. Match SQLAlchemy column and constraint order exactly. Include existing-table additions in the startup logic as well. For an existing table an index may require an explicit idempotent creation step because SQLAlchemy `create_all` skips that table.

Keep previously deployed definitions unchanged. Use the [release procedure](../../../docs/setup.md#approved-database-additions) and verify the receipt, exact commit, tree and application health after the switch.
