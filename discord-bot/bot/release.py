"""Managed activation pinned by the verified launcher and live Discord checks."""
from __future__ import annotations

import asyncio
from dataclasses import dataclass
import inspect
import json
from pathlib import Path
import re
import time


@dataclass(frozen=True)
class Release:
    path: Path
    commit: str
    epoch: str
    drain_receipt: Path | None = None

    @classmethod
    def from_env(cls, env):
        if "AI_DRAWING_RELEASE_STATE" not in env:
            return None
        path = Path(env["AI_DRAWING_RELEASE_STATE"] or "")
        commit = env.get("AI_DRAWING_RELEASE_ID") or ""
        epoch = env.get("AI_DRAWING_RELEASE_EPOCH") or ""
        receipt = env.get("AI_DRAWING_BOT_DRAIN_RECEIPT")
        if (not path.is_absolute() or not re.fullmatch(r"[0-9a-f]{40}(?:[0-9a-f]{24})?", commit)
                or not epoch or not epoch.isascii() or not epoch.isprintable() or epoch.strip() != epoch
                or (receipt is not None and not Path(receipt).is_absolute())):
            raise ValueError("Invalid managed Discord activation")
        return cls(path, commit, epoch, Path(receipt) if receipt else None)

    def headers(self):
        return {"X-AI-Drawing-Client": "discord", "X-AI-Drawing-Commit": self.commit,
                "X-AI-Drawing-Epoch": self.epoch}

    def matches_operator(self, headers):
        expected = {**self.headers(), "X-AI-Drawing-Client": "mcp"}
        return all((headers.getall(key, []) if hasattr(headers, "getall") else [headers.get(key)]) == [value]
                   for key, value in expected.items())

    def permits(self, *operations):
        try:
            with self.path.open("rb") as source:
                payload = source.read(262145)
            if len(payload) > 262144:
                return False
            data = json.loads(payload)
            if (data["commit"] != self.commit or data["epoch"] != self.epoch
                    or data["stage"] not in ("open", "partial")
                    or not all(isinstance(data[key], list) for key in ("enabled", "selected", "opened", "checks"))
                    or not set(data["opened"]) <= set(data["selected"]) <= set(data["enabled"])):
                return False
            checks = {row["id"]: row for row in data["checks"]}
            required = {"backend", "data", "discord", *operations}
            if "series" in required:
                required.add("generation")
            if "generation" in required:
                required.add("comfy")
            now = time.time()
            return (len(checks) == len(data["checks"]) and required.issubset(data["opened"])
                    and all(checks[key]["status"] == "passed" and checks[key]["observed"] == self.commit
                            and 0 <= now - checks[key]["checked_at"] <= 300 for key in required))
        except (OSError, ValueError, TypeError, KeyError, OverflowError, RecursionError):
            return False


def _options(value):
    # Discord expands default fields in fetched options. Keep meaningful
    # values, including numeric zero for range limits and choice values.
    if isinstance(value, list):
        return [_options(child) for child in value]
    if isinstance(value, dict):
        return {key: _options(child) for key, child in value.items()
                if child is not None and child is not False and child != [] and child != {}}
    return value


def _changes(tree, guild, registered):
    local = {cmd.name: cmd for cmd in tree.get_commands(guild=guild)}
    remote = {cmd.name: cmd for cmd in registered}
    changes = []
    if not local or len(remote) != len(registered):
        changes.append("ambiguous registration")
    for name in sorted(local.keys() | remote.keys()):
        if name not in local:
            changes.append(f"remove /{name}")
            continue
        if name not in remote:
            changes.append(f"register /{name}")
            continue
        cmd, actual = local[name], remote[name]
        if (tree.get_command(name, guild=guild) is not cmd or not inspect.iscoroutinefunction(cmd.callback)
                or not getattr(cmd.callback, "__admission_guard__", False)):
            changes.append(f"check local handler /{name}")
        try:
            # Bind the same arguments the command tree dispatches, without
            # constructing a real interaction or executing the callback.
            inspect.signature(cmd.callback).bind(None, **{p.name: None for p in cmd.parameters})
        except (TypeError, ValueError):
            changes.append(f"check local arguments /{name}")
        expected = cmd.to_dict(tree)
        observed = actual.to_dict()
        changed = [field for field in ("type", "description", "options")
                   if _options(expected[field]) != _options(observed[field])]
        if cmd.nsfw != actual.nsfw:
            changed.append("nsfw")
        if cmd.default_permissions != actual.default_member_permissions:
            changed.append("permissions")
        if actual.guild_id != guild.id:
            changed.append("guild")
        if changed:
            changes.append(f"update /{name} ({', '.join(changed)})")
    return changes


class Readiness:
    """Compare the actual guild without registering, dispatching or replying."""

    def __init__(self, client, tree, guild):
        self.client, self.tree, self.guild = client, tree, guild
        self._lock = asyncio.Lock()
        self.changes = []
        self._checked_socket = None
        self._checked_at = 0.0

    def ready(self):
        return bool(self.client.is_ready() and self.client.ws and self.client.ws.open)

    def verified(self):
        return (self.ready() and self.client.ws is self._checked_socket
                and not self.changes and time.monotonic() - self._checked_at < 120)

    def invalidate(self):
        self._checked_socket = None

    async def refresh(self, *, force=True):
        async with self._lock:
            socket = self.client.ws
            if not self.ready():
                self.invalidate()
                self.changes = []
            elif force or socket is not self._checked_socket or time.monotonic() - self._checked_at >= 60:
                try:
                    registered = await asyncio.wait_for(self.tree.fetch_commands(guild=self.guild), timeout=2)
                    self.changes = _changes(self.tree, self.guild, registered)
                except Exception:
                    self.changes = ["guild command check unavailable"]
                self._checked_at = time.monotonic()
                self._checked_socket = socket
            return {"ready": self.ready(), "commands": self.verified(), "command_changes": self.changes}
