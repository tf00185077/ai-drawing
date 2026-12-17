"""Release-bound project Skill client. Run from the production project with Python 3.11 -I -B."""

import argparse
import hashlib
import http.client
import json
from pathlib import Path
import re
import sys
import time
from uuid import uuid4


SKILLS = {"ai-drawing-patreon": "patreon", "civitai-to-template": "civitai"}
OPERATIONS = ("resources", "generation", "library", "comfy_admin")
ATTEMPT = {"capture": "POST", "saved": "GET", "draft": "POST", "report": "POST"}
READS = {"state": "/state", "attempts": "/attempts?limit=100"}


class Stopped(Exception):
    """Only stable stop codes may leave this client on failure."""


def require(condition, code="release_unverified"):
    if not condition:
        raise Stopped(code)


def request(headers, method, path, body=None):
    # Use a fixed loopback endpoint. No proxy, redirect or automatic retry.
    conn = http.client.HTTPConnection("127.0.0.1", 8001, timeout=30)
    try:
        if body is not None:
            headers = {**headers, "Content-Type": "application/json"}
            body = json.dumps(body).encode()
        conn.request(method, path, body=body, headers=headers)
        response = conn.getresponse()
        raw = response.read()
        if response.status == 204:
            return {"status": 204}
        data = json.loads(raw)
        if response.status != 200:
            error = data.get("error") or data.get("detail")
            code = error.get("code") if isinstance(error, dict) else None
            raise Stopped(code if isinstance(code, str) and re.fullmatch("[a-z_]{1,64}", code)
                          else "request_rejected")
        return data
    finally:
        conn.close()


def binding(resolved_skill):
    """Reject a checkout, a shadow Skill or a helper outside the active project."""
    project = Path.cwd().resolve()
    agents = project / ".agents"
    root = project.parents[1]
    skill = Path(resolved_skill)
    name = skill.parent.name
    helper = agents / "skills/production.py"
    require(project == root / "clients/project" and name in SKILLS
            and skill.name == "SKILL.md" and skill.is_absolute()
            and skill.resolve(strict=True) == agents / "skills" / name / "SKILL.md"
            and Path(__file__).resolve(strict=True) == helper, "wrong_project_skill")
    marker = json.loads((agents / "release.json").read_bytes())
    identity = {key: marker[key] for key in ("commit", "epoch", "request_id")}
    require(re.fullmatch("[a-f0-9]{40}", identity["commit"])
            and all(re.fullmatch("[a-zA-Z0-9_.:-]{1,128}", value) for value in identity.values()))
    status, evidence = Path(marker["state"]), Path(marker["observations"])
    require(status == root / "status/unified.json" and evidence == root / "observations")
    source = root / "clients" / identity["commit"]
    shipped = source / skill.parent.relative_to(project)
    files = sorted(skill.parent.rglob("*"))
    require([file.relative_to(skill.parent) for file in files] ==
            [file.relative_to(shipped) for file in sorted(shipped.rglob("*"))], "skill_build_mismatch")
    digest = hashlib.sha256(json.dumps(identity, sort_keys=True).encode())
    for file in [helper, *files]:
        require(file.resolve(strict=True) == file, "skill_build_mismatch")
        relative = file.relative_to(project)
        if file.is_dir():
            require((source / relative).is_dir(), "skill_build_mismatch")
            continue
        contents = file.read_bytes()
        require(contents == (source / relative).read_bytes(), "skill_build_mismatch")
        digest.update(str(relative).encode() + b"\0" + hashlib.sha256(contents).digest())
    return SKILLS[name], identity, digest.hexdigest(), status, evidence


def observe(evidence, key, identity):
    temp = evidence / f"{key}-{uuid4()}.tmp"
    try:
        with temp.open("x", encoding="utf-8") as stream:
            json.dump(dict(identity, verified=True, checked_at=time.time()), stream)
        temp.replace(evidence / f"{key}.json")
    finally:
        temp.unlink(missing_ok=True)


def invoke(resolved_skill, action, *, pin=None, number=None, payload=None, operation=None):
    key, identity, current_pin, status, evidence = binding(resolved_skill)
    require(action == "verify" or current_pin == pin, "release_stale")
    headers = {"X-AI-Drawing-Client": key, "X-AI-Drawing-Commit": identity["commit"],
               "X-AI-Drawing-Epoch": identity["epoch"]}
    report = request(headers, "GET", "/api/system/release")
    state = json.loads(status.read_bytes())
    require(report["loaded_commit"] == identity["commit"] and report["loaded_epoch"] == identity["epoch"]
            and all(state[k] == report[k] == v for k, v in identity.items()), "release_stale")
    # A held or expired client can verify. The service still owns admission and task proof.
    observe(evidence, key, identity)
    if action == "verify":
        return dict(identity, verified=True, pin=current_pin)
    if key == "civitai":
        require(action == "permit" and operation in OPERATIONS, "unsupported_operation")
        needed = {"backend", "data", "civitai", "mcp", operation}
        if operation in {"generation", "comfy_admin"}:
            needed.add("comfy")
    else:
        needed = {"backend", "data", "patreon", "automation"}
    # Only the Backend can validate the active ID and its original lease. Never
    # relax a new claim, a queue read, or a second attempt during settlement.
    require(state["stage"] in ("open", "partial", "draining"), "release_closed")
    if key == "patreon" and action in ATTEMPT:
        require(type(number) is int and number > 0, "attempt_id_required")
        suffix = "capture" if action == "saved" else action
        return request(headers, ATTEMPT[action], f"/api/publishing/attempts/{number}/{suffix}", payload)
    fresh = {row["id"] for row in state["checks"]
             if row["status"] == "passed" and row["observed"] == identity["commit"]
             and type(row["checked_at"]) in (float, int) and 0 <= time.time() - row["checked_at"] <= 300}
    require(state["stage"] != "draining" and needed <= fresh & set(report["admitted"])
            and all(needed <= set(state[field]) for field in ("enabled", "selected", "opened")),
            "release_closed")
    if key == "civitai":
        return {"permitted": operation}
    if action in READS:
        return request(headers, "GET", "/api/publishing" + READS[action])
    require(action == "claim" and type(number) is int and number > 0, "batch_id_required")
    queue = request(headers, "GET", "/api/publishing/state")
    require(queue["folders_enabled"] is True and queue["settings"]["paused"] is False
            and queue["next_run"]["batch_id"] == number, "queue_changed")
    return request(headers, "POST", f"/api/publishing/claims?codex_head={number}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("resolved_skill", type=Path)
    commands = parser.add_subparsers(dest="mode", required=True)
    commands.add_parser("verify")
    permit = commands.add_parser("permit")
    permit.add_argument("pin")
    permit.add_argument("operation", choices=OPERATIONS)
    authorized = commands.add_parser("authorized")
    authorized.add_argument("pin")
    authorized.add_argument("action", choices=[*READS, "claim", *ATTEMPT])
    authorized.add_argument("number", type=int, nargs="?")
    try:
        args = vars(parser.parse_args())
        mode = args.pop("mode")
        if mode != "authorized":
            args["action"] = mode
        elif ATTEMPT.get(args["action"]) == "POST":
            args["payload"] = json.load(sys.stdin)
            require(isinstance(args["payload"], dict), "json_object_required")
        print(json.dumps(invoke(**args)))
        return 0
    except (Stopped, OSError, KeyError, IndexError, AttributeError, TypeError, ValueError,
            RuntimeError, OverflowError, http.client.HTTPException) as exc:
        print(str(exc) if isinstance(exc, Stopped) else "request_unconfirmed", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
