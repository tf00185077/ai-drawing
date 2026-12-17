"""環境變數載入；缺必要值即 fail-fast。"""
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
import hashlib
import uuid
import sys
from urllib.parse import urlsplit
from importlib.metadata import version, PackageNotFoundError

from .release import Release


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Config:
    discord_token: str
    guild_id: int
    backend_base_url: str
    operator_token: str | None = None
    operator_destinations: tuple[tuple[str, int], ...] = ()
    operator_port: int = 8765
    delivery_ledger_path: Path = Path(".state/result-deliveries.json")
    maintenance_closed: bool = False
    maintenance_owner: str = "discord-bot"
    maintenance_epoch: str = ""
    owner_user_id: int | None = None
    publishing_channel_id: int | None = None
    series_channel_id: int | None = None
    series_token: str | None = field(default=None, repr=False)
    release: Release | None = None


def source_version() -> str:
    digest=hashlib.sha256()
    for p in sorted(Path(__file__).parent.glob('*.py')):
        digest.update(p.name.encode());digest.update(p.read_bytes())
    return digest.hexdigest()


def path_key(path: str | Path) -> str:
    value = os.path.normcase(path)
    if os.name == 'nt':
        if value.startswith('\\\\?\\unc\\'):
            return '\\\\' + value[8:]
        return value.removeprefix('\\\\?\\')
    return value


def ledger_binding(config: Config | None = None, path: Path | None = None) -> dict:
    path=config.delivery_ledger_path if config else path
    public = ({'guild':config.guild_id,'destinations':config.operator_destinations,
               'backend':config.backend_base_url,'owner':config.maintenance_owner}
              if config else {'standalone':True})
    versions={}
    for name in ('discord.py','aiohttp','httpx'):
        try:versions[name]=version(name)
        except PackageNotFoundError:versions[name]='unavailable'
    public['runtime']={'python':sys.version,'dependencies':versions}
    if config and config.release:
        public["publishing"] = (config.owner_user_id, config.publishing_channel_id)
    if config and config.series_channel_id:
        public['series'] = (config.owner_user_id, config.series_channel_id)
    return {'cwd':path_key(Path.cwd().resolve()),'root':path_key(path.parent.resolve()),
            'source':source_version(),
            'config':hashlib.sha256(json.dumps(public,sort_keys=True).encode()).hexdigest()}



def _optional_discord_id(env: dict, name: str) -> int | None:
    raw = env.get(name)
    if raw is None or raw == "":
        return None
    try:
        value = int(raw)
        if value > 0 and not isinstance(raw, bool):
            return value
    except (TypeError, ValueError):
        pass
    raise ConfigError(f"{name} 必須是正整數")


def load_config(env: dict | None = None) -> Config:
    if env is None:
        # Explicit file only; no repo/cwd discovery. Process env has precedence.
        process=dict(os.environ)
        config_file=process.get('DISCORD_CONFIG_FILE')
        values={}
        if config_file:
            p=Path(config_file)
            if not p.is_absolute() or p.is_symlink() or not p.is_file():
                raise ConfigError('DISCORD_CONFIG_FILE must name an explicit absolute file')
            from dotenv import dotenv_values
            values=dict(dotenv_values(p,interpolate=False))
        env={**values,**process}

    token = env.get("DISCORD_BOT_TOKEN") or env.get("DISCORD_TOKEN")
    guild = env.get("DISCORD_GUILD_ID") or env.get("GUILD_ID")
    base = env.get("BACKEND_BASE_URL") or "http://localhost:8000"
    operator_token = env.get("DISCORD_OPERATOR_TOKEN")
    raw_destinations = env.get("DISCORD_DESTINATION_ALIASES", "")

    missing = [
        name
        for name, value in (
            ("DISCORD_BOT_TOKEN", token),
            ("DISCORD_GUILD_ID", guild),
        )
        if not value
    ]
    if missing:
        raise ConfigError(f"缺少環境變數：{', '.join(missing)}")
    assert isinstance(token, str) and isinstance(guild, str)

    try:
        guild_id = int(guild)
    except (TypeError, ValueError):
        raise ConfigError("GUILD_ID 必須是整數")

    try:
        operator_port = int(env.get("DISCORD_OPERATOR_PORT", "8765"))
    except (TypeError, ValueError):
        raise ConfigError("DISCORD_OPERATOR_PORT 必須是整數")
    if not 1 <= operator_port <= 65535:
        raise ConfigError("DISCORD_OPERATOR_PORT 必須介於 1 到 65535")

    destinations: tuple[tuple[str, int], ...] = ()
    if raw_destinations:
        try:
            parsed = json.loads(raw_destinations)
            if (
                not isinstance(parsed, dict)
                or not parsed
                or not all(
                    isinstance(alias, str)
                    and bool(alias)
                    and alias.replace("-", "").replace("_", "").isalnum()
                    and isinstance(channel_id, (str, int))
                    and not isinstance(channel_id, bool)
                    for alias, channel_id in parsed.items()
                )
            ):
                raise ValueError
            destinations = tuple(
                sorted((alias, int(channel_id)) for alias, channel_id in parsed.items())
            )
            if any(channel_id <= 0 for _, channel_id in destinations):
                raise ValueError
        except (json.JSONDecodeError, TypeError, ValueError):
            raise ConfigError(
                "DISCORD_DESTINATION_ALIASES 必須是 alias 到 Discord channel ID 的 JSON object"
            )
    if bool(operator_token) != bool(destinations):
        raise ConfigError(
            "DISCORD_OPERATOR_TOKEN 與 DISCORD_DESTINATION_ALIASES 必須一起設定"
        )

    mode=env.get("AI_DRAWING_MAINTENANCE","normal")
    if mode not in {"normal","closed"}:
        raise ConfigError("AI_DRAWING_MAINTENANCE must be normal or closed")
    ledger_path=Path(env.get("DISCORD_DELIVERY_LEDGER_PATH", ".state/result-deliveries.json"))
    if not ledger_path.is_absolute():
        raise ConfigError("DISCORD_DELIVERY_LEDGER_PATH must be absolute and explicitly provisioned")
    owner = _optional_discord_id(env, "DISCORD_OWNER_USER_ID")
    series_channel = _optional_discord_id(env, "DISCORD_SERIES_CHANNEL_ID")
    series_token = env.get("DISCORD_SERIES_TOKEN") or None
    if series_channel or series_token:
        if not owner or not series_channel or not series_token:
            raise ConfigError("系列生成需要 DISCORD_OWNER_USER_ID、DISCORD_SERIES_CHANNEL_ID 與 DISCORD_SERIES_TOKEN")
        if not series_token.isascii() or not series_token.isprintable() or " " in series_token:
            raise ConfigError("DISCORD_SERIES_TOKEN 格式不符")
        target = urlsplit(base)
        if target.scheme not in ("http", "https") or target.hostname not in ("127.0.0.1", "localhost", "::1"):
            raise ConfigError("系列生成只允許本機 Backend")
    try:
        release = Release.from_env(env)
    except ValueError as exc:
        raise ConfigError(str(exc)) from exc
    return Config(
        release=release,
        discord_token=token,
        guild_id=guild_id,
        backend_base_url=base.rstrip("/"),
        operator_token=operator_token,
        operator_destinations=destinations,
        operator_port=operator_port,
        delivery_ledger_path=ledger_path,
        maintenance_closed=mode=="closed",
        maintenance_owner=env.get("AI_DRAWING_MAINTENANCE_OWNER","discord-bot"),
        maintenance_epoch=env.get("AI_DRAWING_MAINTENANCE_EPOCH") or str(uuid.uuid4()),
        owner_user_id=owner,
        series_channel_id=series_channel,
        series_token=series_token,
        publishing_channel_id=_optional_discord_id(env, "DISCORD_PUBLISHING_CHANNEL_ID"),
    )
