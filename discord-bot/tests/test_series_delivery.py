"""Business cases for the owner-operated Discord series queue and its delivery ledger."""

import hashlib
from types import SimpleNamespace
from unittest.mock import AsyncMock
from uuid import uuid4

import discord
import pytest

from bot.delivery import DeliveryError, DeliveryLedger, ResultDeliveryService
from bot.series_delivery import SeriesRuntime


def completed_run(data):
    items = []
    for position, content in enumerate(data):
        job = str(uuid4())
        items.append({
            "position": position, "status": "completed", "job_id": job,
            "original_url": f"/gallery/series/{job}.png",
            "png_sha256": hashlib.sha256(content).hexdigest(),
        })
    return dict(id=17, notification_revision=1, recipe_id="cup", status="completed", total=len(items), completed=len(items),
                outstanding=0, failed=0, needs_review=0, items=items)


class Channel:
    id = 30
    type = discord.ChannelType.text
    guild = SimpleNamespace(id=10, default_role=object(), me=object(), filesize_limit=1024)

    def __init__(self):
        self.sent = []
        self.edited = []
        self.private = True
        self.age_restricted = True
        self.can_attach = True

    def permissions_for(self, role):
        if role is self.guild.me:
            return SimpleNamespace(send_messages=True, attach_files=self.can_attach)
        assert role is self.guild.default_role
        return SimpleNamespace(view_channel=not self.private)

    def is_nsfw(self):
        return self.age_restricted

    async def send(self, content, *, files=(), **kwargs):
        self.sent.append((content, [file.fp.read() for file in files]))
        return SimpleNamespace(id=len(self.sent))

    def get_partial_message(self, mid):
        async def edit(*, content, **kwargs):
            self.edited.append((mid, content))
        return SimpleNamespace(edit=edit)


def runtime(channel, api, ledger):
    delivery = ResultDeliveryService(api, ledger)
    client = SimpleNamespace(admission=delivery.admission, get_channel=lambda _: channel)
    config = SimpleNamespace(guild_id=10, owner_user_id=20, series_channel_id=30)
    return SeriesRuntime(client, config, api, delivery)


def interaction(user=20):
    return SimpleNamespace(
        id=500, user=SimpleNamespace(id=user), channel_id=30, guild_id=10,
        response=SimpleNamespace(send_message=AsyncMock(), defer=AsyncMock()),
        followup=SimpleNamespace(send=AsyncMock(return_value=SimpleNamespace(id=501))),
    )


async def test_series_uses_one_progress_card_and_batches_originals_across_lost_ack_and_restart(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    channel = Channel()
    channel.private = False
    files = [bytes([i]) for i in range(200)]
    run = completed_run(files)
    payload = dict(zip((item["original_url"] for item in run["items"]), files, strict=True))
    pending = dict(run, status="queued", completed=0, outstanding=len(files))
    api = SimpleNamespace(
        pending_notifications=AsyncMock(side_effect=[[pending], [pending], [run], [run]]),
        download=AsyncMock(side_effect=payload.__getitem__), ack=AsyncMock(side_effect=[OSError(), None]),
    )
    with DeliveryLedger(path) as ledger:
        bot = runtime(channel, api, ledger)
        assert bot.allowed(interaction())
        await bot.poll_once()
        await bot.poll_once()
        assert len(channel.sent) == 1 and not channel.edited
        assert "剩餘 200" in channel.sent[0][0]
        api.ack.assert_not_called()
    with DeliveryLedger(path) as ledger:
        await runtime(channel, api, ledger).poll_once()
        assert channel.edited[0][0] == 1 and "完成 200 / 200" in channel.edited[0][1]
        assert [batch for _, batch in channel.sent] == [[]] + [files[i:i + 10] for i in range(0, len(files), 10)]
        assert "200 張" in channel.sent[-1][0]
    with DeliveryLedger(path) as ledger:
        await runtime(channel, api, ledger).poll_once()
        assert len(channel.sent) == 21
        assert api.ack.await_count == 2
        assert api.download.await_count == len(files)


async def test_late_original_is_delivered_without_resending_prior_members(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    channel = Channel()
    complete = completed_run([b"late", b"early"])
    complete["notification_revision"] = 2
    partial = dict(complete, status="partial", needs_review=1, completed=1, notification_revision=1,
                   items=[{"status": "needs_review"}, complete["items"][1]])
    api = SimpleNamespace(
        pending_notifications=AsyncMock(side_effect=[[partial], [complete]]),
        download=AsyncMock(side_effect=[b"early", b"late"]), ack=AsyncMock(),
    )
    for revision in (1, 2):
        with DeliveryLedger(path) as ledger:
            await runtime(channel, api, ledger).poll_once()
            api.ack.assert_awaited_with(17, revision)
    assert [batch for _, batch in channel.sent] == [[], [b"early"], [b"late"]]


async def test_owner_only_at_the_configured_age_limited_destination_rechecked_before_send(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    channel = Channel()
    run = completed_run([b"image"])

    async def download(_):
        channel.age_restricted = False
        return b"image"

    api = SimpleNamespace(
        pending_notifications=AsyncMock(return_value=[run]), download=download,
        run=AsyncMock(return_value=run), ack=AsyncMock(),
    )
    with DeliveryLedger(path) as ledger:
        bot = runtime(channel, api, ledger)
        channel.private = False
        other = interaction()
        other.channel_id = 31
        assert not bot.allowed(other)
        other = interaction()
        other.guild_id = 11
        assert not bot.allowed(other)
        blocked = interaction(user=21)
        await bot.images(blocked, 17, originals=True)
        api.run.assert_not_called()
        blocked.followup.send.assert_not_called()
        channel.age_restricted = False
        assert not bot.allowed(interaction())
        await bot.poll_once()
        channel.age_restricted = True
        channel.id = 31
        await bot.poll_once()
        channel.id = 30
        channel.can_attach = False
        await bot.poll_once()
        api.pending_notifications.assert_not_called()
        channel.can_attach = True
        await bot.poll_once()
        assert [batch for _, batch in channel.sent] == [[]]
        api.ack.assert_not_called()
        assert ledger.uncertain_count == 0
        assert bot.admission.status()["state"] == "open"


async def test_manual_originals_are_private_and_validate_job_identity_bytes_and_upload_limit(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    channel = Channel()
    channel.guild = SimpleNamespace(id=10, default_role=object(), me=object(), filesize_limit=6)
    run = completed_run([b"blue", b"green", b"yellow", b"red", b"incorrect", b"oversized"])
    items = run["items"]
    items[2]["original_url"] = items[0]["original_url"]
    items[3]["original_url"] = "https://invalid.example/gallery/series/job.png"
    items.append({"status": "needs_review"})
    download = AsyncMock(side_effect=[b"blue", b"green", b"bytes", b"oversized"])
    api = SimpleNamespace(download=download, run=AsyncMock(return_value=run))
    event = interaction()
    with DeliveryLedger(path) as ledger:
        await runtime(channel, api, ledger).images(event, 17, originals=True)
    assert not channel.sent
    calls = event.followup.send.await_args_list
    assert all(call.kwargs["ephemeral"] for call in calls)
    assert [call.kwargs["files"][0].fp.read() for call in calls[:-1]] == [b"blue", b"green"]
    assert "3、4、5、6" in calls[-1].args[0]
    assert download.await_count == 4


async def test_uncertain_series_receipt_holds_the_shared_ledger_after_restart(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    channel = Channel()
    channel.send = AsyncMock(side_effect=[SimpleNamespace(id=10), discord.DiscordException("reply lost")])
    api = SimpleNamespace(
        pending_notifications=AsyncMock(return_value=[completed_run([b"png"])]),
        download=AsyncMock(return_value=b"png"), ack=AsyncMock(),
    )
    with DeliveryLedger(path) as ledger:
        await runtime(channel, api, ledger).poll_once()
        assert ledger.uncertain_count == 1
    with DeliveryLedger(path) as ledger:
        bot = runtime(channel, api, ledger)
        assert bot.admission.status()["state"] == "uncertain_closed"
        await bot.poll_once()
    assert channel.send.await_count == 2
    api.ack.assert_not_called()


async def test_ordinary_result_delivery_cannot_forward_a_series_job_to_another_channel(tmp_path):
    path = tmp_path.resolve() / "test.json"
    DeliveryLedger.provision(path)
    item = completed_run([b"png"])["items"][0]
    api = SimpleNamespace(collect_job_result=AsyncMock(return_value={
        "status": "completed", "artifacts": [("job.png", b"png")],
        "urls": ["http://localhost:8001" + item["original_url"]],
    }))
    with DeliveryLedger(path) as ledger:
        service = ResultDeliveryService(api, ledger)
        send = AsyncMock()
        with pytest.raises(DeliveryError, match="series_history"):
            await service.deliver(item["job_id"], "room", send, force_resend=True)
        send.assert_not_called()
        assert service.admission.status()["state"] == "open"
