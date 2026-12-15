"""Only the configured local bot may collect a private series backlog."""
import httpx
import pytest

from bot.config import ConfigError, load_config
from bot.series_api import SeriesApi


def _settings(tmp_path):
    return dict(
        DISCORD_TOKEN="test", DISCORD_GUILD_ID="10", BACKEND_BASE_URL="http://127.0.0.1:8001",
        DISCORD_OWNER_USER_ID="20", DISCORD_SERIES_CHANNEL_ID="30", DISCORD_SERIES_TOKEN="local-fixture",
        DISCORD_DELIVERY_LEDGER_PATH=str(tmp_path.resolve() / "ledger.json"),
    )


def test_private_series_needs_complete_local_destination(tmp_path):
    env = _settings(tmp_path)
    for key in ("DISCORD_SERIES_CHANNEL_ID", "DISCORD_OWNER_USER_ID", "DISCORD_SERIES_TOKEN"):
        with pytest.raises(ConfigError):
            load_config({**env, key: ""})
    with pytest.raises(ConfigError):
        load_config({**env, "BACKEND_BASE_URL": "https://remote.invalid"})
    normal = load_config({**env, "DISCORD_SERIES_CHANNEL_ID": "", "DISCORD_SERIES_TOKEN": ""})
    assert normal.series_channel_id is None and normal.series_token is None


async def test_completed_delivery_behind_ten_active_runs_is_still_seen(tmp_path):
    def respond(request):
        assert request.headers["X-Series-Scope"] == "10:30:20"
        after = int(request.url.params["after"])
        assert after in (0, 10)
        return httpx.Response(200, json={"items": [
            {"id": job, "outstanding": int(job <= 10)}
            for job in range(after + 1, min(12, after + 11))
        ]})

    config = load_config(_settings(tmp_path))
    async with httpx.AsyncClient(base_url=config.backend_base_url, transport=httpx.MockTransport(respond)) as client:
        runs = await SeriesApi(config, client=client).pending_notifications()
    assert [run["id"] for run in runs if not run["outstanding"]] == [11]
