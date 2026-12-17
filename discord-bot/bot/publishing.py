"""Discord publishing command registration and notification delivery."""
import asyncio
import logging

import discord

from .config import Config
from .delivery import DeliveryError
from .maintenance import MaintenanceClosed, guarded
from .publishing_api import PublishingApi, PublishingRequestError
from .publishing_views import (
    NO_MENTIONS,
    RECOVERY_HINTS,
    NotificationView,
    PublishStatusView,
    check_publishing_permission,
    display_name,
    display_tier,
    image_count,
    is_age_restricted,
    patreon_post_url,
    render_status,
    reply_request_error,
)


logger = logging.getLogger(__name__)


class NotificationPoller:
    def __init__(
        self, api: PublishingApi, channel, interval_s: float = 60, *,
        owner_user_id: int | None = None, guild_id: int | None = None, resolve_channel=None,
        delivery=None,
    ):
        self.api = api
        self.delivery = delivery
        self.admission = getattr(api, "admission", None)
        self.channel = channel
        self.resolve_channel = resolve_channel
        self.interval_s = interval_s
        self.owner_user_id = owner_user_id
        self.guild_id = guild_id if guild_id is not None else getattr(getattr(channel, "guild", None), "id", None)
        self._sent: set[int] = set()
        self._lock = asyncio.Lock()
        self._stop = asyncio.Event()
        self._task: asyncio.Task | None = None

    def start(self):
        if self._task is None:
            self._task = asyncio.create_task(self._run())

    async def close(self):
        self._stop.set()
        if self._task is not None:
            await self._task

    async def _run(self):
        while not self._stop.is_set():
            await self.poll_once()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.interval_s)
            except TimeoutError:
                pass

    def _destination(self):
        return self.resolve_channel() if self.resolve_channel is not None else self.channel

    @guarded("publishing_poll")
    async def poll_once(self):
        async with self._lock:
            if not is_age_restricted(self._destination(), self.guild_id):
                return
            already_sent = self._sent.copy()
            for attempt_id in sorted(already_sent):
                await self._ack(attempt_id)
            try:
                pending = await self.api.notifications()
            except (OSError, PublishingRequestError):
                logger.warning("Could not fetch publishing notifications")
                return

            batches = None
            for attempt in pending:
                attempt_id = attempt["attempt_id"]
                if attempt_id in already_sent:
                    continue
                if batches is None:
                    try:
                        state = await self.api.state()
                        batches = {batch["id"]: batch for batch in state["batches"]}
                    except (OSError, PublishingRequestError, MaintenanceClosed):
                        batches = {}
                destination = self._destination()
                if not is_age_restricted(destination, self.guild_id):
                    return
                if not await self._send(destination, attempt, batches.get(attempt["batch_id"])):
                    continue
                already_sent.add(attempt_id)
                self._sent.add(attempt_id)
                await self._ack(attempt_id)

    async def _ack(self, attempt_id: int):
        try:
            await self.api.ack(attempt_id)
        except (OSError, PublishingRequestError):
            logger.warning("Could not acknowledge publishing attempt %s", attempt_id)
        else:
            self._sent.discard(attempt_id)

    async def _send(self, destination, attempt: dict, batch: dict | None) -> bool:
        outcome = attempt["outcome"]
        resolved = attempt.get("resolved_published") if outcome == "unknown_after_publish" else None
        batch_id = attempt["batch_id"]
        attempt_id = attempt["attempt_id"]
        if attempt.get("upload_count") is not None:
            saved = dict(id=batch_id, name=attempt.get("claimed_title"), tier=attempt.get("claimed_tier"))
            description = f"「{display_name(saved)}」{attempt['upload_count']} 張 → Tier: {display_tier(saved)}"
        elif batch is not None and not batch.get("membership_pending"):
            description = f"「{display_name(batch)}」{image_count(batch)} 張 → Tier: {display_tier(batch)}"
        else:
            description = f"次數 #{attempt_id}"
        error = attempt["error_code"]
        returned_to_draft = outcome == "failed_before_publish" and error == "returned_to_draft"
        error_text = f"（`{error}`）" if error else ""
        hint = RECOVERY_HINTS.get(error, "請在電腦上檢查發布紀錄。") if error else ""
        if outcome == "published" or resolved is True:
            post_url = attempt["post_url"] or (batch.get("post_url") if batch else None)
            link = f"\n<{post_url}>" if patreon_post_url(post_url) else ""
            headline = "已確認發布" if resolved is True else "已發布"
            text = f"✅ {headline}：{description}{link}"
            if attempt.get("archive_pending"):
                text += "\n歸檔尚未完成，請在電腦上重試歸檔。"
            if batch and batch.get("membership_pending"):
                text += "\n實際發布的圖片清單待核對。"
        elif resolved is False:
            text = f"↩️ 已確認未發出：{description}"
        elif returned_to_draft:
            text = f"↩️ 已在上傳前退回草稿：{description}"
        elif outcome == "failed_before_publish":
            position = batch["queue_position"] if batch else None
            queue = f"目前佇列第 {position} 位。\n" if position is not None else ""
            text = f"❌ 發布失敗：{description}{error_text}\n{queue}{hint}"
        elif outcome == "unknown_after_publish":
            text = (
                f"⚠️ 發布結果未知：{description}{error_text}\n"
                "請前往 Patreon 核對是否已發出。這篇不會自動重試。"
            )
        elif outcome == "skipped_nothing_ready":
            text = "⏭️ 目前沒有可發布的批次，本次已略過。"
        elif outcome == "skipped_paused":
            text = "⏭️ 發文已暫停，本次已略過。"
        elif outcome == "skipped_blocked":
            text = f"⏭️ 本次已略過：{description}{error_text}\n{hint}"
        else:
            logger.warning("Unknown notification outcome for publishing attempt %s", attempt_id)
            return False

        options = {"allowed_mentions": NO_MENTIONS, "suppress_embeds": True}
        if (self.owner_user_id is not None and resolved is None and not returned_to_draft
                and outcome in {"failed_before_publish", "unknown_after_publish"}):
            view = NotificationView(
                outcome, batch_id, attempt_id, self.owner_user_id, api=self.api, guild_id=self.guild_id,
            )
            if view.children:
                options["view"] = view
        try:
            if self.admission and self.admission.release:
                if self.delivery is None:
                    return False
                await self.delivery.notification(
                    "publishing", str(attempt_id), f"channel:{self.guild_id}:{destination.id}",
                    lambda: destination.send(text, **options), artifact_count=0,
                    permitted=lambda: self._destination() is destination
                    and is_age_restricted(destination, self.guild_id),
                )
            else:
                await destination.send(text, **options)
        except (discord.DiscordException, OSError, DeliveryError):
            logger.warning("Could not send publishing notification for attempt %s", attempt_id)
            return False
        return True


class PublishingRuntime:
    def __init__(self, client, config: Config):
        self.client = client
        self.config = config
        self.admission = client.admission
        self.api = PublishingApi(config.backend_base_url, self.admission)
        self.poller: NotificationPoller | None = None

    def _notification_channel(self):
        channel_id = self.config.publishing_channel_id
        channel = self.client.get_channel(channel_id)
        if (
            getattr(channel, "id", None) == channel_id
            and callable(getattr(channel, "send", None))
            and is_age_restricted(channel, self.config.guild_id)
        ):
            return channel
        return None

    @guarded("publishing_start")
    async def start(self):
        if self.poller is not None or self.config.publishing_channel_id is None:
            return
        channel = self._notification_channel()
        if channel is None:
            logger.warning("Publishing notification channel must be age-restricted and in the configured guild")
            return
        self.poller = NotificationPoller(
            self.api, channel, owner_user_id=self.config.owner_user_id,
            guild_id=self.config.guild_id, resolve_channel=self._notification_channel,
            delivery=getattr(self.client, "delivery", None),
        )
        self.poller.start()

    async def close(self):
        if self.poller is not None:
            await self.poller.close()
        await self.api.close()


def register_publishing(tree, guild, client, config: Config) -> None:
    """Register before guild sync. The client starts and closes the runtime with its gateway."""
    client.publishing_runtime = None
    owner_user_id = config.owner_user_id
    if owner_user_id is None:
        return
    if guild.id != config.guild_id:
        raise ValueError("Publishing commands must use the configured guild")

    runtime = client.publishing_runtime = PublishingRuntime(client, config)

    @tree.command(name="publish", description="查看 Patreon 發布狀態與佇列", guild=guild)
    @guarded("callback", resolve=lambda *_: runtime.admission, operations=("publishing", "delivery"))
    async def publish(interaction: discord.Interaction):
        if not await check_publishing_permission(interaction, owner_user_id, config.guild_id):
            return
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            state = await runtime.api.state()
        except PublishingRequestError as exc:
            await reply_request_error(interaction, exc)
            return
        await interaction.edit_original_response(
            content=render_status(state), allowed_mentions=NO_MENTIONS,
            view=PublishStatusView(state, owner_user_id, api=runtime.api, guild_id=config.guild_id),
        )
