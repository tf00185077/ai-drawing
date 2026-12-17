"""Owner decisions and recovery exercised through the protected release intake."""

import json
import sqlite3
import sys
import threading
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
    db.execute("CREATE TABLE lora_training_jobs(status TEXT)")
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
        "unified": {"enabled": enabled},
    }))
    rig = SimpleNamespace(
        bad={"discord"}, checked_at={}, busy=False, evidence={}, on_admission=lambda action: None,
        database=tmp_path / "live.db", missing_ack=set(), unprepared=set(), observed=[],
        current=lambda: json.loads((tmp_path / "status/active.json").read_text()),
        live=lambda: json.loads((tmp_path / "status/unified.json").read_text()),
    )

    def probe(store, binding, config, state):
        return [
            {"id": key, "status": "failed" if key in rig.bad else "passed",
             "observed": rig.evidence.get(key, binding.commit), "reason": "", "hint": "",
             "checked_at": rig.checked_at.get(key, time.time()), "source": "local"}
            for key in state["enabled"]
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
        rig.observed.append(state)
        admitted = set(state["opened"]) if state["stage"] in {"open", "partial"} else set()
        return {"admitted": sorted(admitted - rig.missing_ack),
                "prepared": sorted(set(state["selected"]) - rig.unprepared),
                "loaded_epoch": state["epoch"], "request_id": state["request_id"], "challenge": state["challenge"],
                "loaded_commit": state["commit"]}

    def restart(**changes):
        if changes:
            options = json.loads(settings.read_text())
            options["unified"].update(changes)
            settings.write_text(json.dumps(options))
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


def test_boot_applies_current_settings_without_granting_new_or_reenabled_capabilities(service):
    open_generation(service)
    previous = service.live()
    service.restart(mcp_client="registered")
    assert service.live()["opened"] == previous["opened"]
    service.stage()
    decision = service.current()["decision"]
    changed = ["backend", "data", "mcp", "generation", "automation"]
    service.restart(enabled=changed)
    assert service.current()["decision"]["stage"] == "staged"
    assert service.current()["decision"]["enabled"] == service.live()["enabled"] == sorted(changed)
    assert service.live()["opened"] == service.current()["authorized"] == ["backend", "data", "mcp"]
    assert [row["id"] for row in service.live()["checks"]] == sorted(changed)
    with pytest.raises(ReleaseError, match="stale_release_decision"):
        service.decide("drain", challenge=decision["challenge"])
    service.decide("cancel")
    with pytest.raises(ReleaseError, match="selection_unverified"):
        service.decide("select", ["generation"])
    service.restart(enabled=previous["enabled"])
    assert service.live()["opened"] == ["backend", "data", "mcp"]


def test_disabled_selection_on_reboot_stays_held_until_a_new_decision(service):
    service.decide("check")
    service.decide("select", ["mcp", "generation"])
    service.restart(enabled=["backend", "data", "mcp", "direct"])
    assert service.monitor.child.held
    assert not service.live()["opened"] and not service.live()["selected"]
    assert "open" not in service.current()["choices"]
    assert {row["id"] for row in service.live()["checks"]} == {"backend", "data", "mcp", "direct"}


def test_automation_requires_only_its_own_check_and_common_services(service):
    enabled = ["automation", "backend", "data"]
    service.restart(enabled=enabled)
    service.decide("check")
    service.decide("select", ["automation"])
    service.decide("open")
    assert service.live()["opened"] == enabled
    service.bad.add("patreon")
    service.restart(enabled=[*enabled, "patreon", "civitai"])
    assert service.live()["stage"] == "open"
    assert service.live()["opened"] == enabled
    assert next(row for row in service.live()["checks"] if row["id"] == "patreon")["status"] == "failed"
    service.bad.add("data")
    service.restart()
    assert not service.live()["opened"]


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


def test_dependency_failure_blocks_selection_and_open(service):
    service.decide("check")
    with pytest.raises(ReleaseError):
        service.decide("select", ["delivery"])
    service.decide("select", ["mcp", "generation"])
    service.bad.add("comfy")
    with pytest.raises(ReleaseError, match="release_proof_changed"):
        service.decide("open")
    assert not service.live()["opened"]
    assert service.monitor.child.held


def test_elapsed_time_does_not_invalidate_a_matching_observation(service):
    stamp = service.checked_at["mcp"] = time.time() - 86400
    open_generation(service)
    service.restart()
    service.decide("recheck", ["discord"])
    assert "mcp" in service.live()["opened"]
    row = next(row for row in service.live()["checks"] if row["id"] == "mcp")
    assert row["checked_at"] == stamp
    service.evidence["mcp"] = "a" * 40
    service.decide("recheck", ["discord"])
    assert "mcp" not in service.live()["opened"]
    assert "generation" in service.live()["opened"]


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


def test_expanding_the_open_subset_does_not_stop_an_existing_generation(service):
    open_generation(service)
    service.bad.clear()
    service.decide("select", ["generation", "mcp", "discord"])

    def observe_busy_worker(action):
        state = service.live()
        if state["stage"] not in ("partial", "open") or "generation" not in state["opened"]:
            # A worker still finishing a job cannot immediately restart.
            service.bad.add("generation")
        assert "discord" not in state["opened"]

    service.monitor.child.on_admission = observe_busy_worker
    service.decide("open")
    assert {"generation", "discord"} <= set(service.current()["authorized"])
    service.restart()
    assert "generation" in service.live()["opened"]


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


def test_dead_backend_cannot_hide_durable_training(service):
    open_generation(service)
    service.stage()
    service.monitor.child = None
    db = sqlite3.connect(service.database)
    db.execute("INSERT INTO lora_training_jobs VALUES ('running')")
    db.commit()
    db.close()
    with pytest.raises(ReleaseError, match="training"):
        service.decide("drain")
    assert service.live()["stage"] == "draining"


def test_failed_rollback_trial_never_edits_the_recovery_checkout(service, monkeypatch):
    open_generation(service)
    original = service.monitor.journal.confirmed
    recipe = Path("prompt_library/recipes/recipe.json")
    (original.checkout / recipe).parent.mkdir(parents=True)
    (original.checkout / recipe).write_bytes(b"previous")
    service.stage()
    service.decide("drain")
    service.decide("load")
    (service.monitor.journal.confirmed.checkout / recipe).write_bytes(b"new format")
    service.decide("rollback")

    def incompatible(binding, *args, **kwargs):
        assert (binding.checkout / recipe).read_bytes() == b"new format"
        raise ReleaseError("incompatible_reader")

    monkeypatch.setattr(service.monitor, "_trial", incompatible)
    with pytest.raises(ReleaseError, match="incompatible_reader"):
        service.decide("load")
    assert (original.checkout / recipe).read_bytes() == b"previous"
    assert service.current()["decision"]["commit"] == original.commit
    assert not service.live()["opened"]
    current = service.live()
    service.restart()
    assert "repair" in service.current()["choices"]
    service.decide("repair")
    assert service.current()["decision"]["commit"] == current["commit"]
    service.decide("load")
    assert service.live()["epoch"] != current["epoch"]
    assert not service.live()["opened"]
    open_generation(service)


def test_interrupted_registration_is_terminal_only_for_unified_registration_drain(tmp_path):
    from service_runtime import check_idle_database

    path = tmp_path / "recovered.db"
    db = sqlite3.connect(path)
    try:
        for table in ("download_jobs", "download_components", "generation_batches",
                      "generation_batch_members", "resource_registration_jobs"):
            db.execute(f"CREATE TABLE {table}(status TEXT)")
        db.execute("INSERT INTO resource_registration_jobs VALUES ('interrupted')")
        db.commit()
        with pytest.raises(RuntimeError):
            check_idle_database(path)
        check_idle_database(path, unified=True)
        db.execute("INSERT INTO download_components VALUES ('interrupted')")
        db.commit()
        with pytest.raises(RuntimeError, match="download_components"):
            check_idle_database(path, unified=True)
    finally:
        db.close()


def test_rebooted_drain_waits_for_gpu_idle_before_interrupted_job_settlement(service, monkeypatch):
    open_generation(service)
    service.stage()
    service.busy = True
    with pytest.raises(ReleaseError, match="direct_effect"):
        service.decide("drain")
    commands = []
    service.on_admission = commands.append
    service.restart()
    assert commands == []
    service.busy = False

    def busy_gpu():
        raise ReleaseError("active_work")

    monkeypatch.setattr(service.monitor, "_comfy_idle", busy_gpu)
    with pytest.raises(ReleaseError, match="active_work"):
        service.decide("recheck")
    assert commands == []
    monkeypatch.setattr(service.monitor, "_comfy_idle", lambda: None)
    service.decide("recheck")
    assert commands == ["close"]
    assert service.current()["decision"]["stage"] == "drained"


def test_rollback_keeps_its_target_if_interrupted_during_drain(service):
    open_generation(service)
    old = service.live()["commit"]
    service.stage()
    service.decide("drain")
    service.decide("load")
    service.busy = True
    with pytest.raises(ReleaseError, match="direct_effect"):
        service.decide("rollback")
    service.restart()
    service.busy = False
    service.decide("rollback")
    assert service.current()["decision"]["commit"] == old
    service.decide("load")
    assert service.live()["commit"] == old


def test_unrelated_failed_probe_revokes_admission_during_targeted_recheck(service):
    open_generation(service)
    service.bad.add("comfy")
    service.decide("recheck", ["discord"])
    assert "generation" not in service.live()["opened"]
    assert "mcp" in service.live()["opened"]


def test_unprepared_operation_never_receives_a_transient_permit(service, monkeypatch):
    monkeypatch.setattr("release_unified._ACK_TIMEOUT", 0)
    service.unprepared.add("generation")
    open_generation(service)
    assert any(row["stage"] == "opening" for row in service.observed)
    assert all("generation" not in row["opened"] for row in [*service.observed, service.live()])
    assert "mcp" in service.live()["opened"]


def test_outage_recovery_requires_fresh_preparation_and_respects_the_confirmed_ceiling(service, monkeypatch):
    monkeypatch.setattr("release_unified._ACK_TIMEOUT", 0)
    open_generation(service)
    service.bad.add("comfy")
    service.decide("recheck")
    assert "generation" not in service.live()["opened"]
    service.observed.clear()
    service.bad.clear()
    service.unprepared.add("generation")
    service.monitor.unified.next_probe = 0
    service.monitor.unified.tick()
    assert all("generation" not in row["opened"] for row in [*service.observed, service.live()])
    assert "mcp" in service.live()["opened"]
    service.unprepared.clear()
    service.monitor.unified.next_probe = 0
    service.monitor.unified.tick()
    assert "generation" in service.live()["opened"]
    assert "discord" not in service.live()["opened"]


def test_crash_after_preparation_never_boots_an_unacknowledged_grant(service):
    service.decide("check")
    service.decide("select", ["generation", "mcp"])
    original = service.monitor.hooks.get_json

    def interrupt_start(port, path):
        if service.live()["opened"]:
            journal = json.loads(service.monitor.journal.path.read_text())["unified"]
            assert journal["opening_grant"] == service.live()["opened"]
            assert not journal["authorized"]
            assert journal["live"]["stage"] == "opening"
            raise SystemExit
        return original(port, path)

    service.monitor.hooks.get_json = interrupt_start
    with pytest.raises(SystemExit):
        service.decide("open")
    service.restart()
    assert not service.live()["opened"]
    assert service.monitor.child.held


def test_final_reader_must_prove_compatibility_before_the_live_switch(service):
    open_generation(service)
    service.stage()
    service.decide("drain")
    trial = {"port": 8123, "env": {
        "AI_DRAWING_RELEASE_ID": service.current()["decision"]["commit"],
        "AI_DRAWING_RELEASE_EPOCH": uid(), "AI_DRAWING_RELEASE_TRIAL_DATABASE": "1",
    }}
    response = {"loaded_commit": trial["env"]["AI_DRAWING_RELEASE_ID"],
                "loaded_epoch": trial["env"]["AI_DRAWING_RELEASE_EPOCH"]}
    service.monitor.hooks.get_json = lambda *args: response
    with pytest.raises(ReleaseError, match="incompatible_release_reader"):
        service.monitor.unified.verify_child(trial)
    response["trial_compatible"] = True
    service.monitor.unified.verify_child(trial)


def test_failed_final_journal_write_withdraws_the_provisional_grant(service, monkeypatch):
    service.decide("check")
    service.decide("select", ["mcp", "generation"])
    journal = service.monitor.journal
    save = journal.save_activation

    def fail_completion(state, **options):
        if state["authorized"]:
            raise ReleaseError("release_journal_write_failed")
        save(state, **options)

    monkeypatch.setattr(journal, "save_activation", fail_completion)
    with pytest.raises(ReleaseError, match="journal_write_failed"):
        service.decide("open")
    assert not service.live()["opened"]
    service.restart()
    assert service.monitor.child.held


def test_incumbent_continues_probing_during_a_long_build_and_copied_trial(service, monkeypatch):
    open_generation(service)
    monitor = service.monitor
    release = monitor.unified
    incumbent = service.live()
    supervisor = threading.get_ident()
    clock = [time.time()]
    monkeypatch.setattr("release_unified.time", SimpleNamespace(
        time=lambda: clock[0], monotonic=lambda: clock[0], sleep=time.sleep, time_ns=time.time_ns,
    ))
    probe = release.bundle.probe
    phases = []
    published = threading.Condition()
    snapshots = []
    publish = release._publish

    def capture():
        assert threading.get_ident() == supervisor
        publish()
        with published:
            snapshots.append(service.live())
            published.notify_all()

    def observe(*args):
        assert threading.get_ident() == supervisor
        return [dict(row, checked_at=clock[0]) for row in probe(*args)]

    def slow_step(name):
        phases.append(name)
        # Advance past multiple supervisor polls in each operation.
        for _ in range(2):
            with published:
                clock[0] += 165
                assert published.wait_for(
                    lambda: snapshots and all(row["checked_at"] >= clock[0] for row in snapshots[-1]["checks"]),
                    timeout=4,
                ), "The active release did not refresh while staging"

    def build(*args):
        slow_step("build")
        return {"backend_python": sys.executable}

    def trial(*args, **kwargs):
        assert kwargs["baseline"] == service.database
        slow_step("trial")
        return service.database

    monkeypatch.setattr(release.bundle, "prepare", build)
    monkeypatch.setattr(release.bundle, "probe", observe)
    monkeypatch.setattr(release, "_publish", capture)
    monkeypatch.setattr(monitor, "_trial", trial)
    service.stage()
    assert phases == ["build", "trial"]
    assert all(row["opened"] == incumbent["opened"] and row["epoch"] == incumbent["epoch"] for row in snapshots)
    assert service.current()["decision"]["stage"] == "staged"
    assert service.live()["opened"] == incumbent["opened"]


def test_client_export_requires_fresh_verification_on_each_boot_even_when_held(service, monkeypatch):
    assert service.live()["bundle_verified"] is True
    bundle = service.monitor.unified.bundle
    prepare = bundle.prepare
    served = []

    def reject(*args):
        assert service.live()["bundle_verified"] is False
        raise ReleaseError("bundle_changed")

    monkeypatch.setattr(bundle, "serve", lambda *args: served.append(service.live()["bundle_verified"]))
    monkeypatch.setattr(bundle, "prepare", reject)
    service.restart()
    service.decide("check")
    assert not served
    assert service.live()["bundle_verified"] is False
    monkeypatch.setattr(bundle, "prepare", prepare)
    service.restart()
    assert served == [True]
    assert service.monitor.child.held and not service.live()["opened"]


def test_failed_load_cannot_serve_a_previously_pinned_export(service, monkeypatch):
    open_generation(service)
    service.decide("repair")
    bundle = service.monitor.unified.bundle

    def changed_build(*args):
        assert service.live()["bundle_verified"] is False
        return {"backend_python": "changed"}

    monkeypatch.setattr(bundle, "prepare", changed_build)
    with pytest.raises(ReleaseError, match="release_build_changed"):
        service.decide("load")
    assert service.live()["bundle_verified"] is False
    assert not service.live()["opened"]
