# Patreon publisher

## Production Gallery workflow

Codex sets the trigger. Keep the existing task paused during adoption.
The [prompt](codex/automation-prompt.txt), [Patreon Skill](codex/patreon-publish/SKILL.md)
and [Gallery instructions](codex/patreon-publish/references/gallery.md)
use the [per-invocation claim](../docs/publishing.md#local-codex-schedule).
A run may take the next ready batch even after a previous run on the same day.
Keep private account details and the signed-in browser outside Git.

Complete [Windows folder adoption](../docs/publishing-folders.md#windows-adoption)
before enabling the workflow. Upload from the saved folder capture. Keep the
original Skill's editor, claim and outcome rules. Check actual outcomes before
resolving uncertain attempts. Do not replay a publish click.

The release copies the existing Skill files unchanged. It leaves installed
user Skills and the Codex task alone. The earlier [fixed-time prompt](codex/daily-folder-prompt.txt)
and [daily guidance](gallery-folders.md) are retained for reference only.
Leave the legacy Windows tasks disabled. A release check never posts to Patreon.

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
