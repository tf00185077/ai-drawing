"""Direct release supervision for the existing Windows Backend service."""
from __future__ import annotations

import contextlib
import http.client
import json
from pathlib import Path
import re
import signal
import socket
import sqlite3
import tempfile
import time
from typing import Callable

from release_child import BackendChild, RuntimeHooks, ServiceStopping
from release_handoff import carry_forward, export_recipes
from release_journal import Binding, ReleaseJournal
from release_store import ReleaseError, ReleaseRequest, ReleaseStore, atomic_json
from release_trial import (
    Migration, apply_approved_migration, binding_config, database_path, parse_migration, snapshot_database,
    verify_database_compatibility,
)


def _is_commit(value: object) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[0-9a-f]{40}", value) is not None


class ReleaseMonitor:
    def __init__(self, options: Path, report: Callable[..., None], *, process_job=contextlib.nullcontext):
        settings = json.loads(options.read_text(encoding="utf-8-sig"))
        if not isinstance(settings, dict) or settings.get("schema_version") != 1:
            raise ValueError("Unsupported release settings")

        self.commit = settings.get("incumbent_commit")
        self.tree = settings.get("incumbent_tree")
        if not _is_commit(self.commit) or not _is_commit(self.tree):
            raise ValueError("Invalid incumbent revision")
        seed = (options.parent / "release-source.txt").read_text(encoding="utf-8-sig").strip()
        if seed != self.commit:
            raise ValueError("Configured incumbent differs from the installed release")

        bootstrap = tuple(settings.get(key) for key in (
            "bootstrap_commit", "bootstrap_tree", "bootstrap_approval_ref",
        ))
        if any(value is not None for value in bootstrap):
            commit, tree, reference = bootstrap
            if (not _is_commit(commit) or commit == self.commit or not _is_commit(tree) or
                    not isinstance(reference, str) or not reference.strip()):
                raise ValueError("Invalid bootstrap approval")
            self.bootstrap = bootstrap
        else:
            self.bootstrap = None

        root = Path(settings["root"])
        self.store = ReleaseStore(root, Path(settings["git"]), process_job=process_job)
        self.installation_record = root / "private" / "installation.json"
        self.report = report
        self.child: BackendChild | None = None
        self.stop_requested = False
        self._pending_receipt: tuple | None = None
        self._inbox_error: str | None = None
        self.unified = None
        if "unified" in settings:
            # Imported here while service_runtime has the protected installer
            # directory on sys.path. Legacy installations do not need these files.
            from release_unified import UnifiedRelease

            self.unified = UnifiedRelease(self, settings["unified"])

    def _stop(self, _signal, _frame) -> None:
        self.stop_requested = True

    def _stopping(self) -> bool:
        return self.stop_requested

    def run(self, deployed: dict, hooks: RuntimeHooks) -> None:
        """Own exactly one live Backend binding under the caller's port lock."""
        self.deployed = deployed
        self.hooks = hooks
        initial = Binding(self.commit, self.tree, Path(deployed["cwd"]).parent, False)
        self.journal = ReleaseJournal(self.store.private / "bindings.json", initial, self.store.releases)
        signal.signal(signal.SIGINT, self._stop)
        signal.signal(signal.SIGBREAK, self._stop)
        try:
            if self.unified:
                self.unified.boot()
            else:
                self.journal.boot_recover()
                self.child = self._start(self.journal.confirmed)
                self._report_active()
            recovered = False
            while not self.stop_requested:
                if self.unified:
                    self.unified.tick()
                elif not self.child or not self.child.running:
                    raise ReleaseError("active_backend_exited")
                if not self._flush_receipt():
                    time.sleep(0.25)
                    continue
                try:
                    if not recovered:
                        self.store.recover_claims(self.journal.confirmed.commit,
                                                  None if self.unified else self.journal.confirmed_request_id)
                        recovered = True
                    request = self.store.claim_next(self.journal.confirmed.commit)
                    self._inbox_error = None
                except (ReleaseError, OSError) as failure:
                    self._report_inbox_error(failure)
                    time.sleep(0.5)
                    continue
                if request is None:
                    time.sleep(0.25)
                    continue
                try:
                    self._handle(request)
                except ReleaseError as failure:
                    self._record_result(request, "failed", code=failure.code)
                except OSError:
                    self._record_result(request, "failed", code="release_io_failed")
        except ServiceStopping:
            pass
        finally:
            try:
                if self.unified:
                    self.unified.shutdown()
            finally:
                self._stop_child()

    def _report_inbox_error(self, failure: Exception) -> None:
        code = failure.code if isinstance(failure, ReleaseError) else "release_io_failed"
        if code != self._inbox_error:
            self._inbox_error = code
            self.report(event="release_inbox_unavailable", code=code)

    def _record_result(self, request: ReleaseRequest, state: str, *, code: str | None = None) -> None:
        self._pending_receipt = (request, state, self.journal.confirmed.commit, code)
        self._flush_receipt()

    def _flush_receipt(self) -> bool:
        if self._pending_receipt is None:
            return True
        request, state, active, code = self._pending_receipt
        try:
            self.store.receipt(request, state, active, code=code)
        except (ReleaseError, OSError) as failure:
            self._report_inbox_error(failure)
            return False
        self._pending_receipt = None
        return True

    def _start(self, binding: Binding, *, held: bool = False, port: int | None = None,
               database: Path | None = None) -> BackendChild:
        if self.stop_requested:
            raise ServiceStopping
        control = None
        config = self.deployed
        if binding.managed:
            self.store.verify_checkout(binding.checkout, binding.commit, binding.tree)
            control = database.parent if database else Path(tempfile.mkdtemp(prefix="control-", dir=self.store.private))
            config = binding_config(self.deployed, binding.checkout, control=control,
                                    commit=binding.commit, held=held, port=port, database=database)
            if self.unified:
                self.unified.configure(config, binding, trial=database is not None)
        if self.hooks.listeners(config["port"]):
            raise ReleaseError("backend_port_busy")
        child = BackendChild(config, self.hooks, control=control, commit=binding.commit)
        try:
            child.wait_ready(held=held, stopping=self._stopping)
            if self.unified:
                self.unified.verify_child(config)
        except BaseException:
            child.close()
            raise
        self.report(event="release_child_ready", release=binding.commit, pid=child.process.pid,
                    port=config["port"], held=held)
        return child

    def _stop_child(self) -> None:
        if self.child is not None:
            self.child.close()
            self.child = None

    def _report_active(self, *, admission_open: bool = True) -> None:
        binding = self.journal.confirmed
        try:
            atomic_json(self.store.status / "active.json", {
                "schema_version": 1, "active": binding.commit, "tree": binding.tree,
                "managed_admission": binding.managed, "admission_open": admission_open,
                "request_id": self.journal.confirmed_request_id,
            })
        except OSError as failure:
            self.report(event="release_status_unavailable", error_type=type(failure).__name__)

    def _comfy_idle(self) -> None:
        try:
            queue = self.hooks.get_json(8188, "/queue")
            self._queue_idle(queue)
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException) as error:
            raise ReleaseError("comfy_queue_unavailable") from error

    @staticmethod
    def _queue_idle(queue: dict) -> None:
        for key in ("queue_running", "queue_pending"):
            if not isinstance(queue.get(key), list):
                raise ValueError("Invalid queue status")
            if queue[key]:
                raise ReleaseError("active_work")

    def _persisted_idle(self) -> Path:
        database = database_path(self.deployed)
        try:
            self.hooks.check_idle_database(database)
        except (OSError, RuntimeError, sqlite3.Error) as error:
            raise ReleaseError("persisted_work_not_idle") from error
        return database

    def _legacy_idle(self) -> None:
        port = self.deployed["port"]
        try:
            queue = self.hooks.get_json(port, "/api/generate/queue")
            self._queue_idle(queue)
            trainer = self.hooks.get_json(port, "/api/lora-train/status")
            durable = trainer.get("durable") or {}
            if (trainer.get("status") != "idle" or trainer.get("queue") != [] or
                    trainer.get("current_job") is not None or durable.get("availability") != "available" or
                    type(durable.get("nonterminal_total")) is not int or durable["nonterminal_total"] != 0):
                raise ReleaseError("active_work")
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException) as error:
            raise ReleaseError("incumbent_queue_unavailable") from error
        self._comfy_idle()
        self._persisted_idle()

    def _probe(self, request: ReleaseRequest) -> None:
        if request.commit != self.commit or request.tree != self.tree:
            raise ReleaseError("incumbent_mismatch")
        self.store.stage(request)
        atomic_json(self.installation_record, {
            "schema_version": 1, "request_id": request.request_id, "commit": self.commit, "tree": self.tree,
        })
        self._record_result(request, "installation_verified")

    def _installation_verified(self) -> bool:
        try:
            receipt = json.loads(self.installation_record.read_text(encoding="utf-8"))
            published = self.store._read_claim(receipt["request_id"])["result"]
            return (receipt["schema_version"] == 1 and receipt["commit"] == self.commit and
                    receipt["tree"] == self.tree and published["state"] == "installation_verified")
        except (OSError, ValueError, TypeError, KeyError, ReleaseError):
            return False

    def _handle(self, request: ReleaseRequest) -> None:
        if request.action == "probe":
            self._probe(request)
            return
        if not self._installation_verified():
            raise ReleaseError("installation_not_verified")
        if request.action == "decision":
            if not self.unified:
                raise ReleaseError("unified_mode_required")
            self.unified.decide(request)
            self._record_result(request, "recorded")
            return
        active = self.journal.confirmed
        if self.unified:
            if request.action == "release":
                self.unified.stage(request)
                self._record_result(request, "prepared")
                return
            if request.action != "export-recipes" or not self.unified.can_export():
                raise ReleaseError("release_already_pending")
        if request.action == "bootstrap":
            if active.managed or (request.commit, request.tree, request.approval_ref) != self.bootstrap:
                raise ReleaseError("bootstrap_not_approved")
        elif not active.managed:
            raise ReleaseError("incumbent_admission_unavailable")

        if request.action == "export-recipes":
            try:
                self.child.admission("close", stopping=self._stopping, timeout=120)
                export_recipes(self.store, request.request_id, active.checkout, active.commit)
            finally:
                if self.child.running and not self.stop_requested:
                    self.child.admission("open", stopping=self._stopping, timeout=45)
            self._record_result(request, "exported")
        else:
            self._activate(request, active)

    def _trial(self, binding: Binding, request: ReleaseRequest, migration: Migration | None,
               *, baseline: Path | None = None) -> Path:
        directory = Path(tempfile.mkdtemp(prefix="trial-" + request.request_id + "-", dir=self.store.private))
        before = directory / "before.db"
        trial = directory / "candidate.db"
        snapshot_database(baseline or self._persisted_idle(), before)
        snapshot_database(before, trial)
        expected = before
        if migration:
            expected = directory / "expected.db"
            snapshot_database(before, expected)
            apply_approved_migration(before, expected, migration)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as address:
            address.bind(("127.0.0.1", 0))
            port = address.getsockname()[1]
        with self.hooks.port_lock(port):
            candidate = self._start(binding, held=True, port=port, database=trial)
            candidate.close()
        verify_database_compatibility(expected, trial)
        return before

    def _activate(self, request: ReleaseRequest, predecessor: Binding) -> None:
        checkout = self.store.stage(request)
        # Bind one immutable plan to both databases before closing admission.
        migration = None
        if request.migration_id:
            migration = parse_migration(request.migration_id, self.store.migration_blob(checkout, request))
        for directory in ("prompt_library/recipes", "backend/workflows"):
            (checkout / directory).mkdir(parents=True, exist_ok=True)
        candidate = Binding(request.commit, request.tree, checkout, True)
        try:
            if predecessor.managed:
                self.child.admission("close", stopping=self._stopping, timeout=120)
                self._comfy_idle()
            else:
                # First installation is attended. The approved legacy service lacks
                # a live gate, so capture mutable files only once its child has exited.
                self._legacy_idle()
                self.journal.begin(candidate, request.request_id)
                self._stop_child()
                if self.hooks.listeners(self.deployed["port"]):
                    raise ReleaseError("backend_port_busy")

            carry_forward(self.store, request.export_id, predecessor.checkout, predecessor.commit, checkout)
            before = self._trial(candidate, request, migration)
            if predecessor.managed:
                self._comfy_idle()
                self.journal.begin(candidate, request.request_id)
                self._stop_child()
            live_database = self._persisted_idle()
            if migration:
                apply_approved_migration(before, live_database, migration)
            self.child = self._start(candidate, held=True)
            self.journal.confirm(request.request_id)
            self._report_active(admission_open=False)
            self.child.admission("open", stopping=self._stopping, timeout=45)
            self._report_active()
        except ServiceStopping:
            raise
        except (ReleaseError, OSError):
            self._recover_activation(request, predecessor, candidate)
            raise
        self._record_result(request, "active")

    def _recover_activation(self, request: ReleaseRequest, predecessor: Binding, candidate: Binding) -> None:
        if self.stop_requested:
            raise ServiceStopping
        if self.journal.confirmed == candidate:
            # An open command can admit work before its receipt is visible.
            # Even after a child exits, ComfyUI and a durable attempt may be
            # active. Keep the confirmed binding until both checks pass.
            try:
                if self.child and self.child.running:
                    self.child.admission("close", stopping=self._stopping, timeout=45)
                self._comfy_idle()
                self._persisted_idle()
            except (ReleaseError, OSError) as error:
                raise ReleaseError("confirmed_release_recovery_required") from error
            self._stop_child()
            self.journal.restore(predecessor, candidate.commit)
        elif self.journal.pending is not None:
            self._stop_child()
            self.journal.rollback(request.request_id)

        if self.child and self.child.running and predecessor.managed:
            self.child.admission("open", stopping=self._stopping, timeout=45)
        elif not self.child or not self.child.running:
            self._stop_child()
            self.child = self._start(predecessor)
        self._report_active()
