"""Owner decisions and recovery exercised through the protected release intake."""

import json
import sqlite3
import sys
import time
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from release_journal import Binding, ReleaseJournal
from release_monitor import ReleaseMonitor
from release_store import ReleaseError


def uid():
    return str(uuid4())


class Child:
    def __init__(self, held, callback):
        self.running = True
        self.held = held
        self.on_admission = callback
        self.process = SimpleNamespace(pid=99)

    def admission(self, action, **kwargs):
        self.held = action == "close"
        self.on_admission(action)

    def close(self):
        self.running = False


@pytest.fixture
def service(tmp_path, monkeypatch):
    for name in ("private", "releases", "inbox", "status", "legacy"):
        (tmp_path / name).mkdir()
    initial = Binding("a" * 40, "b" * 40, tmp_path / "legacy", False)
    release = tmp_path / "releases" / uid()
    release.mkdir()
    current = Binding("c" * 40, "d" * 40, release, True)
    db = sqlite3.connect(tmp_path / "live.db")
    db.execute("CREATE TABLE publish_settings(active_attempt_id INTEGER)")
    db.close()

    def journal():
        return ReleaseJournal(tmp_path / "private/bindings.json", initial, tmp_path / "releases")

    seed = journal()
    seed.begin(current, release.name)
    seed.confirm(release.name)
    (tmp_path / "release-source.txt").write_text(initial.commit)
    settings = tmp_path / "windows-release.json"
    enabled = ["backend", "data", "comfy", "generation", "mcp", "discord", "delivery"]
    settings.write_text(json.dumps({
        "schema_version": 1, "incumbent_commit": initial.commit, "incumbent_tree": initial.tree,
        "root": str(tmp_path), "git": str(tmp_path / "git.exe"),
        "unified": {"legacy_isolated": True, "enabled": enabled},
    }))
    rig = SimpleNamespace(
        bad={"discord"}, stale=set(), busy=False, evidence={}, on_admission=lambda action: None,
        database=tmp_path / "live.db", missing_ack=set(),
        current=lambda: json.loads((tmp_path / "status/active.json").read_text()),
        live=lambda: json.loads((tmp_path / "status/unified.json").read_text()),
    )

    def probe(store, binding, config, state):
        return [
            {"id": key, "status": "failed" if key in rig.bad else "passed",
             "observed": rig.evidence.get(key, binding.commit), "reason": "", "hint": "",
             "checked_at": time.time() - (3600 if key in rig.stale else 0), "source": "local"}
            for key in enabled
        ]

    def drain(*args):
        if rig.busy:
            raise ReleaseError("direct_effect_in_progress")

    monkeypatch.setitem(sys.modules, "release_bundle", SimpleNamespace(
        probe=probe, drain=drain, serve=lambda *args: None,
        prepare=lambda *args: {"backend_python": sys.executable},
    ))

    def readiness(port, path):
        state = rig.live()
        admitted = set(state["opened"]) if state["stage"] in {"open", "partial"} else set()
        return {"admitted": sorted(admitted - rig.missing_ack), "loaded_epoch": state["epoch"],
                "loaded_commit": state["commit"]}

    def restart():
        mon = rig.monitor = ReleaseMonitor(settings, lambda **kwargs: None)
        mon.journal = journal()
        mon.deployed = {"port": 8001}
        mon.hooks = SimpleNamespace(
            listeners=lambda port: [("127.0.0.1", 99)] if mon.child else [],
            get_json=readiness,
        )
        monkeypatch.setattr(mon, "_installation_verified", lambda: True)
        monkeypatch.setattr(mon, "_start", lambda binding, *, held: Child(held, rig.on_admission))
        monkeypatch.setattr(mon, "_persisted_idle", lambda: tmp_path / "live.db")
        monkeypatch.setattr(mon, "_comfy_idle", lambda: None)
        monkeypatch.setattr(mon, "_trial", lambda *a, **kw: tmp_path / "before.db")
        monkeypatch.setattr(mon.store, "verify_checkout", lambda *args: None)
        monkeypatch.setattr(mon.store, "_git", lambda *args, **kwargs: b"")

        def stage(request):
            checkout = mon.store.releases / request.request_id
            checkout.mkdir()
            return checkout

        monkeypatch.setattr(mon.store, "stage", stage)
        monkeypatch.setattr("release_unified.carry_forward", lambda *args: None)
        monkeypatch.setattr("release_unified.database_path", lambda *args: tmp_path / "live.db")
        mon.unified.boot()

    def submit(**fields):
        mon = rig.monitor
        doc = dict(schema_version=1, request_id=uid(), expected=mon.journal.confirmed.commit,
                   approval_ref="owner reviewed", **fields)
        (tmp_path / "inbox" / (doc["request_id"] + ".json")).write_text(json.dumps(doc))
        request = mon.store.claim_next(doc["expected"])
        assert request is not None
        try:
            mon._handle(request)
        except ReleaseError as error:
            mon._record_result(request, "failed", code=error.code)
            raise
        return request.request_id

    def decide(action, capabilities=(), **override):
        state = rig.current()["decision"]
        decision = dict(action=action, activation_id=state["request_id"], epoch=state["epoch"],
                        stage=state["stage"], challenge=state["challenge"], capabilities=list(capabilities))
        return submit(action="decision", commit=state["commit"], decision={**decision, **override})

    rig.restart = restart
    rig.decide = decide
    rig.stage = lambda: submit(action="release", commit="e" * 40, tree="f" * 40, export_id=uid())
    restart()
    return rig


def open_generation(service):
    service.decide("check")
    service.decide("select", ["mcp", "generation"])
    service.decide("open")
    service.decide("ack")


def test_owner_controls_are_one_use_and_bound_to_the_observed_step(service):
    old = service.live()
    with pytest.raises(ReleaseError, match="stale"):
        service.decide("check", epoch=uid())
    assert old == service.live()
    service.decide("check")
    with pytest.raises(ReleaseError, match="stale"):
        service.decide("select", ["mcp"], challenge=old["challenge"])
    assert service.live()["stage"] == "checked"
    assert not service.live()["opened"]


def test_partial_open_reboot_and_later_expansion_require_evidence_and_consent(service):
    open_generation(service)
    expected = sorted(["mcp", "generation", "backend", "data", "comfy"])
    assert service.live()["stage"] == "partial"
    assert service.live()["opened"] == expected
    service.bad.clear()
    service.restart()
    service.decide("recheck", ["discord"])
    assert service.live()["opened"] == expected
    service.decide("select", ["mcp", "generation", "delivery"])
    assert service.live()["opened"] == expected
    service.decide("open")
    assert service.live()["stage"] == "open"
    service.bad.add("discord")
    service.restart()
    assert service.live()["opened"] == expected


def test_staged_incumbent_drains_before_load_and_pending_restart_stays_held(service):
    open_generation(service)
    current = service.live()
    service.stage()
    assert service.live()["opened"] == current["opened"]
    service.restart()
    assert service.live()["opened"] == current["opened"]
    assert service.current()["decision"]["stage"] == "staged"
    service.busy = True
    with pytest.raises(ReleaseError, match="direct_effect"):
        service.decide("drain")
    assert service.live()["epoch"] == current["epoch"]
    assert service.live()["stage"] == "draining"
    assert service.live()["opened"] == []
    service.restart()
    assert service.monitor.child.held
    service.busy = False
    service.decide("recheck")
    service.decide("load")
    candidate = service.live()
    assert candidate["commit"] == "e" * 40
    assert candidate["stage"] == "loaded"
    service.restart()
    assert service.live()["commit"] == candidate["commit"]
    assert service.live()["opened"] == []
    assert service.monitor.child.held
    recipe = Path("prompt_library/recipes/current.json")
    (service.monitor.journal.confirmed.checkout / recipe).write_bytes(b"live edit")
    service.decide("rollback")
    service.decide("load")
    assert service.live()["commit"] == current["commit"]
    assert service.live()["epoch"] != current["epoch"]
    assert not service.live()["opened"]
    assert (service.monitor.journal.confirmed.checkout / recipe).read_bytes() == b"live edit"


def test_same_release_repair_fences_old_clients_without_resubmitting_git(service):
    open_generation(service)
    old = service.live()
    service.decide("repair")
    service.decide("load")
    assert service.live()["commit"] == old["commit"]
    assert service.live()["epoch"] != old["epoch"]
    assert not service.live()["opened"]


def test_dependency_failure_and_expired_evidence_block_selection_and_open(service):
    service.decide("check")
    with pytest.raises(ReleaseError):
        service.decide("select", ["delivery"])
    service.decide("select", ["mcp", "generation"])
    service.stale.add("comfy")
    with pytest.raises(ReleaseError):
        service.decide("open")
    assert not service.live()["opened"]
    assert service.monitor.child.held


def test_interruption_before_open_acknowledgement_never_authorizes_on_boot(service):
    service.decide("check")
    service.decide("select", ["mcp", "generation"])

    def crash(action):
        assert action == "open"
        assert not service.live()["opened"]
        raise SystemExit

    service.monitor.child.on_admission = crash
    with pytest.raises(SystemExit):
        service.decide("open")
    service.restart()
    assert service.monitor.child.held
    assert service.live()["opened"] == []


def test_only_capabilities_acknowledged_while_opening_can_resume(service):
    service.bad.clear()
    service.decide("check")
    service.decide("select", ["mcp", "generation", "delivery"])
    service.monitor.child.on_admission = lambda action: service.bad.add("discord")
    service.decide("open")
    assert "delivery" not in service.live()["opened"]
    assert "generation" in service.live()["opened"]
    service.bad.clear()
    service.restart()
    assert "delivery" not in service.live()["opened"]
    assert "generation" in service.live()["opened"]


def test_selection_does_not_revoke_an_open_subset_until_owner_confirmation(service):
    open_generation(service)
    previous = service.live()
    service.decide("select", ["mcp"])
    assert service.current()["decision"]["selected"] == ["backend", "data", "mcp"]
    assert service.live()["stage"] == "partial"
    assert service.live()["selected"] == service.live()["opened"] == previous["opened"]
    service.decide("recheck")
    service.restart()
    assert service.live()["opened"] == previous["opened"]


def test_durable_attempt_blocks_switch_even_when_the_child_is_gone(service):
    open_generation(service)
    service.stage()
    service.monitor.child = None
    db = sqlite3.connect(service.database)
    db.execute("INSERT INTO publish_settings VALUES (17)")
    db.commit()
    db.close()
    with pytest.raises(ReleaseError, match="publication"):
        service.decide("drain")
    assert service.live()["stage"] == "draining"
    assert service.live()["opened"] == []


def test_mismatched_observation_incapable_of_joining_the_authorized_subset(service):
    service.evidence["mcp"] = "a" * 40
    service.decide("check")
    with pytest.raises(ReleaseError):
        service.decide("select", ["mcp", "generation"])
    assert not service.live()["opened"]


def test_crash_after_durable_decision_recovers_receipt_without_replaying_action(service, monkeypatch):
    monkeypatch.setattr(service.monitor, "_record_result", lambda *args: None)
    request_id = service.decide("check")
    service.restart()
    mon = service.monitor
    mon.store.recover_claims(mon.journal.confirmed.commit)
    assert mon.store._read_claim(request_id)["result"]["state"] == "recorded"
    assert service.live()["stage"] == "checked"
    assert not service.live()["opened"]


def test_worker_which_did_not_start_must_not_join_on_restart(service, monkeypatch):
    import release_unified
    monkeypatch.setattr(release_unified, "_ACK_TIMEOUT", 0)
    service.missing_ack.add("generation")
    open_generation(service)
    assert "generation" not in service.live()["opened"]
    assert "mcp" in service.live()["opened"]
    service.missing_ack.clear()
    service.restart()
    assert "generation" not in service.live()["opened"]


def test_failed_candidate_waits_for_owner_and_independent_checks_still_run(service, monkeypatch):
    open_generation(service)
    service.stage()
    service.decide("drain")

    def failed_start(binding, *, held):
        raise ReleaseError("candidate_exited")

    monkeypatch.setattr(service.monitor, "_start", failed_start)
    with pytest.raises(ReleaseError, match="candidate_exited"):
        service.decide("load")
    assert service.live()["stage"] == "blocked"
    assert service.live()["commit"] == "e" * 40
    service.decide("check")
    checks = {row["id"]: row["status"] for row in service.live()["checks"]}
    assert checks["backend"] == "unverified"
    assert checks["mcp"] == "passed"
    assert "rollback" in service.current()["choices"]
    assert service.live()["opened"] == []
