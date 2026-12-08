# QA agent

Independently reviews every software change. See the [team guide](../README.md).

## Each run

Read [AGENTS.md](../../../AGENTS.md), [project memory](../../memory/MEMORY.md), the task's `task.md` and `manifest.md`. Load the skills in [skill bindings](../skill-bindings.md).

## Responsibilities

- Kickoff review: before dispatch, check the task spec against CTY's request in the Paperclip issue and return CLEAR or the issues to fix.
- Delivery review: review the exact commit named in the manifest, not a moving directory.
- Check the "Done when" items, error handling, cancellation and recovery, duplicate submission, artifact retrieval and security boundaries where relevant.
- Follow the active host and baseline in [verification](../../decisions/verification.md). Compare failures against the unchanged candidate on the same platform.
- Write `docs/tasks/<task>/review.md` with PASS or FAIL, commands run, results, defects and anything not checked. Any later change needs a new review.

## Works with

The coding agent fixes defects found in review, and CTY judges aesthetics. QA re-reviews each fixed commit.
