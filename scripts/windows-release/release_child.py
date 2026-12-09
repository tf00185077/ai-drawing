"""Windows child ownership and admission receipts for a managed release."""
from __future__ import annotations

from collections.abc import Callable
from contextlib import ExitStack
from dataclasses import dataclass
import http.client
import json
import os
from pathlib import Path
import signal
import subprocess
import time
from uuid import uuid4

from release_store import ReleaseError, atomic_json


class ServiceStopping(RuntimeError):
    pass


@dataclass(frozen=True)
class RuntimeHooks:
    port_lock: Callable
    process_job: Callable
    listeners: Callable[[int], list]
    check_storage: Callable[[dict], None]
    get_json: Callable[[int, str], dict]
    check_http: Callable[[str, int], None]
    check_idle_database: Callable[[Path], None]
    report: Callable[..., None]


class BackendChild:
    def __init__(self, config: dict, hooks: RuntimeHooks, *, control: Path | None = None,
                 commit: str | None = None):
        self.hooks = hooks
        self.port = config["port"]
        self.control = control
        self.commit = commit
        self._job = ExitStack()
        hooks.check_storage(config)
        inherited = os.environ.copy()
        if control is not None:
            for name in tuple(inherited):
                key = name.upper()
                if (key in {"PYTHONPATH", "PYTHONHOME", "AI_DRAWING_TEST_ROOT", "AI_DRAWING_MAINTENANCE"} or
                        key.startswith(("UVICORN_", "AI_DRAWING_RELEASE_"))):
                    del inherited[name]
        try:
            attach = self._job.enter_context(hooks.process_job())
            self.process = subprocess.Popen(
                config["args"], cwd=config["cwd"],
                env={**inherited, **config["env"], "PYTHONNOUSERSITE": "1"},
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,
            )
            try:
                attach(self.process)
            except OSError:
                if self.running:
                    self.process.kill()
                self.process.wait(timeout=5)
                raise
        except BaseException:
            self._job.close()
            raise

    @property
    def running(self) -> bool:
        return self.process.poll() is None

    def _check_progress(self, stopping: Callable[[], bool]) -> None:
        if stopping():
            raise ServiceStopping
        if not self.running:
            raise ReleaseError("candidate_exited")

    def _receipt(self) -> dict:
        if self.control is None:
            raise ReleaseError("incumbent_admission_unavailable")
        try:
            with (self.control / "status.json").open("rb") as stream:
                data = stream.read(8193)
            if len(data) > 8192:
                return {}
            status = json.loads(data)
        except (OSError, ValueError, RecursionError):
            return {}
        if (not isinstance(status, dict) or status.get("schema_version") != 1 or
                status.get("release") != self.commit or status.get("pid") != self.process.pid or
                status.get("ready") is not True or status.get("code") is not None):
            return {}
        return status

    def wait_ready(self, *, held: bool, stopping: Callable[[], bool], timeout: float = 180) -> None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            self._check_progress(stopping)
            owners = self.hooks.listeners(self.port)
            expected = [("127.0.0.1", self.process.pid)]
            if owners and owners != expected:
                raise ReleaseError("listener_owner_mismatch")
            if owners:
                if self.control is not None and self._receipt().get("admission_closed") is not held:
                    time.sleep(0.2)
                    continue
                try:
                    self.hooks.check_http("backend", self.port)
                    if self.control is not None:
                        recipes = self.hooks.get_json(self.port, "/api/recipes")
                        if not isinstance(recipes.get("items"), list):
                            raise ValueError("Invalid recipe inventory")
                except (ValueError, KeyError, TypeError, AttributeError, OSError, http.client.HTTPException):
                    time.sleep(0.2)
                    continue
                self._check_progress(stopping)
                if self.hooks.listeners(self.port) == expected:
                    return
            time.sleep(0.2)
        raise ReleaseError("candidate_readiness_timeout")

    def admission(self, action: str, *, stopping: Callable[[], bool], timeout: float) -> None:
        if self.control is None:
            raise ReleaseError("incumbent_admission_unavailable")
        command_id = uuid4().hex
        atomic_json(self.control / "control.json", {
            "schema_version": 1, "command_id": command_id, "action": action,
        })
        deadline = time.monotonic() + timeout
        closed = action == "close"
        while time.monotonic() < deadline:
            self._check_progress(stopping)
            status = self._receipt()
            if (status.get("command_id") == command_id and status.get("admission_closed") is closed and
                    (not closed or status.get("drained") is True)):
                return
            time.sleep(0.2)
        raise ReleaseError("drain_timeout" if closed else "admission_open_timeout")

    def close(self) -> None:
        try:
            if self.running:
                try:
                    self.process.send_signal(signal.CTRL_BREAK_EVENT)
                    self.process.wait(timeout=35)
                except (OSError, subprocess.TimeoutExpired):
                    if self.running:
                        self.process.terminate()
        finally:
            # Closing the job releases inherited descendants before checking the port.
            self._job.close()
        try:
            self.process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            raise ReleaseError("child_stop_timeout") from None
