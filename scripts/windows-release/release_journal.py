"""Durable authority for the confirmed Windows Backend checkout."""

from copy import deepcopy
from dataclasses import dataclass
from pathlib import Path

from release_store import (
    ReleaseError,
    _ID,
    _OBJECT,
    _matches,
    _publish_json,
    _read_request,
    _require_directory,
    atomic_json,
)


_JOURNAL_FIELDS = {"schema_version", "confirmed", "confirmed_request_id", "pending", "request_id"}
_BINDING_FIELDS = {"commit", "tree", "checkout", "managed"}


@dataclass(frozen=True)
class Binding:
    commit: str
    tree: str
    checkout: Path
    managed: bool

    def _document(self) -> dict:
        return {"commit": self.commit, "tree": self.tree, "checkout": str(self.checkout),
                "managed": self.managed}


@dataclass(frozen=True)
class _State:
    confirmed: Binding
    confirmed_request_id: str | None = None
    pending: Binding | None = None
    request_id: str | None = None
    unified: dict | None = None

    def document(self) -> dict:
        return {
            "schema_version": 1,
            "confirmed": self.confirmed._document(),
            "confirmed_request_id": self.confirmed_request_id,
            "pending": self.pending._document() if self.pending is not None else None,
            "request_id": self.request_id,
            **({"unified": self.unified} if self.unified is not None else {}),
        }


def _local_absolute(path: Path) -> bool:
    return (path.is_absolute() and not path.drive.startswith("\\") and
            ".." not in path.parts and "\0" not in str(path))


class ReleaseJournal:
    """Persist a pending trial without changing the selected boot target.

    The launcher must hold its single-supervisor lock while using the journal.
    """

    def __init__(self, path: Path, initial: Binding, releases: Path) -> None:
        self.path = Path(path)
        self.releases = Path(releases)
        self._initial = initial
        if not _local_absolute(self.path) or not _local_absolute(self.releases):
            raise ReleaseError("invalid_release_journal_path")
        _require_directory(self.path.parent)
        _require_directory(self.releases)
        self._validate_binding(initial, check_checkout=False)

        try:
            self.path.lstat()
        except FileNotFoundError:
            self._validate_binding(initial)
            try:
                _publish_json(self.path, _State(initial).document(), exclusive=True)
            except OSError:
                raise ReleaseError("release_journal_write_failed") from None
        except OSError:
            raise ReleaseError("invalid_release_journal") from None
        self._state = self._load()

    @property
    def confirmed(self) -> Binding:
        return self._state.confirmed

    @property
    def confirmed_request_id(self) -> str | None:
        return self._state.confirmed_request_id

    @property
    def pending(self) -> Binding | None:
        return self._state.pending

    @property
    def request_id(self) -> str | None:
        return self._state.request_id

    @property
    def unified(self) -> dict | None:
        return deepcopy(self._state.unified)

    def managed_binding(self, data: dict) -> Binding:
        binding = self._read_binding(data, check_checkout=False)
        if not binding.managed:
            raise ReleaseError("invalid_release_binding")
        return binding

    def _validate_binding(self, binding: Binding, *, check_checkout: bool = True) -> None:
        if (not _matches(_OBJECT, binding.commit) or not _matches(_OBJECT, binding.tree) or
                type(binding.managed) is not bool or not isinstance(binding.checkout, Path) or
                not _local_absolute(binding.checkout)):
            raise ReleaseError("invalid_release_binding")
        if binding.managed:
            if binding.checkout.parent != self.releases or not _matches(_ID, binding.checkout.name):
                raise ReleaseError("invalid_release_binding")
        elif binding != self._initial:
            raise ReleaseError("invalid_release_binding")
        if check_checkout:
            _require_directory(binding.checkout)

    def _read_binding(self, data: object, *, check_checkout: bool) -> Binding:
        if (not isinstance(data, dict) or set(data) != _BINDING_FIELDS or
                not isinstance(data["checkout"], str)):
            raise ReleaseError("invalid_release_binding")
        binding = Binding(data["commit"], data["tree"], Path(data["checkout"]), data["managed"])
        self._validate_binding(binding, check_checkout=check_checkout)
        return binding

    @staticmethod
    def _match_candidate(binding: Binding, request_id: str) -> None:
        if not _matches(_ID, request_id) or not binding.managed or binding.checkout.name != request_id:
            raise ReleaseError("invalid_release_binding")

    def _load(self) -> _State:
        try:
            data = _read_request(self.path, limit=1_048_576)
            if (not isinstance(data, dict) or set(data) not in (_JOURNAL_FIELDS, _JOURNAL_FIELDS | {"unified"}) or
                    type(data["schema_version"]) is not int or data["schema_version"] != 1):
                raise ReleaseError("invalid_release_journal")
            confirmed = self._read_binding(data["confirmed"], check_checkout=True)
            confirmed_id = data["confirmed_request_id"]
            if confirmed_id is not None:
                self._match_candidate(confirmed, confirmed_id)
            pending_id = data["request_id"]
            if "unified" in data:
                if (not confirmed.managed or not isinstance(data["unified"], dict) or
                        data["pending"] is not None or pending_id is not None):
                    raise ReleaseError("invalid_release_journal")
                return _State(confirmed, confirmed_id, unified=data["unified"])
            if data["pending"] is None:
                if pending_id is not None:
                    raise ReleaseError("invalid_release_journal")
                return _State(confirmed, confirmed_id)
            # A missing or unusable staged checkout cannot prevent recovery.
            # Its locator is validated but the abandoned trial is never opened.
            pending = self._read_binding(data["pending"], check_checkout=False)
            self._match_candidate(pending, pending_id)
            if pending.commit == confirmed.commit or pending.checkout == confirmed.checkout:
                raise ReleaseError("invalid_release_journal")
            return _State(confirmed, confirmed_id, pending, pending_id)
        except ReleaseError:
            raise ReleaseError("invalid_release_journal") from None

    def _save(self, state: _State) -> None:
        if self._state.unified is not None and state.unified is None:
            raise ReleaseError("unified_journal_required")
        try:
            atomic_json(self.path, state.document())
        except OSError:
            raise ReleaseError("release_journal_write_failed") from None
        self._state = state

    def save_activation(self, document: dict, *, loaded: Binding | None = None) -> None:
        """Change the boot binding and its admission authority in one durable write."""
        if self.pending is not None:
            raise ReleaseError("release_already_pending")
        binding = loaded or self.confirmed
        self._validate_binding(binding)
        self._match_candidate(binding, binding.checkout.name)
        state = document["live"]
        if (state["commit"], state["tree"]) != (binding.commit, binding.tree):
            raise ReleaseError("invalid_release_binding")
        self._save(_State(binding, binding.checkout.name, unified=deepcopy(document)))

    def boot_recover(self) -> str | None:
        """Discard an interrupted trial and keep the last confirmed checkout."""
        if self._state.unified is not None:
            raise ReleaseError("unified_journal_required")
        interrupted = self.request_id
        if interrupted is not None:
            self._save(_State(self.confirmed, self.confirmed_request_id))
        return interrupted

    def begin(self, binding: Binding, request_id: str) -> None:
        if self.pending is not None:
            raise ReleaseError("release_already_pending")
        self._validate_binding(binding)
        self._match_candidate(binding, request_id)
        if binding.commit == self.confirmed.commit or binding.checkout == self.confirmed.checkout:
            raise ReleaseError("release_binding_unchanged")
        self._save(_State(self.confirmed, self.confirmed_request_id, binding, request_id))

    def confirm(self, request_id: str) -> None:
        binding = self.pending
        if binding is None or request_id != self.request_id:
            raise ReleaseError("stale_release_request")
        self._validate_binding(binding)
        self._save(_State(binding, request_id))

    def rollback(self, request_id: str) -> None:
        if self.pending is None or request_id != self.request_id:
            raise ReleaseError("stale_release_request")
        self._save(_State(self.confirmed, self.confirmed_request_id))

    def restore(self, binding: Binding, attempted_commit: str) -> None:
        """Restore a previous binding after a safe post-confirmation refusal."""
        if self.pending is not None or self.confirmed.commit != attempted_commit:
            raise ReleaseError("stale_release_request")
        self._validate_binding(binding)
        if binding.commit == attempted_commit or binding.checkout == self.confirmed.checkout:
            raise ReleaseError("release_binding_unchanged")
        self._save(_State(binding))
