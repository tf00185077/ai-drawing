"""Phase 6.6 service-owned staging, operator exports and read-only observations."""

import hashlib
import hmac
import http.client
import json
from pathlib import Path
import shutil
import time
from uuid import uuid4

from release_build import build, fingerprint
from release_store import (
    ReleaseError, _matches, _OBJECT, _read_request, _require_directory, atomic_json,
)
from release_web import start_server


def _manifest(store, commit):
    if not _matches(_OBJECT, commit):
        raise ReleaseError("invalid_bundle_commit")
    return store.private / f"bundle-{commit}.json"


def prepare(store, binding, settings):
    """Only the service can seal an export. Never promote a partial directory."""
    store.verify_checkout(binding.checkout, binding.commit, binding.tree)
    seal = _manifest(store, binding.commit)
    clients = store.root / "clients"
    _require_directory(clients)
    target = clients / binding.commit
    try:
        if seal.exists():
            manifest = _read_request(seal)
            if (manifest["commit"] != binding.commit or manifest["tree"] != binding.tree
                    or manifest["content"] != fingerprint(target)
                    or manifest["protocol"] != 1):
                raise ReleaseError("bundle_changed")
            return manifest
        if target.exists():
            _require_directory(target)
            target.rename(clients / f"incomplete-{uuid4().hex}")
        target.mkdir()
        manifest = build(binding.checkout, target, settings, binding.commit,
                         process_job=store._process_job)
        manifest.update(commit=binding.commit, tree=binding.tree, protocol=1,
                        content=fingerprint(target))
        atomic_json(seal, manifest)
        return manifest
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ReleaseError("bundle_unavailable") from exc


def _identity(state):
    return {k: state[k] for k in ("commit", "epoch", "request_id")}


def _publish_skills(store, binding, state):
    # A stable read-only local project. On Windows an open directory can block
    # rename. A missing or mismatched marker leaves only these Skills unavailable.
    clients = store.root / "clients"
    project = clients / "project"
    project.mkdir(exist_ok=True)
    _require_directory(project)
    current = project / ".agents"
    source = clients / binding.commit / ".agents"
    marker = current / "release.json"
    expected = _identity(state)
    if marker.exists() and _read_request(marker) == expected:
        if fingerprint(current / "skills") != fingerprint(source / "skills"):
            raise ReleaseError("skill_copy_changed")
        return
    staging = clients / f"skills-{uuid4().hex}"
    shutil.copytree(source, staging, copy_function=shutil.copyfile)
    atomic_json(staging / "release.json", expected)
    if current.exists():
        current.rename(clients / f"retired-{uuid4().hex}")
    staging.rename(current)


def serve(store, binding, settings, state):
    # A failed client must not take down the independent status channel.
    if {"civitai", "patreon"} & set(state["enabled"]):
        try:
            _publish_skills(store, binding, state)
        except (OSError, ReleaseError):
            pass  # probe observes the missing or stale marker
    if "workbench" in state["enabled"] and getattr(store, "_web", None) is None:
        try:
            store._web = start_server(store.root / "clients", store.status / "unified.json")
        except OSError:
            pass  # the Workbench probe reports the listener failure


def drain(store, binding, settings, state):
    """Writers register busy markers before re-reading the live permission."""
    directory = store.root / "observations"
    _require_directory(directory)
    if any(p.name.startswith("effect-") and p.suffix == ".busy" for p in directory.iterdir()):
        raise ReleaseError("direct_effect_in_progress")
    if "discord" in state["opened"] or (directory / "bot-running.json").exists():
        try:
            receipt = _read_request(directory / "bot-drained.json")
            if (receipt.get("commit") != binding.commit or receipt.get("epoch") != state["epoch"]
                    or receipt.get("drained") is not True or (directory / "bot-running.json").exists()):
                raise ReleaseError("bot_drain_pending")
        except (AttributeError, ReleaseError):
            raise ReleaseError("bot_drain_pending") from None


def get_json(port, path, *, headers=None):
    conn = http.client.HTTPConnection("127.0.0.1", port, timeout=3)
    try:
        conn.request("GET", path, headers=headers or {})
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError("probe failed")
        value = json.loads(response.read(262145))
        if not isinstance(value, dict):
            raise ValueError("invalid status")
        return value
    finally:
        conn.close()


def _observed(store, key, state):
    evidence = _read_request(store.root / "observations" / f"{key}.json")
    if not isinstance(evidence, dict):
        raise ValueError
    if (all(evidence.get(k) == v for k, v in _identity(state).items())
            and evidence.get("verified") is True
            and type(evidence.get("checked_at")) in (int, float)):
        return evidence
    raise ValueError


def _discord(store, settings, state):
    # The file is provisioned outside the client export. Never return raw
    # headers, endpoint payloads, account names or a private source path.
    try:
        owner = _read_request(store.root / "observations/bot-running.json")
    except ReleaseError:
        raise ReleaseError("bot_owner_unverified") from None
    if owner != _identity(state):
        raise ReleaseError("bot_owner_mismatch")
    token = Path(settings["discord_token_file"]).read_text(encoding="utf-8-sig").strip()
    if not token or not token.isascii() or not token.isprintable():
        raise ValueError
    nonce = uuid4().hex
    key = token.encode()
    signature = hmac.new(key, b"probe:" + nonce.encode(), "sha256").hexdigest()
    response = get_json(8765, "/operator/v1/maintenance/status",
                        headers={"X-AI-Drawing-Probe": nonce, "X-AI-Drawing-Proof": signature})
    report = response["report"]
    data = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
    expected = hmac.new(key, b"report:" + nonce.encode() + b":" + data, "sha256").hexdigest()
    if not hmac.compare_digest(expected, response["proof"]):
        raise ReleaseError("bot_status_unverified")
    folder = store.root / "clients" / state["commit"] / "discord-bot/bot"
    source = hashlib.sha256()
    for file in sorted(folder.glob("*.py")):
        source.update(file.name.encode())
        source.update(file.read_bytes())
    if (report.get("commit") != state["commit"] or report.get("epoch") != state["epoch"]
            or source.hexdigest() != report.get("version")):
        raise ReleaseError("bot_build_mismatch")
    if report.get("local_closed") is not False:
        raise ReleaseError("bot_operator_hold")
    if report.get("ledger") is not True or report.get("uncertain"):
        raise ReleaseError("ledger_held")
    if report.get("ready") is not True:
        raise ReleaseError("gateway_offline")
    if report.get("commands") is not True:
        raise ReleaseError("commands_mismatch")


def _workbench(store, state):
    if getattr(store, "_web", None) is None:
        raise ReleaseError("workbench_port_unavailable")
    dist = store.root / "clients" / state["commit"] / "dist"
    conn = http.client.HTTPConnection("127.0.0.1", 5173, timeout=3)
    try:
        conn.request("GET", "/gallery?release=1")
        response = conn.getresponse()
        if (response.status != 200 or response.getheader("X-AI-Drawing-Commit") != state["commit"]
                or response.read(65537) != (dist / "index.html").read_bytes()):
            raise ReleaseError("workbench_build_mismatch")
    finally:
        conn.close()
    proxied = get_json(5173, "/api/system/release")
    if proxied.get("loaded_commit") != state["commit"] or proxied.get("loaded_epoch") != state["epoch"]:
        raise ReleaseError("workbench_backend_mismatch")
    browser = store._web.browser
    if not browser or browser[:2] != (state["commit"], state["epoch"]):
        raise ReleaseError("browser_handshake_pending")
    return browser[2]


def _skill(store, key, state):
    agents = store.root / "clients/project/.agents"
    if any(_read_request(agents / "release.json").get(k) != v for k, v in _identity(state).items()):
        raise ReleaseError("skill_binding_changed")
    name = "patreon-publish" if key == "patreon" else "civitai-to-template"
    source = store.root / "clients" / state["commit"] / ".agents/skills" / name
    if fingerprint(agents / "skills" / name) != fingerprint(source):
        raise ReleaseError("skill_copy_changed")


_PROBE_ERRORS = (OSError, ReleaseError, http.client.HTTPException, ValueError, KeyError,
                 TypeError, AttributeError, RecursionError, OverflowError)

def probe(store, binding, settings, state):
    """Return one independent result per enabled capability, including missing prerequisites."""
    enabled = state["enabled"]
    rows = {}
    available = set()

    def record(key, source, reason="", hint="", status="failed", stamp=None):
        rows[key] = dict(id=key, status=status if reason else "passed",
                         observed=None if reason else binding.commit, source=source,
                         reason=reason, hint=hint, checked_at=time.time() if stamp is None else stamp)

    def ok(key):
        return rows.get(key, {}).get("status") == "passed"

    try:
        report = get_json(8001, "/api/system/release")
        if report.get("loaded_commit") != binding.commit or report.get("loaded_epoch") != state["epoch"]:
            raise ReleaseError("backend_build_mismatch")
        available = set(report["available"])
        record("backend", "loaded_backend")
    except _PROBE_ERRORS:
        record("backend", "loaded_backend", "backend_identity_unknown", "Check the held service and port 8001.")
    if "data" in available:
        record("data", "database_read")
    else:
        record("data", "database_read", "database_unverified", "Verify the database and ownership.", "unverified")
    if "comfy" in enabled:
        try:
            queue = get_json(8188, "/queue")
            if not all(isinstance(queue[k], list) for k in ("queue_running", "queue_pending")):
                raise ValueError
            record("comfy", "local_queue")
        except _PROBE_ERRORS as exc:
            record("comfy", "local_queue", getattr(exc, "code", "comfy_unreachable"),
                   "Check the local ComfyUI service and queue on port 8188.")
    if "workbench" in enabled:
        try:
            stamp = _workbench(store, state)
            record("workbench", "served_build", stamp=stamp)
        except _PROBE_ERRORS as exc:
            code = getattr(exc, "code", "workbench_unavailable")
            if code == "browser_handshake_pending":
                record("workbench", "browser", code, "Load the dashboard in a fresh tab.", "unverified")
            else:
                record("workbench", "served_build", code, "Check the built UI, loopback port 5173 and API proxy.")
    if "discord" in enabled:
        try:
            _discord(store, settings, state)
            record("discord", "bot_status")
        except _PROBE_ERRORS as exc:
            record("discord", "bot_status", getattr(exc, "code", "bot_unreachable"),
                   "Check the Bot gateway, credentials, ledger and guild commands.")
    for key in ("patreon", "civitai"):
        if key not in enabled:
            continue
        try:
            _skill(store, key, state)
            record(key, "skill_files")
        except _PROBE_ERRORS as exc:
            record(key, "skill_files", getattr(exc, "code", "skill_copy_unavailable"),
                   "Check the project Skill export.", "unverified")
    for key in ("mcp", "direct"):
        if key not in enabled:
            continue
        try:
            name = key
            if key == "mcp":
                name = "mcp-" + hashlib.sha256(settings["mcp_client"].encode()).hexdigest()
            evidence = _observed(store, name, state)
            if key == "mcp" and (not settings.get("mcp_client")
                                 or evidence.get("client") != settings["mcp_client"]):
                raise ValueError("registered_transport_unverified")
            record(key, "operator_observation", stamp=evidence["checked_at"])
        except _PROBE_ERRORS:
            record(key, "operator_observation", "observation_missing_or_mismatched",
                   "Verify the registered client in the current activation.", "unverified")
    for key in enabled:
        if key in rows:
            continue
        dependencies = {
            "delivery": ("discord",), "comfy_admin": ("comfy", "mcp"),
            "generation": ("backend", "data", "comfy"), "history": ("backend", "data", "comfy"),
            "series": ("backend", "data", "comfy"),
        }.get(key, ("backend", "data"))
        missing = next((item for item in dependencies if not ok(item)), None)
        if missing:
            record(key, "prerequisites", "requires_" + missing, "Recheck the prerequisite.", "unverified")
        elif key in {"delivery", "comfy_admin"} or key in available:
            record(key, "capability")
        else:
            record(key, "capability", "capability_unavailable", "Check the Backend startup report.", "unverified")
    return [rows[key] for key in enabled]
