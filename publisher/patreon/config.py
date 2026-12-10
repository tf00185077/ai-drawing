"""Private settings for the Windows-local publisher."""
import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urlsplit


class ConfigError(ValueError):
    pass


@dataclass(frozen=True)
class PublisherConfig:
    backend_url: str
    profile_dir: Path
    browsers_path: Path
    headless: bool
    failure_dir: Path
    creator_slug: str


def _private_path(value: str) -> Path:
    path = Path(value)
    if not path.is_absolute() or str(path).startswith("\\\\"):
        raise ConfigError("Use an absolute local path.")
    path = path.resolve()
    if path.is_relative_to(Path(__file__).resolve().parents[2]):
        raise ConfigError("Keep publisher settings and browser data outside the source checkout.")
    return path


def load() -> PublisherConfig:
    try:
        source = _private_path(os.environ["PUBLISHER_CONFIG_FILE"])
        data = json.loads(source.read_text(encoding="utf-8-sig"))
        backend = urlsplit(data["backend_url"])
        if (backend.scheme not in {"http", "https"} or
                backend.hostname not in {"localhost", "127.0.0.1", "::1"} or
                backend.username is not None or backend.path not in {"", "/"} or
                backend.query or backend.fragment):
            raise ConfigError("Use a loopback Backend URL.")
        if type(data["headless"]) is not bool:
            raise ConfigError("Set headless to true or false.")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", data["creator_slug"]):
            raise ConfigError("Set the creator slug from the editor URL.")
        return PublisherConfig(
            backend_url=data["backend_url"].rstrip("/"),
            profile_dir=_private_path(data["profile_dir"]),
            browsers_path=_private_path(data["browsers_path"]),
            headless=data["headless"],
            failure_dir=_private_path(data["failure_dir"]),
            creator_slug=data["creator_slug"],
        )
    except (KeyError, TypeError, OSError, ValueError) as exc:
        raise ConfigError("Check the private PUBLISHER_CONFIG_FILE settings.") from exc
