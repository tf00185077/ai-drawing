"""Process-local, linearizable admission. This cannot certify a legacy process."""
from __future__ import annotations

import asyncio
from collections import Counter
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
import inspect
import threading
import time

from .release import Release


class MaintenanceClosed(Exception):
    """No response is sent on rejection: replies are external effects too."""


_permits: ContextVar[tuple] = ContextVar('maintenance_permits', default=())


class Admission:
    def __init__(self, *, owner: str, epoch: str, version: str, closed: bool = False,
                 release: Release | None = None):
        self.release = release
        self.verified = lambda: False
        self.owner, self.epoch, self.version = owner, epoch, version
        self._closed = closed
        self._active = Counter()
        self._uncertain = Counter()
        self._lock = threading.RLock()
        self._tokens = set()

    def _allowed(self, *operations):
        return self.release is None or (self.release.permits(*operations) and self.verified())

    def require(self, *operations):
        """Refresh the authorization even inside an already admitted callback."""
        if self.release is None:
            return
        with self._lock:
            inherited = {operation for gate, token, required in _permits.get()
                         if gate is self and token in self._tokens for operation in required}
            if self._closed or not self._allowed(*inherited, *operations):
                raise MaintenanceClosed("Discord activation is held or stale")

    def headers(self):
        return self.release.headers() if self.release else {}

    @contextmanager
    def enter(self, kind: str, *operations):
        with self._lock:
            # A copied context alone is not a permit once its original scope exits.
            nested = any(g is self and t in self._tokens for g, t, _ in _permits.get())
            if self._closed and not nested:
                raise MaintenanceClosed('maintenance admission is closed')
            if not operations:
                operations = ("generation",) if kind == "submit" else ("delivery",)
            self.require(*operations)
            token = object()
            self._tokens.add(token)
            self._active[kind] += 1
        context = _permits.set((*_permits.get(), (self, token, operations)))
        try:
            yield
        except MaintenanceClosed:
            raise
        except BaseException:
            self.hold(kind)
            raise
        finally:
            _permits.reset(context)
            with self._lock:
                self._tokens.remove(token)
                self._active[kind] -= 1
                if not self._active[kind]: del self._active[kind]

    def hold(self, kind: str):
        with self._lock:
            self._closed = True
            self._uncertain[kind] += 1

    def set_hold(self, kind: str, count: int):
        with self._lock:
            self._closed = True
            self._uncertain[kind] = max(self._uncertain[kind], count)

    def close(self):
        with self._lock:
            self._closed = True
        return self.status()

    def status(self):
        with self._lock:
            closed = self._closed or not self._allowed("delivery")
            state = ('uncertain_closed' if self._uncertain else
                     'draining' if closed and self._active else
                     'closed' if closed else 'open')
            return {'schema_version': 1, 'owner': self.owner, 'epoch': self.epoch,
                    **({"commit": self.release.commit, "local_closed": self._closed} if self.release else {}),
                    'version': self.version, 'state': state,
                    'active': dict(self._active), 'uncertain': dict(self._uncertain),
                    'legacy_process_certified': False}

    async def drain(self, timeout: float):
        self.close()
        deadline = time.monotonic() + max(0, timeout)
        while self.status()['active'] and time.monotonic() < deadline:
            await asyncio.sleep(min(0.01, max(0, deadline-time.monotonic())))
        return self.status()


class _Interaction:
    """Fence replies and edits after awaits, including deferred follow-ups."""

    def __init__(self, target, admission):
        self._target = target
        self._admission = admission

    def __getattr__(self, name):
        value = getattr(self._target, name)
        if name in {"response", "followup"}:
            return _Interaction(value, self._admission)
        if name in {"defer", "edit_original_response", "send", "send_message", "edit_message", "send_modal"}:
            async def guarded_call(*args, **kwargs):
                self._admission.require("delivery")
                return await value(*args, **kwargs)
            return guarded_call
        return value


def guarded(kind, *, resolve=None, reject=False, known_rejection=None, operations=()):
    """Register the complete callback before its first await, including replies."""
    def decorate(fn):
        @wraps(fn)
        async def wrapped(*args, **kwargs):
            admission = resolve(*args, **kwargs) if resolve else getattr(args[0], 'admission', None)
            if not isinstance(admission, Admission):
                return await fn(*args, **kwargs)
            try:
                rejected_error = None
                with admission.enter(kind, *operations):
                    if admission.release and kind == "callback":
                        bound = wrapped.__signature__.bind(*args, **kwargs)
                        bound.arguments["interaction"] = _Interaction(bound.arguments["interaction"], admission)
                        args, kwargs = bound.args, bound.kwargs
                    try:
                        return await fn(*args, **kwargs)
                    except Exception as exc:
                        if known_rejection is None or not known_rejection(exc):
                            raise
                        rejected_error = exc
                # A confirmed non-admission must leave the permit normally before
                # its caller receives the refusal. Unknown effects still hold.
                if rejected_error is not None:
                    raise rejected_error
            except MaintenanceClosed:
                if reject:raise
                return None
        wrapped.__signature__ = inspect.signature(fn,eval_str=True)
        wrapped.__admission_guard__ = True
        return wrapped
    return decorate
