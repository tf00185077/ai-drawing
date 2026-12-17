"""Bot 進入點：註冊 /draw、/result 到指定 guild。"""
from __future__ import annotations

import asyncio
from collections.abc import Callable
from contextlib import ExitStack
import os
import signal
import uuid

import discord
from discord import app_commands

from .api_client import ApiClient
from .config import Config, load_config, ledger_binding, source_version
from .attempt_store import StoreError
from .maintenance import Admission, guarded
from .release import Readiness
from .rebind import drain_receipt
from .delivery import DeliveryError, DeliveryLedger, ResultDeliveryService, mixed_batch_warning
from .main_types import normalize_job_id
from .operator_api import OperatorConfig, OperatorDeliveryServer
from .publishing import register_publishing
from .publishing_views import is_age_restricted
from .series_api import SeriesApi
from .series_delivery import SeriesRuntime
from .series_views import CHANNEL_ERROR, open_history, open_series
from .views import FixedVideoModal, MiniMaxH3I2VModal, SharedStyleView
from .validation import (
    ValidationError,
    parse_minimax_h3_dimensions,
    parse_video_dimensions,
    validate_discord_attachment,
)

# Backward-compatible private name used by existing tests/callers.
_mixed_batch_warning = mixed_batch_warning

EXECUTION_TARGET_CHOICES = [
    app_commands.Choice(name="本機", value="local"),
    app_commands.Choice(name="Windows（Worker）", value="worker"),
]


def _execution_target_value(choice: app_commands.Choice[str] | None) -> str:
    return choice.value if choice is not None else "local"


def build_bot(config: Config, *, on_startup_failure: Callable[[Exception], None] | None = None):
    intents = discord.Intents.none()
    intents.guilds = config.owner_user_id is not None
    release = config.release
    admission = Admission(
        owner=config.maintenance_owner, version=source_version(), closed=config.maintenance_closed,
        release=release, epoch=release.epoch if release else config.maintenance_epoch or str(uuid.uuid4()),
    )
    client = ManagedClient(intents=intents)
    client.admission=admission
    tree = app_commands.CommandTree(client)
    api = ApiClient(config.backend_base_url)
    api.bind(admission)
    try:
        ledger=DeliveryLedger(config.delivery_ledger_path,binding=ledger_binding(config))
    except StoreError:
        ledger=None
        admission.hold('ledger')
    guild = discord.Object(id=config.guild_id)
    register_publishing(tree, guild, client, config)
    publishing = client.publishing_runtime
    delivery = ResultDeliveryService(
        api, ledger, admission,
        publishing_api=publishing.api if publishing else None,
        owner_user_id=config.owner_user_id,
        publishing_guild_id=config.guild_id,
    )
    client.readiness = None
    client.delivery = delivery
    if release:
        client.readiness = Readiness(client, tree, guild)
        admission.verified = lambda: client.readiness.verified() and delivery.ledger_valid()
        if ledger is not None and release.drain_receipt:
            try:
                drain_receipt(ledger, release, drained=False)
            except StoreError:
                admission.hold("drain_receipt")
    client.series_runtime = None
    if config.owner_user_id and config.series_channel_id and config.series_token:
        runtime = SeriesRuntime(client, config, SeriesApi(config, admission=admission), delivery)
        client.series_runtime = runtime

        async def open_if_allowed(interaction, handler):
            if not runtime.allowed(interaction):
                await interaction.response.send_message(CHANNEL_ERROR, ephemeral=True)
                return
            await handler(interaction, runtime)

        @tree.command(name="series", description="選擇共用風格或方案，建立系列", guild=guild)
        @guarded("callback", operations=("series", "delivery"), resolve=lambda *a, **k: admission)
        async def series(interaction: discord.Interaction):
            await open_if_allowed(interaction, open_series)

        @tree.command(name="series_history", description="查看網頁與 Discord 系列進度、選圖發布或再生成", guild=guild)
        @guarded("callback", operations=("series", "delivery"), resolve=lambda *a, **k: admission)
        async def series_history(interaction: discord.Interaction):
            await open_if_allowed(interaction, open_history)
    operator_server: OperatorDeliveryServer | None = None
    if config.operator_token and config.operator_destinations:
        operator_server = OperatorDeliveryServer(
            client,
            delivery,
            OperatorConfig(
                token=config.operator_token,
                destinations=dict(config.operator_destinations),
                port=config.operator_port,
            ),
            config.guild_id,
        )

    @tree.command(name="draw", description="使用共用畫風生圖", guild=guild)
    @guarded("callback", operations=("generation", "delivery"), resolve=lambda *a, **k: admission)
    async def draw(interaction: discord.Interaction):
        await interaction.response.defer(ephemeral=True, thinking=True)
        try:
            styles = await api.list_shared_styles()
        except Exception:
            await interaction.edit_original_response(
                content="❌ 暫時無法讀取共用畫風清單，請稍後重新開啟 `/draw`。"
            )
            return
        if not styles:
            await interaction.edit_original_response(
                content="目前沒有可用的共用畫風。請讓助理儲存共用畫風，或在 Prompt Workbench 建立並分享。"
            )
            return
        view = SharedStyleView(api, styles)
        await interaction.edit_original_response(content=view.content, view=view)

    @tree.command(name="animegen_i2v", description="選圖與輸出尺寸後開啟 AnimeGen I2V 設定", guild=guild)
    @app_commands.describe(
        image="起始圖片；動作與時間選項會在下一步彈窗輸入",
        width="輸出寬度（256–2048，須為 16 的倍數）",
        height="輸出高度（256–2048，須為 16 的倍數）",
        execution_target="執行位置（預設 Mac 本機）",
    )
    @app_commands.choices(execution_target=EXECUTION_TARGET_CHOICES)
    @guarded("callback", operations=("generation", "delivery"), resolve=lambda *a, **k: admission)
    async def animegen_i2v(
        interaction: discord.Interaction,
        image: discord.Attachment,
        width: app_commands.Range[int, 256, 2048],
        height: app_commands.Range[int, 256, 2048],
        execution_target: app_commands.Choice[str] | None = None,
    ):
        try:
            validate_discord_attachment(image, kind="image")
            width, height = parse_video_dimensions(width, height)
        except ValidationError as exc:
            await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
            return
        await interaction.response.send_modal(
            FixedVideoModal(
                api, mode="animegen", image=image, width=width, height=height,
                execution_target=_execution_target_value(execution_target),
            )
        )

    @tree.command(name="minimax_h3_i2v", description="固定 Mac MLX 的 MiniMax H3 I2V", guild=guild)
    @app_commands.describe(
        image="起始圖片；Prompt 與 1–5 秒會在下一步輸入",
        width="輸出寬度（256–1024，須為 32 的倍數）",
        height="輸出高度（256–1024，須為 32 的倍數）",
    )
    @guarded("callback", operations=("generation", "delivery"), resolve=lambda *a, **k: admission)
    async def minimax_h3_i2v(
        interaction: discord.Interaction,
        image: discord.Attachment,
        width: app_commands.Range[int, 256, 1024],
        height: app_commands.Range[int, 256, 1024],
    ):
        try:
            validate_discord_attachment(image, kind="image")
            width, height = parse_minimax_h3_dimensions(width, height)
        except ValidationError as exc:
            await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
            return
        await interaction.response.send_modal(
            MiniMaxH3I2VModal(api, image=image, width=width, height=height)
        )

    @tree.command(name="wan22_animate", description="選參考圖與driver後開啟互動設定", guild=guild)
    @app_commands.describe(
        reference_image="角色參考圖；其餘選項會在下一步彈窗輸入",
        driver_video="提供臉部與身體動作的driver影片",
        execution_target="執行位置（預設 Mac 本機）",
    )
    @app_commands.choices(execution_target=EXECUTION_TARGET_CHOICES)
    @guarded("callback", operations=("generation", "delivery"), resolve=lambda *a, **k: admission)
    async def wan22_animate(
        interaction: discord.Interaction,
        reference_image: discord.Attachment,
        driver_video: discord.Attachment,
        execution_target: app_commands.Choice[str] | None = None,
    ):
        try:
            validate_discord_attachment(reference_image, kind="image")
            validate_discord_attachment(driver_video, kind="video")
        except ValidationError as exc:
            await interaction.response.send_message(f"❌ {exc}", ephemeral=True)
            return
        await interaction.response.send_modal(
            FixedVideoModal(
                api,
                mode="wan22_animate",
                image=reference_image,
                driver_video=driver_video,
                execution_target=_execution_target_value(execution_target),
            )
        )

    @tree.command(name="result", description="用 job id 反查生圖或影片結果", guild=guild)
    @app_commands.describe(id="生圖時取得的 job id")
    @guarded('callback', resolve=lambda *a,**k:admission)
    async def result(interaction: discord.Interaction, id: str):
        await interaction.response.defer(thinking=True)
        job_id = normalize_job_id(id)
        if job_id is None:
            await interaction.followup.send(
                "❌ job id 格式錯誤；請貼上訊息中的 UUID，或整段 `/result id:...`"
            )
            return
        guild_id = getattr(interaction, "guild_id", None) or config.guild_id
        channel_id = getattr(interaction, "channel_id", None) or "unknown"
        try:
            receipt = await delivery.deliver(
                job_id,
                f"channel:{guild_id}:{channel_id}",
                interaction.followup.send,
                # Invoking /result is itself an explicit request to send the files again.
                # Operator delivery remains deduplicated unless force_resend is requested.
                force_resend=True,
                destination_age_restricted=lambda: (
                    isinstance(channel_id, int)
                    and is_age_restricted(client.get_channel(channel_id), config.guild_id)
                ),
            )
        except DeliveryError as exc:
            prefixes = {
                "job_not_found": "",
                "job_not_completed": "⏳ ",
                "generation_failed": "❌ ",
                "artifacts_missing": "",
            }
            prefix = prefixes.get(exc.code, "❌ ")
            await interaction.followup.send(f"{prefix}{exc}")
            return
        if receipt.deduplicated:
            ids = ", ".join(receipt.message_ids)
            await interaction.followup.send(f"✅ 此結果已送出（Discord message IDs: {ids}）")

    initial_ready = False

    @guarded("reconnect", resolve=lambda: admission)
    async def legacy_ready():
        nonlocal initial_ready
        try:
            await tree.sync(guild=guild)
            if operator_server is not None:
                await operator_server.start()
            if publishing is not None:
                await publishing.start()
            if client.series_runtime is not None:
                await client.series_runtime.start()
        except Exception as exc:
            # discord.py logs event errors without stopping the gateway task.
            if not initial_ready and on_startup_failure is not None:
                on_startup_failure(exc)
            raise
        initial_ready = True
        print(f"Logged in as {client.user} — commands synced to guild {config.guild_id}")

    @client.event
    async def on_ready():
        if client.readiness:
            await client.readiness.refresh()
        else:
            await legacy_ready()

    @client.event
    async def on_disconnect():
        if client.readiness:
            client.readiness.invalidate()

    @client.event
    async def on_resumed():
        if client.readiness:
            await client.readiness.refresh()

    # Expose lifecycle object for controlled shutdown/tests without exposing credentials.
    client.operator_delivery_server = operator_server  # type: ignore[attr-defined]
    client.api=api
    client.ledger=ledger
    return client, tree, api


class ManagedClient(discord.Client):
    _watcher = None

    async def watch_release(self):
        # Start a poller only after opening. Each poll and effect rechecks
        # admission independently, including during subsequent suspensions.
        while True:
            await self.readiness.refresh(force=False)
            if self.admission.status()["state"] == "open":
                if self.publishing_runtime:
                    await self.publishing_runtime.start()
                if self.series_runtime:
                    await self.series_runtime.start()
            await asyncio.sleep(2)

    async def shutdown(self, timeout: float = 30.0) -> bool:
        status=await self.admission.drain(timeout)
        if status['active']:
            return False  # retain HTTP/client/store handles; never cancel active send
        if self._watcher is not None:
            self._watcher.cancel()
            await asyncio.gather(self._watcher, return_exceptions=True)
            self._watcher = None
        server=getattr(self,'operator_delivery_server',None)
        if server is not None:
            await server.close(timeout=0)
        publishing = getattr(self, 'publishing_runtime', None)
        if publishing is not None:
            await publishing.close()
        runtime = getattr(self, "series_runtime", None)
        if runtime is not None:
            await runtime.close()
            await runtime.api.close()
        await self.api.close()
        try:
            await super().close()
            release = self.admission.release
            if release and release.drain_receipt and self.ledger is not None:
                final = self.delivery.status()
                if not final["active"] and not final["uncertain"]:
                    drain_receipt(self.ledger, release, drained=True)
        finally:
            if self.ledger is not None:
                self.ledger.close()
                self.ledger = None
        return True

    async def close(self):
        await self.shutdown()


async def run_bot(config: Config):
    stop = asyncio.Event()
    loop = asyncio.get_running_loop()
    with ExitStack() as handlers:
        if os.name == 'nt':
            def request_stop(signum, frame):
                loop.call_soon_threadsafe(stop.set)

            for sig in (signal.SIGINT, signal.SIGBREAK, signal.SIGTERM):
                previous = signal.signal(sig, request_stop)
                handlers.callback(signal.signal, sig, previous)
        else:
            for sig in (signal.SIGINT, signal.SIGTERM):
                loop.add_signal_handler(sig, stop.set)
                handlers.callback(loop.remove_signal_handler, sig)

        startup_error = None

        def startup_failed(exc):
            nonlocal startup_error
            if startup_error is None:
                startup_error = exc
            stop.set()

        client, _, _ = build_bot(config, on_startup_failure=startup_failed)
        runner = None
        managed = config.release is not None
        login = client.ledger is not None if managed else client.admission.status()["state"] == "open"
        if (managed or not login) and client.operator_delivery_server is not None:
            # Keep status available before login and when another owner has
            # the ledger. The latter must never open a second gateway.
            client.request_stop = stop.set
            try:
                await client.operator_delivery_server.start()
            except BaseException:
                await client.shutdown()
                raise
        if login:
            if managed:
                client._watcher = asyncio.create_task(client.watch_release())
                client._watcher.add_done_callback(lambda _: stop.set())
            runner = asyncio.create_task(client.start(config.discord_token))
            runner.add_done_callback(lambda _: stop.set())
        while True:
            await stop.wait()
            stop.clear()
            if await client.shutdown():
                break
            if startup_error is not None:
                stop.set()  # Continue draining admitted work after a failed startup.
                continue
            print('Maintenance drain partial; process retained closed; request status before another stop')
        if runner is not None:
            try:
                await runner
            finally:
                if startup_error is not None:
                    raise startup_error


def main() -> None:
    asyncio.run(run_bot(load_config()))


if __name__ == "__main__":
    main()
