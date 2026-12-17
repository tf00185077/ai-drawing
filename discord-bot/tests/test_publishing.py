import asyncio
import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import httpx
import pytest

from bot.config import Config
from bot.delivery import DeliveryError, DeliveryLedger, ResultDeliveryService
from bot.maintenance import Admission


GUILD = 7
OWNER = 21


def channel(*, guild_id=GUILD, nsfw=True, send=None):
    return SimpleNamespace(
        id=9, guild=SimpleNamespace(id=guild_id), is_nsfw=lambda: nsfw,
        send=send or AsyncMock(),
    )


def interaction(*, user_id=OWNER, destination=None):
    deferred = AsyncMock()
    return SimpleNamespace(
        user=SimpleNamespace(id=user_id), guild_id=GUILD,
        channel=destination or channel(),
        response=SimpleNamespace(
            send_message=AsyncMock(), defer=deferred, is_done=lambda: bool(deferred.await_count),
            send_modal=AsyncMock(), edit_message=AsyncMock(),
        ),
        edit_original_response=AsyncMock(),
        followup=SimpleNamespace(send=AsyncMock()),
    )


def batch(id, name, status, images, position=None):
    return {
        "id": id, "name": name, "status": status, "image_ids": images,
        "queue_position": position, "tier": "Gold", "post_url": None, "last_error_code": None,
    }


def state(*batches):
    return {
        "settings": {"min_images": 2, "max_images": 60, "paused": False,
                     "publish_time": "20:00", "default_tier": "Gold"},
        "next_run": {"time": "2030-12-11T20:00", "batch_id": 1},
        "batches": list(batches),
        "pool": [4],
    }


def outcome(*names):
    return {
        "status": "completed", "artifacts": [(name, b"image") for name in names],
        "urls": [f"http://localhost:8000/gallery/generated/{name}" for name in names],
    }


def row(id, path, *, approved=False):
    return {"image_id": id, "gallery_path": path,
            "publish_state": {"approved": approved, "batch_id": None, "published": False}}


def notification(*, result="failed_before_publish", error="login_required", batch_id=1):
    return {
        "attempt_id": 13, "batch_id": batch_id, "outcome": result, "error_code": error,
        "post_url": None, "draft_url": None, "started_at": "2030-12-10T20:00",
        "finished_at": "2030-12-10T20:01",
    }


@pytest.mark.parametrize("user_id,nsfw,expected", [
    (42, True, "沒有權限"),
    (OWNER, False, "年齡限制"),
])
async def test_non_owner_or_unverified_interaction_rejected(user_id, nsfw, expected):
    from bot.publishing_views import ApprovalView

    api = SimpleNamespace(state=AsyncMock())
    view = ApprovalView([101], [], OWNER, api=api, guild_id=GUILD, min_images=2)
    click = interaction(user_id=user_id, destination=channel(nsfw=nsfw))
    await view.children[-1].callback(click)
    assert expected in click.response.send_message.await_args.args[0]
    assert click.response.send_message.await_args.kwargs["ephemeral"] is True
    api.state.assert_not_awaited()


async def test_approval_view_only_in_nsfw_channels(tmp_path, monkeypatch):
    monkeypatch.setattr("bot.delivery.DISCORD_MAX_FILES_PER_MESSAGE", 2)
    value = outcome("x.png", "no-match.png", "%E5%9C%96.png", "ambiguous.png", "z.png")
    publishing = SimpleNamespace(
        job_images=AsyncMock(return_value=[
            row(110, "generated/x.png"), row(116, "generated/圖.png", approved=True),
            row(118, "generated/ambiguous.png"), row(119, "generated/ambiguous.png"),
            row(120, "generated/z.png"),
        ]),
        state=AsyncMock(return_value=state()),
    )
    api = SimpleNamespace(collect_job_result=AsyncMock(return_value=value))
    send = AsyncMock(return_value=SimpleNamespace(id=123))
    path = tmp_path / "ledger.json"
    DeliveryLedger.provision(path)
    with DeliveryLedger(path) as ledger:
        enabled = ResultDeliveryService(api, ledger, publishing_api=publishing, owner_user_id=OWNER)
        with pytest.raises(DeliveryError) as denied:
            await enabled.deliver("job", "room", send, destination_age_restricted=None)
        assert denied.value.code == "age_restriction_required"
        send.assert_not_awaited()
        publishing.job_images.assert_not_awaited()

        receipt = await enabled.deliver("job", "room", send, destination_age_restricted=lambda: True)
        assert receipt.artifact_count == 5
        assert [
            [(choice.value, choice.label) for choice in call.kwargs["view"].children[0].options]
            for call in send.await_args_list
        ] == [[("110", "圖1 #110")], [("116", "✅ 圖3 #116")], [("120", "圖5 #120")]]

        send.reset_mock()
        disabled = ResultDeliveryService(api, ledger)
        await disabled.deliver("job", "other-room", send, destination_age_restricted=lambda: False)
        assert len(send.await_args_list) == 3
        assert all("view" not in call.kwargs for call in send.await_args_list)


@pytest.mark.parametrize("link_only", [False, True])
async def test_approval_mapping_omitted_for_unpaired_or_link_only_results(tmp_path, monkeypatch, link_only):
    value = outcome("x.png", "y.png")
    if link_only:
        monkeypatch.setattr("bot.delivery.DISCORD_UPLOAD_LIMIT_BYTES", 1)
    else:
        value["urls"].pop()
    publishing = SimpleNamespace(job_images=AsyncMock(), state=AsyncMock())
    api = SimpleNamespace(collect_job_result=AsyncMock(return_value=value))
    send = AsyncMock(return_value=SimpleNamespace(id=123))
    path = tmp_path / "ledger.json"
    DeliveryLedger.provision(path)
    with DeliveryLedger(path) as ledger:
        delivery = ResultDeliveryService(api, ledger, publishing_api=publishing, owner_user_id=OWNER)
        await delivery.deliver("job", "room", send, destination_age_restricted=lambda: True)
    publishing.job_images.assert_not_awaited()
    assert all("view" not in call.kwargs for call in send.await_args_list)


async def test_approve_selected_images_into_draft_and_edit_original():
    from bot.publishing_views import ApprovalView

    draft = batch(3, "Hana", "draft", [92])
    from bot.publishing_api import PublishingApi

    requests = []

    def approve(request):
        requests.append((request.method, request.url.path, json.loads(request.content)))
        return httpx.Response(200, json={"image_ids": [101], "batch": batch(3, "Hana", "draft", [92, 101])})

    admission = Admission(owner="fixture", epoch="test", version="test")
    async with httpx.AsyncClient(base_url="http://backend.test", transport=httpx.MockTransport(approve)) as client:
        api = PublishingApi("http://backend.test", admission, client=client)
        view = ApprovalView([101, 102], [draft], OWNER, api=api, guild_id=GUILD, min_images=2)
        select_images, select_batch, approve_selected, _ = view.children
        select_images._values = ["101"]
        select_batch._values = ["3"]
        await select_images.callback(interaction())
        await select_batch.callback(interaction())
        click = interaction()
        await approve_selected.callback(click)
    assert requests == [("POST", "/api/publishing/approvals", {"image_ids": [101], "via": "discord", "batch_id": 3})]
    assert click.edit_original_response.await_args.kwargs["content"] == "✅ 已核准 #101 → 「Hana」現在 2/2 張"


async def test_approve_all_with_new_named_draft():
    from bot.publishing_views import ApprovalView

    api = SimpleNamespace(approve=AsyncMock(return_value={
        "image_ids": [101, 102], "batch": batch(4, "Hana", "draft", [101, 102]),
    }))
    view = ApprovalView([101, 102], [], OWNER, api=api, guild_id=GUILD, min_images=2)
    select_batch = view.children[1]
    select_batch._values = ["new"]
    click = interaction()
    await select_batch.callback(click)
    modal = click.response.send_modal.await_args.args[0]
    modal.children[0]._value = "Hana"

    denied = interaction(user_id=98)
    await modal.on_submit(denied)
    assert "沒有權限" in denied.response.send_message.await_args.args[0]
    api.approve.assert_not_awaited()

    await modal.on_submit(interaction())
    approve = interaction()
    await view.children[-1].callback(approve)
    api.approve.assert_awaited_once_with([101, 102], new_batch_name="Hana")
    assert "「Hana」現在 2/2 張" in approve.edit_original_response.await_args.kwargs["content"]


async def test_discord_approval_does_not_move_an_image_between_existing_batches():
    from bot.publishing_views import ApprovalView

    from bot.publishing_api import PublishingRequestError

    draft = batch(5, "Miko", "draft", [])
    api = SimpleNamespace(
        approve=AsyncMock(side_effect=PublishingRequestError("image_already_batched", "請在電腦上移動圖片。")),
    )
    view = ApprovalView([101], [draft], OWNER, api=api, guild_id=GUILD, min_images=2)
    view.children[1]._values = ["5"]
    await view.children[1].callback(interaction())
    click = interaction()
    await view.children[-1].callback(click)
    assert "電腦" in click.followup.send.await_args.args[0]
    api.approve.assert_awaited_once_with([101], batch_id=5)


async def test_publish_status_lists_eligible_drafts_only_and_refreshes_after_mark_ready():
    from bot.publishing_views import PublishStatusView, render_status

    ready = batch(1, "Hana", "ready", [10, 11], 1)
    small = batch(2, "Miko", "draft", [12])
    eligible = batch(3, "Rin", "draft", [13, 14])
    current = state(ready, small, eligible)
    updated = state(ready, small, batch(3, "Rin", "ready", [13, 14], 2))
    api = SimpleNamespace(mark_ready=AsyncMock(), state=AsyncMock(return_value=updated))
    view = PublishStatusView(current, OWNER, api=api, guild_id=GUILD)
    status = render_status(current)
    assert "Hana" in status.splitlines()[0] and "20:00" not in status
    assert "佇列（可發布）  1. Hana 2 張 Gold" in status
    assert "草稿            · Miko 1/2" in status
    assert "未分批已核准：1 張" in status
    select = view.children[0]
    assert [option.value for option in select.options] == ["3"]
    select._values = ["3"]
    click = interaction()
    await select.callback(click)
    api.mark_ready.assert_awaited_once_with(3)
    assert "2. Rin 2 張 Gold" in click.edit_original_response.await_args.kwargs["content"]


async def test_notification_acked_only_after_send():
    from bot.publishing import NotificationPoller

    events = []

    async def send(*args, **kwargs):
        events.append("send")
        if len(events) == 1:
            raise discord.DiscordException("could not send")

    async def ack(attempt_id):
        events.append(f"ack {attempt_id}")

    api = SimpleNamespace(
        notifications=AsyncMock(return_value=[notification()]), ack=ack,
        state=AsyncMock(return_value=state(batch(1, "Hana", "failed", [101, 102], 1))),
    )
    poller = NotificationPoller(api, channel(send=send), owner_user_id=OWNER, guild_id=GUILD)
    await poller.poll_once()
    assert events == ["send"]
    await poller.poll_once()
    assert events == ["send", "send", "ack 13"]


async def test_notification_ack_failure_retries_ack_without_resending():
    from bot.publishing import NotificationPoller

    api = SimpleNamespace(
        notifications=AsyncMock(return_value=[notification()]),
        ack=AsyncMock(side_effect=[OSError("offline"), None]),
        state=AsyncMock(return_value=state()),
    )
    destination = channel()
    poller = NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD)
    await poller.poll_once()
    await poller.poll_once()
    destination.send.assert_awaited_once()
    text = destination.send.await_args.args[0]
    assert "#13" in text and "login_required" in text and "登入" in text
    assert api.ack.await_count == 2


@pytest.mark.parametrize("error_code", ["claim_lost", "returned_to_draft"])
async def test_needs_check_url_modal_rechecks_authorization_before_resolving(error_code):
    from bot.publishing import NotificationPoller

    api = SimpleNamespace(
        notifications=AsyncMock(return_value=[notification(result="unknown_after_publish", error=error_code)]),
        ack=AsyncMock(), resolve=AsyncMock(),
        state=AsyncMock(return_value=state(batch(1, "Hana", "needs_check", [101, 102]))),
    )
    destination = channel()
    await NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD).poll_once()
    message = destination.send.await_args
    assert "不會自動重試" in message.args[0]
    view = message.kwargs["view"]
    click = interaction()
    await view.children[0].callback(click)
    modal = click.response.send_modal.await_args.args[0]
    modal.children[0]._value = "https://www.patreon.com/creator/posts/hana-123?pr=true"

    submission = interaction(destination=channel(nsfw=None))
    await modal.on_submit(submission)
    api.resolve.assert_not_awaited()

    await modal.on_submit(interaction())
    api.resolve.assert_awaited_once_with(
        1, expected_attempt_id=13, published=True,
        post_url="https://www.patreon.com/creator/posts/hana-123?pr=true",
    )


async def test_register_polling_requires_the_configured_nsfw_guild_and_stops_for_drain():
    from bot.publishing import register_publishing

    admission = Admission(owner="fixture", epoch="epoch", version="test")
    wrong_guild = channel(guild_id=12)
    destination = channel()
    current = wrong_guild
    client = SimpleNamespace(admission=admission, get_channel=lambda channel_id: current)
    calls = {}

    def command(**kwargs):
        def register(callback):
            calls[kwargs["name"]] = callback
            return callback
        return register

    tree = SimpleNamespace(command=command)
    guild = discord.Object(id=GUILD)
    register_publishing(tree, guild, client, Config("offline", GUILD, "http://localhost:8000"))
    assert calls == {}
    register_publishing(tree, guild, client, Config(
        "offline", GUILD, "http://localhost:8000",
        owner_user_id=OWNER, publishing_channel_id=9,
    ))
    assert "publish" in calls
    runtime = client.publishing_runtime
    api_read = AsyncMock(return_value=[])
    runtime.api.notifications = api_read
    try:
        await runtime.start()
        await asyncio.sleep(0)
        api_read.assert_not_awaited()

        current = destination
        admission.close()
        await runtime.start()
        await asyncio.sleep(0)
        api_read.assert_not_awaited()
    finally:
        await runtime.close()


async def test_notification_retries_ack_after_backend_commits_and_response_is_lost():
    from bot.publishing import NotificationPoller

    api = SimpleNamespace(
        notifications=AsyncMock(side_effect=[[notification()], []]),
        ack=AsyncMock(side_effect=[OSError("ack response lost"), None]),
        state=AsyncMock(return_value=state()),
    )
    destination = channel()
    poller = NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD)
    await poller.poll_once()
    await poller.poll_once()
    destination.send.assert_awaited_once()
    assert api.ack.await_count == 2


@pytest.mark.parametrize("link_only", [False, True])
async def test_age_restriction_is_rechecked_before_each_media_send(tmp_path, monkeypatch, link_only):
    monkeypatch.setattr("bot.delivery.DISCORD_MAX_FILES_PER_MESSAGE", 1)
    if link_only:
        monkeypatch.setattr("bot.delivery.DISCORD_UPLOAD_LIMIT_BYTES", 1)
        monkeypatch.setattr("bot.delivery.DISCORD_MESSAGE_LIMIT", 74)
    api = SimpleNamespace(collect_job_result=AsyncMock(return_value=outcome("x.png", "y.png")))
    path = tmp_path / "ledger.json"
    verified = True
    sent = []

    async def send(content, **kwargs):
        nonlocal verified
        sent.append(content)
        verified = False
        return SimpleNamespace(id=123)

    DeliveryLedger.provision(path)
    with DeliveryLedger(path) as ledger:
        service = ResultDeliveryService(api, ledger, owner_user_id=OWNER)
        with pytest.raises(DeliveryError) as denied:
            await service.deliver("job", "room", send, destination_age_restricted=lambda: verified)
        assert denied.value.code == "delivery_uncertain"
        assert len(sent) == 1
        assert service.admission.status()["uncertain"] == {"delivery_attempt": 1}
        assert ledger.uncertain_count == 1

    with DeliveryLedger(path) as ledger:
        restarted = ResultDeliveryService(api, ledger, owner_user_id=OWNER)
        with pytest.raises(DeliveryError) as denied:
            await restarted.deliver("job", "room", send, force_resend=True, destination_age_restricted=lambda: True)
        assert denied.value.code == "maintenance_closed"
    assert len(sent) == 1


@pytest.mark.parametrize("result,button,path,body", [
    ("failed_before_publish", 0, "retry", {"expected_attempt_id": 13}),
    ("unknown_after_publish", 1, "resolve", {"expected_attempt_id": 13, "published": False}),
])
async def test_notification_mutations_include_the_original_attempt_id(result, button, path, body):
    from bot.publishing import NotificationPoller
    from bot.publishing_api import PublishingApi

    calls = []

    def request_backend(request):
        endpoint = request.url.path
        if endpoint == "/api/publishing/notifications":
            return httpx.Response(200, json=[notification(result=result)])
        if endpoint == "/api/publishing/state":
            return httpx.Response(200, json=state())
        if endpoint == "/api/publishing/notifications/13/ack":
            return httpx.Response(204)
        calls.append((request.method, endpoint, json.loads(request.content) if request.content else None))
        return httpx.Response(200, json=batch(1, "Hana", "ready", [101, 102], 1))

    destination = channel()
    admission = Admission(owner="fixture", epoch="test", version="test")
    async with httpx.AsyncClient(base_url="http://backend.test", transport=httpx.MockTransport(request_backend)) as client:
        api = PublishingApi("http://backend.test", admission, client=client)
        await NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD).poll_once()
        view = destination.send.await_args.kwargs["view"]
        await view.children[button].callback(interaction())

    assert calls == [("POST", f"/api/publishing/batches/1/{path}", body)]


async def test_approval_rechecks_age_restriction_after_acquiring_action_lock():
    from bot.publishing_views import ApprovalView

    api = SimpleNamespace(
        approve=AsyncMock(return_value={"image_ids": [101]}), state=AsyncMock(return_value=state()),
    )
    view = ApprovalView([101], [], OWNER, api=api, guild_id=GUILD, min_images=2)
    destination = channel()
    verified = iter([True, False])
    destination.is_nsfw = lambda: next(verified)
    click = interaction(destination=destination)
    await view.children[-1].callback(click)
    api.approve.assert_not_awaited()
    assert "年齡限制" in click.response.send_message.await_args.args[0]


@pytest.mark.parametrize("user_id,expected", [(OWNER, "正在處理"), (42, "沒有權限")])
async def test_concurrent_approval_click_gets_an_ephemeral_response_while_view_is_busy(user_id, expected):
    from bot.publishing_views import ApprovalView

    admission = Admission(owner="fixture", epoch="test", version="test")
    api = SimpleNamespace(admission=admission, approve=AsyncMock())
    view = ApprovalView([101], [], OWNER, api=api, guild_id=GUILD, min_images=2)
    click = interaction(user_id=user_id)
    async with view.lock:
        await asyncio.wait_for(view.children[-1].callback(click), timeout=0.5)
        reply = click.response.send_message.await_args
        assert expected in reply.args[0]
        assert reply.kwargs["ephemeral"] is True
    assert admission.status()["state"] == "open"
    api.approve.assert_not_awaited()


@pytest.mark.parametrize("status", ["ready", "draft"])
async def test_unpublished_confirmation_reports_the_returned_batch_status(status):
    from bot.publishing_views import NotificationView

    api = SimpleNamespace(resolve=AsyncMock(return_value=batch(1, "Hana", status, [101])))
    view = NotificationView("unknown_after_publish", 1, 13, OWNER, api=api, guild_id=GUILD)
    click = interaction()
    await view.children[1].callback(click)
    text = click.edit_original_response.await_args.kwargs["content"]
    if status == "draft":
        assert "草稿" in text and "標為可發布" in text and "已退回發布佇列" not in text
    else:
        assert "佇列" in text
    assert "佇列" not in view.children[1].label


async def test_returning_to_draft_is_not_a_retryable_failure():
    from bot.publishing import NotificationPoller

    api = SimpleNamespace(
        notifications=AsyncMock(return_value=[notification(error="returned_to_draft")]),
        state=AsyncMock(return_value=state(batch(1, "Hana", "draft", [101]))),
        ack=AsyncMock(),
    )
    destination = channel()
    await NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD).poll_once()
    message = destination.send.await_args
    assert "草稿" in message.args[0] and "失敗" not in message.args[0]
    assert "view" not in message.kwargs


@pytest.mark.parametrize("resolved, headline", [(True, "已確認發布"), (False, "已確認未發出")])
async def test_delayed_notice_uses_the_owner_settlement_without_stale_controls(resolved, headline):
    from bot.publishing import NotificationPoller

    attempt = notification(result="unknown_after_publish", error="claim_lost")
    attempt["resolved_published"] = resolved
    attempt.update(claimed_title="Original", claimed_tier="Gold", upload_count=9)
    attempt["post_url"] = "https://www.patreon.com/posts/hana-123" if resolved else None
    api = SimpleNamespace(
        notifications=AsyncMock(return_value=[attempt]),
        state=AsyncMock(return_value=state(batch(1, "Hana", "ready", [101]))),
        ack=AsyncMock(),
    )
    destination = channel()
    await NotificationPoller(api, destination, owner_user_id=OWNER, guild_id=GUILD).poll_once()
    message = destination.send.await_args
    assert headline in message.args[0]
    assert "Original" in message.args[0] and "9 張" in message.args[0] and "Gold" in message.args[0]
    assert "Hana" not in message.args[0]
    assert "view" not in message.kwargs
    api.ack.assert_awaited_once_with(13)
