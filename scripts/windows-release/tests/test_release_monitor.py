import importlib
import json
from pathlib import Path
from types import SimpleNamespace

import pytest


class ProbeStore:
    def __init__(self, root, git, *, process_job):
        self.staged = []
        self.receipts = []

    def stage(self, request):
        self.staged.append(request.commit)

    def receipt(self, request, state, active_commit, *, code=None):
        self.receipts.append((state, active_commit, code))


def monitor_for(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    launcher = importlib.import_module("release_monitor")
    monkeypatch.setattr(launcher, "ReleaseStore", ProbeStore)
    commit = "a" * 40
    tree = "b" * 40
    root = tmp_path / "state"
    (root / "private").mkdir(parents=True)
    (tmp_path / "release-source.txt").write_text(commit, encoding="ascii")
    options = tmp_path / "windows-release.json"
    options.write_text(json.dumps({
        "schema_version": 1,
        "root": str(root),
        "git": str(tmp_path / "git.exe"),
        "incumbent_commit": commit,
        "incumbent_tree": tree,
    }), encoding="utf-8")
    monitor = launcher.ReleaseMonitor(options, lambda **event: None)
    monitor.journal = SimpleNamespace(confirmed=SimpleNamespace(commit=commit, managed=False))
    return monitor


def test_installation_probe_stages_only_the_confirmed_incumbent(tmp_path, monkeypatch):
    monitor = monitor_for(tmp_path, monkeypatch)
    request = SimpleNamespace(action="probe", request_id="probe", commit=monitor.commit, tree=monitor.tree)

    monitor._handle(request)

    assert monitor.store.staged == [monitor.commit]
    assert monitor.store.receipts == [("installation_verified", monitor.commit, None)]
    assert json.loads(monitor.installation_record.read_text(encoding="utf-8")) == {
        "schema_version": 1,
        "request_id": "probe",
        "commit": monitor.commit,
        "tree": monitor.tree,
    }


def test_ordinary_release_does_not_bypass_the_legacy_gate(tmp_path, monkeypatch):
    monitor = monitor_for(tmp_path, monkeypatch)
    request = SimpleNamespace(action="release", commit="c" * 40)
    monitor.journal = SimpleNamespace(confirmed=SimpleNamespace(managed=False))
    monkeypatch.setattr(monitor, "_installation_verified", lambda: True)
    from release_store import ReleaseError

    with pytest.raises(ReleaseError, match="incumbent_admission_unavailable"):
        monitor._handle(request)

    assert monitor.store.staged == []
