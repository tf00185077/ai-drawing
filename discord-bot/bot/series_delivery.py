"""Private, restart-safe Discord progress and Gallery image delivery."""

import asyncio
import hashlib
import io
import logging
import time
from uuid import UUID

import discord
import httpx

from .api_client import BackendError
from .delivery import DISCORD_MAX_FILES_PER_MESSAGE, DISCORD_UPLOAD_LIMIT_BYTES, DeliveryError
from .maintenance import guarded
from .publishing_views import NO_MENTIONS, is_age_restricted
from .series_views import result_view

logger = logging.getLogger(__name__)
READ_ERRORS = (BackendError, httpx.HTTPError, OSError)
CHANNEL_ERROR = "請由本人在指定的私人年齡限制頻道操作。"


def _progress_text(run, note):
    done, total = run["completed"], run["total"]
    state = {
        "queued": "排隊中", "running": "生成中", "paused": "已暫停，請在工作台查看",
        "completed": "已完成", "partial": "有未完成項目",
    }[run["status"]]
    style = discord.utils.escape_markdown(discord.utils.escape_mentions(run["recipe_id"][:80]))
    text = (
        f"**系列 #{run['id']} · {state}**\n風格 {style}　完成 {done} / {total} 張\n"
        f"剩餘 {run['outstanding']}　失敗 {run['failed']}　待確認 {run['needs_review']}"
    )
    if note:
        text += "\n" + note
    return text


def _image_url(item):
    job_id = item.get("job_id")
    url = item.get("original_url")
    if not isinstance(job_id, str):
        return None
    try:
        if str(UUID(job_id)) == job_id and url == f"/gallery/series/{job_id}.png":
            return url
    except ValueError:
        pass
    return None


class SeriesRuntime:
    """Only runs admitted for this owner, guild and channel appear in the inbox."""

    def __init__(self, client, config, api, delivery):
        self.client = client
        self.config = config
        self.api = api
        self.admission = client.admission
        self.delivery = delivery
        self._target = f"channel:{config.guild_id}:{config.series_channel_id}"
        self._task = None
        self._stop = asyncio.Event()
        self._last_progress = {}

    def _channel(self):
        channel_id = self.config.series_channel_id
        if not self.config.owner_user_id or not channel_id:
            return None
        channel = self.client.get_channel(channel_id)
        if (getattr(channel, "id", None) != channel_id
                or getattr(channel, "type", None) != discord.ChannelType.text
                or not is_age_restricted(channel, self.config.guild_id)):
            return None
        try:
            guild = channel.guild
            if getattr(guild, "unavailable", False) or channel.permissions_for(guild.default_role).view_channel is not False:
                return None
            permissions = channel.permissions_for(guild.me)
            if permissions.send_messages and permissions.attach_files:
                return channel
        except (AttributeError, TypeError, discord.DiscordException):
            return None
        return None

    def allowed(self, interaction):
        return (
            interaction.user.id == self.config.owner_user_id
            and interaction.guild_id == self.config.guild_id
            and interaction.channel_id == self.config.series_channel_id
            and self._channel() is not None
        )

    async def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self._poll())

    async def close(self):
        self._stop.set()
        if self._task is not None:
            await self._task

    async def _poll(self):
        while not self._stop.is_set():
            await self.poll_once()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=8)
            except TimeoutError:
                pass

    @guarded("series_poll")
    async def poll_once(self):
        if self._channel() is None:
            return
        try:
            pending = await self.api.pending_notifications()
        except READ_ERRORS:
            logger.warning("Could not read series notifications")
            return
        for run in pending:
            if self._stop.is_set() or self.admission.status()["state"] != "open" or self._channel() is None:
                return
            try:
                await self._progress(run)
                if not run["outstanding"]:
                    note = await self._images(run)
                    if note:
                        await self._progress(run, note)
                    await self.api.ack(run["id"], run["notification_revision"])
                    self._last_progress.pop(run["id"], None)
            except (*READ_ERRORS, DeliveryError, discord.DiscordException):
                # A lost send receipt holds the ledger. A lost backend ack is
                # replayable because every successful Discord send is recorded.
                logger.warning("Series notification incomplete for run %s", run["id"])

    async def _progress(self, run, note=""):
        run_id = run["id"]
        content = _progress_text(run, note)
        previous = self._last_progress.get(run_id)
        now = time.monotonic()
        if previous and previous[0] == content and now - previous[1] < 3000:
            return
        channel = self._channel()
        if channel is None:
            raise DeliveryError("series_channel", CHANNEL_ERROR, status_code=403)

        async def create():
            return await channel.send(content, view=result_view(self, run), allowed_mentions=NO_MENTIONS)

        receipt = await self.delivery.series_message(
            f"{run_id}:progress", self._target, create,
            permitted=lambda: self._channel() is channel, artifact_count=0,
        )
        if receipt.deduplicated:
            # Edits target the existing message ID even after a bot restart.
            message = channel.get_partial_message(int(receipt.message_ids[0]))
            try:
                await message.edit(content=content, view=result_view(self, run), allowed_mentions=NO_MENTIONS)
            except discord.NotFound:
                # Do not replace a deleted progress card. Results remain available.
                pass
        self._last_progress[run_id] = (content, now)

    @guarded("callback")
    async def images(self, interaction, run_id: int, *, originals: bool):
        if not self.allowed(interaction):
            await interaction.response.send_message(CHANNEL_ERROR, ephemeral=True)
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            run = await self.api.run(run_id)
            if run["id"] != run_id:
                raise DeliveryError("series_run", "無法核對系列，請重新開啟 /series_history。")
            note = await self._images(run, interaction=interaction, originals=originals)
        except DeliveryError as error:
            note = str(error)
        except READ_ERRORS:
            note = "暫時無法讀取圖片，請稍後從 /series_history 查看。"
        if note and self.allowed(interaction):
            await interaction.followup.send(note, ephemeral=True, allowed_mentions=NO_MENTIONS)

    async def _images(self, run, *, interaction=None, originals=False):
        """Only transmit verified originals. Keep one bounded upload in memory."""
        channel = self._channel()
        if channel is None:
            raise DeliveryError("series_channel", CHANNEL_ERROR, status_code=403)
        limit = min(DISCORD_UPLOAD_LIMIT_BYTES, channel.guild.filesize_limit)
        action = "auto" if interaction is None else str(interaction.id)
        title = "原圖" if originals else "已完成圖片"
        chunk, size, skipped = [], 0, []
        delivered = self.delivery.delivered_series_jobs(self._target, run["id"]) if interaction is None else set()

        async def flush():
            positions = "、".join(str(position) for position, _, _ in chunk)
            content = f"系列 #{run['id']} · {title} · 第 {positions} 張"

            async def send():
                files = [
                    discord.File(io.BytesIO(data), filename=f"series-{run['id']}-{position:02}.png")
                    for position, _, data in chunk
                ]
                if interaction is not None:
                    return await interaction.followup.send(
                        content, files=files, ephemeral=True, wait=True, allowed_mentions=NO_MENTIONS,
                    )
                return await channel.send(content, files=files, allowed_mentions=NO_MENTIONS)

            jobs = ",".join(job for _, job, _ in chunk)
            await self.delivery.series_message(
                f"{run['id']}:{action}:{jobs}", self._target, send, artifact_count=len(chunk),
                permitted=lambda: self._channel() is channel and (interaction is None or self.allowed(interaction)),
            )

        for item in run["items"]:
            if item["status"] != "completed" or item.get("job_id") in delivered:
                continue
            position = item["position"] + 1
            url = _image_url(item)
            data = await self.api.download(url) if url else None
            if not data or len(data) > limit or hashlib.sha256(data).hexdigest() != item.get("png_sha256"):
                skipped.append(str(position))
                continue
            if chunk and (len(chunk) >= DISCORD_MAX_FILES_PER_MESSAGE or size + len(data) > limit):
                await flush()
                chunk, size = [], 0
            chunk.append((position, item["job_id"], data))
            size += len(data)
        if chunk:
            await flush()
        if skipped:
            return f"第 {'、'.join(skipped)} 張超過上傳限制或無法核對原圖，請回工作台查看。"
        if not chunk and interaction is not None:
            return "目前沒有可取得的已完成圖片。"
        return ""
