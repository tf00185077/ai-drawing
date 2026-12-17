"""Discord 生圖與影片設定介面。"""
import asyncio

import discord

from .api_client import ApiClient, BackendError, SharedStyleSummary
from .maintenance import guarded
from .validation import (
    ValidationError,
    parse_count,
    parse_dimension,
    parse_minimax_h3_contract,
    parse_video_contract,
)

MODAL_DEFAULTS_TIMEOUT_SECONDS = 2.0
DRAW_PROMPT_LIMIT = 4000
STYLES_PER_PAGE = 25


def _draw_error_message(error: BackendError) -> str:
    if error.code in {"recipe_revision_conflict", "recipe_unshared", "recipe_archived", "recipe_not_found"}:
        return f"❌ 畫風已更新或無法使用，請重新開啟 `/draw`。錯誤碼：`{error.code}`"
    if not error.code:
        return "❌ 後端暫時無法處理畫圖請求。"
    message = f"❌ {error}（`{error.code}`）"
    return f"{message}\n{error.hint}" if error.hint else message


class DrawModal(discord.ui.Modal, title="生圖設定"):
    def __init__(self, api: ApiClient, recipe_id: str, revision: int,
                 positive_default: str, negative_default: str, *,
                 width: int, height: int):
        super().__init__()
        self._api = api
        self._recipe_id = recipe_id
        self._revision = revision
        self.positive_prompt = discord.ui.TextInput(
            label="正向 Prompt",
            style=discord.TextStyle.paragraph,
            default=positive_default,
            required=True,
            max_length=DRAW_PROMPT_LIMIT,
        )
        self.negative_prompt = discord.ui.TextInput(
            label="負向 Prompt",
            style=discord.TextStyle.paragraph,
            default=negative_default,
            required=False,
            max_length=DRAW_PROMPT_LIMIT,
        )
        self.width = discord.ui.TextInput(label="寬 (256-2048)", default=str(width), required=True, max_length=4)
        self.height = discord.ui.TextInput(label="高 (256-2048)", default=str(height), required=True, max_length=4)
        self.count = discord.ui.TextInput(label="張數 (1-8)", default="4", required=False, max_length=1)
        for item in (
            self.positive_prompt,
            self.negative_prompt,
            self.width,
            self.height,
            self.count,
        ):
            self.add_item(item)

    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self,*a,**k:getattr(self._api,'admission',None))
    async def on_submit(self, interaction: discord.Interaction):
        try:
            width = parse_dimension(self.width.value, field="寬")
            height = parse_dimension(self.height.value, field="高")
            count = parse_count(self.count.value)
        except ValidationError as exc:
            await interaction.response.send_message(f"⚠️ {exc}，請重跑 /draw", ephemeral=True)
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            job_id = await self._api.submit_draw(
                self._recipe_id,
                expected_revision=self._revision,
                positive_prompt=self.positive_prompt.value,
                negative_prompt=self.negative_prompt.value,
                width=width,
                height=height,
                count=count,
            )
        except BackendError as exc:
            await interaction.followup.send(_draw_error_message(exc), ephemeral=True)
            return
        except Exception:
            await interaction.followup.send("❌ 目前無法確認畫圖請求的提交結果。", ephemeral=True)
            return
        await interaction.followup.send(
            f"✅ 已排入生圖（{count} 張）\njob id：`{job_id}`\n用 `/result id:{job_id}` 查詢結果",
            ephemeral=True,
        )


class FixedVideoModal(discord.ui.Modal):
    """Collect the five editable fields after slash-command attachment selection."""

    def __init__(self, api, mode: str, image: discord.Attachment,
                 driver_video: discord.Attachment | None = None,
                 width: int | None = None, height: int | None = None,
                 execution_target: str = "local"):
        if mode not in {"animegen", "wan22_animate"}:
            raise ValueError(f"unsupported fixed-video mode: {mode}")
        if mode == "animegen" and (width is None or height is None):
            raise ValueError("animegen requires output width and height")
        if mode == "wan22_animate" and driver_video is None:
            raise ValueError("wan22_animate requires a driver video")
        title = "AnimeGen I2V 設定" if mode == "animegen" else "Wan2.2 Animate 設定"
        super().__init__(title=title)
        self._api = api
        self.mode = mode
        self.image = image
        self.driver_video = driver_video
        self.width = width
        self.height = height
        self.execution_target = execution_target
        self.prompt = discord.ui.TextInput(
            label="動作 Prompt",
            style=discord.TextStyle.paragraph,
            placeholder="描述人物動作、幅度、節奏與鏡頭穩定要求",
            required=True,
            max_length=4000,
        )
        self.negative_prompt = discord.ui.TextInput(
            label="負向 Prompt（選填）",
            style=discord.TextStyle.paragraph,
            placeholder="例如 camera shake, face distortion, flicker",
            required=False,
            max_length=4000,
        )
        self.total_seconds = discord.ui.TextInput(
            label="總秒數／首末幀跨度 (1-20)",
            default="3",
            required=True,
            max_length=5,
        )
        self.source_frames = discord.ui.TextInput(
            label="原始總幀數 (17-321，須為 4n+1)",
            default="49",
            required=True,
            max_length=3,
        )
        self.film_target_frames = discord.ui.TextInput(
            label="FILM 最終總幀數 (17-1921)",
            default="97",
            required=True,
            max_length=4,
        )
        for item in (
            self.prompt,
            self.negative_prompt,
            self.total_seconds,
            self.source_frames,
            self.film_target_frames,
        ):
            self.add_item(item)

    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self,*a,**k:getattr(self._api,'admission',None))
    async def on_submit(self, interaction: discord.Interaction):
        prompt = self.prompt.value.strip()
        try:
            if not prompt:
                raise ValidationError("動作 Prompt 不可空白")
            seconds, source, target = parse_video_contract(
                self.total_seconds.value,
                self.source_frames.value,
                self.film_target_frames.value,
            )
        except ValidationError as exc:
            command = "/animegen_i2v" if self.mode == "animegen" else "/wan22_animate"
            await interaction.response.send_message(
                f"⚠️ {exc}，請重跑 {command}", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            image_data = await self.image.read()
            negative = self.negative_prompt.value.strip() or None
            if self.mode == "animegen":
                assert self.width is not None and self.height is not None
                job_id = await self._api.submit_animegen_i2v(
                    image=(self.image.filename, image_data, self.image.content_type or ""),
                    prompt=prompt,
                    negative_prompt=negative,
                    width=self.width,
                    height=self.height,
                    total_seconds=seconds,
                    source_frames=source,
                    film_target_frames=target,
                    execution_target=self.execution_target,
                )
                label = "AnimeGen I2V"
            else:
                assert self.driver_video is not None
                driver_data = await self.driver_video.read()
                job_id = await self._api.submit_wan22_animate(
                    reference_image=(
                        self.image.filename,
                        image_data,
                        self.image.content_type or "",
                    ),
                    driver_video=(
                        self.driver_video.filename,
                        driver_data,
                        self.driver_video.content_type or "",
                    ),
                    prompt=prompt,
                    negative_prompt=negative,
                    total_seconds=seconds,
                    source_frames=source,
                    film_target_frames=target,
                    execution_target=self.execution_target,
                )
                label = "Wan2.2 Animate 動作轉移"
        except BackendError as exc:
            await interaction.followup.send(f"❌ 後端拒絕：{exc}", ephemeral=True)
            return
        except Exception:
            await interaction.followup.send(
                "❌ 後端連不上或附件讀取失敗", ephemeral=True
            )
            return

        await interaction.followup.send(
            f"✅ {label} 已排入佇列\njob id：`{job_id}`\n"
            f"用 `/result id:{job_id}` 查詢結果",
            ephemeral=True,
        )


class MiniMaxH3I2VModal(discord.ui.Modal, title="MiniMax H3 I2V 設定"):
    """Collect the fixed-Mac MLX prompt and requested duration."""

    def __init__(self, api, image: discord.Attachment, width: int, height: int):
        super().__init__()
        self._api = api
        self.image = image
        self.width = width
        self.height = height
        self.prompt = discord.ui.TextInput(
            label="正向／動作 Prompt",
            style=discord.TextStyle.paragraph,
            placeholder="描述人物動作、場景聲音、幅度與鏡頭穩定要求",
            required=True,
            max_length=4000,
        )
        self.total_seconds = discord.ui.TextInput(
            label="要求影片秒數 (整數 1-5；會向上對齊)",
            default="5",
            required=True,
            max_length=1,
        )
        self.add_item(self.prompt)
        self.add_item(self.total_seconds)

    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self,*a,**k:getattr(self._api,'admission',None))
    async def on_submit(self, interaction: discord.Interaction):
        prompt = self.prompt.value.strip()
        try:
            if not prompt:
                raise ValidationError("正向／動作 Prompt 不可空白")
            seconds, source_frames, actual_span, container_duration = parse_minimax_h3_contract(
                self.total_seconds.value
            )
        except ValidationError as exc:
            await interaction.response.send_message(
                f"⚠️ {exc}，請重跑 /minimax_h3_i2v", ephemeral=True
            )
            return

        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            image_data = await self.image.read()
            job_id = await self._api.submit_minimax_h3_i2v(
                image=(self.image.filename, image_data, self.image.content_type or ""),
                prompt=prompt, width=self.width, height=self.height,
                total_seconds=seconds,
            )
        except BackendError as exc:
            await interaction.followup.send(f"❌ 後端拒絕：{exc}", ephemeral=True)
            return
        except Exception:
            await interaction.followup.send(
                "❌ 後端連不上或附件讀取失敗", ephemeral=True
            )
            return

        await interaction.followup.send(
            "✅ MiniMax H3 I2V 已排入佇列（固定 Mac MLX）\n"
            f"要求 {seconds} 秒 → H3 {source_frames} frames @ 24 FPS "
            f"（首末幀跨度 {actual_span:.3f} 秒；容器長度 {container_duration:.3f} 秒）\n"
            f"job id：`{job_id}`\n用 `/result id:{job_id}` 查詢結果",
            ephemeral=True,
        )


class SharedStyleSelect(discord.ui.Select):
    def __init__(self, api: ApiClient, options: list[discord.SelectOption], recipe_ids: dict[str, str]):
        super().__init__(placeholder="選擇共用畫風", options=options, row=0)
        self._api = api
        self._recipe_ids = recipe_ids

    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self, *args: self._api.admission)
    async def callback(self, interaction: discord.Interaction):
        recipe_id = self._recipe_ids[self.values[0]]
        try:
            # A modal has to be the initial response to this select interaction.
            defaults = await asyncio.wait_for(
                self._api.get_shared_style_defaults(recipe_id),
                timeout=MODAL_DEFAULTS_TIMEOUT_SECONDS,
            )
        except BackendError as exc:
            await interaction.response.send_message(_draw_error_message(exc), ephemeral=True)
            return
        except Exception:
            await interaction.response.send_message(
                "❌ 暫時無法讀取畫風設定，請稍後重新開啟 `/draw`。", ephemeral=True
            )
            return

        if max(len(defaults.positive_prompt), len(defaults.negative_prompt)) > DRAW_PROMPT_LIMIT:
            await interaction.response.send_message(
                f"❌ 這個畫風的 Prompt 超過 Discord 的 {DRAW_PROMPT_LIMIT} 字限制。"
                "請在 Prompt Workbench 縮短後重新開啟 `/draw`。",
                ephemeral=True,
            )
            return

        await interaction.response.send_modal(DrawModal(
            self._api, recipe_id, defaults.revision,
            defaults.positive_prompt, defaults.negative_prompt,
            width=defaults.width, height=defaults.height,
        ))


class SharedStyleView(discord.ui.View):
    def __init__(self, api: ApiClient, styles: list[SharedStyleSummary]):
        super().__init__(timeout=300)
        self._api = api
        styles = sorted(styles, key=lambda style: (style.title.casefold(), style.id))
        recipe_ids = {str(index): style.id for index, style in enumerate(styles)}
        self._options = [
            discord.SelectOption(label=style.title[:100], value=str(index), description=style.id[:100])
            for index, style in enumerate(styles)
        ]
        self._page_count = (len(styles) + STYLES_PER_PAGE - 1) // STYLES_PER_PAGE
        self._page = 0
        self._picker = SharedStyleSelect(api, self._options[:STYLES_PER_PAGE], recipe_ids)
        self.add_item(self._picker)
        self.previous_page.disabled = True
        if self._page_count == 1:
            self.remove_item(self.previous_page)
            self.remove_item(self.next_page)

    @property
    def content(self) -> str:
        if self._page_count == 1:
            return "選擇共用畫風："
        return f"選擇共用畫風（第 {self._page + 1}/{self._page_count} 頁）："

    async def _turn_page(self, interaction: discord.Interaction, offset: int) -> None:
        self._page = max(0, min(self._page + offset, self._page_count - 1))
        start = self._page * STYLES_PER_PAGE
        self._picker.options = self._options[start:start + STYLES_PER_PAGE]
        self.previous_page.disabled = self._page == 0
        self.next_page.disabled = self._page == self._page_count - 1
        await interaction.response.edit_message(content=self.content, view=self)

    @discord.ui.button(label="上一頁", row=1)
    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self, *args: self._api.admission)
    async def previous_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._turn_page(interaction, -1)

    @discord.ui.button(label="下一頁", row=1)
    @guarded('callback', operations=("generation", "delivery"), resolve=lambda self, *args: self._api.admission)
    async def next_page(self, interaction: discord.Interaction, button: discord.ui.Button):
        await self._turn_page(interaction, 1)
