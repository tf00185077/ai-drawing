import importlib
import json
from pathlib import Path

import pytest


REQUEST = "1df40030-e51f-4bdf-b0fa-e077cd279994"
OTHER_REQUEST = "8171f12f-4dcc-403e-b972-7a791e14883f"


@pytest.fixture
def journal_setup(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1]))
    module = importlib.import_module("release_journal")
    root = tmp_path.resolve()
    legacy = root / "production-checkout"
    releases = root / "releases"
    staged = releases / REQUEST
    legacy.mkdir()
    staged.mkdir(parents=True)
    initial = module.Binding("a" * 40, "b" * 40, legacy, False)
    candidate = module.Binding("c" * 40, "d" * 40, staged, True)
    return module, root / "boot.json", releases, initial, candidate


def test_boot_recovers_confirmed_binding_if_pending_checkout_disappears(journal_setup):
    module, path, releases, initial, candidate = journal_setup
    journal = module.ReleaseJournal(path, initial, releases)
    journal.begin(candidate, REQUEST)
    candidate.checkout.rmdir()

    restarted = module.ReleaseJournal(path, initial, releases)
    assert restarted.boot_recover() == REQUEST
    assert restarted.confirmed == initial
    assert restarted.pending is None

    again = module.ReleaseJournal(path, initial, releases)
    assert again.boot_recover() is None
    assert again.confirmed == initial


def test_confirmed_request_remains_visible_after_restart(journal_setup):
    module, path, releases, initial, candidate = journal_setup
    journal = module.ReleaseJournal(path, initial, releases)
    journal.begin(candidate, REQUEST)
    journal.confirm(REQUEST)

    restarted = module.ReleaseJournal(path, initial, releases)
    assert restarted.boot_recover() is None
    assert restarted.confirmed == candidate
    assert restarted.confirmed_request_id == REQUEST
    assert restarted.request_id is None


def test_stale_confirmation_preserves_current_pending_transition(journal_setup):
    module, path, releases, initial, candidate = journal_setup
    journal = module.ReleaseJournal(path, initial, releases)
    journal.begin(candidate, REQUEST)

    with pytest.raises(module.ReleaseError) as caught:
        journal.confirm(OTHER_REQUEST)
    assert caught.value.code == "stale_release_request"
    assert journal.confirmed == initial
    assert journal.pending == candidate
    assert module.ReleaseJournal(path, initial, releases).request_id == REQUEST


def test_restore_requires_the_attempted_revision_to_be_confirmed(journal_setup):
    module, path, releases, initial, candidate = journal_setup
    journal = module.ReleaseJournal(path, initial, releases)
    journal.begin(candidate, REQUEST)
    journal.confirm(REQUEST)

    with pytest.raises(module.ReleaseError) as caught:
        journal.restore(initial, "e" * 40)
    assert caught.value.code == "stale_release_request"
    assert module.ReleaseJournal(path, initial, releases).confirmed == candidate

    journal.restore(initial, candidate.commit)
    assert module.ReleaseJournal(path, initial, releases).confirmed == initial


def test_invalid_existing_journal_cannot_fall_back_to_the_legacy_binding(journal_setup):
    module, path, releases, initial, candidate = journal_setup
    journal = module.ReleaseJournal(path, initial, releases)
    journal.begin(candidate, REQUEST)
    journal.confirm(REQUEST)
    document = json.loads(path.read_text(encoding="utf-8"))
    document["confirmed"]["checkout"] = str(initial.checkout)
    path.write_text(json.dumps(document), encoding="utf-8")

    with pytest.raises(module.ReleaseError) as caught:
        module.ReleaseJournal(path, initial, releases)
    assert caught.value.code == "invalid_release_journal"
