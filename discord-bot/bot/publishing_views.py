"""Owner-only components for approving and managing Patreon batches."""
import asyncio
from datetime import date, datetime, timedelta
from urllib.parse import urlsplit

import discord

from .maintenance import Admission, guarded
from .publishing_api import PublishingApi, PublishingRequestError


PAUSE_LABEL = "⏸ 暫停發文"
RESUME_LABEL = "▶️ 恢復發文"
MAX_OPTIONS = 25
NO_MENTIONS = discord.AllowedMentions.none()

RECOVERY_HINTS = {
    "batch_locked": "請重新整理，並在電腦上檢查批次狀態。",
    "batch_not_failed": "請重新整理，並在電腦上檢查批次狀態。",
    "batch_not_found": "請重新整理，並選擇現有的批次。",
    "batch_not_needs_check": "請重新整理，並在電腦上檢查批次狀態。",
    "batch_too_large": "請在電腦上移除圖片，使批次符合張數上限。",
    "batch_too_small": "請加入更多圖片，使批次達到最低張數。",
    "challenge_detected": "請在發布用的 Chrome 中手動完成 Patreon 驗證。",
    "claim_lost": "請先到 Patreon 確認文章是否已發出。",
    "image_already_published": "請在電腦上查看已發布的圖片。",
    "image_file_missing": "請恢復圖庫檔案，或在電腦上將該圖移出批次。",
    "image_not_approved": "請先核准圖片，再加入批次。",
    "image_not_found": "請在圖庫中確認圖片仍然存在。",
    "layout_changed": "請在發布用的 Chrome 中檢查 Patreon 版面及發文步驟。",
    "login_required": "請在發布用的 Chrome 中重新登入 Patreon。",
    "notify_switch_on": "請在 Patreon 編輯器關閉會員發文通知，再重試。",
    "profile_in_use": "請關閉使用發布專用設定檔的 Chrome 視窗，再重試。",
    "tier_not_set": "請在電腦上設定預設會員等級或此批次的會員等級。",
    "timeout": "請檢查 Patreon 是否可連線，並確認草稿狀態後再重試。",
    "upload_failed": "請檢查批次圖片及 Patreon 上傳狀態後再重試。",
}


def is_age_restricted(channel, guild_id: int | None) -> bool:
    if guild_id is None or getattr(getattr(channel, "guild", None), "id", None) != guild_id:
        return False
    check = getattr(channel, "is_nsfw", None)
    if not callable(check):
        return False
    try:
        return check() is True
    except (AttributeError, discord.DiscordException):
        return False


async def check_publishing_permission(interaction, owner_user_id: int, guild_id: int | None) -> bool:
    if getattr(interaction.user, "id", None) != owner_user_id:
        await interaction.response.send_message("沒有權限", ephemeral=True)
        return False
    interaction_guild = getattr(interaction, "guild_id", None)
    expected_guild = guild_id if guild_id is not None else interaction_guild
    destination = interaction.channel
    resolve_channel = getattr(getattr(interaction, "client", None), "get_channel", None)
    if callable(resolve_channel) and interaction.channel_id is not None:
        destination = resolve_channel(interaction.channel_id)
    if interaction_guild != expected_guild or not is_age_restricted(destination, expected_guild):
        await interaction.response.send_message("請在已設定年齡限制的伺服器頻道使用此功能。", ephemeral=True)
        return False
    return True


def batch_name(batch: dict) -> str:
    name = " ".join((batch.get("name") or "").split()) or f"批次 #{batch['id']}"
    return name[:85]


def image_count(batch: dict) -> int:
    return len(batch["image_ids"])


def draft_label(batch: dict, minimum: int) -> str:
    return f"{batch_name(batch)}（{image_count(batch)}/{minimum}）"


def display_name(batch: dict) -> str:
    return discord.utils.escape_markdown(batch_name(batch))


def display_tier(batch: dict) -> str:
    tier = " ".join((batch.get("tier") or "").split()) or "未設定"
    return discord.utils.escape_markdown(tier[:85])


def _status_date(value: str) -> str:
    timestamp = datetime.fromisoformat(value)
    today = date.today()
    day = {today: "今天", today + timedelta(days=1): "明天"}.get(timestamp.date(), timestamp.date().isoformat())
    return f"{day} {timestamp:%H:%M}"


def _bounded_items(items: list[str], *, limit: int = 750) -> str:
    lines: list[str] = []
    size = 0
    for index, item in enumerate(items):
        if size + len(item) + 3 > limit:
            lines.append(f"…（還有 {len(items) - index} 批）")
            break
        lines.append(item)
        size += len(item) + 3
    return "   ".join(lines) or "無"


def render_status(state: dict) -> str:
    settings = state["settings"]
    ready = sorted(
        (batch for batch in state["batches"] if batch["status"] == "ready"),
        key=lambda batch: (batch["queue_position"] is None, batch["queue_position"] or 0, batch["id"]),
    )
    next_id = state["next_run"]["batch_id"]
    head = next((batch for batch in ready if batch["id"] == next_id), None)
    if settings["paused"]:
        next_text = "已暫停"
    elif head is None:
        next_text = "目前沒有可發布的批次"
    else:
        scheduled = _status_date(state["next_run"]["time"])
        next_text = f"{scheduled} 起可領取「{display_name(head)}」{image_count(head)} 張 → Tier: {display_tier(head)}"
    queue_text = _bounded_items([
        f"{batch['queue_position'] or index}. {display_name(batch)} {image_count(batch)} 張 {display_tier(batch)}"
        for index, batch in enumerate(ready, start=1)
    ])
    draft_text = _bounded_items([
        f"· {display_name(batch)} {image_count(batch)}/{settings['min_images']}"
        for batch in state["batches"] if batch["status"] == "draft"
    ])
    notices = []
    if state.get("folder_error"):
        notices.append("資料夾尚未同步，請在電腦上檢查。")
    for batch in state["batches"]:
        if batch["status"] in {"publishing", "needs_check"} and (saved := batch.get("upload")):
            notices.append(f"批次 #{batch['id']} 已於 {saved['captured_at']} 保存上傳版本，後續修改只影響工作副本。")
    return (
        f"📅 下一篇：{next_text}\n"
        f"佇列（可發布）  {queue_text}\n"
        f"草稿            {draft_text}\n"
        f"未分批已核准：{len(state['pool'])} 張"
        + ("\n" + _bounded_items(notices) if notices else "")
    )


async def reply_request_error(interaction, error: PublishingRequestError):
    if error.uncertain:
        text = f"❌ 無法確認操作結果（`{error.code}`），請先在電腦上核對。"
    else:
        hint = RECOVERY_HINTS.get(error.code) or error.hint or "請重新整理再確認。"
        text = f"❌ 操作未完成（`{error.code}`）。{hint}"
    if interaction.response.is_done():
        await interaction.followup.send(text, ephemeral=True, allowed_mentions=NO_MENTIONS)
    else:
        await interaction.response.send_message(text, ephemeral=True, allowed_mentions=NO_MENTIONS)


class PublishingView(discord.ui.View):
    def __init__(
        self, owner_user_id: int, api: PublishingApi, guild_id: int | None,
        *, admission: Admission | None = None,
    ):
        super().__init__(timeout=None)
        self.owner_user_id = owner_user_id
        self.api = api
        self.guild_id = guild_id
        self.admission = admission or getattr(api, "admission", None)
        self.lock = asyncio.Lock()

    def add_action(self, item, handler):
        @guarded("callback", operations=("publishing", "delivery"), resolve=lambda *_: self.admission)
        async def callback(interaction):
            await self.run_action(interaction, handler)

        item.callback = callback
        self.add_item(item)

    async def run_action(self, interaction, handler):
        if not await self.permitted(interaction):
            return
        if self.lock.locked():
            await interaction.response.send_message("這則訊息正在處理，請稍後再試。", ephemeral=True)
            return
        async with self.lock:
            if not await self.permitted(interaction):
                return
            if self.is_finished():
                await interaction.response.send_message("這則訊息已處理。", ephemeral=True)
                return
            try:
                await handler(interaction)
            except PublishingRequestError as exc:
                await reply_request_error(interaction, exc)

    async def permitted(self, interaction) -> bool:
        return await check_publishing_permission(interaction, self.owner_user_id, self.guild_id)


class PublishingInputModal(discord.ui.Modal):
    def __init__(self, view: PublishingView, *, title: str, label: str, limit: int, submit):
        super().__init__(title=title, timeout=300)
        self.view = view
        self.admission = view.admission
        self.value = discord.ui.TextInput(label=label, max_length=limit)
        self.submit_value = submit
        self.add_item(self.value)

    @guarded("callback", operations=("publishing", "delivery"))
    async def on_submit(self, interaction: discord.Interaction):
        await self.view.run_action(interaction, self._submit)

    async def _submit(self, interaction):
        value = self.value.value.strip()
        if not value:
            await interaction.response.send_message("請填寫內容。", ephemeral=True)
            return
        await self.submit_value(interaction, value)


class ApprovalView(PublishingView):
    def __init__(
        self, image_ids: list[int], drafts: list[dict], owner_user_id: int,
        *, api: PublishingApi, guild_id: int | None = None, min_images: int,
        ordinals: list[int] | None = None, approved_ids: set[int] | None = None,
        admission: Admission | None = None,
    ):
        super().__init__(owner_user_id, api, guild_id, admission=admission)
        self.image_ids = image_ids
        self.min_images = min_images
        self.selected: set[int] = set()
        self.target = "unbatched"
        self.new_name: str | None = None
        self.image_menu = discord.ui.Select(
            placeholder="選擇要核准的圖（可多選）", row=0, min_values=1, max_values=len(image_ids),
            options=[
                discord.SelectOption(
                    label=f"{'✅ ' if image_id in (approved_ids or ()) else ''}圖{ordinal} #{image_id}",
                    value=str(image_id),
                )
                for ordinal, image_id in zip(ordinals or range(1, len(image_ids) + 1), image_ids, strict=True)
            ],
        )
        self.batch_menu = discord.ui.Select(
            placeholder="放進哪一批", row=1,
            options=[
                discord.SelectOption(label="未分批", value="unbatched", default=True),
                discord.SelectOption(label="＋新批次…", value="new"),
                *[
                    discord.SelectOption(label=draft_label(batch, min_images), value=str(batch["id"]))
                    for batch in drafts[: MAX_OPTIONS - 2]
                ],
            ],
        )
        self.add_action(self.image_menu, self.select_images)
        self.add_action(self.batch_menu, self.select_batch)
        self.add_action(discord.ui.Button(label="✅ 核准選取", row=2), self.approve_selected)
        self.add_action(discord.ui.Button(label="✅ 全部核准", row=2), self.approve_all)

    async def select_images(self, interaction):
        self.selected = {int(value) for value in self.image_menu.values}
        for option in self.image_menu.options:
            option.default = int(option.value) in self.selected
        await interaction.response.edit_message(view=self)

    async def select_batch(self, interaction):
        target = self.batch_menu.values[0]
        if target == "new":
            await interaction.response.send_modal(PublishingInputModal(
                self, title="新批次", label="批次名稱", limit=85, submit=self.set_new_name,
            ))
            return
        await self.set_target(interaction, target)

    async def set_new_name(self, interaction, name):
        self.new_name = " ".join(name.split())
        await self.set_target(interaction, "new")

    async def set_target(self, interaction, target):
        self.target = target
        for option in self.batch_menu.options:
            option.default = option.value == target
            if option.value == "new":
                option.label = self.new_name or "＋新批次…"
        await interaction.response.edit_message(view=self)

    async def approve_selected(self, interaction):
        ids = [image_id for image_id in self.image_ids if image_id in self.selected]
        if not ids:
            await interaction.response.send_message("請先選擇要核准的圖。", ephemeral=True)
            return
        await self.approve(interaction, ids)

    async def approve_all(self, interaction):
        await self.approve(interaction, self.image_ids)

    async def approve(self, interaction, image_ids: list[int]):
        await interaction.response.defer()
        if self.target == "new":
            approved = await self.api.approve(image_ids, new_batch_name=self.new_name)
        elif self.target.isdecimal():
            approved = await self.api.approve(image_ids, batch_id=int(self.target))
        else:
            approved = await self.api.approve(image_ids)

        image_text = " ".join(f"#{image_id}" for image_id in approved["image_ids"])
        batch = approved.get("batch")
        if batch is None:
            destination = "「未分批」"
            try:
                state = await self.api.state()
            except PublishingRequestError:
                # The approval response is authoritative even if the follow-up read fails.
                pass
            else:
                destination += f"現在 {len(state['pool'])} 張"
        else:
            destination = f"「{display_name(batch)}」現在 {image_count(batch)}/{self.min_images} 張"
        if approved.get("folder_error"):
            destination += "\n資料夾尚未同步，請在電腦上檢查。"
        for batch_id, when in (approved.get("captured_batches") or {}).items():
            destination += f"\n批次 #{batch_id} 已於 {when} 擷取，修改只影響工作副本。"
        await interaction.edit_original_response(
            content=f"✅ 已核准 {image_text} → {destination}"[:1999], view=None, allowed_mentions=NO_MENTIONS,
        )
        self.stop()


class PublishStatusView(PublishingView):
    def __init__(self, state: dict, owner_user_id: int, *, api: PublishingApi, guild_id: int):
        super().__init__(owner_user_id, api, guild_id)
        self.paused = state["settings"]["paused"]
        minimum = state["settings"]["min_images"]
        drafts = [
            batch for batch in state["batches"]
            if batch["status"] == "draft" and image_count(batch) >= minimum
        ]
        if drafts:
            self.ready_menu = discord.ui.Select(
                placeholder="✅ 標為可發布", row=0,
                options=[
                    discord.SelectOption(label=draft_label(batch, minimum), value=str(batch["id"]))
                    for batch in drafts[:MAX_OPTIONS]
                ],
            )
            self.add_action(self.ready_menu, self.mark_ready)
        self.add_action(discord.ui.Button(label=RESUME_LABEL if self.paused else PAUSE_LABEL, row=1), self.pause)
        self.add_action(discord.ui.Button(label="🔄 重新整理", row=1), self.refresh)

    async def update(self, interaction):
        state = await self.api.state()
        await interaction.edit_original_response(
            content=render_status(state),
            view=PublishStatusView(state, self.owner_user_id, api=self.api, guild_id=self.guild_id),
            allowed_mentions=NO_MENTIONS,
        )
        self.stop()

    async def mark_ready(self, interaction):
        await interaction.response.defer()
        await self.api.mark_ready(int(self.ready_menu.values[0]))
        await self.update(interaction)

    async def pause(self, interaction):
        await interaction.response.defer()
        await self.api.set_paused(not self.paused)
        await self.update(interaction)

    async def refresh(self, interaction):
        await interaction.response.defer()
        await self.update(interaction)


def patreon_post_url(value) -> bool:
    if not isinstance(value, str) or any(character.isspace() for character in value):
        return False
    try:
        url = urlsplit(value)
    except ValueError:
        return False
    segments = url.path.strip("/").split("/")
    return (
        url.scheme == "https"
        and url.netloc.lower() in {"patreon.com", "www.patreon.com"}
        and len(segments) in {2, 3}
        and segments[-2] == "posts"
        and all(segment and segment not in {".", ".."} for segment in segments)
        and not any(character in value for character in "<>\\")
    )


class NotificationView(PublishingView):
    def __init__(
        self, outcome: str, batch_id: int | None, attempt_id: int, owner_user_id: int,
        *, api: PublishingApi, guild_id: int,
    ):
        super().__init__(owner_user_id, api, guild_id)
        self.batch_id = batch_id
        self.attempt_id = attempt_id
        if outcome == "failed_before_publish":
            if batch_id is not None:
                self.add_action(discord.ui.Button(label="🔁 重試"), self.retry)
            self.add_action(discord.ui.Button(label=PAUSE_LABEL), self.pause)
        elif outcome == "unknown_after_publish" and batch_id is not None:
            self.add_action(discord.ui.Button(label="已發出（貼網址）"), self.ask_for_url)
            self.add_action(discord.ui.Button(label="確認未發出"), self.confirm_unpublished)

    async def retry(self, interaction):
        await interaction.response.defer()
        await self.api.retry(self.batch_id, expected_attempt_id=self.attempt_id)
        await self.confirm(interaction, "✅ 已重新排入發布佇列。")

    async def pause(self, interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        await self.api.set_paused(True)
        await interaction.edit_original_response(content="⏸ 已暫停發文。", allowed_mentions=NO_MENTIONS)

    async def ask_for_url(self, interaction):
        await interaction.response.send_modal(PublishingInputModal(
            self, title="確認已發出的文章", label="Patreon 文章網址", limit=1024, submit=self.confirm_published,
        ))

    async def confirm_published(self, interaction, post_url):
        if not patreon_post_url(post_url):
            await interaction.response.send_message("請貼上 Patreon 文章網址。", ephemeral=True)
            return
        await interaction.response.defer()
        await self.api.resolve(
            self.batch_id, expected_attempt_id=self.attempt_id, published=True, post_url=post_url,
        )
        await self.confirm(interaction, f"✅ 已確認發出：<{post_url}>")

    async def confirm_unpublished(self, interaction):
        await interaction.response.defer()
        batch = await self.api.resolve(self.batch_id, expected_attempt_id=self.attempt_id, published=False)
        text = "✅ 已確認未發出。"
        if batch["status"] == "draft":
            text += "批次已退回草稿。如要重新排入佇列，請再次「標為可發布」。"
        elif batch["status"] == "ready":
            text += "已退回發布佇列。"
        await self.confirm(interaction, text)

    async def confirm(self, interaction, text: str):
        await interaction.edit_original_response(content=text, view=None, allowed_mentions=NO_MENTIONS)
        self.stop()
