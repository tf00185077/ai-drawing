# Patreon publisher

## Production Gallery workflow

Codex schedules the Windows job once a day by default when enabled. Each
authorized invocation can claim one eligible batch. Another invocation on
the same day can publish the next eligible batch. No daily cutoff, calendar
quota or Codex execution ID is used. Leave the task paused during adoption.
Keep the retired Windows tasks disabled.

1. Follow [folder adoption](../docs/publishing-folders.md#windows-adoption)
   and the [managed release procedure](../docs/setup.md). Keep the creator
   mapping, sign-in integration, flagged sets and Ego Lite profile private.
   Use the production project under `clients/project` on the Windows host.
   Require the actual resolved [project Skill](../.agents/skills/ai-drawing-patreon/SKILL.md)
   and its [helper](../.agents/skills/production.py). During verification use
   only `verify`. Never probe with a state read, login, claim, draft or post.
2. In a separately confirmed one-time migration, preserve the existing task
   ID, recurrence, model, local permissions and pause. Bind to that production
   project and the [short prompt](../.agents/skills/ai-drawing-patreon/task-prompt.txt).
   Compare the supported readback privately with the installed
   `release_clients.py verify-task --expected-id <existing-id>` using JSON on
   stdin. A paused, stale, unknown or changed task cannot authorize claims.
   Never rewrite task drift automatically. The offline prompts in `codex/`
   point to the same Skill. The standalone template and private installed
   Skill provide no managed Gallery entry.
3. For an authorized run use the [Gallery procedure](../.agents/skills/ai-drawing-patreon/references/gallery.md)
   and [editor checks](../.agents/skills/ai-drawing-patreon/references/editor.md).
   Read queue and attempts, then request the first ready ID once with
   `codex_head`. Preserve pause, exclusive claim and deadline. Check the
   creator, same-post history, saved file hashes, safety, exact paid tier,
   one cover and ordered paid body in the editor and both previews. Turn
   off individual sale, member notification and scheduling. Recheck the
   live saved capture immediately before the sole publish click.

## Verification and recovery

After a lost claim or report inspect its existing record and stop. A confirmed
pre-click failure requires correction and an explicit retry action. Keep
uncertain outcomes in `needs_check` for owner verification by creator and
numeric post ID. Never repeat a possible click. A confirmed post leaves the
queue. Retry only the archive if the saved version failed to reach `已發佈`.

## Legacy Chrome publisher

The remaining sections describe the retired implementation for reference only.
Its media checks are incompatible with the current layout. Leave it disabled.

The original Windows-local publisher asks the Backend for one claim and opens installed
Google Chrome only for a valid, unexpired claim. The Backend owns the publish
time, pause state, queue and recovery. The Chrome profile belongs to a dedicated
Windows user. Use the Traditional Chinese Patreon editor for this profile.

## Set up the private configuration

Install the publisher requirements into its Python 3.11 virtual environment.
Keep the config and browser data outside the source checkout, with access
limited to the profile's Windows user. Set PUBLISHER_CONFIG_FILE to the
absolute config path or supply it with --config. Example config with
placeholder paths and creator slug:

    {
      "backend_url": "http://127.0.0.1:8001",
      "profile_dir": "C:\\ai-drawing-publisher\\chrome-profile",
      "browsers_path": "C:\\ai-drawing-publisher\\browsers",
      "headless": true,
      "failure_dir": "C:\\ai-drawing-publisher\\failures",
      "creator_slug": "your-creator-slug"
    }

Sign in manually in installed Chrome under the profile's Windows user with
--user-data-dir pointing to the dedicated profile directory. Close Chrome
before running the publisher. Create the private failure directory to enable
local screenshots on a failure. Screenshots may show draft content.

## Schedule on Windows

After acceptance, run register-task.ps1 with the absolute accepted -SourceRoot,
venv -PythonPath, private -ConfigPath and Windows -ProfileUser. Pass a
PSCredential created with Get-Credential for that same user for logged-off
execution. Use headless mode with this principal. Windows Task Scheduler
manages the credential. Add -InteractiveOnly instead to run only when the
profile's Windows user is signed in. -PrintDefinition shows the XML without
registering anything.

The task runs every 15 minutes, starts when available after a missed tick, and
allows one instance at a time. The Backend decides when a batch is due or
whether a retry can claim it. Use a distinct -TaskName for the authorized
paused or empty rehearsal. Verify that the task can run when its user is
signed out before relying on unattended execution.

For an authorized manual run, start at the accepted source root and use the
publisher venv's Python:

    & 'C:\ai-drawing-publisher\venv\Scripts\python.exe' -m publisher.patreon.run --config 'C:\ai-drawing-publisher\config.json'

## Recover an attempt

Check the Backend record before taking action. A failed preparation can leave
one draft with its URL recorded. A verified login loss or CAPTCHA needs the
profile owner. A busy profile needs the manual Chrome window closed.
If the editor cannot prove the image order, empty body, exact paid tier,
notification switch off, or saved status, the attempt stops before publishing.
The publisher rechecks the draft identity, complete media region, paid tier,
notification switch and saved state at the click. A bare post URL also needs
a matching creator profile link inside the share dialog. An authorized
Patreon rehearsal must verify the live editor's media region and filenames,
the body editor, the controls after their panels close, and the share dialog.

After a click with an ambiguous result, check the draft and published posts
before resolving the batch. If the report response is lost, let the Backend
reconcile the open attempt.
