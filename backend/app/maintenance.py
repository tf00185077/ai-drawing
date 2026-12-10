"""Admission and private control for startup and live maintenance."""
import asyncio
import hashlib
import json
import logging
import os
import re
import tempfile
import uuid
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI
from starlette.responses import JSONResponse


_CONTROL_ENV = (
    "AI_DRAWING_RELEASE_CONTROL_DIR", "AI_DRAWING_RELEASE_ID", "AI_DRAWING_RELEASE_START_HELD",
)
_READINESS_PATHS = frozenset({"/health", "/api/gallery/", "/api/recipes"})
_RELEASE_ID = re.compile(r"(?:[0-9a-f]{40}|[0-9a-f]{64})\Z")
_COMMAND_ID = re.compile(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,127}\Z")
_MAX_CONTROL_BYTES = 4096
_PUBLISH_REPORT = re.compile(r"/api/publishing/attempts/[1-9][0-9]*/report")
_POLL_SECONDS = 0.25
_logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReleaseConfiguration:
    directory: Path
    release_id: str
    start_held: bool
    trial_database: bool = False

    @classmethod
    def from_environment(cls) -> "ReleaseConfiguration | None":
        values = [os.environ.get(key) for key in _CONTROL_ENV]
        if all(value is None for value in values):
            return None
        directory, release_id, held = values
        trial = os.environ.get("AI_DRAWING_RELEASE_TRIAL_DATABASE", "0")
        if (not directory or not release_id or held not in {"0", "1"} or trial not in {"0", "1"} or
                (trial == "1" and held != "1")):
            raise RuntimeError("Incomplete managed release configuration")
        path = Path(directory)
        if not path.is_absolute() or not path.is_dir() or not _RELEASE_ID.fullmatch(release_id):
            raise RuntimeError("Invalid managed release configuration")
        return cls(path, release_id, held == "1", trial == "1")


class ReleaseAdmission:
    """Maintain the gate and in-flight HTTP count on the ASGI event loop."""

    def __init__(self, initially_closed: bool = False):
        self.closed = initially_closed
        self.active = 0
        self.settling = False

    def close(self, *, settle_existing: bool = False) -> None:
        # Only an open incumbent can enter settlement. A held startup, stop,
        # invalid control command, or sealed drain cannot open this window.
        self.settling = settle_existing and (not self.closed or self.settling)
        self.closed = True

    def open(self) -> None:
        self.closed = False
        self.settling = False

    def admit(self, *, report: bool = False) -> bool:
        if self.closed and not (self.settling and report):
            return False
        self.active += 1
        return True

    def finish(self) -> None:
        self.active -= 1


class ReleaseAdmissionMiddleware:
    def __init__(self, app, *, gate: ReleaseAdmission):
        self.app = app
        self.gate = gate

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or (
            scope["method"] == "GET" and scope["path"] in _READINESS_PATHS
        ):
            await self.app(scope, receive, send)
            return
        report = scope["method"] == "POST" and _PUBLISH_REPORT.fullmatch(scope["path"]) is not None
        if not self.gate.admit(report=report):
            response = JSONResponse(
                {"detail": {
                    "code": "maintenance_closed",
                    "message": "The Backend is preparing a managed release.",
                    "hint": "Wait for the release result before submitting new work.",
                }},
                status_code=503,
            )
            await response(scope, receive, send)
            return
        try:
            await self.app(scope, receive, send)
        finally:
            self.gate.finish()


@dataclass(frozen=True)
class ReleaseWorkers:
    start_consumers: Callable[[], None]
    start_autonomous: Callable[[], None]
    stop_consumers: Callable[[], bool]
    stop_autonomous: Callable[[], bool]
    idle: Callable[[], bool]


def _read_command(path: Path) -> tuple[str, str] | None:
    try:
        with path.open("rb") as source:
            payload = source.read(_MAX_CONTROL_BYTES + 1)
    except FileNotFoundError:
        return None
    if len(payload) > _MAX_CONTROL_BYTES:
        raise ValueError("Oversized release control command")
    command = json.loads(payload)
    if not isinstance(command, dict) or set(command) != {"schema_version", "command_id", "action"}:
        raise ValueError("Invalid release control command")
    command_id, action = command["command_id"], command["action"]
    if (
        type(command["schema_version"]) is not int or command["schema_version"] != 1
        or not isinstance(command_id, str) or not _COMMAND_ID.fullmatch(command_id)
        or not isinstance(action, str) or action not in {"close", "open"}
    ):
        raise ValueError("Invalid release control command")
    return command_id, action


class ReleaseControl:
    def __init__(self, configuration: ReleaseConfiguration, workers: ReleaseWorkers):
        self.configuration = configuration
        self.workers = workers
        self.gate = ReleaseAdmission(configuration.start_held)
        self.command: tuple[str, str] | None = None
        self._consumers_started = False
        self._autonomous_started = False
        self._consumers_stopping = False
        self._autonomous_stopping = False
        self._last_status: dict | None = None
        self._ending = asyncio.Event()

    async def start(self) -> asyncio.Task:
        if not self.configuration.start_held:
            await self._open()
        self._publish(drained=False)
        return asyncio.create_task(self._run())

    def stop(self) -> None:
        self.gate.close()
        self._ending.set()

    async def _drain(self) -> bool:
        if self._autonomous_started:
            self._autonomous_stopping = True
            if await asyncio.to_thread(self.workers.stop_autonomous):
                self._autonomous_started = self._autonomous_stopping = False
        if self.gate.active or self._autonomous_started:
            return False
        if self._consumers_started:
            if not self._consumers_stopping and not await asyncio.to_thread(self.workers.idle):
                return False
            self._consumers_stopping = True
            if not await asyncio.to_thread(self.workers.stop_consumers):
                return False
            self._consumers_started = self._consumers_stopping = False
        if not await asyncio.to_thread(self.workers.idle) or self.gate.active:
            return False
        self.gate.close()
        return True

    async def _open(self) -> None:
        if self._consumers_stopping:
            if not await asyncio.to_thread(self.workers.stop_consumers):
                return
            self._consumers_started = self._consumers_stopping = False
        if not self._consumers_started:
            self._consumers_started = True
            try:
                await asyncio.to_thread(self.workers.start_consumers)
            except Exception:
                self._consumers_stopping = True
                raise
        if self._autonomous_stopping:
            if not await asyncio.to_thread(self.workers.stop_autonomous):
                # A timed-out drain may reopen an incumbent while an accepted
                # autonomous callback finishes. Reattach the observers afterwards.
                if not self._ending.is_set():
                    self.gate.open()
                return
            self._autonomous_started = self._autonomous_stopping = False
        if not self._autonomous_started:
            self._autonomous_started = True
            try:
                await asyncio.to_thread(self.workers.start_autonomous)
            except Exception:
                self._autonomous_stopping = True
                raise
        if not self._ending.is_set():
            self.gate.open()

    def _publish(self, *, drained: bool, code: str | None = None) -> None:
        status = {
            "schema_version": 1,
            "command_id": None if code == "release_control_invalid" or not self.command else self.command[0],
            "pid": os.getpid(),
            "release": self.configuration.release_id,
            "ready": True,
            "admission_closed": self.gate.closed,
            "drained": drained,
        }
        if code is not None:
            status["code"] = code
        if status == self._last_status:
            return
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(dir=self.configuration.directory, delete=False) as output:
                temporary = Path(output.name)
                output.write(json.dumps(status, separators=(",", ":")).encode("utf-8"))
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary, self.configuration.directory / "status.json")
            self._last_status = status
        finally:
            if temporary is not None:
                temporary.unlink(missing_ok=True)

    def _try_publish(self, *, drained: bool, code: str | None = None) -> None:
        try:
            self._publish(drained=drained, code=code)
        except OSError:
            # A short Windows sharing violation can be retried without
            # changing admission or acknowledging an unrecorded status.
            pass

    async def _run(self) -> None:
        control = self.configuration.directory / "control.json"
        while not self._ending.is_set():
            drained = False
            code = None
            try:
                command = _read_command(control)
                if command is not None:
                    if self.command and command[0] == self.command[0] and command[1] != self.command[1]:
                        raise ValueError("Release control command ID reused")
                    self.command = command
            except (OSError, RecursionError, ValueError):
                code = "release_control_invalid"
            try:
                if code or (self.command and self.command[1] == "close"):
                    self.gate.close(settle_existing=code is None)
                    last = self._last_status or {}
                    command_id = self.command[0] if self.command and code is None else None
                    if (
                        last.get("command_id") != command_id
                        or not last.get("admission_closed")
                        or last.get("code") != code
                    ):
                        self._try_publish(drained=False, code=code)
                    drained = await self._drain()
                elif self.command and self.command[1] == "open":
                    await self._open()
            except Exception:
                self.gate.close()
                code = code or "release_worker_state_unavailable"
                if not self._last_status or self._last_status.get("code") != code:
                    _logger.exception("Could not establish managed release worker state")
            self._try_publish(drained=drained and code is None, code=code)
            try:
                await asyncio.wait_for(self._ending.wait(), timeout=_POLL_SECONDS)
            except TimeoutError:
                pass


def closed_app():
    app=FastAPI(docs_url=None,redoc_url=None,openapi_url=None)
    digest=hashlib.sha256()
    for file in sorted(Path(__file__).parent.rglob('*.py')):
        digest.update(str(file.relative_to(Path(__file__).parent)).encode());digest.update(file.read_bytes())
    status={'schema_version':1,'state':'closed','active':{},'uncertain':{},
            'owner':os.environ.get('AI_DRAWING_MAINTENANCE_OWNER','backend'),
            'epoch':os.environ.get('AI_DRAWING_MAINTENANCE_EPOCH') or str(uuid.uuid4()),
            'version':digest.hexdigest(), 'legacy_process_certified':False}
    @app.middleware('http')
    async def deny(request,call_next):
        if request.url.path=='/maintenance/status' and request.method=='GET':
            return JSONResponse(status)
        return JSONResponse({'detail':{'code':'maintenance_closed'}},status_code=503)
    return app
