import contextlib
import importlib
import hashlib
import hmac
import json
import io
import time
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def bundle(monkeypatch, tmp_path):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    mod = importlib.import_module("release_bundle")
    for part in ("private", "status", "clients", "observations", "checkout"):
        (tmp_path / part).mkdir()
    store = SimpleNamespace(root=tmp_path, private=tmp_path / "private", status=tmp_path / "status",
                            verify_checkout=lambda *args: None, _process_job=contextlib.nullcontext)
    binding = SimpleNamespace(checkout=tmp_path / "checkout", commit="a" * 40, tree="b" * 40)
    state = dict(commit=binding.commit, epoch="e1", request_id="r1", bundle_verified=True,
                 enabled=["backend", "data", "generation", "comfy", "discord", "mcp", "delivery"])
    return mod, store, binding, state


def test_changed_export_blocks_reuse_even_if_git_is_clean(bundle, monkeypatch):
    mod, store, binding, _ = bundle
    def build(checkout, path, settings, commit, **kwargs):
        (path / "tool.py").write_bytes(b"pass")
        return {"backend_python": str(path / "python.exe")}
    monkeypatch.setattr(mod, "build", build)
    manifest = mod.prepare(store, binding, {})
    assert mod.prepare(store, binding, {}) == manifest
    (store.root / "clients" / binding.commit / "tool.py").write_bytes(b"changed")
    with pytest.raises(mod.ReleaseError, match="bundle_changed"):
        mod.prepare(store, binding, {})


def test_unverified_target_cannot_launch_operator_processes(bundle):
    mod, store, _, state = bundle
    client = importlib.import_module("release_clients")
    (store.status / "unified.json").write_text(json.dumps(dict(state, bundle_verified=False)))
    with pytest.raises(mod.ReleaseError, match="no_loaded_release"):
        client.selected(store.root)


def test_offline_bot_and_stale_observation_do_not_block_verified_generation(bundle, monkeypatch):
    mod, store, binding, state = bundle
    def read(port, path, **kw):
        if port == 8001:
            return {"loaded_epoch": "e1", "loaded_commit": binding.commit, "available": ["data", "generation"]}
        if port == 8188:
            if path == "/system_stats":
                return {"devices": [{"type": "cuda", "name": "RTX 4070 Ti"}]}
            return {"queue_running": [], "queue_pending": []}
        raise OSError
    monkeypatch.setattr(mod, "get_json", read)
    (store.root / "observations" / "mcp.json").write_text(json.dumps(dict(state, epoch="old")))
    rows = mod.probe(store, binding, {}, state)
    assert next(r for r in rows if r["id"] == "discord")["reason"] == "bot_owner_unverified"
    checks = {r["id"]: r["status"] for r in rows}
    assert checks["generation"] == checks["backend"] == "passed"
    assert checks["discord"] != "passed"
    assert checks["delivery"] == "unverified"
    assert checks["mcp"] != "passed"


def test_drain_blocks_direct_effect_and_rejects_old_bot_receipt(bundle):
    mod, store, binding, state = bundle
    state["opened"] = ["mcp", "discord"]
    receipt = store.root / "observations" / "bot-drained.json"
    receipt.write_text(json.dumps(dict(state, epoch="old", drained=True)))
    with pytest.raises(mod.ReleaseError):
        mod.drain(store, binding, {}, state)
    receipt.write_text(json.dumps(dict(state, drained=True)))
    busy = receipt.parent / "effect-one.busy"
    busy.touch()
    with pytest.raises(mod.ReleaseError):
        mod.drain(store, binding, {}, state)
    busy.unlink()
    mod.drain(store, binding, {}, state)


def test_failed_task_readback_revokes_prior_proof(bundle, monkeypatch):
    _, store, _, state = bundle
    client = importlib.import_module("release_clients")
    (store.status / "unified.json").write_text(json.dumps(state))
    proof = store.root / "observations/automation.json"
    proof.write_text("{}")
    monkeypatch.setattr("sys.stdin", io.StringIO("bad"))
    with pytest.raises(ValueError):
        client.verify_task(store.root, "task")
    assert not proof.exists()


def test_repeated_probes_cannot_renew_old_observations(bundle, monkeypatch):
    mod, store, binding, state = bundle
    monkeypatch.setattr(mod, "get_json", lambda *args: {})
    stamp = time.time() - 280
    proof = store.root / "observations" / ("mcp-" + hashlib.sha256(b"registered").hexdigest() + ".json")
    proof.write_text(json.dumps(dict(state, client="registered", verified=True, checked_at=stamp)))
    row = next(row for row in mod.probe(store, binding, {"mcp_client": "registered"}, state) if row["id"] == "mcp")
    assert row["status"] == "passed"
    assert row["checked_at"] == stamp
    row = next(row for row in mod.probe(store, binding, {"mcp_client": "other"}, state) if row["id"] == "mcp")
    assert row["status"] == "unverified"


def test_different_active_task_cannot_substitute_the_approved_binding(bundle, monkeypatch):
    mod, store, binding, state = bundle
    client = importlib.import_module("release_clients")
    (store.status / "unified.json").write_text(json.dumps(state))
    prompt = store.root / "clients" / binding.commit / ".agents/skills/ai-drawing-patreon/task-prompt.txt"
    prompt.parent.mkdir(parents=True)
    prompt.write_text("approved")
    task = dict(id="existing", prompt="approved", status="ACTIVE", executionEnvironment="local",
                cwds=[str(store.root / "clients/project")], model="model", permissions="local",
                rrule="FREQ=DAILY")
    state["enabled"].append("automation")
    report = dict(loaded_epoch=state["epoch"], loaded_commit=state["commit"], available=["data", "automation"])
    monkeypatch.setattr(mod, "get_json", lambda *args: report)
    settings = {"task_binding_sha256": client.task_fingerprint(task)}
    for change, expected in (({}, "passed"), ({"id": "other"}, "unverified"),
                             ({"rrule": "FREQ=HOURLY"}, "unverified"), ({"model": "new"}, "unverified"),
                             ({"permissions": "different"}, "unverified"), ({"status": "PAUSED"}, "paused")):
        readback = {**task, **change}
        monkeypatch.setattr("sys.stdin", io.StringIO(json.dumps(readback)))
        client.verify_task(store.root, readback["id"])
        row = next(r for r in mod.probe(store, binding, settings, state) if r["id"] == "automation")
        assert row["status"] == expected


def test_failed_bot_exit_cannot_disappear_from_drain_when_discord_unavailable(bundle, monkeypatch):
    mod, store, binding, state = bundle
    client = importlib.import_module("release_clients")
    state["opened"] = []
    (store.status / "unified.json").write_text(json.dumps(state))
    monkeypatch.setattr(client.subprocess, "Popen", lambda *a, **kw: SimpleNamespace(wait=lambda: 1))
    with pytest.raises(mod.ReleaseError, match="bot_drain_pending"):
        client.run_process(store.root, "discord", [])
    with pytest.raises(mod.ReleaseError, match="bot_drain_pending"):
        mod.drain(store, binding, {}, state)


def test_operator_probe_rejects_replayed_readiness_without_disclosing_token(bundle, monkeypatch):
    mod, store, binding, state = bundle
    (store.root / "observations/bot-running.json").write_text(json.dumps(mod._identity(state)))
    token = store.private / "operator"
    token.write_text("private")
    replay = []

    def answer(port, path, *, headers):
        assert "Authorization" not in headers
        nonce = headers["X-AI-Drawing-Probe"].encode()
        assert headers["X-AI-Drawing-Proof"] == hmac.new(b"private", b"probe:" + nonce, "sha256").hexdigest()
        if not replay:
            report = dict(commit=binding.commit, epoch=state["epoch"], version=hashlib.sha256().hexdigest(),
                          local_closed=False, ledger=True, uncertain={}, ready=True, commands=True)
            data = json.dumps(report, sort_keys=True, separators=(",", ":")).encode()
            proof = hmac.new(b"private", b"report:" + nonce + b":" + data, "sha256").hexdigest()
            replay.append(dict(report=report, proof=proof))
        return replay[0]

    monkeypatch.setattr(mod, "get_json", answer)
    settings = {"discord_token_file": str(token)}
    mod._discord(store, settings, state)
    with pytest.raises(mod.ReleaseError, match="bot_status_unverified"):
        mod._discord(store, settings, state)
