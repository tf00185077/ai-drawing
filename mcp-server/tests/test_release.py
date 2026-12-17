"""Managed entry points exercise real HTTP adapters against offline transports."""
import hashlib
import json
from pathlib import Path
import runpy
import shutil
import time
from unittest.mock import Mock

import httpx
import pytest

from mcp_server.config import get_mcp_settings
from mcp_server.server import mcp


COMMIT = "a" * 40
PIN = {"commit": COMMIT, "epoch": "activation1", "request_id": "request1"}


def snapshot(*extra):
    opened = ["backend", "data", "mcp", *extra]
    return dict(PIN, stage="partial", opened=opened, enabled=opened, selected=opened,
                checks=[dict(id=key, status="passed", observed=COMMIT, checked_at=time.time())
                        for key in opened])


@pytest.fixture
def managed(monkeypatch, tmp_path):
    from mcp_server import release

    state = tmp_path / "status.json"
    monkeypatch.setenv("AI_DRAWING_RELEASE_STATE", str(state))
    monkeypatch.setenv("AI_DRAWING_RELEASE_OBSERVATIONS", str(tmp_path))
    monkeypatch.setenv("AI_DRAWING_RELEASE_EPOCH", PIN["epoch"])
    monkeypatch.setenv("AI_DRAWING_RELEASE_ID", COMMIT)
    monkeypatch.setenv("MCP_DISCORD_OPERATOR_TOKEN", "fixture")
    get_mcp_settings.cache_clear()
    monkeypatch.setattr(release, "session", release.Session.from_environment())
    monkeypatch.setattr(release, "_start_heartbeat", Mock())
    yield state
    get_mcp_settings.cache_clear()


@pytest.mark.parametrize("fault", ["stale", "expired", "unreadable", "held", "missing_dependency", "excluded"])
async def test_direct_effects_require_current_open_capabilities(managed, monkeypatch, fault):
    state = snapshot("comfy", "comfy_admin", "discord", "delivery")
    if fault == "stale":
        state["epoch"] = "other"
    elif fault == "expired":
        state["checks"][2]["checked_at"] -= 301
    elif fault == "held":
        state["stage"] = "draining"
    elif fault == "missing_dependency":
        state["opened"] = ["backend", "data", "mcp", "comfy_admin", "delivery"]
    elif fault == "excluded":
        state["selected"] = ["backend", "data", "mcp", "comfy", "discord"]
    managed.write_text(json.dumps(state) if fault != "unreadable" else "{")
    monkeypatch.setattr(httpx, "Client", lambda **kw: pytest.fail("admin request escaped"))
    monkeypatch.setattr(httpx, "post", lambda *a, **kw: pytest.fail("delivery escaped"))
    for name, args in [
        ("comfyui_admin", {"action": "restart"}),
        ("comfyui_admin", {"action": "free_memory"}),
        ("comfyui_admin", {"action": "install_node", "node_class_names": ["Example"]}),
        ("deliver_to_discord", {"job_id": "job", "destination_alias": "fixture"}),
    ]:
        _, result = await mcp.call_tool(name, args)
        assert result["error"]["code"] == "release_closed"
    assert not list(managed.parent.glob("effect-*.busy"))


async def test_delivery_registers_before_recheck_and_preserves_authentication(managed, monkeypatch):
    from mcp_server import release

    managed.write_text(json.dumps(snapshot("discord", "delivery")))
    read = release.Session.snapshot

    def registered(self):
        assert len(list(managed.parent.glob("effect-*.busy"))) == 1
        return read(self)

    def deliver(url, **kwargs):
        assert len(list(managed.parent.glob("effect-*.busy"))) == 1
        assert kwargs["headers"]["Authorization"] == "Bearer fixture"
        assert kwargs["headers"]["X-AI-Drawing-Client"] == "mcp"
        assert kwargs["headers"]["X-AI-Drawing-Epoch"] == PIN["epoch"]
        assert kwargs["headers"]["X-AI-Drawing-Commit"] == COMMIT
        return httpx.Response(200, json={"ok": True, "artifact_count": 1, "message_ids": ["1"]})

    monkeypatch.setattr(release.Session, "snapshot", registered)
    monkeypatch.setattr(httpx, "post", deliver)
    _, result = await mcp.call_tool("deliver_to_discord", {"job_id": "job", "destination_alias": "fixture"})
    assert result["ok"]
    assert not list(managed.parent.glob("effect-*.busy"))


async def test_held_health_proves_only_matching_activation_without_retagging(managed, monkeypatch):
    from mcp_server import release
    from mcp_server.client import get_backend_client

    state = dict(snapshot(), stage="loaded", opened=[])
    managed.write_text(json.dumps(state))
    requests = []

    def respond(request):
        requests.append(request)
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "healthy"})
        if request.url.path == "/api/system/release":
            return httpx.Response(200, json=dict(state, loaded_commit=COMMIT, loaded_epoch=state["epoch"]))
        return httpx.Response(200, json={})

    sync, aio = httpx.Client, httpx.AsyncClient
    transport = httpx.MockTransport(respond)
    monkeypatch.setattr(httpx, "Client", lambda **kw: sync(transport=transport, **kw))
    monkeypatch.setattr(httpx, "AsyncClient", lambda **kw: aio(transport=transport, **kw))
    proof = managed.parent / ("mcp-" + hashlib.sha256(b"offline-stdio").hexdigest() + ".json")
    _, unknown = await mcp.call_tool("health", {})
    assert not unknown["data"]["release"]["verified"] and not proof.exists()
    context = Mock()
    monkeypatch.setattr(mcp, "get_context", lambda: context)
    context.session.client_params.clientInfo.name = "bad\nname"
    _, malformed = await mcp.call_tool("health", {})
    assert not malformed["data"]["release"]["verified"] and not proof.exists()
    context.session.client_params.clientInfo.name = "offline-stdio"
    _, first = await mcp.call_tool("health", {})
    assert first["data"]["release"]["verified"]
    assert first["data"]["release"]["client"] == "offline-stdio"
    assert all(req.url.path in ("/health", "/api/system/release") for req in requests)
    observed = json.loads(proof.read_bytes())
    assert 0 <= time.time() - observed.pop("checked_at") <= 10
    assert observed == dict(PIN, verified=True, client="offline-stdio")
    release._start_heartbeat.assert_called_once()
    assert release._start_heartbeat.call_args.args[-1] == "offline-stdio"
    context.session.client_params.clientInfo.name = "cli"
    await mcp.call_tool("health", {})
    assert json.loads(proof.read_bytes())["client"] == "offline-stdio"
    state["epoch"] = "activation2"
    managed.write_text(json.dumps(state))
    monkeypatch.setenv("AI_DRAWING_RELEASE_EPOCH", "activation2")
    _, stale = await mcp.call_tool("health", {})
    status = stale["data"]["release"]
    assert not status["verified"] and status["loaded_epoch"] == "activation2"
    assert status["epoch"] == PIN["epoch"]
    assert json.loads(proof.read_bytes())["epoch"] == PIN["epoch"]
    api = get_backend_client()
    api.post("example")
    await api.get_async("example")
    assert all(req.headers["X-AI-Drawing-Client"] == "mcp"
               and req.headers["X-AI-Drawing-Commit"] == COMMIT
               and req.headers["X-AI-Drawing-Epoch"] == PIN["epoch"] for req in requests)


@pytest.mark.parametrize("outcome", ["busy", "start_failed", "lost", "incomplete", "poll_error"])
async def test_uncertain_install_holds_drain_and_never_requeues(managed, monkeypatch, outcome):
    from mcp_server.tools import comfyui_nodes

    managed.write_text(json.dumps(snapshot("comfy", "comfy_admin")))
    manager = Mock()
    manager.get.side_effect = [
        {"pack": [["Example"]]},
        httpx.ReadError("poll failed") if outcome == "poll_error" else
        {} if outcome == "incomplete" else {"is_processing": True, "in_progress_count": 1},
    ]
    if outcome == "start_failed":
        manager.post.side_effect = [{}, httpx.ConnectError("stopped after queueing")]
    if outcome == "lost":
        manager.post.side_effect = httpx.ReadTimeout("installation response lost")
    monkeypatch.setattr(comfyui_nodes, "_get_comfyui_client", lambda: manager)
    monkeypatch.setattr(comfyui_nodes, "_INSTALL_POLL_TIMEOUT_SECONDS", 0.01)
    monkeypatch.setattr(comfyui_nodes, "_INSTALL_POLL_INTERVAL_SECONDS", 0.02)
    args = {"action": "install_node", "node_class_names": ["Example"]}
    _, result = await mcp.call_tool("comfyui_admin", args)
    assert result["error"]["code"] == "direct_effect_unconfirmed"
    assert len(list(managed.parent.glob("effect-*.busy"))) == 1
    _, refused = await mcp.call_tool("comfyui_admin", args)
    assert not refused["ok"]
    assert manager.post.call_count == (1 if outcome == "lost" else 2)


@pytest.mark.parametrize("accepted", [True, False])
async def test_confirmed_install_or_definite_rejection_releases_drain(managed, monkeypatch, accepted):
    from mcp_server.tools import comfyui_nodes

    managed.write_text(json.dumps(snapshot("comfy", "comfy_admin")))
    manager = Mock()
    manager.get.side_effect = [{"pack": [["Example"]]}, {"is_processing": False, "in_progress_count": 0}]
    if not accepted:
        manager.post.side_effect = httpx.HTTPStatusError(
            "refused", request=httpx.Request("POST", "http://fixture/"), response=httpx.Response(403))
    monkeypatch.setattr(comfyui_nodes, "_get_comfyui_client", lambda: manager)
    _, result = await mcp.call_tool("comfyui_admin", {"action": "install_node", "node_class_names": ["Example"]})
    assert result["ok"] is accepted
    assert not list(managed.parent.glob("effect-*.busy"))


async def test_lost_discord_send_holds_drain_even_on_force_resend(managed, monkeypatch):
    managed.write_text(json.dumps(snapshot("discord", "delivery")))
    send = Mock(side_effect=httpx.ReadTimeout("receipt lost"))
    monkeypatch.setattr(httpx, "post", send)
    args = {"job_id": "job", "destination_alias": "fixture"}
    _, result = await mcp.call_tool("deliver_to_discord", args)
    assert result["error"]["code"] == "direct_effect_unconfirmed"
    _, refused = await mcp.call_tool("deliver_to_discord", dict(args, force_resend=True))
    assert not refused["ok"] and send.call_count == 1
    assert len(list(managed.parent.glob("effect-*.busy"))) == 1


@pytest.fixture
def production(tmp_path, monkeypatch):
    source = Path(__file__).resolve().parents[2] / ".agents/skills"
    project = tmp_path / "clients/project"
    export = tmp_path / "clients" / COMMIT
    for root in (project, export):
        shutil.copytree(source, root / ".agents/skills")
    monkeypatch.chdir(project)
    status = tmp_path / "status/unified.json"
    status.parent.mkdir()
    evidence = tmp_path / "observations"
    evidence.mkdir()
    marker = project / ".agents/release.json"
    marker.write_text(json.dumps(dict(PIN, state=str(status), observations=str(evidence))))
    helper = runpy.run_path(str(project / ".agents/skills/production.py"))
    return helper, status, evidence


@pytest.mark.parametrize("skill,key", [("ai-drawing-patreon", "patreon"), ("civitai-to-template", "civitai")])
def test_project_probe_never_claims_or_certifies_a_different_skill(production, monkeypatch, skill, key):
    helper, status, evidence = production
    state = dict(snapshot(), stage="loaded", opened=[])
    status.write_text(json.dumps(state))
    probe = Mock(return_value=dict(state, loaded_commit=COMMIT, loaded_epoch=PIN["epoch"], admitted=[]))
    invoke = helper["invoke"]
    monkeypatch.setitem(invoke.__globals__, "request", probe)
    source = Path.cwd() / ".agents/skills" / skill / "SKILL.md"
    result = invoke(source, "verify")
    assert result["verified"] and result["pin"]
    probe.assert_called_once()
    assert probe.call_args.args[1:] == ("GET", "/api/system/release")
    assert probe.call_args.args[0]["X-AI-Drawing-Client"] == key
    proof = evidence / (key + ".json")
    assert json.loads(proof.read_bytes())["epoch"] == PIN["epoch"]
    proof.unlink()
    with pytest.raises(helper["Stopped"]):
        invoke(status.parents[1] / "clients" / COMMIT / ".agents/skills" / skill / "SKILL.md", "verify")
    probe.return_value["loaded_epoch"] = "other"
    with pytest.raises(helper["Stopped"]):
        invoke(source, "verify")
    assert not proof.exists()


def test_patreon_pins_each_head_and_keeps_only_attempt_settlement_during_drain(production, monkeypatch):
    helper, status, _ = production
    state = snapshot("patreon", "automation")
    status.write_text(json.dumps(state))
    calls = []

    def send(headers, method, path, body=None):
        assert headers["X-AI-Drawing-Client"] == "patreon"
        assert headers["X-AI-Drawing-Epoch"] == PIN["epoch"]
        if path == "/api/system/release":
            return dict(state, loaded_commit=COMMIT, loaded_epoch=PIN["epoch"], admitted=state["opened"])
        calls.append((method, path))
        if path.endswith("/state"):
            return {"folders_enabled": True, "settings": {"paused": False},
                    "next_run": {"batch_id": 27}}
        return {}

    invoke = helper["invoke"]
    monkeypatch.setitem(invoke.__globals__, "request", send)
    path = Path.cwd() / ".agents/skills/ai-drawing-patreon/SKILL.md"
    pin = invoke(path, "verify")["pin"]
    with pytest.raises(helper["Stopped"]):
        invoke(path, "claim", pin="wrong", number=27)
    invoke(path, "claim", pin=pin, number=27)
    state.update(stage="draining", opened=[])
    status.write_text(json.dumps(state))
    with pytest.raises(helper["Stopped"]):
        invoke(path, "claim", pin=pin, number=28)
    invoke(path, "report", pin=pin, number=54, payload={"outcome": "unknown_after_publish"})
    assert [path for method, path in calls if method == "POST"] == [
        "/api/publishing/claims?codex_head=27", "/api/publishing/attempts/54/report",
    ]


def test_project_skill_cannot_borrow_mcp_or_another_activation(production, monkeypatch):
    helper, status, _ = production
    state = snapshot("resources", "civitai")
    status.write_text(json.dumps(state))
    invoke = helper["invoke"]
    probe = Mock(return_value=dict(state, loaded_commit=COMMIT, loaded_epoch=PIN["epoch"],
                                   admitted=state["opened"]))
    monkeypatch.setitem(invoke.__globals__, "request", probe)
    path = Path.cwd() / ".agents/skills/civitai-to-template/SKILL.md"
    pin = invoke(path, "verify")["pin"]
    assert invoke(path, "permit", pin=pin, operation="resources")["permitted"] == "resources"
    state["opened"] = ["backend", "data", "mcp", "resources"]
    status.write_text(json.dumps(state))
    with pytest.raises(helper["Stopped"], match="release_closed"):
        invoke(path, "permit", pin=pin, operation="resources")
    marker = Path(".agents/release.json")
    marker.write_text(json.dumps(dict(json.loads(marker.read_bytes()), epoch="replacement")))
    with pytest.raises(helper["Stopped"], match="release_stale"):
        invoke(path, "permit", pin=pin, operation="resources")


def test_incomplete_project_skill_cannot_refresh_its_proof(production, monkeypatch):
    helper, _, evidence = production
    path = Path.cwd() / ".agents/skills/civitai-to-template/SKILL.md"
    path.with_name("reference.md").unlink()
    invoke = helper["invoke"]
    monkeypatch.setitem(invoke.__globals__, "request", lambda *args: pytest.fail("unverified request"))
    with pytest.raises(helper["Stopped"], match="skill_build_mismatch"):
        invoke(path, "verify")
    assert not (evidence / "civitai.json").exists()
