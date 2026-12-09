"""Snapshot fenced Workbench writes and merge them in a protected candidate."""
from __future__ import annotations

import base64
import json
import os
import stat
import tempfile
import unicodedata
from pathlib import Path

from release_store import (
    _OBJECT,
    _RESERVED,
    _is_reparse,
    _matches,
    _open_request,
    _request_id,
    _require_directory,
    _validate_checkout_paths,
    ReleaseError,
    ReleaseStore,
    atomic_json,
)


_RECIPES = "prompt_library/recipes"
_WORKFLOWS = "backend/workflows"
_LIVE_SCOPES = (_RECIPES, _WORKFLOWS)


def _check_paths(paths, scopes: tuple[str, ...]) -> None:
    seen = set()
    for relative in paths:
        directory, _, filename = relative.rpartition("/")
        normalized = unicodedata.normalize("NFC", filename).casefold()
        key = (directory, normalized)
        # Both current writers use flat JSON files, including workflow sidecars.
        if (
            directory not in scopes or not normalized.endswith(".json") or key in seen
            or normalized == ".json" or _RESERVED.fullmatch(normalized.split(".", 1)[0].rstrip())
            or any(ord(char) < 32 or char in '<>:"\\|?*' for char in filename)
        ):
            raise ReleaseError("unsafe_handoff_path")
        seen.add(key)


def _directory(checkout: Path, scope: str, *, create: bool = False) -> Path | None:
    current = checkout
    for component in scope.split("/"):
        current = current / component
        if not os.path.lexists(current):
            if not create:
                return None
            current.mkdir()
        _require_directory(current)
    return current


def _read_file(path: Path) -> bytes:
    with os.fdopen(_open_request(path), "rb") as stream:
        status = os.fstat(stream.fileno())
        if not stat.S_ISREG(status.st_mode) or _is_reparse(status) or status.st_nlink != 1:
            raise ReleaseError("unsafe_handoff_path")
        return stream.read()


def _working_files(checkout: Path, scopes: tuple[str, ...]) -> dict[str, bytes]:
    _require_directory(checkout)
    files = {}
    for scope in scopes:
        directory = _directory(checkout, scope)
        if directory is None:
            continue
        for path in directory.iterdir():
            if path.suffix.casefold() == ".json":
                files[f"{scope}/{path.name}"] = _read_file(path)
    _check_paths(files, scopes)
    return files


def _committed_files(store: ReleaseStore, checkout: Path, commit: str,
                     scopes: tuple[str, ...]) -> dict[str, bytes]:
    _require_directory(checkout)
    _require_directory(checkout / ".git")
    if not _matches(_OBJECT, commit):
        raise ReleaseError("handoff_predecessor_mismatch")
    head = store._git(checkout, "rev-parse", "--verify", "HEAD").strip()
    if head != commit.encode("ascii"):
        raise ReleaseError("handoff_predecessor_mismatch")
    entries = store._git(checkout, "ls-tree", "-r", "-z", "--full-tree", commit, "--", *scopes)
    _validate_checkout_paths(entries)
    files = {}
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        header, name = entry.split(b"\t", 1)
        mode, object_type, object_id = header.decode("ascii").split()
        relative = name.decode("utf-8")
        if not relative.casefold().endswith(".json"):
            continue
        if object_type != "blob" or mode not in {"100644", "100755"} or not _matches(_OBJECT, object_id):
            raise ReleaseError("unsafe_handoff_path")
        _check_paths((relative,), scopes)
        files[relative] = store._git(checkout, "cat-file", "blob", object_id)
    _check_paths(files, scopes)
    return files


def _write_file(path: Path, data: bytes) -> None:
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".handoff-", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
        if os.path.lexists(path):
            previous = path.lstat()
            if not stat.S_ISREG(previous.st_mode) or _is_reparse(previous) or previous.st_nlink != 1:
                raise ReleaseError("unsafe_handoff_path")
            if os.name != "nt":
                temporary.chmod(stat.S_IMODE(previous.st_mode))
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _apply(checkout: Path, current: dict[str, bytes], result: dict[str, bytes],
           scopes: tuple[str, ...]) -> None:
    _check_paths(result, scopes)
    # Deletes precede additions so an approved case-only rename works on NTFS.
    for relative in sorted(current.keys() - result.keys()):
        path = checkout / relative
        status = path.lstat()
        if not stat.S_ISREG(status.st_mode) or _is_reparse(status) or status.st_nlink != 1:
            raise ReleaseError("unsafe_handoff_path")
        path.unlink()
    for relative, data in sorted(result.items()):
        if current.get(relative) != data:
            directory, _, filename = relative.rpartition("/")
            parent = _directory(checkout, directory, create=True)
            assert parent is not None
            _write_file(parent / filename, data)


def _git_patch(store: ReleaseStore, baseline: dict[str, bytes], current: dict[str, bytes]) -> bytes:
    if baseline == current:
        return b""
    # Populate and stage a separate repository. Neither the incumbent index nor
    # its object store participates in generating the Workbench patch.
    with tempfile.TemporaryDirectory(dir=store.private, prefix="recipe-patch-") as scratch:
        repo = Path(scratch)
        store._git(repo, "init", "--quiet", "--object-format=sha1", "--template=")
        _directory(repo, _RECIPES, create=True)
        if baseline:
            _apply(repo, {}, baseline, (_RECIPES,))
            store._git(repo, "add", "--all", "--force", "--", _RECIPES)
        tree = store._git(repo, "write-tree").strip().decode("ascii")
        _apply(repo, baseline, current, (_RECIPES,))
        store._git(repo, "add", "--all", "--force", "--", _RECIPES)
        return store._git(
            repo, "diff", "--cached", "--binary", "--full-index", "--no-renames",
            "--no-color", "--no-ext-diff", "--no-textconv", "--src-prefix=a/", "--dst-prefix=b/",
            tree, "--", _RECIPES,
        )


def _snapshot_path(store: ReleaseStore, request_id: str) -> Path:
    normalized = _request_id(request_id)
    if normalized is None or normalized != request_id:
        raise ReleaseError("invalid_recipe_export")
    return store.private / f"recipe-export-{request_id}.json"


def _read_snapshot(store: ReleaseStore, request_id: str, checkout: Path,
                   commit: str) -> tuple[dict[str, bytes], bytes]:
    try:
        data = json.loads(_read_file(_snapshot_path(store, request_id)))
        if type(data["schema_version"]) is not int or data["schema_version"] != 1 or data["request_id"] != request_id:
            raise ValueError("invalid recipe export record")
        if data["commit"] != commit or Path(data["checkout"]) != checkout:
            raise ReleaseError("recipe_export_predecessor_mismatch")
        recipes = {path: base64.b64decode(value, validate=True) for path, value in data["recipes"].items()}
        _check_paths(recipes, (_RECIPES,))
        return recipes, base64.b64decode(data["patch"], validate=True)
    except FileNotFoundError:
        raise ReleaseError("recipe_export_missing") from None
    except (OSError, ValueError, KeyError, TypeError, AttributeError, RecursionError):
        raise ReleaseError("invalid_recipe_export") from None


def _release_checkout(store: ReleaseStore, checkout: Path) -> bool:
    return checkout.parent == store.releases and _request_id(checkout.name) == checkout.name


def export_recipes(store: ReleaseStore, request_id: str, checkout: Path, commit: str) -> None:
    """Publish a worktree recipe patch and retain the exact snapshot for activation."""
    destination = _snapshot_path(store, request_id)
    patch_path = store.status / f"{request_id}.patch"
    if not _release_checkout(store, checkout):
        raise ReleaseError("recipe_export_unmanaged_incumbent")
    try:
        if os.path.lexists(destination):
            _, patch = _read_snapshot(store, request_id, checkout, commit)
            if not os.path.lexists(patch_path) or _read_file(patch_path) != patch:
                _write_file(patch_path, patch)
            return
        baseline = _committed_files(store, checkout, commit, (_RECIPES,))
        recipes = _working_files(checkout, (_RECIPES,))
        patch = _git_patch(store, baseline, recipes)
        _write_file(patch_path, patch)
        atomic_json(destination, {
            "schema_version": 1,
            "request_id": request_id,
            "commit": commit,
            "checkout": str(checkout),
            "recipes": {path: base64.b64encode(data).decode("ascii") for path, data in recipes.items()},
            "patch": base64.b64encode(patch).decode("ascii"),
        })
    except OSError:
        raise ReleaseError("recipe_export_failed") from None


def _probe_checkout(store: ReleaseStore, commit: str) -> Path:
    # The legacy worktree stays operator-owned. Use the service-verified probe
    # for its committed bytes and avoid invoking Git in the legacy directory.
    try:
        record = json.loads(_read_file(store.private / "installation.json"))
        request_id = _request_id(record["request_id"])
        if (type(record["schema_version"]) is not int or record["schema_version"] != 1 or record["commit"] != commit
                or not _matches(_OBJECT, record["tree"]) or request_id is None):
            raise ValueError("probe does not match incumbent")
        checkout = store.releases / request_id
        _require_directory(checkout)
        tree = store._git(checkout, "rev-parse", "--verify", "HEAD^{tree}").strip()
        if tree != record["tree"].encode("ascii"):
            raise ValueError("probe tree changed")
        return checkout
    except (OSError, ValueError, KeyError, TypeError, ReleaseError, RecursionError):
        raise ReleaseError("legacy_handoff_unverified") from None


def _merge(base: dict[str, bytes], live: dict[str, bytes], incoming: dict[str, bytes]) -> dict[str, bytes]:
    result = {}
    for path in sorted(base.keys() | live.keys() | incoming.keys()):
        previous, saved, approved = base.get(path), live.get(path), incoming.get(path)
        comparisons = (previous, saved, approved)
        if path.startswith("backend/workflows/"):
            # The legacy Windows checkout can have CRLF while its Git blobs use LF.
            comparisons = tuple(value.replace(b"\r\n", b"\n") if value is not None else None
                                for value in comparisons)
        old_content, live_content, approved_content = comparisons
        if live_content == old_content or live_content == approved_content:
            chosen = approved
        elif approved_content == old_content:
            chosen = saved
        else:
            raise ReleaseError("handoff_conflict")
        if chosen is not None:
            result[path] = chosen
    return result


def carry_forward(store: ReleaseStore, export_id: str | None, incumbent_checkout: Path,
                  incumbent_commit: str, candidate_checkout: Path) -> None:
    """Apply only disjoint live edits before the staged candidate starts."""
    if (not incumbent_checkout.is_absolute() or not _release_checkout(store, candidate_checkout)
            or incumbent_checkout == candidate_checkout):
        raise ReleaseError("unsafe_handoff_candidate")
    try:
        if _release_checkout(store, incumbent_checkout):
            baseline_checkout = incumbent_checkout
        elif export_id is None:
            baseline_checkout = _probe_checkout(store, incumbent_commit)
            if baseline_checkout == candidate_checkout:
                raise ReleaseError("unsafe_handoff_candidate")
        else:
            raise ReleaseError("recipe_export_unmanaged_incumbent")
        committed = _committed_files(store, baseline_checkout, incumbent_commit, _LIVE_SCOPES)
        incoming = _working_files(candidate_checkout, _LIVE_SCOPES)
        base = committed
        if export_id is not None:
            base, _ = _read_snapshot(store, export_id, incumbent_checkout, incumbent_commit)
            for path in base.keys() | {name for name in committed if name.startswith("prompt_library/recipes/")}:
                if base.get(path) != committed.get(path) and incoming.get(path) == committed.get(path):
                    raise ReleaseError("recipe_export_missing_from_release")
            base.update({name: contents for name, contents in committed.items()
                         if name.startswith("backend/workflows/")})
        live = _working_files(incumbent_checkout, _LIVE_SCOPES)
        merged = _merge(base, live, incoming)
        _apply(candidate_checkout, incoming, merged, _LIVE_SCOPES)
    except OSError:
        raise ReleaseError("handoff_io_failed") from None
