"""Durable owner-controlled activation for the installed Windows supervisor."""

from __future__ import annotations

import base64
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import closing
import hashlib
import http.client
import json
import sqlite3
import time
from uuid import uuid4

from release_child import ServiceStopping
from release_handoff import _apply, _LIVE_SCOPES, _working_files, carry_forward
from release_journal import Binding
from release_store import _ID, _matches, _TOKEN, ReleaseError, ReleaseRequest, atomic_json
from release_trial import apply_approved_migration, database_path, parse_migration, snapshot_database


CAPABILITIES = {
    "backend", "data", "comfy", "workbench", "mcp", "discord", "patreon", "direct", "civitai",
    "library", "generation", "series", "resources", "training", "caption", "history", "publishing",
    "automation", "delivery", "comfy_admin",
}
REQUIRES = {
    "generation": {"comfy"}, "history": {"comfy"}, "series": {"generation"},
    "delivery": {"discord"}, "comfy_admin": {"comfy", "mcp"},
}
_SKILL_CHECKS = {"patreon", "civitai"}
_COMMON = {"backend", "data"}
_ACTIVE = {"open", "partial"}
_ACK_TIMEOUT = 5


def _dependencies(choices) -> set[str]:
    required = set(choices) | _COMMON
    while True:
        expanded = required.union(*(REQUIRES.get(key, ()) for key in required))
        if expanded == required:
            return required
        required = expanded


def _eligible(choices, passing) -> list[str]:
    return sorted(key for key in choices if _dependencies([key]) <= passing)


def validated_enabled(settings) -> list[str]:
    """A disabled prerequisite holds its dependents without preventing startup."""
    enabled = settings.get("enabled") if isinstance(settings, dict) else None
    if (not isinstance(enabled, list) or not all(isinstance(key, str) for key in enabled)
            or len(enabled) != len(set(enabled)) or not set(enabled) <= CAPABILITIES
            or not _COMMON <= set(enabled)):
        raise ReleaseError("invalid_unified_configuration")
    return sorted(enabled)


def _id() -> str:
    return str(uuid4())


def _fingerprint(value) -> str:
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


class UnifiedRelease:
    """The journal is private authority. Only the live snapshot can grant admission.

    Before load, the owner addresses the separate target in -Current. In
    particular a draining claim must still see its incumbent commit and epoch.
    """

    def __init__(self, monitor, settings):
        import release_bundle

        self.bundle = release_bundle
        self.monitor = monitor
        self.store = monitor.store
        self.path = self.store.status / "unified.json"
        self.settings = settings
        self.enabled = validated_enabled(settings)
        self.permits = sorted(set(self.enabled) - _SKILL_CHECKS)
        self._verified_activation = None
        self.resumed_drain = False
        self.python = {}
        self.backend_sites = {}
        self.document = None
        self.next_probe = 0.0

    @property
    def live(self):
        return self.document["live"]

    @property
    def decision(self):
        return self.document["next"] or self.live

    @property
    def bundle_verified(self):
        # Never restore an export attestation from the journal or the cache of
        # Python paths. Even repair of the same commit receives a new epoch.
        return self._verified_activation == (self.live["commit"], self.live["epoch"])

    def _snapshot(self, binding, request_id, previous, stage):
        return {
            "request_id": request_id, "commit": binding.commit, "tree": binding.tree,
            "epoch": _id(), "stage": stage, "challenge": _id(), "previous": previous,
            "enabled": self.enabled, "selected": [], "opened": [], "checks": [],
        }

    def _choices(self):
        stage = self.decision["stage"]
        if stage == "opening":
            return []
        if stage == "staged":
            return ["drain", "cancel"]
        if stage == "draining":
            return ["recheck", "rollback"]
        if stage == "drained":
            if self.document["kind"] == "rollback":
                return ["load", "repair"]
            return ["load", "rollback"]
        actions = ["repair"]
        if self.document["fallback"]:
            actions.append("rollback")
        if stage in {"loaded", "blocked"}:
            actions.append("check")
        elif self.document["ack_pending"]:
            actions.append("ack")
        else:
            actions.extend(["recheck", "select"])
            if stage == "selected":
                actions.append("open")
        return actions

    def _mirror(self):
        # The public client view retains the acknowledged authorization while
        # an owner reviews changes. The proposed list belongs to -Current only.
        state = self.live
        if state["stage"] == "selected" and self.document["authorized"]:
            state = dict(state, selected=self.document["authorized"], stage="partial")
        if state["stage"] == "opening" and state["opened"]:
            # On an in-place expansion only the still-requested, previously
            # acknowledged workers can keep running through preparation.
            state = dict(state, stage="partial")
        if state["stage"] == "partial" and state["opened"] == self.permits:
            state = dict(state, stage="open")
        return dict(state, target=self.decision["commit"], decision_stage=self.decision["stage"],
                    bundle_verified=self.bundle_verified,
                    choices=self._choices(), authorized=self.document["authorized"])

    @staticmethod
    def _write_status(path, document):
        # A Windows reader can transiently deny file replacement.
        deadline = time.monotonic() + 3
        while True:
            try:
                atomic_json(path, document)
                return
            except PermissionError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.05)

    def _publish(self):
        # The authoritative mirror must update before any participant is told to
        # switch. Never treat a failed file replacement as a successful fence.
        self._write_status(self.path, self._mirror())
        self._write_status(self.store.status / "active.json", {
            "schema_version": 1, "active": self.live["commit"], "tree": self.live["tree"],
            "managed_admission": True, "admission_open": bool(self.live["opened"]),
            "request_id": self.live["request_id"], "decision": self.decision,
            "build": self.document["builds"].get(self.decision["commit"]),
            "authorized": self.document["authorized"], "choices": self._choices(),
            "opened": self.live["opened"], "error": self.document["error"],
            "kind": self.document["kind"],
        })

    def _save(self, *, loaded=None, history=False):
        try:
            self.monitor.journal.save_activation(self.document, loaded=loaded)
        except ReleaseError:
            # Never continue operating on a transition absent from the journal.
            self.document = self.monitor.journal.unified
            if self.document and self.live["stage"] == "opening":
                # Revoke any provisional grant whose final acknowledgement
                # could not be committed. Boot recovery will request consent.
                self._write_status(self.path, dict(self.live, opened=[]))
            raise
        self._publish()
        if history:
            atomic_json(self.store.private / f"activation-{time.time_ns()}-{_id()}.json", self.document)

    def _verify(self, binding):
        self.store.verify_checkout(binding.checkout, binding.commit, binding.tree)
        self._pin_build(binding, self.bundle.prepare(self.store, binding, self.settings))

    def _verify_live(self):
        binding = self.monitor.journal.confirmed
        try:
            self._verify(binding)
        except (ReleaseError, OSError):
            self._verified_activation = None
            self.live["opened"] = []
            self._write_status(self.path, self._mirror())
            raise
        self._verified_activation = (binding.commit, self.live["epoch"])
        self._write_status(self.path, self._mirror())

    def _pin_build(self, binding, manifest):
        digest = _fingerprint(manifest)
        records = self.document["builds"]
        if binding.commit in records and records[binding.commit] != digest:
            raise ReleaseError("release_build_changed")
        records[binding.commit] = digest
        self.python[binding.commit] = manifest["backend_python"]
        self.backend_sites[binding.commit] = manifest.get("backend_site")

    def configure(self, config, binding, *, trial):
        # A trial uses a unique epoch which can never match a live permit.
        config["args"][0] = self.python[binding.commit]
        site = self.backend_sites[binding.commit]
        if site:
            # Execute the base interpreter directly so its PID owns the
            # listener. -I -S excludes user, global and inherited packages.
            config["args"] = [
                self.python[binding.commit], "-I", "-S", "-B", "-c",
                "import os,runpy,sys;sys.path[:0]=[os.getcwd(),sys.argv.pop(1)];"
                "runpy.run_module('uvicorn',run_name='__main__',alter_sys=True)",
                site, *config["args"][5:],
            ]
        config["env"].update({
            "AI_DRAWING_RELEASE_STATE": str(self.path),
            "AI_DRAWING_RELEASE_ID": binding.commit,
            "AI_DRAWING_RELEASE_EPOCH": _id() if trial else self.live["epoch"],
        })

    def verify_child(self, config):
        env = config["env"]
        try:
            status = self.monitor.hooks.get_json(config["port"], "/api/system/release")
            if (status.get("loaded_commit") != env["AI_DRAWING_RELEASE_ID"] or
                    status.get("loaded_epoch") != env["AI_DRAWING_RELEASE_EPOCH"]):
                raise ReleaseError("backend_identity_mismatch")
            # The preparatory trial can overlap ongoing work. The final copy,
            # with admission fenced, must prove this exact reader understands
            # all current mutable formats, including on rollback.
            if (env["AI_DRAWING_RELEASE_TRIAL_DATABASE"] == "1" and self.live["stage"] == "draining"
                    and status.get("trial_compatible") is not True):
                raise ReleaseError("incompatible_release_reader")
        except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
            raise ReleaseError("backend_identity_unknown") from None

    def _serve(self):
        if not self.bundle_verified:
            return
        try:
            self.bundle.serve(self.store, self.monitor.journal.confirmed, self.settings, self._mirror())
        except (ReleaseError, OSError):
            self.monitor.report(event="release_workbench_unavailable")

    def boot(self):
        self._verified_activation = None
        self._write_status(self.path, {"stage": "blocked", "opened": [], "bundle_verified": False})
        journal = self.monitor.journal
        binding = journal.confirmed
        if not binding.managed or journal.pending is not None:
            raise ReleaseError("managed_incumbent_required")
        self.document = journal.unified
        if self.document is None:
            self.document = {
                "live": self._snapshot(binding, binding.checkout.name, None, "loaded"),
                "next": None, "target": None, "fallback": None, "builds": {},
                "authorized": [], "drain_opened": [], "ack_pending": False,
                "kind": "adoption", "error": None, "command": None,
            }
        self._validate_boot(binding)
        enabled_changed = self.live["enabled"] != self.enabled
        self._apply_enabled()
        self.resumed_drain = self.live["stage"] == "draining"
        self.live["opened"] = []
        self.decision["challenge"] = _id()
        if self.live["stage"] == "opening":
            # The child may have admitted work. No subset was acknowledged.
            self.live.update(stage="checked", selected=[])
            self.document.pop("opening_grant", None)
            self.document.update(authorized=[], ack_pending=False, error="opening_interrupted")
        self._save()
        # Recover a completed step even if its process died before mirroring
        # the inbox receipt. Never replay the command or its side effects.
        completed = self.document.get("completed")
        if completed:
            claim = self.store._read_claim(completed)
            if claim["result"]["state"] == "claimed":
                request = ReleaseRequest.from_document(claim["request"], completed)
                self.monitor._record_result(request, "prepared" if request.action == "release" else "recorded")
        try:
            self._verify_live()
            self._serve()
            self.monitor.child = self.monitor._start(binding, held=True)
            if self.document["authorized"]:
                self._admit(reboot=True)
            elif enabled_changed and self.live["stage"] in {"checked", "selected"}:
                self._refresh()
        except (ReleaseError, OSError) as exc:
            self.live["opened"] = []
            if self.live["stage"] == "loaded":
                self.live["stage"] = "blocked"
            self.document["error"] = getattr(exc, "code", "release_io_failed")
        self._save(history=True)
        self.next_probe = time.monotonic() + 30

    def _validate_boot(self, binding):
        try:
            doc = self.document
            for key in ("fallback", "target"):
                if doc[key] is not None:
                    self.monitor.journal.managed_binding(doc[key])
            live_stages = {"loaded", "blocked", "checked", "selected", "opening", "draining"} | _ACTIVE
            pairs = [(self.live, binding, live_stages)]
            if doc["next"] is not None:
                target = self.monitor.journal.managed_binding(doc["target"])
                pairs.append((doc["next"], target, {"staged", "draining", "drained"}))
            for state, expected, stages in pairs:
                if ((state["commit"], state["tree"]) != (expected.commit, expected.tree)
                        or state["stage"] not in stages or not set(state["enabled"]) <= CAPABILITIES
                        or not all(_matches(_ID, state[key]) for key in ("epoch", "request_id", "challenge"))
                        or not set(state["selected"]) <= set(state["enabled"])):
                    raise ValueError
            allowed = set(doc["authorized"])
            if allowed and (not allowed <= set(self.live["enabled"]) or _dependencies(allowed) != allowed
                            or self.live["stage"] in _ACTIVE and not allowed <= set(self.live["selected"])
                            or self.live["stage"] not in _ACTIVE | {"selected"}
                            or self.decision["stage"] in {"draining", "drained"}):
                raise ValueError
        except (KeyError, TypeError, ValueError):
            raise ReleaseError("invalid_release_journal") from None

    def _apply_enabled(self):
        # The saved grant is a ceiling. Disabling a prerequisite also retires
        # its dependent grants, even if the prerequisite is re-enabled later.
        doc = self.document
        doc.pop("configuration", None)
        permitted = set(self.permits)
        doc["authorized"] = _eligible(doc["authorized"], permitted)
        for state in (self.live, doc["next"]):
            if state is None:
                continue
            state["enabled"] = self.enabled
            state["checks"] = [row for row in state["checks"] if row["id"] in self.enabled]
            selected = _eligible(state["selected"], permitted)
            if state["stage"] == "selected" and state["selected"] != selected:
                # Never turn a pending choice into a different opening request.
                state.update(stage="partial" if doc["authorized"] else "checked", selected=doc["authorized"])
            else:
                state["selected"] = selected
        # drain_opened records outstanding work from before the fence and
        # must survive even if the corresponding writer is now disabled.

    def shutdown(self):
        self._verified_activation = None
        if self.document:
            self._write_status(self.path, dict(self.live, opened=[], bundle_verified=False))
            self._write_status(self.store.status / "active.json", {
                "schema_version": 1, "active": self.live["commit"], "tree": self.live["tree"],
                "managed_admission": True, "admission_open": False, "opened": [],
                "request_id": self.live["request_id"], "choices": [], "error": "supervisor_stopped",
            })

    def can_export(self):
        return (self.live["stage"] in _ACTIVE and not self.document["next"]
                and not self.document["ack_pending"] and self._owned())

    def _owned(self):
        child = self.monitor.child
        return bool(child and child.running and self.monitor.hooks.listeners(self.monitor.deployed["port"])
                    == [("127.0.0.1", child.process.pid)])

    def tick(self):
        if self.monitor.child and not self.monitor.child.running:
            self.monitor._stop_child()
            self.live["opened"] = []
            self.document["error"] = "active_backend_exited"
            self._save(history=True)
        if time.monotonic() >= self.next_probe and self.live["stage"] in _ACTIVE | {"checked", "selected"}:
            self.next_probe = time.monotonic() + 30
            old = self.live["opened"]
            previous = self._proofs(self.live["checks"], self.enabled)
            self._recheck()
            changed = previous != self._proofs(self.live["checks"], self.enabled)
            self._save(history=old != self.live["opened"] or changed)

    def _migration(self, binding, request):
        if request.migration_id:
            return parse_migration(request.migration_id, self.store.migration_blob(binding.checkout, request))
        return None

    def _trial(self, binding, request, *, initial=False):
        migration = self._migration(binding, request)
        baseline = database_path(self.monitor.deployed) if initial else None
        before = self.monitor._trial(binding, request, migration, baseline=baseline)
        if migration:
            # Rehearse both readers on copied data before permitting live DDL.
            reader = self.monitor.journal.confirmed
            if initial:
                # Do not run a second Backend against the live checkout while
                # the incumbent can be editing its recipes and workflows.
                reader = self._rollback_copy(reader)
            self.monitor._trial(reader, request, None, baseline=before.parent / "expected.db")
        return before, migration

    def _build_candidate(self, request):
        checkout = self.store.stage(request)
        self.store._git(checkout, "merge-base", "--is-ancestor", request.expected, request.commit,
                        failure="release_not_descendant")
        for directory in ("prompt_library/recipes", "backend/workflows"):
            (checkout / directory).mkdir(parents=True, exist_ok=True)
        candidate = Binding(request.commit, request.tree, checkout, True)
        self.store.verify_checkout(checkout, candidate.commit, candidate.tree)
        return candidate, self.bundle.prepare(self.store, candidate, self.settings)

    def _await_preparation(self, future):
        # Keep the supervisor as the only journal writer. No other request
        # can be claimed or dispatched until this operation has returned.
        while not future.done():
            if self.monitor._stopping():
                self.shutdown()
                raise ServiceStopping
            self.tick()
            wait([future], timeout=0.25)
        if self.monitor._stopping():
            raise ServiceStopping
        return future.result()

    def stage(self, request):
        if not self.can_export():
            raise ReleaseError("release_already_pending")
        # Join the bounded Git, build and held-child operations on every exit.
        # All decisions, pinning and incumbent observations stay on this thread.
        with ThreadPoolExecutor(max_workers=1, thread_name_prefix="release-stage") as worker:
            candidate, manifest = self._await_preparation(worker.submit(self._build_candidate, request))
            self._pin_build(candidate, manifest)
            self._await_preparation(worker.submit(self._trial, candidate, request, initial=True))
        if not self._owned():
            raise ReleaseError("backend_owner_unverified")
        self.document.update(
            next=self._snapshot(candidate, request.request_id, request.expected, "staged"),
            target=candidate._document(), kind="release", error=None, command=request.request_id,
            completed=request.request_id,
        )
        self._save(history=True)

    def decide(self, request: ReleaseRequest):
        step = request.decision
        state = self.decision
        if (request.commit != state["commit"] or step["activation_id"] != state["request_id"] or
                any(state[key] != step[key] for key in ("epoch", "challenge", "stage"))):
            raise ReleaseError("stale_release_decision")
        action = step["action"]
        if action not in self._choices():
            raise ReleaseError("wrong_release_step")
        choices = step["capabilities"]
        if not set(choices) <= set(self.enabled):
            raise ReleaseError("disabled_capability")
        # Consume before any side effect. Interrupted commands cannot replay.
        state["challenge"] = _id()
        self.document.update(command=request.request_id, error=None)
        self._save(history=True)
        try:
            if action == "drain" or action == "recheck" and state["stage"] == "draining":
                self._drain()
            elif action == "load":
                self._load()
            elif action in ("repair", "rollback"):
                self._recover(request, action)
            elif action == "cancel":
                self.document.update(next=None, target=None)
                self.live["challenge"] = _id()
            elif action in ("check", "recheck"):
                self._recheck(choices)
                if state["stage"] not in _ACTIVE:
                    allowed = self.document["authorized"]
                    state.update(stage="partial" if allowed else "checked", selected=allowed)
            elif action == "select":
                requested = set(choices) - _SKILL_CHECKS
                if not requested:
                    raise ReleaseError("invalid_selection")
                required = _dependencies(requested)
                if not required <= self._refresh():
                    raise ReleaseError("selection_unverified")
                state.update(selected=sorted(required), stage="selected")
            elif action == "open":
                self._admit(reboot=False)
            elif action == "ack":
                self.document["ack_pending"] = False
        except (ReleaseError, OSError) as exc:
            self.decision["challenge"] = _id()
            self.document["error"] = getattr(exc, "code", "release_io_failed")
            if self.live["stage"] == "opening":
                self.live.update(stage="checked", selected=[], opened=[])
                self.document.pop("opening_grant", None)
                self.document["authorized"] = []
            self._save(history=True)
            raise
        self.decision["challenge"] = _id()
        self.document["completed"] = request.request_id
        self._save(history=True)

    def _recover(self, request, action):
        # A failed drain still owns its old binding. A failed candidate load
        # already has its predecessor recorded in the same private journal.
        if action == "rollback" and self.document["next"] and self.document["kind"] == "rollback":
            # Resume the already identified predecessor after an interrupted
            # drain. A new decision must never retarget an existing rollback.
            self._drain()
            return
        binding = self.monitor.journal.confirmed
        if action == "rollback" and not self.document["next"]:
            binding = self.monitor.journal.managed_binding(self.document["fallback"])
        self.document.update(
            kind=action, target=binding._document(), ack_pending=False,
            next=self._snapshot(binding, request.request_id, self.live["commit"], "draining"),
        )
        self._drain()

    def _settled(self):
        if self.monitor.child and self.monitor.child.running:
            if self.resumed_drain:
                # The first new close can reconcile abandoned durable jobs.
                # Require both the same held process and an idle GPU first.
                if not self._owned():
                    raise ReleaseError("backend_owner_unverified")
                self.monitor._comfy_idle()
            self.monitor.child.admission("close", stopping=self.monitor._stopping, timeout=120)
            self.resumed_drain = False
        self.bundle.drain(self.store, self.monitor.journal.confirmed, self.settings,
                          dict(self.live, opened=self.document["drain_opened"]))
        self.monitor._comfy_idle()
        path = self.monitor._persisted_idle()
        # A dead child cannot testify that a previous publication settled.
        # Read its durable lock without expiring, clearing or renewing the lease.
        try:
            with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True, timeout=5)) as db:
                db.execute("PRAGMA trusted_schema=OFF")
                if db.execute("SELECT 1 FROM publish_settings WHERE active_attempt_id IS NOT NULL LIMIT 1").fetchone():
                    raise ReleaseError("active_publication")
                if db.execute(
                    "SELECT 1 FROM lora_training_jobs WHERE status IS NULL OR "
                    "status COLLATE BINARY NOT IN ('completed','failed','cancelled') LIMIT 1"
                ).fetchone():
                    raise ReleaseError("active_training")
        except sqlite3.Error:
            raise ReleaseError("durable_work_unknown") from None
        return path

    def _drain(self):
        if self.live["stage"] != "draining":
            self.document["drain_opened"] = self.live["opened"]
        self.document["authorized"] = []
        self.live.update(stage="draining", opened=[])
        self.decision["stage"] = "draining"
        self._save()
        database = self._settled()
        snapshot_database(database, self.store.private / ("drain-" + _id() + ".db"))
        self.decision["stage"] = "drained"

    def _load(self):
        old = self.monitor.journal.confirmed
        target = self.monitor.journal.managed_binding(self.document["target"])
        self._settled()
        # A persistent static listener can outlive the old Backend. Fence it
        # throughout verification and trial, including a same-commit repair.
        self._verified_activation = None
        self._write_status(self.path, self._mirror())
        self._verify(target)
        request_id = self.decision["request_id"]
        request = ReleaseRequest.from_document(self.store._read_claim(request_id)["request"], request_id)
        live_files = _working_files(old.checkout, _LIVE_SCOPES)
        atomic_json(self.store.private / ("handoff-" + _id() + ".json"), {
            "commit": old.commit, "epoch": self.live["epoch"],
            "files": {name: base64.b64encode(data).decode() for name, data in live_files.items()},
        })
        if self.document["kind"] == "release":
            carry_forward(self.store, request.export_id, old.checkout, old.commit, target.checkout)
        elif target != old:
            # Never modify the retained recovery checkout. Stage its exact Git
            # bytes in a fresh protected directory, including on a failed retry.
            target = self._rollback_copy(target)
            _apply(target.checkout, _working_files(target.checkout, _LIVE_SCOPES), live_files, _LIVE_SCOPES)
        before, migration = self._trial(target, request)
        database = self._settled()
        self.monitor._stop_child()
        if self.monitor.hooks.listeners(self.monitor.deployed["port"]):
            raise ReleaseError("backend_port_busy")
        if migration:
            apply_approved_migration(before, database, migration)
        if old != target:
            self.document["fallback"] = old._document()
        self.document.update(live=self.decision, next=None, target=None, drain_opened=[])
        self.live["stage"] = "loaded"
        self._verified_activation = (target.commit, self.live["epoch"])
        self._save(loaded=target)
        self._serve()
        try:
            self.monitor.child = self.monitor._start(target, held=True)
        except (ReleaseError, OSError):
            self.live["stage"] = "blocked"
            raise

    def _rollback_copy(self, binding):
        checkout = self.store.releases / _id()
        checkout.mkdir()
        self.store._git(checkout, "init", "--quiet", "--object-format=sha1", "--template=")
        self.store._git(checkout, "fetch", "--no-tags", "--no-recurse-submodules", "--no-write-fetch-head",
                        "--", binding.checkout.as_posix(), "HEAD:refs/staged/release", failure="git_fetch_failed")
        self.store._git(checkout, "checkout", "--quiet", "--detach", binding.commit,
                        failure="git_checkout_failed")
        self.store.verify_checkout(checkout, binding.commit, binding.tree)
        for directory in _LIVE_SCOPES:
            (checkout / directory).mkdir(parents=True, exist_ok=True)
        return Binding(binding.commit, binding.tree, checkout, True)

    @staticmethod
    def _proofs(rows, choices):
        return {row["id"]: (row["status"], row.get("observed"), row.get("source"))
                for row in rows if row["id"] in choices}

    def _refresh(self, choices=()):
        self._serve()
        try:
            observations = self.bundle.probe(self.store, self.monitor.journal.confirmed,
                                             self.settings, self.live)
        except (ReleaseError, OSError):
            observations = []
        state = self.live
        old = state["checks"]
        now = time.time()
        rows = {}
        for row in observations:
            key = row.get("id")
            if not _matches(_TOKEN, key):
                continue
            if key in rows or row.get("status") not in {"passed", "failed", "unverified", "paused", "disabled"}:
                rows[key] = None
            else:
                rows[key] = row
        if choices:
            affected = _dependencies(choices)
            affected.update(key for key in self.enabled if _dependencies([key]) & set(choices))
            for row in old:
                # Never hide a negative, missing or mismatched result
                # merely because the owner asked about a different capability.
                latest = rows.get(row["id"])
                if (row["id"] not in affected and latest and latest["status"] == "passed"
                        and latest.get("observed") == state["commit"]):
                    rows[row["id"]] = row
        owned = self.bundle_verified and self._owned()
        for key in set(rows) | set(self.enabled):
            row = rows.get(key)
            if (not row or (key == "backend" and not owned)
                    or (key in self.enabled and row["status"] == "passed" and row.get("observed") != state["commit"])):
                rows[key] = {
                    "id": key, "status": "unverified", "observed": None, "source": "launcher",
                    "reason": "missing_or_mismatched_evidence", "hint": "Recheck this capability.",
                    "checked_at": now,
                }
        state["checks"] = [rows[key] for key in sorted(rows)]
        passed = {key for key in self.enabled if rows[key]["status"] == "passed"}
        if state["stage"] == "selected":
            chosen = state["selected"]
            if (not set(chosen) <= passed or self._proofs(old, chosen) != self._proofs(state["checks"], chosen)):
                state.update(stage="partial" if self.document["authorized"] else "checked",
                             selected=self.document["authorized"], challenge=_id())
                self.document["error"] = "release_proof_changed"
        # A probe may revoke a permit. A positive probe alone can never grant
        # one, including when a previously acknowledged worker comes back.
        state["opened"] = _eligible(state["opened"], passed)
        if state["stage"] in _ACTIVE:
            state["stage"] = "open" if state["opened"] == self.permits else "partial"
        return passed

    def _recheck(self, choices=()):
        passed = self._refresh(choices)
        if self.document["authorized"]:
            proposed = _eligible(self.document["authorized"], passed)
            self.live["opened"] = self._open_prepared(proposed, new_grant=False)
            if self.live["stage"] in _ACTIVE:
                self.live["stage"] = "open" if self.live["opened"] == self.permits else "partial"

    def _acknowledged(self, proposed, field):
        # Check the live child and the exact snapshot it read. In particular
        # a preflight cannot stand in for actual worker startup.
        deadline = time.monotonic() + _ACK_TIMEOUT
        while self._owned() and not self.monitor._stopping():
            try:
                status = self.monitor.hooks.get_json(self.monitor.deployed["port"], "/api/system/release")
                ready = status.get(field)
                if (status.get("loaded_commit") != self.live["commit"] or
                        status.get("loaded_epoch") != self.live["epoch"] or
                        status.get("request_id") != self.live["request_id"] or
                        status.get("challenge") != self.live["challenge"] or not isinstance(ready, list)):
                    return []
                admitted = _eligible(proposed, set(ready))
            except (OSError, ValueError, TypeError, AttributeError, http.client.HTTPException):
                return []
            if admitted == proposed or time.monotonic() >= deadline:
                return admitted
            time.sleep(0.25)
        return []

    def _open_prepared(self, proposed, *, new_grant):
        # Refresh the public proofs with the existing permissions only. During
        # first admission this is opening with no previous permits.
        self._publish()
        prepared = self._acknowledged(proposed, "prepared") if proposed else []
        if not prepared:
            return []
        if new_grant:
            # An interruption before final acknowledgement still boots held.
            # The private grant must precede every newly permitted effect.
            self.document["opening_grant"] = prepared
            self._save(history=True)
        elif not set(prepared) <= set(self.document["authorized"]):
            raise ReleaseError("unapproved_capability")
        provisional = dict(self._mirror(), stage="partial", opened=prepared)
        if prepared != self.live["opened"]:
            self._write_status(self.path, provisional)
        acknowledged = self._acknowledged(prepared, "admitted")
        if acknowledged != prepared:
            self._write_status(self.path, dict(provisional, opened=acknowledged))
        self.document.pop("opening_grant", None)
        return acknowledged

    def _admit(self, *, reboot):
        state = self.live
        requested = self.document["authorized"] if reboot else state["selected"]
        if not reboot:
            self._verify_live()
        passed = self._refresh()
        if not reboot and (state["stage"] != "selected" or not set(requested) <= passed):
            raise ReleaseError("release_proof_changed")
        if not self._owned():
            raise ReleaseError("backend_owner_unverified")
        if not reboot:
            retained = sorted(set(state["opened"]) & set(requested) & set(self.document["authorized"]))
            state.update(stage="opening", opened=retained)
            self.document["authorized"] = []
            self._save(history=True)
        else:
            state["opened"] = []
        self.monitor.child.admission("open", stopping=self.monitor._stopping, timeout=45)
        passed = self._refresh()
        proposed = _eligible(requested, passed)
        acknowledged = self._open_prepared(proposed, new_grant=not reboot)
        state["opened"] = acknowledged
        if not reboot:
            self.document.update(authorized=acknowledged, ack_pending=True)
        if not reboot or state["stage"] in _ACTIVE:
            state["stage"] = "open" if acknowledged == self.permits else "partial"
        if proposed != acknowledged:
            self.document["error"] = "admission_incomplete"
