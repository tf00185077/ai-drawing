---
name: mcp-client-request-ingestion
description: "Recover and invoke the reviewed scratch MCP client without long interactive JSON input."
metadata:
  captured_on: "2026-12-04"
  curated_on: "2026-12-04"
---

## Context

The reusable scratch client consumes one complete UTF-8 JSON document from a file
or a noninteractive pipe at EOF, then uses the official SDK and registered launcher.
Its exact source and recovery instructions are in a durable attachment, not Git.

## Why

Interactive terminal input can fail before a request reaches MCP. Process exit or
a printed summary does not establish that a tool succeeded, and removed run-owned
scratch cannot be a future session's only client source. The original OS cause
is unproved; this is a client invocation rule, not a product-defect diagnosis.

## How to apply

Recover the reviewed attachment and verify its hashes in each new session. Send
complete request files or pipes, retaining full input/wire/response records. Keep
the project's `mcp-server/.venv/bin/python` path spelling; resolving that interpreter
symlink can select bare Python without the SDK. Inspect the full `response.json`
envelope and correlated wire, rather than assuming exit 0 means `ok=true`.
After an ambiguous submission, inspect the sent request and acknowledged job ID
before resubmitting. The client's wait bound does not prove a job failed.

## Evidence

- [Accepted client and exact artifact hashes](../tasks/p2-15a-client-transport/acceptance.md).
- [Independent file/pipe and retained live-wire review](../tasks/p2-15a-client-transport/review.md).
