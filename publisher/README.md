# Patreon publisher

## Production Gallery workflow

The [project Skill](codex/patreon-publish/SKILL.md) and its
[Gallery reference](codex/patreon-publish/references/gallery.md) are the
single source for publishing instructions. Edit them together in this
checkout. Keep account details and browser sessions private.

- Point the local `patreon-publish` Skill directory at the project's
  `publisher/codex/patreon-publish` directory. A Windows directory junction
  keeps both paths on the same files without a second installation.
- Use the [Codex task prompt](codex/automation-prompt.txt) in the Windows
  project, replacing `{{creator}}` only in the local task. The prompt
  selects the Skill. Set the trigger and pause state in Codex.
- See [folder setup](../docs/publishing-folders.md#windows-adoption)
  and the [Backend API](../docs/publishing.md) for storage and recovery.

The Chrome publisher and Windows scheduled tasks are retired. Leave them
disabled. A configuration check does not authorize a post.
