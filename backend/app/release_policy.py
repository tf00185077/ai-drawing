"""Read the launcher's public, atomic authorization. Never infer rights from a client tag."""
from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
import re
import stat
import time

from fastapi import HTTPException, Request


ENTRIES = {"workbench", "mcp", "discord", "patreon", "direct", "civitai"}
OPERATIONS = {
    "library", "generation", "series", "resources", "training", "caption", "history",
    "publishing", "automation", "delivery", "comfy_admin",
}
COMMON = {"backend", "data"}
DEPENDENCIES = {
    "generation": {"comfy"}, "series": {"generation", "comfy"}, "history": {"comfy"},
    "automation": {"patreon"}, "delivery": {"discord"}, "comfy_admin": {"mcp", "comfy"},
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


def publishing_available() -> bool:
    """Inspect the activated private tree without scanning a batch or repairing files."""
    from app.config import get_settings
    from app.services.lora_observation import _reader
    from app.services.publishing_inventory import Inventory, POSTED, WORK, configured_root

    try:
        with _reader() as db:
            flags = db.execute(
                "SELECT folders_activated, folders_on_gallery_volume FROM publish_settings WHERE id = 1"
            ).fetchone()
        if not flags or flags[0] != 1:
            return False
        root = get_settings().validate_publishing_root(configured_root(bool(flags[1])))
        inventory = Inventory(root)
        for directory in (root, inventory.private, inventory.path(WORK), inventory.path(POSTED)):
            if not directory.is_dir() or not os.access(directory, os.R_OK | os.W_OK):
                return False
            with os.scandir(directory):
                pass
        return True
    except Exception:
        return False


def _claim_verified(path: Path, state: dict) -> bool:
    """Check the current task observation at claim time, between launcher polls."""
    expected = state.get("task_binding_sha256")
    if not isinstance(expected, str) or not re.fullmatch("[0-9a-f]{64}", expected):
        return False
    evidence = path.parent.parent / "observations" / "automation.json"
    for item in (evidence.parent, evidence):
        info = item.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            return False
    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
        return False
    with evidence.open("rb") as stream:
        data = stream.read(16_385)
    if len(data) > 16_384:
        return False
    proof = json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique)
    return (
        isinstance(proof, dict) and proof.get("verified") is True and proof.get("paused") is False
        and proof.get("binding") == expected
        and all(proof.get(k) == state[k] for k in ("commit", "epoch", "request_id"))
        and type(proof.get("checked_at")) in (float, int) and 0 <= time.time() - proof["checked_at"] <= 300
    )


def _snapshot(path: Path, *, claim: bool) -> dict:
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
    if claim and (not _claim_verified(path, raw) or not publishing_available()):
        raise ValueError
    return result


def _operation(method: str, path: str, client: str) -> str | None:
    # GETs which reconcile records, initialize settings, or expire claims are writers.
    if path == "/api/publishing/claims" or (
        path.startswith("/api/publishing/attempts/") and not path.endswith("/archive")
    ):
        return "automation"
    if path.startswith(("/api/publishing/notifications", "/api/series/discord/notifications")):
        return "delivery"
    if path == "/api/publishing/state":
        return "automation" if client == "patreon" else "publishing"
    if path.startswith("/api/publishing/batches/") and path.endswith("/folder"):
        return "publishing"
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
            "code": "release_stale", "message": "Client identity missing or out of date.",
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

    def snapshot(self, *, claim=False) -> dict:
        try:
            return _snapshot(self.path, claim=claim)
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
        now = time.time()
        fresh = {
            row["id"] for row in state["checks"]
            if row["status"] == "passed" and row["observed"] == self.commit and row["checked_at"] is not None
            and 0 <= now - row["checked_at"] <= 300
        }
        return self.supported(frozenset(state["selected"]).intersection(fresh))

    def permits(self, state: dict) -> frozenset[str]:
        if state["stage"] not in {"open", "partial"}:
            return frozenset()
        return self.supported(self.prepared(state).intersection(state["opened"]))

    def _continuation(self, state: dict, allowed: frozenset[str]) -> bool:
        if state["stage"] == "draining":
            return True
        # A proof lasts five minutes. Its expiry must not shorten a claim's
        # original lease. Explicit withdrawal, a mismatched build or loss of
        # shared admission still fences the publisher.
        if not COMMON <= allowed or not {"patreon", "automation"} <= set(state["selected"]):
            return False
        rows = {row["id"]: row for row in state["checks"]}
        expired = False
        for key in ("patreon", "automation"):
            if key in allowed:
                continue
            row = rows.get(key)
            if not row:
                return False
            if row["status"] == "unverified" and row["reason"] in {
                "missing_or_expired_evidence", "proof_missing_or_stale",
            }:
                expired = True
                continue
            if (row["status"] != "passed" or row["observed"] != self.commit
                    or row["checked_at"] is None or row["checked_at"] > time.time()):
                return False
            expired |= time.time() - row["checked_at"] > 300
        return expired

    def authorize(self, request: Request, ready: frozenset[str]) -> bool:
        """Return true only for the narrow existing-attempt settlement exception."""
        method = request.method
        path = request.scope["path"].rstrip("/")
        state = self.snapshot(claim=method == "POST" and path == "/api/publishing/claims")
        if not self.matches(state):
            raise denied()
        client = request.headers.get("X-AI-Drawing-Client", "")
        operation = _operation(method, path, client)
        allowed = self.permits(state) & ready
        if operation is None:
            if not COMMON <= allowed:
                raise denied()
            return False
        for header, expected in (("Client", client), ("Commit", self.commit), ("Epoch", self.epoch)):
            if client not in ENTRIES or request.headers.getlist("X-AI-Drawing-" + header) != [expected]:
                raise denied(stale=True)
        if operation == "automation":
            if client != "patreon":
                raise denied()
            if path == "/api/publishing/claims" and len(request.query_params.getlist("codex_head")) != 1:
                raise denied()
            # The underlying local publisher route verifies the exact durable
            # active ID, permissions, deadline and capture. No archive, retry,
            # state read, or new claim can use this exception.
            if _ATTEMPT.fullmatch(path) and self._continuation(state, allowed) and (
                method == "POST" or (method == "GET" and path.endswith("/capture"))
            ):
                return True
        if client not in allowed or operation not in OPERATIONS or operation not in allowed:
            raise denied()
        if path.startswith("/api/lora-train/jobs/") and path.endswith("/smoke-test") and "generation" not in allowed:
            raise denied()
        return False
