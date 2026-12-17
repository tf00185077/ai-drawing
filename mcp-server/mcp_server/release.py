"""A stdio process keeps the launcher's identity for its entire lifetime."""

from dataclasses import dataclass
from functools import wraps
import json
import os
from pathlib import Path
import re
import threading
import time
from uuid import uuid4

import httpx


def _token(value):
    return isinstance(value, str) and re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}", value)


@dataclass(frozen=True)
class Session:
    state: Path
    observations: Path
    commit: str
    epoch: str

    @classmethod
    def from_environment(cls):
        path = os.environ.get("AI_DRAWING_RELEASE_STATE")
        if path is None:
            return None
        return cls(Path(path), Path(os.environ.get("AI_DRAWING_RELEASE_OBSERVATIONS", "")),
                   os.environ.get("AI_DRAWING_RELEASE_ID", ""), os.environ.get("AI_DRAWING_RELEASE_EPOCH", ""))

    def snapshot(self):
        if (not self.state.is_absolute() or not self.observations.is_absolute()
                or not re.fullmatch("[a-f0-9]{40}", self.commit) or not _token(self.epoch)):
            raise ValueError
        with self.state.open("rb") as source:
            payload = source.read(262145)
        if len(payload) > 262144:
            raise ValueError
        state = json.loads(payload)
        if (state["commit"] != self.commit or state["epoch"] != self.epoch
                or not _token(state["request_id"])):
            raise ValueError
        return state

    def allows(self, required):
        state = self.snapshot()
        if state["stage"] not in ("open", "partial"):
            return False
        if any(not isinstance(state[key], list) or not required <= set(state[key])
               for key in ("enabled", "selected", "opened")):
            return False
        now = time.time()
        checks = {row["id"]: row for row in state["checks"]}
        if len(checks) != len(state["checks"]):
            return False
        for key in required:
            check = checks[key]
            if (check["status"] != "passed"
                    or check["observed"] != self.commit or type(check["checked_at"]) not in (int, float)
                    or not 0 <= now - check["checked_at"] <= 300):
                return False
        return True


session = Session.from_environment()
_heartbeat_lock = threading.Lock()
_heartbeat = None
_READ_ERRORS = (OSError, KeyError, ValueError, TypeError, AttributeError, RecursionError, OverflowError)


def headers():
    if session is None:
        return {}
    return {"X-AI-Drawing-Client": "mcp", "X-AI-Drawing-Commit": session.commit,
            "X-AI-Drawing-Epoch": session.epoch}


def transport_options():
    return {"headers": headers(), "trust_env": False} if session else {}


def direct_effect(*capabilities):
    """Register first. Drain can then either see the marker or deny the recheck."""
    required = {"backend", "data", "mcp", *capabilities}

    def decorate(func):
        @wraps(func)
        def checked(*args, **kwargs):
            if session is None:
                return func(*args, **kwargs)
            marker = session.observations / f"effect-{uuid4()}.busy"
            created = False
            try:
                try:
                    if not marker.is_absolute():
                        raise ValueError
                    marker.touch(exist_ok=False)
                    created = True
                    permitted = session.allows(required)
                except _READ_ERRORS:
                    permitted = False
                if not permitted:
                    return {"ok": False, "error": {
                        "code": "release_closed", "message": "Direct action is held for this release.",
                        "hint": "Check release status and use a current, admitted MCP session.",
                    }}
                return func(*args, **kwargs)
            finally:
                if created:
                    # A stranded marker keeps drain closed. Never obscure a send receipt.
                    try:
                        marker.unlink()
                    except OSError:
                        pass
        return checked
    return decorate


def observe(client):
    """Report the pinned and answering builds separately even for a stale process."""
    result = {"commit": session.commit, "epoch": session.epoch, "verified": False}
    try:
        report = client.get("/api/system/release")
        if re.fullmatch("[a-f0-9]{40}", report["loaded_commit"]) and _token(report["loaded_epoch"]):
            result.update(loaded_commit=report["loaded_commit"], loaded_epoch=report["loaded_epoch"])
        state = session.snapshot()
        if (result.get("loaded_commit") != session.commit or result.get("loaded_epoch") != session.epoch
                or any(report.get(key) != state[key] for key in ("request_id", "commit", "epoch"))
                or state["stage"] not in {"staged", "draining", "drained", "loaded", "checked",
                                          "selected", "opening", "open", "partial", "blocked"}):
            return result
        proof = dict(commit=session.commit, epoch=session.epoch, request_id=state["request_id"],
                     checked_at=time.time(), verified=True)
        temporary = session.observations / f"mcp-{uuid4()}.tmp"
        try:
            with temporary.open("x", encoding="utf-8") as stream:
                json.dump(proof, stream)
            temporary.replace(session.observations / "mcp.json")
        finally:
            temporary.unlink(missing_ok=True)
        result.update(verified=True, stage=state["stage"])
    except _READ_ERRORS + (httpx.HTTPError,):
        pass
    return result


def health(client):
    if session is None:
        return {}
    result = observe(client)
    if result["verified"]:
        _start_heartbeat(client)
    else:
        result["hint"] = "Verify the registered MCP launcher and Backend from a fresh session."
    return {"release": result}


def _start_heartbeat(client):
    def refresh():
        while True:
            time.sleep(60)
            observe(client)

    global _heartbeat
    with _heartbeat_lock:
        if _heartbeat is None or not _heartbeat.is_alive():
            _heartbeat = threading.Thread(target=refresh, daemon=True, name="mcp-release")
            _heartbeat.start()
