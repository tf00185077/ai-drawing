"""Fixed operator entry points installed alongside the protected launcher."""

import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
import time
from urllib.parse import urlsplit

from release_store import _OBJECT, _matches, _read_request, atomic_json, ReleaseError

ROOT = Path(os.environ.get("ProgramData", r"C:\ProgramData")) / "AI-Drawing-WindowsRelease"


def selected(root):
    status = root / "status/unified.json"
    state = json.loads(status.read_bytes())
    if (state.get("bundle_verified") is not True or not _matches(_OBJECT, state.get("commit"))
            or not state.get("epoch")):
        raise ReleaseError("no_loaded_release")
    binding = {key: state[key] for key in ("commit", "epoch", "request_id")}
    return root / "clients" / binding["commit"], binding


def run_process(root, role, args):
    folder, binding = selected(root)
    if role == "mcp":
        cwd = folder / "mcp-server"
        module = "mcp_server.server"
        runtime = "env-mcp"
    else:
        cwd = folder / "discord-bot"
        module = "bot.main" if role == "discord" else "bot.rebind"
        runtime = "env-discord-bot"
    python = folder / runtime / "Scripts/python.exe"
    # Co-operating clients pin once, including while verification is held.
    env = {k: v for k, v in os.environ.items()
           if not k.upper().startswith(("PYTHON", "AI_DRAWING_RELEASE_"))}
    obs = root / "observations"
    if role == "mcp":
        env.update(MCP_BACKEND_API_URL="http://127.0.0.1:8001",
                   MCP_COMFYUI_API_URL="http://127.0.0.1:8188",
                   MCP_DISCORD_OPERATOR_URL="http://127.0.0.1:8765")
    else:
        env.update(BACKEND_BASE_URL="http://127.0.0.1:8001", DISCORD_OPERATOR_PORT="8765")
    env.update(AI_DRAWING_RELEASE_STATE=str(root / "status/unified.json"),
               AI_DRAWING_RELEASE_ID=binding["commit"], AI_DRAWING_RELEASE_EPOCH=binding["epoch"],
               AI_DRAWING_RELEASE_OBSERVATIONS=str(obs),
               AI_DRAWING_BOT_DRAIN_RECEIPT=str(obs / "bot-drained.json"))
    argv = [str(python), "-B", "-s", "-X", "utf8", "-u", "-m", module, *args]
    if role != "discord":
        return subprocess.call(argv, cwd=cwd, env=env)
    marker = obs / "bot-running.json"
    with marker.open("x", encoding="utf-8") as handle:
        json.dump(binding, handle)
    try:
        (obs / "bot-drained.json").unlink(missing_ok=True)
        child = subprocess.Popen(argv, cwd=cwd, env=env)
    except BaseException:
        marker.unlink(missing_ok=True)
        raise
    # A missing shutdown receipt or stale marker requires operator reconciliation.
    while True:
        try:
            code = child.wait()
            break
        except KeyboardInterrupt:
            continue
    # A crash is not a handoff. Preserve the ownership hold even if a later
    # availability check has already removed Discord from the opened subset.
    try:
        receipt = _read_request(obs / "bot-drained.json")
        if (receipt.get("commit") == binding["commit"] and receipt.get("epoch") == binding["epoch"]
                and receipt.get("drained") is True):
            marker.unlink(missing_ok=True)
            return code
    except (AttributeError, ReleaseError):
        pass
    raise ReleaseError("bot_drain_pending")


def direct(root, method, path):
    url = urlsplit(path)
    if (url.scheme or url.netloc or not path.startswith("/api/") or url.fragment
            or any(c in path for c in "\r\n\\")):
        raise ReleaseError("invalid_api_path")
    _, identity = selected(root)
    headers = {"X-AI-Drawing-Client": "direct", "X-AI-Drawing-Commit": identity["commit"],
               "X-AI-Drawing-Epoch": identity["epoch"]}
    body = None
    if method in ("POST", "PUT", "PATCH"):
        body = sys.stdin.buffer.read()
        if body:
            json.loads(body)
            headers["Content-Type"] = "application/json"
    conn = http.client.HTTPConnection("127.0.0.1", 8001, timeout=30)
    try:
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        data = response.read()
        if method == "GET" and path == "/api/system/release" and response.status == 200:
            status = json.loads(data)
            if status.get("loaded_commit") != identity["commit"] or status.get("loaded_epoch") != identity["epoch"]:
                raise ReleaseError("backend_build_mismatch")
            observe(root, "direct", identity)
        sys.stdout.buffer.write(data)
        return 0 if 200 <= response.status < 300 else 1
    finally:
        conn.close()


def observe(root, key, identity, **details):
    if identity != selected(root)[1]:
        raise ReleaseError("activation_changed")
    atomic_json(root / "observations" / f"{key}.json",
                dict(identity, checked_at=time.time(), verified=True, **details))


def task_fingerprint(task):
    """Pin the owner's existing task contract without copying settings into receipts."""
    fields = {key: task.get(key) for key in ("id", "rrule", "model", "permissions")}
    if (not all(isinstance(fields[k], str) and fields[k].strip() for k in ("id", "model", "rrule"))
            or not fields["permissions"]):
        raise ReleaseError("task_settings_unknown")
    fields["reasoning"] = task.get("reasoningEffort", task.get("reasoning_effort"))
    return hashlib.sha256(json.dumps(fields, sort_keys=True, separators=(",", ":"),
                                     allow_nan=False).encode()).hexdigest()


def verify_task(root, expected_id):
    """Compare a supported readback on stdin, never save the raw task."""
    # Invalidate previous proof even when the readback is unavailable or malformed.
    proof = root / "observations/automation.json"
    proof.unlink(missing_ok=True)
    folder, identity = selected(root)
    readback = json.load(sys.stdin)
    skill = folder / ".agents/skills/ai-drawing-patreon"
    expected = (skill / "task-prompt.txt").read_text(encoding="utf-8-sig").strip()
    project = root / "clients/project"
    if (not expected_id or readback.get("id") != expected_id
            or readback.get("status") not in {"ACTIVE", "PAUSED"}
            or readback.get("executionEnvironment", readback.get("execution_environment")) != "local"
            or readback.get("prompt", "").strip() != expected
            or len(readback.get("cwds", [])) != 1
            or Path(readback["cwds"][0]).resolve() != project.resolve()):
        raise ReleaseError("task_binding_unverified")
    observe(root, "automation", identity, paused=readback["status"] == "PAUSED",
            binding=task_fingerprint(readback))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="role", required=True)
    for name in ("mcp", "discord"):
        commands.add_parser(name)
    commands.add_parser("inspect-ledger")
    commands.add_parser("task-fingerprint")
    rebind = commands.add_parser("rebind")
    for field in ("ledger", "checkpoint", "target"):
        rebind.add_argument("--" + field, required=True)
    api = commands.add_parser("direct")
    api.add_argument("method", choices=("GET", "POST", "PUT", "PATCH", "DELETE"))
    api.add_argument("path")
    task = commands.add_parser("verify-task")
    task.add_argument("--expected-id", required=True)
    args = parser.parse_args()
    try:
        if args.role == "direct":
            return direct(ROOT, args.method, args.path)
        if args.role == "task-fingerprint":
            print(task_fingerprint(json.load(sys.stdin)))
            return 0
        if args.role == "verify-task":
            verify_task(ROOT, args.expected_id)
            return 0
        extra = []
        if args.role == "inspect-ledger":
            extra = ["inspect"]
        if args.role == "rebind":
            extra = ["apply", "--ledger", args.ledger, "--checkpoint", args.checkpoint, "--target", args.target]
        return run_process(ROOT, args.role, extra)
    except (ReleaseError, ValueError, OSError, AttributeError, TypeError, KeyError, http.client.HTTPException) as exc:
        print(getattr(exc, "code", "client_unavailable"), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
