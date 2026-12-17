"""Protected Windows release intake and exact local Git staging."""

import contextlib
import ctypes
from dataclasses import asdict, dataclass
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import tempfile
import unicodedata


_ID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\Z")
_OBJECT = re.compile(r"[0-9a-f]{40}\Z")
_TOKEN = re.compile(r"[a-z][a-z0-9_-]{0,63}\Z")
_RESERVED = re.compile(r"(?:con|prn|aux|nul|(?:com|lpt)[1-9¹²³])\Z")
_FIELDS = frozenset({"schema_version", "request_id", "action", "expected", "commit", "tree",
                     "approval_ref", "export_id", "migration_id"})
_MIGRATION = re.compile(r"(?=.{1,64}\Z)[a-z][a-z0-9]*(?:-[a-z0-9]+)*-v[1-9][0-9]*\Z")
MAX_MIGRATION_BYTES = 64 * 1024
_ACTIONS = frozenset({"probe", "release", "bootstrap", "export-recipes", "decision"})
_DECISIONS = {"drain", "load", "check", "select", "recheck", "open", "ack", "repair", "rollback", "cancel"}
_IN_PROGRESS = frozenset({"claimed", "staging", "staged", "running", "draining", "validating", "pending"})


class ReleaseError(RuntimeError):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def _matches(pattern: re.Pattern, value: object) -> bool:
    return isinstance(value, str) and pattern.fullmatch(value) is not None


def _request_id(value: object) -> str | None:
    return value.lower() if isinstance(value, str) and _matches(_ID, value.lower()) else None


@dataclass(frozen=True)
class ReleaseRequest:
    request_id: str
    action: str
    expected: str
    commit: str | None = None
    tree: str | None = None
    approval_ref: str | None = None
    export_id: str | None = None
    migration_id: str | None = None
    decision: dict | None = None

    @classmethod
    def from_document(cls, data: object, request_id: str) -> "ReleaseRequest":
        if (not isinstance(data, dict) or data.keys() - _FIELDS - {"decision"} or
                type(data.get("schema_version")) is not int or data["schema_version"] != 1 or
                _request_id(data.get("request_id")) != request_id):
            raise ReleaseError("invalid_request")
        action = data.get("action")
        expected = data.get("expected")
        commit = data.get("commit")
        tree = data.get("tree")
        approval = data.get("approval_ref")
        export_id = data.get("export_id")
        migration = data.get("migration_id")
        if "migration_id" in data and (action != "release" or not _matches(_MIGRATION, migration)):
            raise ReleaseError("invalid_request")
        if not isinstance(action, str) or action not in _ACTIONS or not _matches(_OBJECT, expected):
            raise ReleaseError("invalid_request")
        if action == "decision":
            step = data.get("decision")
            if (not _matches(_OBJECT, commit) or tree is not None or export_id is not None or
                    not isinstance(approval, str) or not 1 <= len(approval) <= 256 or
                    approval != approval.strip() or not approval.isprintable() or
                    not isinstance(step, dict) or step.keys() != {
                        "action", "activation_id", "epoch", "stage", "challenge", "capabilities"
                    } or not all(_matches(_ID, step[key]) for key in ("activation_id", "epoch", "challenge")) or
                    not _matches(_TOKEN, step["stage"]) or not _matches(_TOKEN, step["action"]) or
                    step["action"] not in _DECISIONS):
                raise ReleaseError("invalid_decision")
            choices = step["capabilities"]
            if (not isinstance(choices, list) or not all(_matches(_TOKEN, item) for item in choices)
                    or len(set(choices)) != len(choices) or (step["action"] == "select" and not choices)
                    or (step["action"] not in {"select", "recheck"} and choices)):
                raise ReleaseError("invalid_selection")
            return cls(request_id, action, expected, commit, approval_ref=approval, decision=step)
        if "decision" in data:
            raise ReleaseError("invalid_request")
        if action == "export-recipes":
            if any(value is not None for value in (commit, tree, approval, export_id)):
                raise ReleaseError("invalid_request")
        elif not _matches(_OBJECT, commit) or not _matches(_OBJECT, tree):
            raise ReleaseError("invalid_request")
        elif action == "probe":
            if commit != expected or approval is not None or export_id is not None:
                raise ReleaseError("invalid_request")
        else:
            if (commit == expected or not isinstance(approval, str) or not (1 <= len(approval) <= 256) or
                    approval != approval.strip() or not approval.isprintable()):
                raise ReleaseError("invalid_request")
            if action == "release" and _request_id(export_id) is None:
                raise ReleaseError("invalid_request")
            if action == "bootstrap" and export_id is not None:
                raise ReleaseError("invalid_request")
        return cls(request_id, action, expected, commit, tree, approval, _request_id(export_id), migration)

    def document(self) -> dict:
        document = {"schema_version": 1, **asdict(self)}
        if self.migration_id is None:
            del document["migration_id"]
        if self.decision is None:
            del document["decision"]
        return document


def _publish_json(path: Path, payload: dict, *, exclusive: bool = False) -> bool:
    """Publish flushed JSON in a protected directory on the same NTFS volume."""
    fd, name = tempfile.mkstemp(dir=path.parent, prefix=".release-", suffix=".tmp")
    temporary = Path(name)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(payload, stream, ensure_ascii=True, separators=(",", ":"))
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        if os.name == "nt":
            from ctypes import wintypes

            move = ctypes.WinDLL("kernel32", use_last_error=True).MoveFileExW
            move.argtypes = (wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
            move.restype = wintypes.BOOL
            write_through, replace_existing = 0x8, 0x1
            flags = write_through | (0 if exclusive else replace_existing)
            if not move(str(temporary), str(path), flags):
                error = ctypes.get_last_error()
                if exclusive and error in (80, 183):
                    return False
                raise ctypes.WinError(error)
        elif exclusive:
            try:
                os.link(temporary, path)
            except FileExistsError:
                return False
        else:
            os.replace(temporary, path)
        return True
    finally:
        temporary.unlink(missing_ok=True)


def atomic_json(path: Path, payload: dict) -> None:
    _publish_json(path, payload)


def _is_reparse(status: os.stat_result) -> bool:
    return stat.S_ISLNK(status.st_mode) or bool(
        getattr(status, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT
    )


def _require_directory(path: Path) -> None:
    try:
        for parent in (*reversed(path.parents), path):
            status = parent.lstat()
            if not stat.S_ISDIR(status.st_mode) or _is_reparse(status):
                raise ReleaseError("invalid_release_directory")
    except OSError:
        raise ReleaseError("invalid_release_directory") from None


def _open_request(path: Path) -> int:
    if os.name != "nt":
        return os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)

    import msvcrt
    from ctypes import wintypes

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = kernel.CreateFileW
    create.argtypes = (wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
                       wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE)
    create.restype = wintypes.HANDLE
    # Generic read, read sharing only, open existing, and never follow a reparse point.
    handle = create(str(path), 0x80000000, 1, None, 3, 0x00200000, None)
    if handle == ctypes.c_void_p(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return msvcrt.open_osfhandle(handle, os.O_RDONLY | os.O_BINARY | os.O_NOINHERIT)
    except BaseException:
        close = kernel.CloseHandle
        close.argtypes = (wintypes.HANDLE,)
        close(handle)
        raise


def _unique_object(pairs: list[tuple[str, object]]) -> dict:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate JSON key")
        result[key] = value
    return result


def _read_request(path: Path, *, limit: int = 16_384) -> object:
    try:
        with os.fdopen(_open_request(path), "rb") as stream:
            status = os.fstat(stream.fileno())
            if not stat.S_ISREG(status.st_mode) or _is_reparse(status) or status.st_nlink != 1:
                raise ReleaseError("invalid_request")
            data = stream.read(limit + 1)
        if len(data) > limit:
            raise ReleaseError("invalid_request")
        return json.loads(data.decode("utf-8-sig"), object_pairs_hook=_unique_object)
    except (OSError, UnicodeError, ValueError, RecursionError):
        raise ReleaseError("invalid_request") from None


def _validate_checkout_paths(entries: bytes) -> None:
    seen = set()
    for entry in entries.rstrip(b"\0").split(b"\0"):
        if not entry:
            continue
        description, separator, name = entry.partition(b"\t")
        if not separator or description.split(b" ", 1)[0] not in {b"040000", b"100644", b"100755"}:
            raise ReleaseError("unsafe_git_tree")
        try:
            path = unicodedata.normalize("NFC", name.decode("utf-8"))
        except UnicodeError:
            raise ReleaseError("unsafe_git_tree") from None
        key = path.casefold()
        if key in seen:
            raise ReleaseError("unsafe_git_tree")
        seen.add(key)
        for part in key.split("/"):
            if (not part or part.endswith((".", " ")) or part in {".git", ".env"} or
                    _RESERVED.fullmatch(part.split(".", 1)[0].rstrip()) or
                    any(ord(char) < 32 or char in '<>:"\\|?*' for char in part)):
                raise ReleaseError("unsafe_git_tree")


class ReleaseStore:
    def __init__(self, root: Path, git: Path, *, process_job=contextlib.nullcontext) -> None:
        self.root = Path(root)
        self.git = Path(git)
        self._process_job = process_job
        if not self.root.is_absolute() or not self.git.is_absolute():
            raise ReleaseError("invalid_release_paths")
        self.inbox = self.root / "inbox"
        self.source = self.root / "source.git"
        self.status = self.root / "status"
        self.private = self.root / "private"
        self.releases = self.root / "releases"
        self._pending_receipts: dict[str, dict] = {}
        for directory in (self.inbox, self.status, self.private, self.releases):
            _require_directory(directory)

    def _claim_path(self, request_id: str) -> Path:
        if not _matches(_ID, request_id):
            raise ReleaseError("invalid_request")
        return self.private / f"request-{request_id}.json"

    def _read_claim(self, request_id: str) -> dict:
        try:
            record = json.loads(self._claim_path(request_id).read_text(encoding="utf-8"))
            result = record["result"]
            if (result["request_id"] != request_id or result["schema_version"] != 1 or
                    not _matches(_TOKEN, result["state"])):
                raise ValueError("claim result does not match request")
            if record["request"] is not None:
                ReleaseRequest.from_document(record["request"], request_id)
            return record
        except (OSError, ValueError, KeyError, TypeError, ReleaseError):
            raise ReleaseError("invalid_release_claim") from None

    def _mirror_result(self, result: dict) -> None:
        request_id = result["request_id"]
        try:
            atomic_json(self.status / f"{request_id}.json", result)
        except OSError:
            # A concurrent Windows reader can deny replacement. The protected
            # claim is authoritative even while its public mirror is stale.
            self._pending_receipts[request_id] = result
        else:
            self._pending_receipts.pop(request_id, None)

    @staticmethod
    def _result(request_id: str, request: ReleaseRequest | None, state: str,
                active: str, code: str | None) -> dict:
        return {
            "schema_version": 1,
            "request_id": request_id,
            "action": request.action if request else None,
            "expected": request.expected if request else None,
            "attempted": request.commit if request else None,
            "active": active,
            "approval_ref": request.approval_ref if request else None,
            **({"decision": request.decision} if request and request.decision else {}),
            **({"migration_id": request.migration_id} if request and request.migration_id else {}),
            "state": state,
            "code": code,
        }

    def claim_next(self, active_commit: str) -> ReleaseRequest | None:
        if not _matches(_OBJECT, active_commit):
            raise ReleaseError("invalid_active_release")
        for result in tuple(self._pending_receipts.values()):
            self._mirror_result(result)
        for path in sorted(self.inbox.glob("*.json")):
            request_id = path.stem
            if not _matches(_ID, request_id) or path.suffix != ".json":
                continue
            claim = self._claim_path(request_id)
            if claim.exists():
                if not (self.status / f"{request_id}.json").exists():
                    self._mirror_result(self._read_claim(request_id)["result"])
                continue
            request = None
            try:
                request = ReleaseRequest.from_document(_read_request(path), request_id)
                if request.expected != active_commit:
                    raise ReleaseError("stale_predecessor")
            except ReleaseError as exc:
                result = self._result(request_id, request, "refused", active_commit, exc.code)
            else:
                result = self._result(request_id, request, "claimed", active_commit, None)
            record = {"request": request.document() if request else None, "result": result}
            if not _publish_json(claim, record, exclusive=True):
                continue
            self._mirror_result(result)
            if result["state"] == "claimed":
                return request
        return None

    def receipt(self, request: ReleaseRequest, state: str, active_commit: str, *,
                code: str | None = None) -> dict:
        if (not _matches(_TOKEN, state) or not _matches(_OBJECT, active_commit) or
                (code is not None and not _matches(_TOKEN, code))):
            raise ReleaseError("invalid_release_result")
        record = self._read_claim(request.request_id)
        if record["request"] != request.document():
            raise ReleaseError("release_claim_mismatch")
        if record["result"]["state"] in _IN_PROGRESS:
            record["result"] = self._result(request.request_id, request, state, active_commit, code)
            atomic_json(self._claim_path(request.request_id), record)
        self._mirror_result(record["result"])
        return record["result"]

    def recover_claims(self, active_commit: str, confirmed_request_id: str | None = None) -> None:
        if not _matches(_OBJECT, active_commit):
            raise ReleaseError("invalid_active_release")
        for path in sorted(self.private.glob("request-*.json")):
            request_id = path.stem.removeprefix("request-")
            if not _matches(_ID, request_id):
                continue
            record = self._read_claim(request_id)
            if record["result"]["state"] in _IN_PROGRESS:
                request = ReleaseRequest.from_document(record["request"], request_id)
                if request_id == confirmed_request_id and request.commit == active_commit:
                    self.receipt(request, "active", active_commit)
                else:
                    self.receipt(request, "failed", active_commit, code="interrupted")
            else:
                self._mirror_result(record["result"])

    def _git(self, checkout: Path, *arguments: str, failure: str = "git_failed") -> bytes:
        environment = {key: value for key, value in os.environ.items()
                       if not key.upper().startswith("GIT_")}
        environment.update({
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": str(self.private / "git-global.config"),
            "GIT_NO_REPLACE_OBJECTS": "1",
            "GIT_TERMINAL_PROMPT": "0",
            "LC_ALL": "C",
        })
        command = [str(self.git), "-c", f"safe.directory={self.source.as_posix()}",
                   "-c", "protocol.allow=never", "-c", "protocol.file.allow=always",
                   "-c", f"core.hooksPath={(self.private / 'disabled-hooks').as_posix()}",
                   "-c", "core.protectNTFS=true", "-c", "core.autocrlf=false", "-c", "core.longpaths=true",
                   "-c", "core.fsmonitor=false", "-c", "fetch.fsckObjects=true", "-c", "gc.auto=0", *arguments]
        try:
            with contextlib.ExitStack() as lifetime:
                process = lifetime.enter_context(subprocess.Popen(
                    command, cwd=checkout, env=environment, stdin=subprocess.DEVNULL,
                    stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                ))
                # Close the Windows job before Popen waits if Git or its helpers stall.
                try:
                    attach = lifetime.enter_context(self._process_job())
                    if attach is not None:
                        attach(process)
                    stdout, stderr = process.communicate(timeout=120)
                except (OSError, subprocess.TimeoutExpired):
                    process.kill()
                    raise
        except (OSError, subprocess.TimeoutExpired):
            raise ReleaseError(failure) from None
        if process.returncode:
            if failure == "git_fetch_failed" and b"couldn't find remote ref" in stderr:
                raise ReleaseError("git_object_missing")
            raise ReleaseError(failure)
        return stdout

    def migration_blob(self, checkout: Path, request: ReleaseRequest) -> bytes:
        """Read a bounded regular file directly from the tree verified by stage(), never a working copy."""
        if request.action != "release" or not _matches(_MIGRATION, request.migration_id):
            raise ReleaseError("invalid_request")
        path = f"scripts/windows-release/migrations/{request.migration_id}.json"
        entry = self._git(checkout, "ls-tree", "-z", request.tree, "--", path)
        match = re.fullmatch(rb"100644 blob ([a-f0-9]{40})\t" + re.escape(path.encode("ascii")) + rb"\0", entry)
        if not match:
            raise ReleaseError("release_migration_unknown")
        oid = match[1].decode("ascii")
        size = self._git(checkout, "cat-file", "-s", oid).strip()
        if not size.isdigit() or not 0 < int(size) <= MAX_MIGRATION_BYTES:
            raise ReleaseError("release_migration_invalid")
        return self._git(checkout, "cat-file", "blob", oid)

    def verify_checkout(self, checkout: Path, commit: str, tree: str) -> None:
        _require_directory(checkout / ".git")
        head = self._git(checkout, "rev-parse", "--verify", "HEAD")
        actual_tree = self._git(checkout, "rev-parse", "--verify", "HEAD^{tree}")
        if head.strip() != commit.encode("ascii") or actual_tree.strip() != tree.encode("ascii"):
            raise ReleaseError("release_checkout_revision_changed")
        changes = self._git(checkout, "--no-optional-locks", "status", "--porcelain=v1", "-z",
                            "--no-renames", "--untracked-files=all", "--ignored=matching")
        for entry in changes.split(b"\0"):
            if not entry:
                continue
            path = entry[3:]
            data_file = path.startswith((b"prompt_library/recipes/", b"backend/workflows/"))
            if not data_file or not path.lower().endswith((b".json", b".lock", b".tmp")):
                raise ReleaseError("release_checkout_code_changed")

    def stage(self, request: ReleaseRequest) -> Path:
        record = self._read_claim(request.request_id)
        if record["request"] != request.document() or record["result"]["state"] not in _IN_PROGRESS:
            raise ReleaseError("release_claim_mismatch")
        if request.action not in {"probe", "release", "bootstrap"} or request.commit is None or request.tree is None:
            raise ReleaseError("invalid_request")
        object_info = self.source / "objects" / "info"
        _require_directory(object_info)
        if any(os.path.lexists(path) for path in (object_info / "alternates", object_info / "http-alternates",
                                                self.source / "info" / "grafts")):
            raise ReleaseError("unsafe_release_source")
        _require_directory(self.releases)
        checkout = self.releases / request.request_id
        try:
            checkout.mkdir()
        except FileExistsError:
            raise ReleaseError("checkout_exists") from None
        except OSError:
            raise ReleaseError("checkout_unavailable") from None
        commit = request.commit
        incoming = "refs/staged/release"
        self._git(checkout, "init", "--quiet", "--object-format=sha1", "--template=")
        self._git(checkout, "fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                  "--", self.source.as_posix(), f"refs/releases/{commit}:{incoming}", failure="git_fetch_failed")
        actual = self._git(checkout, "rev-parse", "--verify", incoming, failure="git_object_missing")
        if actual.strip() != commit.encode("ascii") or self._git(checkout, "cat-file", "-t", commit).strip() != b"commit":
            raise ReleaseError("commit_mismatch")
        tree = self._git(checkout, "rev-parse", "--verify", f"{commit}^{{tree}}")
        if tree.strip() != request.tree.encode("ascii"):
            raise ReleaseError("tree_mismatch")
        _validate_checkout_paths(self._git(checkout, "ls-tree", "-r", "-t", "-z", "--full-tree", commit))
        self._git(checkout, "checkout", "--quiet", "--detach", commit, failure="git_checkout_failed")
        return checkout
