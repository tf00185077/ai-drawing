"""Read the launcher's public, atomic authorization. Never infer rights from a client tag."""
from dataclasses import dataclass
import json
import math
from pathlib import Path
import re

from fastapi import HTTPException, Request


ENTRIES = {"workbench", "mcp", "discord", "direct"}
OPERATIONS = {
    "library", "generation", "series", "resources", "training", "caption", "history",
    "publishing", "automation", "delivery", "comfy_admin",
}
COMMON = {"backend", "data"}
DEPENDENCIES = {
    "generation": {"comfy"}, "series": {"generation", "comfy"}, "history": {"comfy"},
    "delivery": {"discord"}, "comfy_admin": {"mcp", "comfy"},
}
_STAGES = {"staged", "draining", "drained", "loaded", "checked", "selected",
           "opening", "open", "partial", "blocked"}
_CHECK_FIELDS = ("id", "status", "observed", "reason", "hint", "source", "checked_at")
_TOKEN = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9_.:-]{0,127}")
_HASH = re.compile(r"[a-f0-9]{40}(?:[a-f0-9]{24})?")
_ATTEMPT = re.compile(r"/api/publishing/attempts/[1-9][0-9]*/(capture|draft|report)")
_MAX_BYTES = 256 * 1024


def _unique(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def _snapshot(path: Path) -> dict:
    with path.open("rb") as source:
        payload = source.read(_MAX_BYTES + 1)
    if len(payload) > _MAX_BYTES:
        raise ValueError
    raw = json.loads(payload, object_pairs_hook=_unique)
    result = {}
    for key in ("request_id", "epoch", "challenge", "commit", "tree", "previous"):
        value = raw.get(key)
        if value is None and key in {"challenge", "previous"}:
            result[key] = None
            continue
        pattern = _HASH if key in {"commit", "tree", "previous"} else _TOKEN
        if not pattern.fullmatch(value):
            raise ValueError
        result[key] = value
    if raw["stage"] not in _STAGES:
        raise ValueError
    result["stage"] = raw["stage"]
    if raw.get("decision_stage") in _STAGES and _HASH.fullmatch(raw.get("target", "")):
        result.update(target=raw["target"], decision_stage=raw["decision_stage"])
        for key in ("choices", "authorized"):
            values = raw.get(key)
            if isinstance(values, list) and all(_TOKEN.fullmatch(item) for item in values):
                result[key] = values
    for key in ("enabled", "selected", "opened"):
        keys = raw[key]
        if not isinstance(keys, list) or not all(_TOKEN.fullmatch(k) for k in keys):
            raise ValueError
        result[key] = keys
    if not set(raw["opened"]) <= set(raw["selected"]) <= set(raw["enabled"]):
        raise ValueError
    result["checks"] = []
    seen = set()
    for row in raw["checks"]:
        if not _TOKEN.fullmatch(row["id"]) or row["id"] in seen:
            raise ValueError
        seen.add(row["id"])
        clean = {key: row.get(key) for key in _CHECK_FIELDS}
        for key in ("status", "observed", "reason", "hint", "source"):
            if clean[key] is not None and (not isinstance(clean[key], str) or len(clean[key]) > 512):
                raise ValueError
        stamp = clean["checked_at"]
        if stamp is not None and (type(stamp) not in (float, int) or not math.isfinite(stamp)):
            raise ValueError
        result["checks"].append(clean)
    return result


def _operation(method: str, path: str, allowed: frozenset[str]) -> str | None:
    # GETs which reconcile records, initialize settings, or expire claims are writers.
    if path == "/api/publishing/claims" or (
        path.startswith("/api/publishing/attempts/") and not path.endswith("/archive")
    ):
        return "automation"
    if path.startswith(("/api/publishing/notifications", "/api/series/discord/notifications")):
        return "delivery"
    if path == "/api/publishing/state":
        # Both the editor and the publisher need to inspect the queue.
        return "automation" if "automation" in allowed else "publishing"
    if path.startswith("/api/publishing/batches/") and path.endswith("/folder"):
        return "publishing"
    if path.startswith("/api/retouch/folders") or (
        path.startswith("/api/retouch/images/") and path.endswith("/pin")
    ):
        return "publishing"
    if path.startswith("/api/retouch/") and method == "POST":
        return "generation"
    if path.startswith("/api/retouch/images/") and path.endswith("/source"):
        # Serving a versioned source may freeze a private source snapshot.
        return "generation"
    if path.startswith("/api/lora-train/jobs/"):
        return "training"
    if path.startswith("/api/series/discord/") and path.endswith("/picker"):
        return "series"
    if method in {"GET", "HEAD"}:
        return None
    if path in {"/api/generate", "/api/recipes/generate"} or path.startswith("/api/generate/") or (
        path.startswith("/api/gallery/") and path.endswith("/rerun")
    ):
        return "generation"
    if path == "/api/recipes" or path.startswith(("/api/recipes/", "/api/prompt-library/",
                                                "/api/workflow-catalog/")):
        return "library"
    if path.startswith("/api/series/"):
        if method == "POST" and path == "/api/series/catalog/pairs":
            return "series"
        if path.endswith(("/picker/save", "/picker/queue")):
            return "publishing"
        if path.startswith(("/api/series/catalog", "/api/series/presets")):
            return "library"
        return "series"
    if path.startswith("/api/publishing/"):
        return "publishing"
    if path.startswith(("/api/civitai/", "/api/resources/")):
        return "resources"
    if path.startswith("/api/lora-docs/"):
        return "caption"
    if path.startswith("/api/lora-train/"):
        return "training"
    # Unsupported writes, including the paused LAN worker, have no permit.
    return "unsupported"


def denied(*, stale=False):
    if stale:
        return HTTPException(409, detail={
            "code": "release_stale", "message": "Client release tags are incomplete or out of date.",
            "hint": "Save your input and reopen the current client before trying again.",
        })
    return HTTPException(503, detail={
        "code": "release_closed", "message": "This operation is held for the current release.",
        "hint": "Check the release panel and wait for admission before submitting new work.",
    })


@dataclass(frozen=True)
class ReleasePolicy:
    path: Path
    commit: str
    epoch: str

    def snapshot(self) -> dict:
        try:
            return _snapshot(self.path)
        except (OSError, ValueError, TypeError, AttributeError, KeyError, OverflowError, RecursionError):
            # Never return stale permissions or file/parse diagnostics.
            return {"stage": "blocked", "enabled": [], "selected": [], "opened": [], "checks": []}

    def matches(self, state: dict) -> bool:
        return state.get("commit") == self.commit and state.get("epoch") == self.epoch

    @staticmethod
    def supported(allowed: frozenset[str]) -> frozenset[str]:
        if not COMMON <= allowed:
            return frozenset()
        return frozenset(k for k in allowed if DEPENDENCIES.get(k, set()) <= allowed)

    def prepared(self, state: dict) -> frozenset[str]:
        """Evaluate an intended subset for the launcher's read-only preflight."""
        if not self.matches(state) or state["stage"] not in {"opening", "open", "partial"}:
            return frozenset()
        passed = {
            row["id"] for row in state["checks"]
            if row["status"] == "passed" and row["observed"] == self.commit
        }
        return self.supported(frozenset(state["selected"]).intersection(passed))

    def permits(self, state: dict) -> frozenset[str]:
        if state["stage"] not in {"open", "partial"}:
            return frozenset()
        return self.supported(self.prepared(state).intersection(state["opened"]))

    def _client(self, request: Request) -> str | None:
        """Legacy requests have no release tags. A tagged request must match in full."""
        clients = request.headers.getlist("X-AI-Drawing-Client")
        commits = request.headers.getlist("X-AI-Drawing-Commit")
        epochs = request.headers.getlist("X-AI-Drawing-Epoch")
        if not (clients or commits or epochs):
            return None
        if (len(clients) != 1 or clients[0] not in ENTRIES
                or commits != [self.commit] or epochs != [self.epoch]):
            raise denied(stale=True)
        return clients[0]

    def authorize(self, request: Request, ready: frozenset[str]) -> bool:
        """Return true only for the narrow existing-attempt settlement exception."""
        method = request.method
        path = request.scope["path"].rstrip("/")
        state = self.snapshot()
        if not self.matches(state):
            raise denied()
        client = self._client(request)
        allowed = self.permits(state) & ready
        # The original publisher checks the live queue and attempt list
        # before uploading and before clicking. These reads must remain
        # available through the same settlement window as its report.
        if state["stage"] == "draining" and method == "GET" and path in {
            "/api/publishing/state", "/api/publishing/attempts",
        }:
            return True
        operation = _operation(method, path, allowed)
        if operation is None:
            if not COMMON <= allowed:
                raise denied()
            return False
        # A draining incumbent can still settle a claim. The local route checks
        # the active attempt ID, deadline and capture before allowing any change.
        if state["stage"] == "draining" and _ATTEMPT.fullmatch(path) and (
            method == "POST" or (method == "GET" and path.endswith("/capture"))
        ):
            return True
        if client is not None and client not in allowed:
            raise denied()
        if operation not in OPERATIONS or operation not in allowed:
            raise denied()
        if path.startswith("/api/lora-train/jobs/") and path.endswith("/smoke-test") and "generation" not in allowed:
            raise denied()
        return False
