# AI Drawing Discord bot

Slash commands that call the Backend directly (no LLM), plus an operator endpoint MCP uses to post finished results.

## Setup

Run from the same `discord-bot` directory each time. Supply settings in the process environment or an absolute private dotenv file named by `DISCORD_CONFIG_FILE`. Process variables take precedence.

| Setting | Purpose |
|---|---|
| `DISCORD_TOKEN` | Bot token |
| `GUILD_ID` | Server ID |
| `DISCORD_OWNER_USER_ID` | Optional owner ID. Enables publishing controls for this account. |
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

## Commands

- `/draw` — pick a ready shared image recipe saved through MCP or Prompt Workbench. The picker reads the Backend each time it opens. Edit the recipe's prompts and dimensions, choose 1–8 images (default 4), and submit for a job ID. The edits apply to that Windows-local draw. Reopen the picker if the recipe changes before submission.
- `/result id:<job_id>` — posts the persisted results of an image or video job.
- `/animegen_i2v`, `/wan22_animate`, `/minimax_h3_i2v` — fixed video commands. **Frozen**: kept working, not developed further; the Phase 4 image-to-video tool replaces them. Frame rules: [video frames and FILM](../docs/memory/video-frame-and-film-rules.md).

## Patreon publishing (optional)

When `DISCORD_OWNER_USER_ID` is set, the bot enables `/publish` and attaches
owner-only approval controls to eligible Gallery image deliveries in
age-restricted guild channels. The bot verifies the destination again before
sending media. Set `DISCORD_PUBLISHING_CHANNEL_ID` to receive status and recovery
messages in an age-restricted channel in that guild. The bot acknowledges an
attempt only after Discord accepts the notification. A restart between send
and acknowledgment can repeat the notification.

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
