import json
import shutil
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from release_handoff import carry_forward, export_recipes  # noqa: E402
from release_store import ReleaseError, ReleaseStore  # noqa: E402


RECIPE = "prompt_library/recipes/recipe.json"
ADDED_RECIPE = "prompt_library/recipes/workbench.json"
DELETED_RECIPE = "prompt_library/recipes/archived.json"
WORKFLOW = "backend/workflows/generated.meta.json"


@pytest.fixture
def release_history(tmp_path):
    git = shutil.which("git")
    if git is None:
        pytest.skip("Git is required to exercise the recipe handoff")
    for name in ("inbox", "status", "private", "releases"):
        (tmp_path / name).mkdir()
    store = ReleaseStore(tmp_path, Path(git))
    incumbent = store.releases / str(uuid4())
    incumbent.mkdir()

    def run(directory, *arguments):
        return subprocess.run(
            [git, "-c", "core.autocrlf=false", "-c", "user.name=Test", "-c", "user.email=test@example.com", *arguments],
            cwd=directory, check=True, capture_output=True,
        ).stdout.strip().decode("ascii")

    run(incumbent, "init")
    for path, data in (
        (RECIPE, b'{"prompt":"incumbent"}\n'),
        (DELETED_RECIPE, b'{"archived":true}\n'),
        (WORKFLOW, b'{"version":1}\n'),
    ):
        _write(incumbent, path, data)
    run(incumbent, "add", ".")
    run(incumbent, "commit", "-m", "Incumbent")
    commit = run(incumbent, "rev-parse", "HEAD")
    candidate = store.releases / str(uuid4())
    run(tmp_path, "clone", "--quiet", str(incumbent), str(candidate))
    return store, incumbent, commit, candidate, run


def _write(checkout, relative, data):
    path = checkout / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)


def test_export_applies_workbench_add_delete_without_touching_incumbent_index(release_history):
    store, incumbent, commit, author, run = release_history
    request_id = str(uuid4())
    _write(incumbent, RECIPE, b'{"prompt":"staged but not live"}\n')
    run(incumbent, "add", RECIPE)
    incumbent_index = (incumbent / ".git" / "index").read_bytes()
    _write(incumbent, RECIPE, b'{"prompt":"live"}\n')
    _write(incumbent, ADDED_RECIPE, b'{"prompt":"new"}\n')
    _write(incumbent, WORKFLOW, b'{"version":2}\n')
    (incumbent / DELETED_RECIPE).unlink()

    export_recipes(store, request_id, incumbent, commit)
    patch = store.status / f"{request_id}.patch"
    original_patch = patch.read_bytes()
    _write(incumbent, RECIPE, b'{"prompt":"later edit"}\n')
    export_recipes(store, request_id, incumbent, commit)
    run(author, "apply", str(patch))

    assert patch.read_bytes() == original_patch
    assert (incumbent / ".git" / "index").read_bytes() == incumbent_index
    assert (author / RECIPE).read_bytes() == b'{"prompt":"live"}\n'
    assert (author / ADDED_RECIPE).read_bytes() == b'{"prompt":"new"}\n'
    assert not (author / DELETED_RECIPE).exists()
    assert (author / WORKFLOW).read_bytes() == b'{"version":1}\n'


def test_carry_forward_keeps_live_and_incoming_changes_on_separate_paths(release_history):
    store, incumbent, commit, candidate, _ = release_history
    request_id = str(uuid4())
    _write(incumbent, RECIPE, b'{"prompt":"exported"}\n')
    export_recipes(store, request_id, incumbent, commit)
    _write(incumbent, RECIPE, b'{"prompt":"later edit"}\n')
    _write(incumbent, WORKFLOW, b'{"version":2}\n')
    (incumbent / DELETED_RECIPE).unlink()
    _write(candidate, RECIPE, b'{"prompt":"exported"}\n')
    _write(candidate, ADDED_RECIPE, b'{"prompt":"approved"}\n')

    carry_forward(store, request_id, incumbent, commit, candidate)

    assert (candidate / RECIPE).read_bytes() == b'{"prompt":"later edit"}\n'
    assert (candidate / ADDED_RECIPE).read_bytes() == b'{"prompt":"approved"}\n'
    assert (candidate / WORKFLOW).read_bytes() == b'{"version":2}\n'
    assert not (candidate / DELETED_RECIPE).exists()


def test_carry_forward_conflict_leaves_every_candidate_path_unchanged(release_history):
    store, incumbent, commit, candidate, _ = release_history
    request_id = str(uuid4())
    export_recipes(store, request_id, incumbent, commit)
    _write(incumbent, RECIPE, b'{"prompt":"later live edit"}\n')
    _write(incumbent, WORKFLOW, b'{"version":2}\n')
    _write(candidate, RECIPE, b'{"prompt":"different approved edit"}\n')

    with pytest.raises(ReleaseError, match="handoff_conflict"):
        carry_forward(store, request_id, incumbent, commit, candidate)

    assert (candidate / RECIPE).read_bytes() == b'{"prompt":"different approved edit"}\n'
    assert (candidate / WORKFLOW).read_bytes() == b'{"version":1}\n'


def test_bootstrap_uses_verified_probe_tree_for_legacy_working_files(release_history):
    store, probe_checkout, commit, candidate, run = release_history
    legacy_checkout = store.root / "legacy-incumbent"
    _write(legacy_checkout, RECIPE, b'{"prompt":"legacy live edit"}\n')
    _write(legacy_checkout, ADDED_RECIPE, b'{"prompt":"legacy untracked"}\n')
    _write(legacy_checkout, WORKFLOW, b'{"version":1}\n')
    (store.private / "installation.json").write_text(json.dumps({
        "schema_version": 1,
        "request_id": probe_checkout.name,
        "commit": commit,
        "tree": run(probe_checkout, "rev-parse", "HEAD^{tree}"),
    }), encoding="utf-8")

    carry_forward(store, None, legacy_checkout, commit, candidate)

    assert (candidate / RECIPE).read_bytes() == b'{"prompt":"legacy live edit"}\n'
    assert (candidate / ADDED_RECIPE).read_bytes() == b'{"prompt":"legacy untracked"}\n'
    assert not (candidate / DELETED_RECIPE).exists()


def test_workflow_checkout_line_endings_do_not_conflict_with_approved_edit(release_history):
    store, incumbent, commit, candidate, _ = release_history
    request_id = str(uuid4())
    export_recipes(store, request_id, incumbent, commit)
    _write(incumbent, WORKFLOW, b'{"version":1}\r\n')
    _write(candidate, WORKFLOW, b'{"version":2}\n')

    carry_forward(store, request_id, incumbent, commit, candidate)

    assert (candidate / WORKFLOW).read_bytes() == b'{"version":2}\n'


def test_candidate_omitting_exported_workbench_recipe_is_refused(release_history):
    store, incumbent, commit, candidate, _ = release_history
    request_id = str(uuid4())
    _write(incumbent, ADDED_RECIPE, b'{"prompt":"exported live recipe"}\n')
    export_recipes(store, request_id, incumbent, commit)

    with pytest.raises(ReleaseError, match="recipe_export_missing_from_release"):
        carry_forward(store, request_id, incumbent, commit, candidate)

    assert not (candidate / ADDED_RECIPE).exists()
    assert (incumbent / ADDED_RECIPE).read_bytes() == b'{"prompt":"exported live recipe"}\n'


def test_launch_allows_recipe_edits_but_refuses_unapproved_code(release_history):
    store, incumbent, commit, _, run = release_history
    tree = run(incumbent, "rev-parse", "HEAD^{tree}")
    _write(incumbent, RECIPE, b'{"prompt":"workbench edit"}\n')
    store.verify_checkout(incumbent, commit, tree)

    _write(incumbent, "backend/app/extra.py", b"pass\n")

    with pytest.raises(ReleaseError, match="release_checkout_code_changed"):
        store.verify_checkout(incumbent, commit, tree)
