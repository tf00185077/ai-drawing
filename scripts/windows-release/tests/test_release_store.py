import json
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import release_store  # noqa: E402
from release_store import ReleaseError, ReleaseStore  # noqa: E402


INCUMBENT = "a" * 40
TARGET = "b" * 40
TREE = "c" * 40


@pytest.fixture
def release_root(tmp_path):
    for name in ("inbox", "status", "private", "releases"):
        (tmp_path / name).mkdir()
    return tmp_path


def submit(root, **overrides):
    request_id = overrides.get("request_id", str(uuid4()))
    payload = {
        "schema_version": 1,
        "request_id": request_id,
        "action": "release",
        "expected": INCUMBENT,
        "commit": TARGET,
        "tree": TREE,
        "approval_ref": "codex:approval-1",
        "export_id": str(uuid4()),
        **overrides,
    }
    path = root / "inbox" / f"{request_id}.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return request_id


def public_result(root, request_id):
    return json.loads((root / "status" / f"{request_id}.json").read_text(encoding="utf-8"))


def test_stale_predecessor_refuses_release_before_staging(release_root):
    request_id = submit(release_root)
    other = "d" * 40
    store = ReleaseStore(release_root, release_root / "unused-git")

    assert store.claim_next(other) is None

    result = public_result(release_root, request_id)
    assert result["code"] == "stale_predecessor"
    assert result["active"] == other
    assert not any((release_root / "releases").iterdir())


def test_release_requires_chat_approval(release_root):
    request_id = submit(release_root, approval_ref=None)
    store = ReleaseStore(release_root, release_root / "unused-git")

    assert store.claim_next(INCUMBENT) is None
    assert public_result(release_root, request_id)["code"] == "invalid_request"


def test_publishing_migration_is_bound_to_the_claimed_release(release_root):
    from dataclasses import replace

    migration = "phase10-publishing-v1"
    store = ReleaseStore(release_root, release_root / "unused-git")
    for fields in ({"migration_id": "unknown"}, {"migration_id": migration, "action": "bootstrap",
                                                 "export_id": None}):
        request_id = submit(release_root, **fields)
        assert store.claim_next(INCUMBENT) is None
        assert public_result(release_root, request_id)["code"] == "invalid_request"

    request_id = submit(release_root, migration_id=migration)
    request = store.claim_next(INCUMBENT)
    assert request is not None
    assert public_result(release_root, request_id)["migration_id"] == migration
    with pytest.raises(ReleaseError, match="release_claim_mismatch"):
        store.stage(replace(request, migration_id=None))


def test_duplicate_cannot_stage_a_changed_release_after_interruption(release_root):
    request_id = submit(release_root)
    git = release_root / "unused-git"
    assert ReleaseStore(release_root, git).claim_next(INCUMBENT).commit == TARGET
    submit(release_root, request_id=request_id, commit="d" * 40)

    recovered = ReleaseStore(release_root, git)
    recovered.recover_claims(INCUMBENT)

    assert recovered.claim_next(INCUMBENT) is None
    result = public_result(release_root, request_id)
    assert result["attempted"] == TARGET
    assert result["code"] == "interrupted"


def test_boot_recovers_success_receipt_after_binding_confirmed(release_root):
    request_id = submit(release_root)
    git = release_root / "unused-git"
    assert ReleaseStore(release_root, git).claim_next(INCUMBENT).commit == TARGET

    recovered = ReleaseStore(release_root, git)
    recovered.recover_claims(TARGET, confirmed_request_id=request_id)

    result = public_result(release_root, request_id)
    assert result["state"] == "active"
    assert result["active"] == TARGET


def test_public_sharing_violation_does_not_strand_terminal_result(release_root, monkeypatch):
    request_id = submit(release_root)
    store = ReleaseStore(release_root, release_root / "unused-git")
    request = store.claim_next(INCUMBENT)
    real_atomic_json = release_store.atomic_json

    def deny_public_replacement(path, payload):
        if path.parent == release_root / "status":
            raise PermissionError("public result is open in another process")
        real_atomic_json(path, payload)

    with monkeypatch.context() as patch:
        patch.setattr(release_store, "atomic_json", deny_public_replacement)
        store.receipt(request, "failed", INCUMBENT, code="git_fetch_failed")
        assert public_result(release_root, request_id)["state"] == "claimed"

    assert store.claim_next(INCUMBENT) is None
    assert public_result(release_root, request_id)["code"] == "git_fetch_failed"


@pytest.fixture
def candidate(release_root):
    git = shutil.which("git")
    if git is None:
        pytest.skip("Git is required to exercise local object verification")
    author = release_root / "author"
    author.mkdir()

    def run(directory, *arguments):
        return subprocess.run(
            [git, "-c", "user.name=Test", "-c", "user.email=test@example.com",
             *arguments], cwd=directory, check=True, capture_output=True, text=True
        ).stdout.strip()

    run(release_root, "init", "--bare", "source.git")
    run(author, "init")
    (author / "backend.py").write_text("pass\n", encoding="utf-8")
    definitions = author / "scripts" / "windows-release" / "migrations"
    definitions.mkdir(parents=True)
    (definitions / "feature-v2.json").write_bytes(b"approved")
    run(author, "add", "backend.py", "scripts")
    run(author, "commit", "-m", "Candidate")
    commit = run(author, "rev-parse", "HEAD")
    run(author, "push", str(release_root / "source.git"), f"HEAD:refs/releases/{commit}")
    return ReleaseStore(release_root, Path(git)), commit, run(author, "rev-parse", "HEAD^{tree}")


def test_stage_refuses_correct_commit_with_a_different_tree(release_root, candidate):
    store, commit, _ = candidate
    request_id = submit(release_root, commit=commit)
    request = store.claim_next(INCUMBENT)

    with pytest.raises(ReleaseError) as caught:
        store.stage(request)

    assert caught.value.code == "tree_mismatch"
    assert not (release_root / "releases" / request_id / "backend.py").exists()


def test_release_definition_comes_from_the_claimed_tree_even_if_a_local_copy_changes(release_root, candidate):
    store, commit, tree = candidate
    submit(release_root, commit=commit, tree=tree, migration_id="feature-v2")
    request = store.claim_next(INCUMBENT)
    checkout = store.stage(request)
    (checkout / "scripts/windows-release/migrations/feature-v2.json").write_bytes(b"changed")
    assert store.migration_blob(checkout, request) == b"approved"
