"""Offline managed Discord ownership, verification and admission."""
from dataclasses import replace
import hashlib
import hmac
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import discord
import httpx
import pytest

from bot import attempt_store, main
from bot.attempt_store import StoreError
from bot.config import ledger_binding, load_config
from bot.delivery import DeliveryLedger
from bot.maintenance import MaintenanceClosed
from bot.operator_api import OperatorDeliveryServer

COMMIT = "a" * 40
AUTH = {"Authorization": "Bearer fixture"}
TAGS = {"X-AI-Drawing-Client": "mcp", "X-AI-Drawing-Commit": COMMIT, "X-AI-Drawing-Epoch": "one"}


@pytest.fixture
def managed(tmp_path):
    state = tmp_path / "release.json"
    receipt = tmp_path / "exit.json"
    config = load_config({
        "DISCORD_TOKEN": "offline", "GUILD_ID": "1",
        "DISCORD_OPERATOR_TOKEN": "fixture", "DISCORD_DESTINATION_ALIASES": '{"room":7}',
        "DISCORD_DELIVERY_LEDGER_PATH": str(tmp_path / "ledger.json"),
        "DISCORD_PUBLISHING_CHANNEL_ID": "7",
        "DISCORD_OWNER_USER_ID": "2", "DISCORD_SERIES_CHANNEL_ID": "7", "DISCORD_SERIES_TOKEN": "mock",
        "BACKEND_BASE_URL": "http://127.0.0.1:8001",
        "AI_DRAWING_RELEASE_STATE": str(state), "AI_DRAWING_RELEASE_EPOCH": "one",
        "AI_DRAWING_RELEASE_ID": COMMIT, "AI_DRAWING_BOT_DRAIN_RECEIPT": str(receipt),
    })
    DeliveryLedger.provision(config.delivery_ledger_path, binding=ledger_binding(config))

    def publish(*opened, epoch="one", stage="partial", failed=""):
        caps = ["backend", "data", "comfy", *opened]
        checks = [dict(id=key, status="failed" if key == failed else "passed", observed=COMMIT, checked_at=time.time() - 86400)
                  for key in caps]
        state.write_text(json.dumps(dict(commit=COMMIT, epoch=epoch, stage=stage, opened=caps,
                                         enabled=caps, selected=caps, checks=checks)))

    publish(stage="checked")
    return SimpleNamespace(config=config, publish=publish, receipt=receipt, state=state)


def registered(tree, guild):
    return [discord.app_commands.AppCommand(
        data={**c.to_dict(tree), "id": i, "application_id": "123", "version": "42", "guild_id": guild.id},
        state=None,
    ) for i, c in enumerate(tree.get_commands(guild=guild), 1)]


@pytest.fixture
async def gateway(managed, monkeypatch):
    client, tree, api = main.build_bot(managed.config)
    guild = discord.Object(id=1)
    client.is_ready = lambda: True
    client.ws = SimpleNamespace(open=True)
    tree.fetch_commands = AsyncMock(return_value=registered(tree, guild))
    tree.sync = AsyncMock()
    monkeypatch.setattr(OperatorDeliveryServer, "start", AsyncMock())
    try:
        await client.on_ready()
        yield client, tree, api
    finally:
        client.ws = None
        await client.shutdown()


async def test_signed_status_proves_held_bot_identity_without_granting_operator_actions(gateway):
    client, tree, _ = gateway
    server = client.operator_delivery_server

    def signed(nonce):
        return {"X-AI-Drawing-Probe": nonce, "X-AI-Drawing-Proof": hmac.new(
            b"fixture", b"probe:" + nonce.encode(), "sha256").hexdigest()}

    nonce = "ab" * 16
    proof = signed(nonce)
    tree.fetch_commands.reset_mock()
    for headers in [signed(nonce.upper()), signed("ab"), {**proof, "X-AI-Drawing-Probe": "cd" * 16},
                    {**AUTH, "X-AI-Drawing-Probe": nonce}, {**proof, "X-AI-Drawing-Proof": "錯誤"}]:
        assert (await server._handle_status(SimpleNamespace(headers=headers))).status == 401
    tree.fetch_commands.assert_not_awaited()
    request = SimpleNamespace(headers=proof)
    assert (await server._handle_delivery(request)).status == 401
    assert (await server._handle_close(request)).status == 401
    assert not client.admission.status()["local_closed"]

    response = await server._handle_status(request)
    assert response.status == 200
    status = json.loads((await server._handle_status(SimpleNamespace(headers=AUTH))).text)
    canonical = json.dumps(status, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    expected = hmac.new(b"fixture", b"report:" + nonce.encode() + b":" + canonical, "sha256").hexdigest()
    assert json.loads(response.text) == {"report": status, "proof": expected}
    assert "fixture" not in response.text

    legacy = OperatorDeliveryServer(client, SimpleNamespace(), server._config, 1)
    assert (await legacy._handle_status(request)).status == 401


async def test_held_login_checks_real_registration_without_sync_or_callbacks(managed, gateway):
    client, tree, api = gateway
    server = client.operator_delivery_server
    interaction = SimpleNamespace(response=SimpleNamespace(defer=AsyncMock()), edit_original_response=AsyncMock())
    api.list_shared_styles = AsyncMock(return_value=[])
    await tree.get_command("draw", guild=discord.Object(id=1)).callback(interaction)
    interaction.response.defer.assert_not_awaited()
    tree.sync.assert_not_awaited()
    assert (await server._handle_status(SimpleNamespace(headers={}))).status == 401

    async def status():
        return json.loads((await server._handle_status(SimpleNamespace(headers=AUTH))).text)

    result = await status()
    assert result["commit"] == COMMIT and result["epoch"] == "one"
    assert result["ready"] and result["commands"] and result["ledger"] and result["state"] == "closed"
    managed.publish("discord", "generation", "delivery")
    assert (await status())["state"] == "open"
    tree.fetch_commands.return_value[0].description = "outdated"
    changed = await status()
    assert not changed["commands"] and changed["command_changes"] and changed["state"] == "closed"
    tree.sync.assert_not_awaited()
    client.ws.open = False
    assert not (await status())["ready"]


async def test_managed_owner_logs_in_while_held_and_backs_up_only_after_drain(managed, monkeypatch):
    starts = []

    async def login(client, token):
        starts.append(client.admission.status()["state"])
        with pytest.raises(MaintenanceClosed):
            with client.admission.enter("delivery"):
                pytest.fail("held delivery")

    monkeypatch.setattr(main.ManagedClient, "start", login)
    monkeypatch.setattr(OperatorDeliveryServer, "start", AsyncMock())
    await main.run_bot(managed.config)
    assert starts == ["closed"]
    assert json.loads(managed.receipt.read_text()) == {"commit": COMMIT, "epoch": "one", "drained": True}
    ledger = managed.config.delivery_ledger_path
    digest = hashlib.sha256(ledger.read_bytes()).hexdigest()
    assert ledger.with_name(f"{ledger.name}.{digest}.bak").read_bytes() == ledger.read_bytes()
    assert ledger.with_name(f"{ledger.name}.{digest}.bak.checkpoint").read_bytes() == ledger.with_suffix(".json.checkpoint").read_bytes()


async def test_disconnected_gateway_requires_command_check_on_resume(managed, gateway):
    client, tree, _ = gateway
    managed.publish("discord", "delivery")
    assert client.admission.status()["state"] == "open"
    await client.on_disconnect()
    assert client.admission.status()["state"] == "closed"
    client.ws = SimpleNamespace(open=True)
    tree.fetch_commands.side_effect = OSError("offline")
    await client.on_resumed()
    assert client.admission.status()["state"] == "closed"
    tree.fetch_commands.side_effect = None
    await client.on_resumed()
    assert client.admission.status()["state"] == "open"


@pytest.mark.parametrize("identity", [{}, TAGS], ids=["legacy", "managed"])
async def test_operator_delivery_respects_authentication_activation_and_drain(managed, gateway, identity):
    client, tree, api = gateway
    server = client.operator_delivery_server
    channel = SimpleNamespace(guild=SimpleNamespace(id=1), send=AsyncMock(return_value=SimpleNamespace(id=123)))
    client.get_channel = lambda _: channel
    api.collect_job_result = AsyncMock(return_value={"status": "completed", "artifacts": [("clip.mp4", b"test")]})

    async def request(headers):
        return await server._handle_delivery(SimpleNamespace(
            headers={**AUTH, **headers},
            json=AsyncMock(return_value={"job_id": "00000000-0000-0000-0000-000000000123", "destination_alias": "room"}),
        ))

    opened = ("discord", "delivery", "mcp") if identity else ("discord", "delivery")
    managed.publish(*opened)
    assert (await request({**identity, "Authorization": "Bearer wrong"})).status == 401
    assert (await request({"X-AI-Drawing-Epoch": "one"})).status == 409
    assert (await request({**TAGS, "X-AI-Drawing-Epoch": "old"})).status == 409
    managed.publish("discord", "delivery")
    assert (await request(TAGS)).status == 503
    managed.publish("discord", "mcp")
    assert (await request(identity)).status == 503
    managed.publish(*opened, stage="draining")
    assert (await request(identity)).status == 503
    managed.publish(*opened, failed="discord")
    assert (await request(identity)).status == 503
    api.collect_job_result.assert_not_called()
    managed.publish(*opened)

    def fence(_):
        managed.publish(*opened, epoch="two")
        return api.collect_job_result.return_value
    api.collect_job_result.side_effect = fence
    assert (await request(identity)).status >= 400
    channel.send.assert_not_called()
    assert client.ledger.uncertain_count == 0
    api.collect_job_result.side_effect = None
    managed.publish(*opened)
    assert (await request(identity)).status == 200
    channel.send.assert_awaited_once()


async def test_pinned_generation_publishing_and_series_recheck_before_backend_effect(managed, gateway):
    client, tree, api = gateway
    calls = []

    def backend(request):
        calls.append(request)
        return httpx.Response(200, json={"job_id": "j"})

    managed.publish("discord", "generation", "publishing", "delivery", "series")
    publishing, series = client.publishing_runtime.api, client.series_runtime.api
    for service in (api, publishing, series):
        service._client._transport = httpx.MockTransport(backend)
    await api.submit_minimax_h3_i2v(image=("a.png", b"pic", "image/png"), prompt="x", width=256, height=256, total_seconds=2)
    await publishing.state()
    await publishing.ack(1)
    await series.ack(1, 2)
    await series.start("j", {"input": {}})
    for request in calls:
        for name, value in {**TAGS, "X-AI-Drawing-Client": "discord"}.items():
            assert request.headers[name] == value
    assert calls[-1].headers["Authorization"] == "Bearer mock"
    managed.publish("discord", "delivery")
    with pytest.raises(MaintenanceClosed):
        await publishing.set_paused(True)
    with pytest.raises(MaintenanceClosed):
        await series.start("j", {"input": {}})
    managed.state.write_text("{")
    with pytest.raises(MaintenanceClosed):
        await series.ack(1, 2)
    assert len(calls) == 5


def test_rebind_is_locked_digest_bound_and_recovers_without_replaying_or_erasing_holds(managed, monkeypatch):
    from bot.rebind import inspect_pair, rebind

    path = managed.config.delivery_ledger_path
    old = ledger_binding(managed.config)
    target = {**old, "source": "b" * 64}
    with DeliveryLedger(path, binding=old) as store:
        sent = store.begin("room:job", job_id="job", destination="room", epoch="before")
        store.receipt(sent, "42")
        store.complete(sent, 1)
        store.begin("room:held", job_id="held", destination="room", epoch="before")
        with pytest.raises(StoreError):
            inspect_pair(path, target)
    original = json.loads(path.read_bytes())
    plan = inspect_pair(path, target)
    assert plan["unfinished"] == 1
    for field in ("ledger", "checkpoint", "target"):
        with pytest.raises(StoreError):
            rebind(path, target, {**plan, field: "0" * 64})
    assert json.loads(path.read_bytes()) == original
    atomic = attempt_store._atomic

    def interrupt(name, data):
        if name == path.with_suffix(".json.checkpoint"):
            raise OSError("power loss")
        return atomic(name, data)
    with monkeypatch.context() as patch:
        patch.setattr(attempt_store, "_atomic", interrupt)
        with pytest.raises(StoreError):
            rebind(path, target, plan)
    with pytest.raises(StoreError):
        DeliveryLedger(path, binding=target)
    rebind(path, target, plan)
    with DeliveryLedger(path, binding=target) as store:
        assert store.get("room:job") == (("42",), 1)
        assert store.uncertain_count == 1
        with pytest.raises(StoreError):
            store.begin("room:held", job_id="held", destination="room", epoch="after", force=True)
    assert json.loads(path.read_bytes()) == {**original, "binding": target}
    rebind(path, old, inspect_pair(path, old))
    assert json.loads(path.read_bytes()) == original


@pytest.mark.parametrize(("lost", "move"), [("send", False), ("ack", False), ("ack", True)])
async def test_lost_notification_response_cannot_replay_after_restart(managed, gateway, lost, move):
    from bot.rebind import inspect_pair, rebind
    from bot.publishing import NotificationPoller

    client, tree, api = gateway
    managed.publish("discord", "delivery", "publishing")
    destination = SimpleNamespace(id=7, guild=SimpleNamespace(id=1), is_nsfw=lambda: True,
                                  send=AsyncMock(return_value=SimpleNamespace(id=314)))
    if lost == "send":
        destination.send.side_effect = OSError("send result unknown")

    async def poll(bot):
        publishing = bot.publishing_runtime.api
        publishing.notifications = AsyncMock(return_value=[dict(
            attempt_id=77, batch_id=1, outcome="skipped_paused", error_code=None,
        )])
        publishing.state = AsyncMock(return_value={"batches": []})
        publishing.ack = AsyncMock(side_effect=OSError("ack result unknown") if bot is client else None)
        poller = NotificationPoller(publishing, destination, delivery=bot.delivery)
        await poller.poll_once()
        return publishing.ack

    first = await poll(client)
    assert first.await_count == (0 if lost == "send" else 1)
    client.ws = None
    await client.shutdown()
    assert json.loads(managed.receipt.read_text())["drained"] is (lost == "ack")
    config = managed.config
    if move:
        destination.id = 8
        config = replace(config, publishing_channel_id=8)
        target = ledger_binding(config)
        plan = inspect_pair(config.delivery_ledger_path, target)
        rebind(config.delivery_ledger_path, target, plan)
    restarted, new_tree, _ = main.build_bot(config)
    try:
        restarted.is_ready = lambda: True
        restarted.ws = SimpleNamespace(open=True)
        new_tree.fetch_commands = tree.fetch_commands
        await restarted.on_ready()
        again = await poll(restarted)
        assert again.await_count == (0 if lost == "send" else 1)
        destination.send.assert_awaited_once()
        if move:
            assert plan["changed"] == ["config"]
            again.assert_awaited_once_with(77)
        assert restarted.ledger.uncertain_count == (1 if lost == "send" else 0)
    finally:
        restarted.ws = None
        await restarted.shutdown()


async def test_drain_while_callback_is_waiting_prevents_reply(managed, gateway):
    client, tree, api = gateway
    managed.publish("discord", "delivery", "generation")

    async def catalog():
        managed.publish(stage="draining")
        return []

    api.list_shared_styles = catalog
    interaction = SimpleNamespace(response=SimpleNamespace(defer=AsyncMock()), edit_original_response=AsyncMock())
    await tree.get_command("draw", guild=discord.Object(id=1)).callback(interaction)
    interaction.response.defer.assert_awaited_once()
    interaction.edit_original_response.assert_not_awaited()
    assert client.admission.status()["active"] == {}


async def test_second_owner_cannot_log_in_or_certify_a_drain(managed, monkeypatch):
    gateway = AsyncMock()
    monkeypatch.setattr(main.ManagedClient, "start", gateway)

    async def listener(server):
        status = json.loads((await server._handle_status(SimpleNamespace(headers=AUTH))).text)
        assert not status["ledger"] and not status["ready"]
        close = await server._handle_close(SimpleNamespace(headers=AUTH, json=AsyncMock(return_value={"stop": True})))
        assert close.status == 200

    monkeypatch.setattr(OperatorDeliveryServer, "start", listener)
    with DeliveryLedger(managed.config.delivery_ledger_path, binding=ledger_binding(managed.config)):
        await main.run_bot(managed.config)
    gateway.assert_not_awaited()
    assert not managed.receipt.exists()


async def test_local_close_stays_closed_even_after_release_opens(managed, gateway):
    client, tree, api = gateway
    server = client.operator_delivery_server
    request = SimpleNamespace(headers=AUTH, json=AsyncMock(return_value={}))
    await server._handle_close(request)
    managed.publish("discord", "delivery", "generation")
    status = json.loads((await server._handle_status(request)).text)
    assert status["local_closed"] and status["state"] == "closed"
    assert status["ready"] and status["commands"] and status["ledger"]


async def test_changed_authorization_after_intent_leaves_hold_without_sending(managed, gateway, monkeypatch):
    from bot.delivery import DeliveryError

    client, tree, api = gateway
    managed.publish("discord", "delivery")
    send = AsyncMock(return_value=SimpleNamespace(id=123))
    begin = client.ledger.begin

    def begin_during_drain(*args, **kwargs):
        attempt = begin(*args, **kwargs)
        managed.publish(stage="draining")
        return attempt

    monkeypatch.setattr(client.ledger, "begin", begin_during_drain)
    with pytest.raises(DeliveryError):
        await client.delivery.series_message("1:progress", "channel:1:7", send, permitted=lambda: True, artifact_count=0)
    send.assert_not_called()
    assert client.ledger.uncertain_count == 1
    managed.publish("discord", "delivery")
    assert client.admission.status()["state"] == "uncertain_closed"


@pytest.mark.parametrize("observed", [None, "b" * 40])
async def test_unproven_commit_blocks_direct_discord_effect(managed, gateway, observed):
    from bot.delivery import DeliveryError

    client, _, _ = gateway
    managed.publish("discord", "delivery")
    state = json.loads(managed.state.read_text())
    proof = next(row for row in state["checks"] if row["id"] == "discord")
    if observed is None:
        proof.pop("observed")
    else:
        proof["observed"] = observed
    managed.state.write_text(json.dumps(state))
    send = AsyncMock(return_value=SimpleNamespace(id=1))
    with pytest.raises(DeliveryError):
        await client.delivery.series_message("1:progress", "channel:1:7", send, permitted=lambda: True, artifact_count=0)
    send.assert_not_called()
    assert not client.ledger.uncertain_count


async def test_rebound_notifications_honor_older_destination_specific_receipts(managed, gateway):
    client, _, _ = gateway
    managed.publish("discord", "delivery")
    prior = client.ledger.begin("channel:1:8:publishing:77", job_id="77",
                                destination="channel:1:8", epoch="before")
    client.ledger.receipt(prior, "123")
    client.ledger.complete(prior, 0)
    send = AsyncMock(return_value=SimpleNamespace(id=1))
    receipt = await client.delivery.notification("publishing", "77", "channel:1:7", send,
                                                 permitted=lambda: True, artifact_count=0)
    send.assert_not_called()
    assert receipt.deduplicated and receipt.message_ids == ("123",)
