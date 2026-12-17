# AI Drawing Discord bot

Slash commands that call the Backend directly (no LLM), plus an operator endpoint MCP uses to post finished results.

## Setup

Run from the same `discord-bot` directory each time. Supply settings in the process environment or an absolute private dotenv file named by `DISCORD_CONFIG_FILE`. Process variables take precedence.

| Setting | Purpose |
|---|---|
| `DISCORD_TOKEN` | Bot token |
| `GUILD_ID` | Server ID |
| `DISCORD_OWNER_USER_ID` | Optional owner ID. Enables publishing controls for this account and identifies the one permitted series operator. |
| `DISCORD_SERIES_CHANNEL_ID` | Optional age-restricted text channel for the two series commands and automatic results. |
| `DISCORD_SERIES_TOKEN` | Separate private random token shared with the local Backend for series access. |
| `DISCORD_PUBLISHING_CHANNEL_ID` | Optional age-restricted channel in the configured guild for attempt notifications. |
| `BACKEND_BASE_URL` | Set to `http://127.0.0.1:8001` for the native Windows Backend. The application default is `http://localhost:8000`. |
| `DISCORD_DELIVERY_LEDGER_PATH` | Absolute path to an already provisioned delivery ledger |

The bot needs the `applications.commands` scope. Use a private local NTFS state directory with restricted access and a direct path free of junctions or symbolic links.

```powershell
Set-Location discord-bot
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
$env:DISCORD_CONFIG_FILE = 'E:\private\ai-drawing\discord.env'
```

For a **fresh delivery history only**, create the private state directory first, then run this command with the intended production configuration, interpreter and working directory. Provisioning refuses to overwrite a ledger or checkpoint.

```powershell
.\.venv\Scripts\python.exe -c "from bot.config import load_config, ledger_binding; from bot.delivery import DeliveryLedger; c=load_config(); DeliveryLedger.provision(c.delivery_ledger_path, binding=ledger_binding(c))"
```

For an existing installation, stop its owner first. Back up the ledger and its adjacent `.checkpoint` together, verify the SHA-256 of each copy against its source, and keep the originals. The checkpoint records the ledger file's SHA-256. The binding covers the working directory, state root, source, runtime and public configuration. When moving hosts or updating these inputs, review any rebind on an isolated copy against the backup and preserve the ledger ID, attempts, receipts and holds. Startup validates the existing binding and checkpoint. A mismatched binding or uncertain send keeps delivery closed until the owner reconciles the history. [Ledger recovery rules](../docs/memory/discord-bot-config-and-ledger.md)

With the owner stopped, validate the intended pair and inspect its unfinished attempt count.

```powershell
.\.venv\Scripts\python.exe -c "from bot.config import load_config, ledger_binding; from bot.delivery import DeliveryLedger; c=load_config(); store=DeliveryLedger(c.delivery_ledger_path,binding=ledger_binding(c)); print('Unfinished attempts:',store.uncertain_count); store.close()"
```

With a validated ledger and zero unfinished attempts, start the bot in the foreground. For a closed startup set `AI_DRAWING_MAINTENANCE=closed` in the environment or config file. This skips Discord login and exposes the authenticated loopback status and drain routes when configured.

```powershell
.\.venv\Scripts\python.exe -m bot.main
```

Press **Ctrl+C** in that PowerShell window to close admission and drain active deliveries. If the 30-second drain expires, the process keeps ownership. Check its maintenance status and press Ctrl+C again once the active deliveries have finished. Keep the `.owner` file in place between runs.

If initial command synchronization or operator listener startup fails, the bot drains admitted work, closes the gateway, releases its ledger and reports the startup error in the console.

## Managed Windows handoff

Use the installed `release_clients.py` helper from the [Windows setup](../docs/setup.md)
with the private Bot environment. The `discord` command supplies the verified
directory, interpreter, commit, epoch and snapshot path. Configure the operator
token and aliases for the authenticated loopback probe on port 8765. Leave
`AI_DRAWING_MAINTENANCE` at its default for managed admission. An explicit
`closed` additionally fences this process until restart.

A managed candidate with exclusive ledger ownership logs in while held. It
compares the configured guild's actual slash commands with local handlers and
options using read-only Discord requests. No automatic registration, test
interaction or test message is performed. Check
`GET /operator/v1/maintenance/status` with the existing bearer token only
after confirming the listener. The managed launcher uses a fresh random
32-character lowercase hexadecimal nonce in `X-AI-Drawing-Probe` and sends
an HMAC-SHA256 in `X-AI-Drawing-Proof`. It verifies the signed report against
that nonce without sending the token. This proof grants no delivery or
shutdown privileges. Compare
`commit`, `epoch` and the startup source digest `version` to the verified export.
`ready` covers the live gateway, `commands` covers registration and local dispatch,
and `ledger` requires valid history without holds. Review `command_changes`
privately. A registration change outside the approved scope is an exception
that requires an owner decision. Never sync commands as a readiness probe.
`local_closed` reports a local stop or hold independently of release admission.
A competing owner cannot log in or certify a drain.

Callbacks, notification polling, acknowledgments and replies require passed checks
for the pinned commit and an explicitly opened Discord entry and delivery operation.
Generation, series and publishing actions additionally need the corresponding
operation. Every operator delivery requires bearer authentication and an allowed
destination. Legacy callers can omit all release headers. A caller supplying
any release header also needs MCP admission and all matching startup headers.
Checks remain valid for the activation. Missing state, a changed epoch, a
failed check or a lost gateway suspend effects. Reconnecting triggers another
command check. To stop a managed Bot, use
Ctrl+C or the authenticated `POST /operator/v1/maintenance/close` with
`{"timeout":30,"stop":true}`. On HTTP 202, wait for active work to finish and
request the stop again. Verify process exit and the matching positive receipt
at `AI_DRAWING_BOT_DRAIN_RECEIPT`. The receipt is invalidated on startup.
A clean stop verifies a lock-held backup beside the ledger, named
`<ledger>.<sha256>.bak` with its matching `.checkpoint`. A missing or stale
receipt, unfinished send or failed backup requires operator review.

### Approve an offline rebind

For a [routine Windows deployment](../docs/unified-releases.md), the owner's
single approval includes the Bot handoff. Codex performs these checks and
the rebind without a second prompt or a chat exchange about digests. The
approved release can change the versioned working directory and Bot source.
Keep the existing ledger, owner, guild, destinations and private settings.

1. Drain and stop the incumbent. Preserve its paired backup. Run the installed
   helper's `inspect-ledger` command with the intended candidate selected. It
   locks and verifies the pair, rehearses the new binding on a private copy and
   reports changed binding fields, unfinished attempts and three SHA-256 digests.
2. Verify the trial passed, no attempts are unfinished, and every change
   matches the approved release. Keep the exact `ledger`, `checkpoint` and
   `target` digests for recovery. If the binding matches, skip the rebind.
   Stop and report unexpected changes, an invalid pair or uncertain sends.
   For a standalone rebind outside a deployment, obtain owner approval for
   the specific change and digests.
   Run the same helper's `rebind --ledger <sha256> --checkpoint <sha256> --target <sha256>`.
   The helper calls `python -m bot.rebind inspect` and `python -m bot.rebind apply`
   in the selected Bot directory. Installation verifies the backup again, changes
   only the binding and preserves the ledger ID, attempts, receipts and holds.
3. Verify the new binding and zero unfinished attempts before starting the
   Bot. If interrupted, reconcile the pair before resuming with **the same
   approved command**. It accepts only the original pair, the exact
   interrupted transition or the installed result.
   On any other change, stop and reconcile. Never provision over history.
   Rollback requires another review against the current pair and predecessor
   binding. Confirm the ledger and gateway checks before selecting admission.

## Commands

- `/draw` — pick a ready shared image recipe saved through MCP or Prompt Workbench. The picker reads the Backend each time it opens. Edit the recipe's prompts and dimensions, choose 1–8 images (default 4), and submit for a job ID. The edits apply to that Windows-local draw. Reopen the picker if the recipe changes before submission.
- `/series` — preview and start a series of up to 200 images with a shared style or an enabled Workbench preset.
- `/series_history` — privately browse Workbench and Discord series, select finished pictures for publishing, or reopen a Discord delivery.
- `/result id:<job_id>` — posts the persisted results of an image or video job.
- `/animegen_i2v`, `/wan22_animate`, `/minimax_h3_i2v` — fixed video commands. **Frozen**: kept working, not developed further; the Phase 4 image-to-video tool replaces them. Frame rules: [video frames and FILM](../docs/memory/video-frame-and-film-rules.md).

## Discord series

1. Deploy the [series preset and delivery tables](../docs/setup.md#discord-series-release) and [selection storage](../docs/setup.md#discord-series-image-selection-release). Keep the Backend on loopback. Generate a dedicated random token locally and set the same `DISCORD_SERIES_TOKEN` in the private Backend and Bot environments. Keep it separate from the Discord login and operator tokens. Never include it in commands, logs or Git.
2. Set the bot's `DISCORD_OWNER_USER_ID` and `DISCORD_SERIES_CHANNEL_ID`. Only the configured owner can operate series in the designated age-restricted text channel. The channel may be visible to other server members. Give the bot View Channel, Send Messages, Read Message History and Attach Files. **Everyone with access to this channel can see the progress card and automatic PNG uploads.** Original files may include prompts and other generation metadata. The picker, prompts and manual retrieval use private interaction replies.
3. Validate the ledger binding with the new source, owner and destination as described in [Setup](#setup). Keep both series-specific settings absent to leave the commands disabled. Restart the bot and verify the guild sync and one private preview. A missing or mismatched Backend token denies series access.
4. Use the [Workbench guide](../docs/series-generator.md#generate-from-discord) for quick modes and presets. A request that loses its response has a same-key retry. Check history first. A new confirmation can produce a separate series.

For a quick combination, set the group count and images per group separately. The product must be at most 200. **Subject only** takes a single image count. A shared Workbench preset keeps its groups, pairing rule and optional B/D filters. You can change images per group for one run without editing the saved preset.

In **Action × outfit**, select labels across pages. With seven actions and six outfits, **Cross combinations** can select up to 42 real pairs. At four images per group, **Select all** produces up to 168 images. At five images per group, the button offers a sample of 40 pairs. **Individually distinct** can use each label once.

The bot checks pending deliveries every eight seconds. Each series has one progress message. The bot verifies original paths, job IDs and PNG digests, then sends finished originals in batches within upload limits. Large or unverifiable files require Workbench review. Late confirmed images can produce another notification. Existing receipts prevent automatic redelivery of already sent jobs. An uncertain external send leaves the ledger on hold. Reconcile it before retrying. Series originals are excluded from ordinary `/result` and operator delivery by job ID. Local Workbench history includes both origins.

### Select series pictures for publishing

Open `/series_history` in the configured channel, choose a series and select **Pick for publishing**. The private picker includes all local Workbench series, including runs made with private recipes. Only Discord runs belonging to this owner, guild and channel can appear alongside them. Automatic channel uploads and Discord regeneration stay limited to those Discord runs. Workbench recipes remain subject to the usual sharing controls.

The [picker guide](../docs/series-generator.md#pick-series-images-in-discord) covers paging, selection recovery and approval. Saving a draft and confirming its queue position are separate actions. Use `/publish` to check the queue.

## Patreon publishing (optional)

When `DISCORD_OWNER_USER_ID` is set, the bot enables `/publish` and attaches
owner-only approval controls to eligible Gallery image deliveries in
age-restricted guild channels. The bot verifies the destination again before
sending media. Set `DISCORD_PUBLISHING_CHANNEL_ID` to receive status and recovery
messages in an age-restricted channel in that guild. The bot acknowledges an
attempt only after Discord accepts the notification. In unmanaged mode a restart between
send and acknowledgment can repeat the notification. Managed releases use
the publishing attempt ID to retry only the acknowledgment after a recorded
send, even if the destination has changed. Changing the managed publishing
channel or owner requires an approved ledger rebind. A lost
Discord receipt holds delivery for owner review.

Recovery controls address the attempt shown in the notification. After a bot
restart, use Workbench for recovery or reopen `/publish` for current status.
Rehearse the revision-bound ledger handoff before restarting an existing bot.
[Publishing operations](../docs/publishing.md)

## Operator / MCP result delivery (optional)

With `DISCORD_OPERATOR_TOKEN` and `DISCORD_DESTINATION_ALIASES` set, the bot serves an authenticated endpoint on `127.0.0.1:8765` that posts a completed `job_id` to an allowlisted alias. Set `MCP_DISCORD_OPERATOR_URL` to the bot's loopback URL and `MCP_DISCORD_OPERATOR_TOKEN` to the same operator token for the registered `deliver_to_discord` tool. Deliveries are de-duplicated per job and channel.

## Known limits

- The Backend queue is in memory; a restart loses queued and running jobs. Finished results stay available to `/result`.
- `/result` matches the Gallery by the first 8 characters of the job ID.
- Results over about 24 MB are posted as Gallery links instead of attachments.
