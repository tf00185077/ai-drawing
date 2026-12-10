import asyncio
import json
import os
import signal
import subprocess
import sys
import uuid
from pathlib import Path
from types import SimpleNamespace

import pytest
import discord

from bot import attempt_store, main
from bot.attempt_store import StoreError
from bot.config import Config, ledger_binding
from bot.delivery import DeliveryError, DeliveryLedger, ResultDeliveryService
from bot.operator_api import OperatorConfig, OperatorDeliveryServer


def test_single_owner_across_processes_and_reopen(tmp_path):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)
    probe = (
        "import sys; from pathlib import Path; from bot.delivery import DeliveryLedger; "
        "from bot.attempt_store import StoreError\n"
        "try: DeliveryLedger(Path(sys.argv[1])).close()\n"
        "except StoreError as exc: sys.exit(str(exc))"
    )

    def other_owner():
        return subprocess.run(
            [sys.executable, "-c", probe, str(path)],
            capture_output=True, text=True, timeout=10,
        )

    with DeliveryLedger(path):
        rejected = other_owner()
        assert rejected.returncode == 1
        assert "state owner unavailable" in rejected.stderr
    assert other_owner().returncode == 0


def test_failed_checkpoint_load_releases_ownership(tmp_path):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)
    anchor = path.with_suffix(".json.checkpoint")
    original = anchor.read_bytes()
    anchor.write_bytes(b"{}")
    with pytest.raises(StoreError):
        DeliveryLedger(path)
    with pytest.raises(StoreError):
        DeliveryLedger.provision(path)
    anchor.write_bytes(original)
    with DeliveryLedger(path) as ledger:
        assert ledger.uncertain_count == 0
        replacement = tmp_path / "unchanged-copy"
        replacement.write_bytes(path.read_bytes())
        replacement.replace(path)
        with pytest.raises(StoreError):
            ledger.begin("key", job_id="job", destination="room", epoch="startup")


def test_checkpoint_write_failure_holds_current_and_new_owner(tmp_path, monkeypatch):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)
    publish = attempt_store._atomic

    def failed_checkpoint(target, data):
        if target.name.endswith(".checkpoint"):
            raise OSError("simulated disk failure")
        return publish(target, data)

    monkeypatch.setattr(attempt_store, "_atomic", failed_checkpoint)
    with DeliveryLedger(path) as ledger:
        with pytest.raises(StoreError):
            ledger.begin("key", job_id="job", destination="room", epoch="startup")
        with pytest.raises(StoreError):
            ledger.get("key")
    with pytest.raises(StoreError):
        DeliveryLedger(path)


@pytest.mark.skipif(os.name != "nt", reason="Windows directory junction")
def test_reparse_root_rejected_before_ledger_is_opened(tmp_path):
    original = tmp_path.resolve() / "original"
    original.mkdir()
    alias = tmp_path.resolve() / "alias"
    cmd = "New-Item -ItemType Junction -Path $env:TEST_JUNCTION -Target $env:TEST_TARGET"
    subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", cmd],
                   env={**os.environ, "TEST_JUNCTION": str(alias), "TEST_TARGET": str(original)},
                   check=True, capture_output=True, timeout=15)
    path = original / "ledger.json"
    DeliveryLedger.provision(path)
    with pytest.raises(StoreError):
        DeliveryLedger(alias / path.name)
    with DeliveryLedger(path) as ledger:
        assert ledger.uncertain_count == 0


@pytest.mark.skipif(os.name != "nt", reason="case-insensitive Windows binding")
def test_windows_path_spelling_preserves_history_and_hold(tmp_path):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)
    with DeliveryLedger(path) as ledger:
        ledger.begin("room:job", job_id="job", destination="room", epoch="startup")
    original = path.read_bytes()
    for alias in (Path(str(path).swapcase()), Path("\\\\?\\" + str(path))):
        with DeliveryLedger(alias) as ledger:
            assert ledger.uncertain_count == 1
            with pytest.raises(StoreError):
                ledger.begin("room:job", job_id="job", destination="room", epoch="new", force=True)
    assert path.read_bytes() == original


async def test_operator_image_receipt_deduplicates_after_restart(tmp_path):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)
    job = str(uuid.uuid4())
    sent = []

    async def collect(job_id):
        assert job_id == job
        return {"status": "completed", "artifacts": [("result.png", b"fixture-image")]}

    async def send(content, *, files):
        sent.append((files[0].filename, files[0].fp.read()))
        return SimpleNamespace(id=1234)

    channel = SimpleNamespace(guild=SimpleNamespace(id=1), send=send)
    client = SimpleNamespace(get_channel=lambda channel_id: channel if channel_id == 7 else None)
    config = OperatorConfig("isolated", {"test-room": 7}, 8765)

    async def request(server, alias):
        async def body():
            return {"job_id": job, "destination_alias": alias}

        return await server._handle_delivery(SimpleNamespace(
            headers={"Authorization": "Bearer isolated"}, json=body,
        ))

    for restarted in (False, True):
        with DeliveryLedger(path) as ledger:
            delivery = ResultDeliveryService(SimpleNamespace(collect_job_result=collect), ledger)
            server = OperatorDeliveryServer(client, delivery, config, guild_id=1)
            assert (await request(server, "other-room")).status == 403
            response = await request(server, "test-room")
            assert response.status == 200
            receipt = json.loads(response.text)
            assert receipt["deduplicated"] is restarted
            assert receipt["message_ids"] == ["1234"]
    assert sent == [("result.png", b"fixture-image")]


async def test_uncertain_send_blocks_force_resend_after_restart(tmp_path):
    path = tmp_path.resolve() / "ledger.json"
    DeliveryLedger.provision(path)

    async def collect(job_id):
        return {"status": "completed", "artifacts": [("result.png", b"image")]}

    sends = []

    async def lost_receipt(*args, **kwargs):
        sends.append(1)
        raise discord.DiscordException("receipt lost")

    api = SimpleNamespace(collect_job_result=collect)
    with DeliveryLedger(path) as ledger:
        service = ResultDeliveryService(api, ledger)
        with pytest.raises(discord.DiscordException):
            await service.deliver("job", "room", lost_receipt)
    with DeliveryLedger(path) as ledger:
        service = ResultDeliveryService(api, ledger)
        assert service.status()["state"] == "uncertain_closed"
        with pytest.raises(DeliveryError) as denied:
            await service.deliver("job", "room", lost_receipt, force_resend=True)
        assert denied.value.code == "maintenance_closed"
    assert sends == [1]


@pytest.mark.skipif(os.name != "nt", reason="Windows console stop")
async def test_windows_console_stop_drains_and_releases_ledger(tmp_path, monkeypatch):
    path = tmp_path.resolve() / "ledger.json"
    config = Config("offline", 1, "http://127.0.0.1:8001", delivery_ledger_path=path)
    binding = ledger_binding(config)
    DeliveryLedger.provision(path, binding=binding)
    previous = signal.getsignal(signal.SIGINT)
    completed = []

    async def offline_gateway(client, token):
        with client.admission.enter("delivery"):
            signal.raise_signal(signal.SIGINT)
            await asyncio.sleep(0.05)
            assert client.admission.status()["state"] == "draining"
            with pytest.raises(StoreError):
                DeliveryLedger(path, binding=binding)
            completed.append("receipt")

    monkeypatch.setattr(main.ManagedClient, "start", offline_gateway)
    await asyncio.wait_for(main.run_bot(config), timeout=5)
    assert signal.getsignal(signal.SIGINT) == previous
    assert completed == ["receipt"]
    with DeliveryLedger(path, binding=binding) as ledger:
        assert ledger.uncertain_count == 0


@pytest.mark.parametrize("failure", ["sync", "listener"])
async def test_initial_ready_failure_stops_gateway_and_releases_ledger(tmp_path, monkeypatch, failure):
    path = tmp_path.resolve() / "ledger.json"
    config = Config("offline", 1, "http://127.0.0.1:8001", operator_token="fixture",
                    operator_destinations=(("test-room", 7),), delivery_ledger_path=path)
    binding = ledger_binding(config)
    DeliveryLedger.provision(path, binding=binding)
    error = OSError(f"fixture {failure} failure")
    disconnected = asyncio.Event()
    original_close = discord.Client.close

    async def sync(tree, *, guild):
        if failure == "sync":
            raise error

    async def fail_bind(*args, **kwargs):
        raise error

    async def offline_gateway(client, token):
        await client._async_setup_hook()
        client.dispatch("ready")
        await asyncio.wait_for(disconnected.wait(), timeout=2)

    async def close(client):
        await original_close(client)
        disconnected.set()

    monkeypatch.setattr(discord.app_commands.CommandTree, "sync", sync)
    monkeypatch.setattr(asyncio.get_running_loop(), "create_server", fail_bind)
    monkeypatch.setattr(main.ManagedClient, "start", offline_gateway)
    monkeypatch.setattr(discord.Client, "close", close)
    with pytest.raises(OSError) as failed:
        await main.run_bot(config)
    assert failed.value is error
    assert disconnected.is_set()
    with DeliveryLedger(path, binding=binding) as ledger:
        assert ledger.uncertain_count == 0


async def test_publishing_command_is_available_to_the_configured_guild_bot(tmp_path):
    from bot.main import build_bot

    ledger = tmp_path.resolve() / 'ledger.json'
    config = Config('offline', 1, 'http://127.0.0.1:8001',
                    owner_user_id=7, publishing_channel_id=8, delivery_ledger_path=ledger)
    DeliveryLedger.provision(ledger, binding=ledger_binding(config))
    bot, tree, _ = build_bot(config)
    try:
        assert tree.get_command('publish', guild=discord.Object(id=1)) is not None
        assert bot.intents.guilds
    finally:
        await bot.shutdown()
