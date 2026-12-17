# Patreon publisher

## Daily folder workflow

The Windows owner runs **Patreon 每日發文** as a local Codex automation for the
`ai-drawing` project every day at 09:00 Asia/Taipei. Keep the computer awake, the
owner signed in, Codex running and authenticated, the Backend available at
`http://127.0.0.1:8001` and the authorized creator session usable in Ego Lite.
Keep account details and credentials out of the project.

Follow [Windows adoption](../docs/publishing-folders.md#windows-adoption) before
enabling this workflow. Pair the [daily folder prompt](codex/daily-folder-prompt.txt)
with the [folder instructions](gallery-folders.md) in the installed
`patreon-publish` skill's `references/gallery.md`. The main skill and
`ego-browser` cover account access, editor actions, verification and recovery.
Keep both Windows tasks `ai-drawing-patreon-codex` and
`ai-drawing-patreon-publisher` disabled.

The [daily job](../docs/publishing.md#daily-gallery-run-on-windows) checks the
09:00–09:04 Taipei start window, Gallery schedule and attempt history. A failed
attempt also consumes the daily slot. Marking a batch ready only queues it.
After the checks pass, the job calls `POST /claims` once without parameters.
It expects an empty initial file list and `capture_required=true`. Only the
ordered files saved by `POST /attempts/{id}/capture` may be uploaded. Never
fill gaps from Gallery or prepare a second batch. Pause the Gallery queue or
the Codex automation to stop future publishing.

## Verification and recovery

- Require an exact match between the first captured file and the single image above the
  title. Every following file must appear once, in order, in the paid body. Check
  the saved editor and unlocked preview. Reject a gallery of all the files above
  the title, a repeated cover, missing or reordered images, or exposed paid content.
- Check the paid tier, disabled sale, notifications and scheduling, and the active
  claim and its deadline before publishing. A definite pre-click failure is
  `failed_before_publish`. Inspect any partially completed draft before retrying.
- A possible click without verified success is `unknown_after_publish`. Check
  the exact creator and post ID on Patreon, then reconcile the attempt in Gallery.
  Never click a second time. Verify the Backend attempt after a lost report.
- Never use a live run to test configuration. A normal run can publish to members.

## Offline Codex templates

The [prompt](codex/automation-prompt.txt), [Patreon skill](codex/patreon-publish/SKILL.md)
and [Gallery instructions](codex/patreon-publish/references/gallery.md) are templates.
Committing these files does not install a skill, update an automation, publish a post
or deploy the Backend. The creator placeholder belongs in the operator's local copy.
Keep credentials, private sign-in integrations and session data out of Git.

These templates use the optional [per-invocation claim](../docs/publishing.md#local-codex-schedule)
with `codex_head`. Each invocation can claim one ready batch even after an earlier
attempt on the same day. This mode also omits the daily job's duplicate and
preview checks. Keep the daily folder prompt and instructions together when
updating that job. Never run both policies against the same queue.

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
