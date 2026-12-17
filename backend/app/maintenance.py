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

from fastapi import FastAPI, HTTPException, Request
from starlette.responses import JSONResponse

from app.release_policy import OPERATIONS, ReleasePolicy, denied, publishing_available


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
    policy: ReleasePolicy | None = None

    @classmethod
    def from_environment(cls) -> "ReleaseConfiguration | None":
        values = [os.environ.get(key) for key in _CONTROL_ENV]
        state = os.environ.get("AI_DRAWING_RELEASE_STATE")
        epoch = os.environ.get("AI_DRAWING_RELEASE_EPOCH")
        if all(value is None for value in values) and state is None and epoch is None:
            return None
        directory, release_id, held = values
        trial = os.environ.get("AI_DRAWING_RELEASE_TRIAL_DATABASE", "0")
        if (not directory or not release_id or held not in {"0", "1"} or trial not in {"0", "1"} or
                (trial == "1" and held != "1")):
            raise RuntimeError("Incomplete managed release configuration")
        path = Path(directory)
        if not path.is_absolute() or not path.is_dir() or not _RELEASE_ID.fullmatch(release_id):
            raise RuntimeError("Invalid managed release configuration")
        policy = None
        if state is not None or epoch is not None:
            if not state or not Path(state).is_absolute() or not epoch or not _COMMAND_ID.fullmatch(epoch):
                raise RuntimeError("Invalid unified release configuration")
            policy = ReleasePolicy(Path(state), release_id, epoch)
        return cls(path, release_id, held == "1", trial == "1", policy)


class ReleaseAdmission:
    """Maintain the gate and in-flight HTTP count on the ASGI event loop."""

    def __init__(self, initially_closed: bool = False, *, policy: ReleasePolicy | None = None):
        self.closed = initially_closed
        self.active = 0
        self.settling = False
        self.policy = policy
        self.ready: frozenset[str] = frozenset()
        self.selection: WorkerSelection | None = None
        self.trial_compatible = False

    def live(self) -> frozenset[str]:
        if self.selection is None:
            return self.ready
        return self.policy.supported(self.ready - self.selection.unavailable(self.ready, self.ready))

    def probe(self, scope) -> bool:
        if scope["method"] != "GET":
            return False
        if self.policy is None:
            return scope["path"] in _READINESS_PATHS
        # Only the launcher's read-only inventory queries. A shared-style
        # inventory query, for instance, can contact ComfyUI.
        path = scope["path"]
        query = scope.get("query_string", b"")
        return path in {"/health", "/api/system/release"} or (
            path == "/api/recipes" and not query
        ) or (path == "/api/gallery/" and query in (b"", b"limit=1"))

    async def recheck(self, request: Request) -> None:
        """FastAPI resolves this after parsing the body and before the endpoint."""
        if self.policy and not self.probe(request.scope):
            settlement = self.policy.authorize(request, self.live())
            if self.closed and not (settlement and self.settling):
                raise denied()

    def status(self):
        from app.services.lora_observation import _reader

        state = self.policy.snapshot()
        available = {"backend"}
        try:
            # This SELECT-only reader refuses missing databases and never
            # creates WAL sidecars or triggers the ORM's lazy initialization.
            with _reader() as db:
                db.execute("SELECT id FROM generated_images LIMIT 1").fetchone()
                db.execute("SELECT active_attempt_id FROM publish_settings LIMIT 1").fetchone()
            available.update({"data", *OPERATIONS})
        except Exception:
            pass
        failures = self.selection.unavailable(state["enabled"], self.ready) if self.selection else frozenset()
        if "automation" not in state["enabled"] or not publishing_available():
            available.discard("automation")
        available.difference_update(failures)
        if "generation" not in available:
            available.discard("series")
        prepared = admitted = frozenset()
        if not self.closed and "data" in available:
            prepared = self.policy.supported(self.policy.prepared(state) - failures)
            admitted = self.policy.supported(self.policy.permits(state) & (self.ready - failures))
            if "automation" not in available:
                prepared = prepared - {"automation"}
                admitted = admitted - {"automation"}
        return JSONResponse({
            **state, "loaded_commit": self.policy.commit, "loaded_epoch": self.policy.epoch,
            "available": sorted(available), "prepared": sorted(prepared), "admitted": sorted(admitted),
            "worker_failures": sorted(failures), "trial_compatible": self.trial_compatible,
        }, headers={"Cache-Control": "no-store"})

    def settle_expired(self):
        """Only a private drain may settle an abandoned claim without a report."""
        from app.db import database
        from app.db.models import PublishAttempt, PublishSettings
        from app.services import publishing

        state = self.policy.snapshot()
        if not self.policy.matches(state) or state["stage"] != "draining":
            return
        with database.SessionLocal() as db:
            settings = db.get(PublishSettings, 1)
            if settings and settings.active_attempt_id is not None:
                attempt = db.get(PublishAttempt, settings.active_attempt_id)
                now = publishing._wall(publishing._clock())
                if attempt and attempt.started_at <= now - publishing.LEASE:
                    publishing.expire_stale_claims(db, now, attempt_id=attempt.id)

    def close(self, *, settle_existing: bool = False) -> None:
        # Only an open incumbent or a resumed drain can enter settlement.
        # Invalid control, a stop or a sealed drain cannot open this window.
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
        if scope["type"] != "http" or self.gate.probe(scope):
            await self.app(scope, receive, send)
            return
        if self.gate.policy:
            try:
                report = self.gate.policy.authorize(Request(scope), self.gate.live())
            except HTTPException as exc:
                await JSONResponse({"detail": exc.detail}, status_code=exc.status_code)(scope, receive, send)
                return
        else:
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
class Worker:
    start: Callable[[], None]
    stop: Callable[[], bool]
    consumer: bool = False
    configured: Callable[[], bool] = lambda: True
    alive: Callable[[], bool] = lambda: True

    def usable(self, *, running: bool) -> bool:
        try:
            return self.configured() and (not running or self.alive())
        except Exception:
            return False


class WorkerSelection:
    """One supervisor task reconciles exclusions before starting newly enabled workers."""

    def __init__(self, policy: ReleasePolicy, workers: dict[str, Worker]):
        self.policy = policy
        self.workers = workers
        self.running: set[str] = set()
        self.stopping: set[str] = set()

    def unavailable(self, keys, live: frozenset[str]) -> frozenset[str]:
        return frozenset(
            key for key, worker in self.workers.items() if key in keys
            and (key in self.stopping or not worker.usable(running=key in live))
        )

    def __call__(self, allowed: frozenset[str], active: bool) -> frozenset[str]:
        allowed = self.policy.supported(allowed - {
            key for key, worker in self.workers.items()
            if key in allowed and not worker.usable(running=False)
        })
        for key in tuple(self.running):
            worker = self.workers[key]
            if key in allowed and key not in self.stopping and worker.usable(running=True):
                continue
            # A consumer must survive a request that can still enqueue work.
            if active and worker.consumer:
                continue
            self.stopping.add(key)
            try:
                if worker.stop():
                    self.running.remove(key)
                    self.stopping.remove(key)
            except Exception:
                _logger.exception("Could not stop managed worker %s", key)
        for key, worker in self.workers.items():
            if key not in allowed or key in self.running:
                continue
            if key == "series" and ("generation" not in self.running or "generation" in self.stopping):
                continue
            if key not in self.policy.permits(self.policy.snapshot()):
                continue
            self.running.add(key)
            try:
                worker.start()
                if not worker.usable(running=True):
                    self.stopping.add(key)
            except Exception:
                self.stopping.add(key)
                _logger.exception("Could not start managed worker %s", key)
        # Stopping workers still prevent the drain from completing.
        if not allowed:
            return frozenset(self.running)
        live = (allowed & self.running) - self.stopping
        return self.policy.supported(allowed.difference(self.workers) | live)


@dataclass(frozen=True)
class ReleaseWorkers:
    start_consumers: Callable[[], None]
    start_autonomous: Callable[[], None]
    stop_consumers: Callable[[], bool]
    stop_autonomous: Callable[[], bool]
    idle: Callable[[], bool]
    select: WorkerSelection | None = None
    settle_interrupted: Callable[[], None] | None = None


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
        self.gate = ReleaseAdmission(configuration.start_held, policy=configuration.policy)
        self.gate.selection = workers.select
        self.command: tuple[str, str] | None = None
        self._resumed_drain: tuple[str, str] | None = None
        self._consumers_started = False
        self._autonomous_started = False
        self._consumers_stopping = False
        self._autonomous_stopping = False
        self._last_status: dict | None = None
        self._ending = asyncio.Event()

    async def start(self) -> asyncio.Task:
        if not self.configuration.start_held:
            await self._open()
        elif self.gate.policy and self.configuration.trial_database:
            from app.release_trial import readable

            try:
                self.gate.trial_compatible = await asyncio.to_thread(lambda: self.workers.idle() and readable())
            except Exception:
                # The trial still answers health. Never log private queue or
                # recipe payloads from model-validation failures.
                _logger.warning("Copied release data could not be read by the trial Backend")
        elif self.gate.policy:
            # Resume only a drain of this exact activation. The candidate
            # stays held and cannot accept the predecessor's settlement.
            state = self.gate.policy.snapshot()
            self.gate.settling = self.gate.policy.matches(state) and state["stage"] == "draining"
            if self.gate.settling and not state["opened"]:
                # A command left by a prior process (including a timed-out
                # close) is never the owner's new recheck of this incarnation.
                try:
                    self.command = _read_command(self.configuration.directory / "control.json")
                except (OSError, RecursionError, ValueError):
                    pass
                else:
                    self._resumed_drain = (state["request_id"], state["tree"])
        self._publish(drained=False)
        return asyncio.create_task(self._run())

    def stop(self) -> None:
        self.gate.close()
        self._ending.set()

    async def _drain(self, *, fresh_close: bool = False) -> bool:
        if self.gate.policy:
            self.gate.ready = frozenset()
            pending = await asyncio.to_thread(self.workers.select, frozenset(), bool(self.gate.active))
            if self.gate.active:
                return False
            if self.gate.settling:
                await asyncio.to_thread(self.gate.settle_expired)
            if (fresh_close and self.command and self.command[1] == "close"
                    and self._resumed_drain and self.workers.settle_interrupted
                    and self.gate.settling and not pending and not self.gate.active):
                state = self.gate.policy.snapshot()
                if (self.gate.policy.matches(state) and state["stage"] == "draining" and not state["opened"]
                        and (state["request_id"], state["tree"]) == self._resumed_drain
                        and _read_command(self.configuration.directory / "control.json") == self.command):
                    await asyncio.to_thread(self.workers.settle_interrupted)
            if pending or not await asyncio.to_thread(self.workers.idle) or self.gate.active:
                return False
            self._resumed_drain = None
            self.gate.close()
            return True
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
        self._resumed_drain = None
        if self.gate.policy:
            if self.configuration.trial_database:
                self.gate.close()
                return
            policy = self.gate.policy
            state = policy.snapshot()
            allowed = policy.permits(state)
            self.gate.ready &= allowed
            ready = await asyncio.to_thread(self.workers.select, allowed, bool(self.gate.active))
            if not self._ending.is_set() and policy.matches(state) and state["stage"] in {
                "opening", "open", "partial",
            }:
                self.gate.ready = ready & allowed
                self.gate.open()
            elif state["stage"] != "draining" or not policy.matches(state):
                self.gate.close()
            return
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
            fresh_close = False
            code = None
            try:
                command = _read_command(control)
                if command is not None:
                    if self.command and command[0] == self.command[0] and command[1] != self.command[1]:
                        raise ValueError("Release control command ID reused")
                    fresh_close = command[1] == "close" and command != self.command
                    self.command = command
            except (OSError, RecursionError, ValueError):
                code = "release_control_invalid"
            try:
                if code or (self.command and self.command[1] == "close") or (
                    self.command is None and self.gate.settling
                ):
                    self.gate.close(settle_existing=code is None)
                    last = self._last_status or {}
                    command_id = self.command[0] if self.command and code is None else None
                    if (
                        last.get("command_id") != command_id
                        or not last.get("admission_closed")
                        or last.get("code") != code
                    ):
                        self._try_publish(drained=False, code=code)
                    drained = await self._drain(fresh_close=fresh_close)
                elif (self.command and self.command[1] == "open") or (
                    self.gate.policy and not self.configuration.start_held
                ):
                    await self._open()
            except Exception:
                # A transient database or worker error is not a sealed drain.
                # Keep only the existing settlement window. Every use checks
                # the same loaded activation, live drain and active attempt.
                self.gate.close(settle_existing=bool(
                    self.gate.policy and self.gate.settling and code is None and not self._ending.is_set()
                ))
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
