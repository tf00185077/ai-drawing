"""Startup checks and foreground service supervision for the Windows deployment."""
from __future__ import annotations

import argparse
import contextlib
import ctypes
import http.client
import ipaddress
import itertools
import json
import os
from pathlib import Path
import runpy
import signal
import socket
import sqlite3
import struct
import subprocess
import sys
import tempfile
import time
from ctypes import wintypes


def emit(**event):
    print(json.dumps(event, ensure_ascii=True), flush=True)


def win_function(library, name, result, *args):
    func = getattr(library, name)
    func.argtypes = args
    func.restype = result
    return func


def listeners(port):
    """Return local addresses/PIDs for all TCP listeners on this port, IPv4 and IPv6."""
    get_table = win_function(
        ctypes.WinDLL("iphlpapi"), "GetExtendedTcpTable", wintypes.DWORD,
        ctypes.c_void_p, ctypes.POINTER(wintypes.DWORD), wintypes.BOOL,
        wintypes.DWORD, wintypes.DWORD, wintypes.DWORD,
    )
    result = []
    for family, row in ((socket.AF_INET, struct.Struct("<6I")),
                        (socket.AF_INET6, struct.Struct("<16sII16sIIII"))):
        size = wintypes.DWORD()
        buffer = None
        while True:
            status = get_table(buffer, ctypes.byref(size), False, family, 3, 0)
            if status == 0:
                break
            if status != 122:  # ERROR_INSUFFICIENT_BUFFER
                raise ctypes.WinError(status)
            buffer = ctypes.create_string_buffer(size.value)
        count, = struct.unpack_from("<I", buffer)
        for index in range(count):
            entry = row.unpack_from(buffer, 4 + index * row.size)
            if socket.ntohs(entry[2] & 0xffff) == port:
                address = struct.pack("<I", entry[1]) if family == socket.AF_INET else entry[0]
                result.append((str(ipaddress.ip_address(address)), entry[-1]))
    return result


@contextlib.contextmanager
def child_job():
    """Windows closes this job on supervisor death and cleans up its child tree."""
    # JOBOBJECT_EXTENDED_LIMIT_INFORMATION holds the basic limits, 6 IO
    # counters and four size_t fields. Use field types to preserve native alignment.
    class BasicLimits(ctypes.Structure):
        _fields_ = [
            ("per_process_time", ctypes.c_int64), ("per_job_time", ctypes.c_int64),
            ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
            ("max_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
            ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD),
            ("schedule", wintypes.DWORD),
        ]

    class ExtendedLimits(ctypes.Structure):
        _fields_ = [("basic", BasicLimits), ("io", ctypes.c_uint64 * 6),
                    ("memory", ctypes.c_size_t * 4)]

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    handle = wintypes.HANDLE
    create = win_function(kernel, "CreateJobObjectW", handle, ctypes.c_void_p, wintypes.LPCWSTR)
    close = win_function(kernel, "CloseHandle", wintypes.BOOL, handle)
    set_info = win_function(kernel, "SetInformationJobObject", wintypes.BOOL, handle,
                            ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
    assign = win_function(kernel, "AssignProcessToJobObject", wintypes.BOOL, handle, handle)
    job = create(None, None)
    if not job:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        limits = ExtendedLimits()
        limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        if not set_info(job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            raise ctypes.WinError(ctypes.get_last_error())

        def attach(child):
            # Popen retains this native process handle, including across PID reuse.
            if not assign(job, int(child._handle)):
                raise ctypes.WinError(ctypes.get_last_error())

        yield attach
    finally:
        close(job)


def service_access(name):
    """Test each requested access independently without changing SCM state."""
    advapi = ctypes.WinDLL("advapi32", use_last_error=True)
    handle = wintypes.HANDLE
    open_manager = win_function(advapi, "OpenSCManagerW", handle,
                                wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD)
    open_service = win_function(advapi, "OpenServiceW", handle, handle, wintypes.LPCWSTR, wintypes.DWORD)
    close = win_function(advapi, "CloseServiceHandle", wintypes.BOOL, handle)
    manager = open_manager(None, None, 1)
    if not manager:
        raise ctypes.WinError(ctypes.get_last_error())
    result = {}
    try:
        for label, bit in (("QUERY_STATUS", 4), ("START", 16), ("STOP", 32), ("CHANGE_CONFIG", 2)):
            service = open_service(manager, name, bit)
            if service:
                close(service)
            else:
                error = ctypes.get_last_error()
                if error != 5:  # a missing service is an error, not an ACL verdict
                    raise ctypes.WinError(error)
            result[label] = bool(service)
    finally:
        close(manager)
    emit(service=name, **result)


def absolute(value):
    path = Path(value)
    if not path.is_absolute():
        raise ValueError(f"Expected an absolute path, got {path}")
    return path


def check_storage(config):
    for name in config["required_files"]:
        with absolute(name).open("rb") as source:
            source.read(1)
    for name in config["writable_dirs"]:
        with tempfile.NamedTemporaryFile(dir=absolute(name), prefix=".aidraw-write-") as trial:
            trial.write(b"ok")
            trial.flush()
    for name in config["hardlink_dirs"]:
        # Exercise the actual publication directory. Creating a subdirectory
        # may be allowed even when creating a file in its parent is denied.
        with tempfile.NamedTemporaryFile(dir=absolute(name), prefix=".aidraw-link-",
                                         delete=False) as trial:
            source = Path(trial.name)
        linked = source.with_name(source.name + ".linked")
        try:
            os.link(source, linked)
            try:
                if not source.samefile(linked):
                    raise RuntimeError(f"Hard-link preflight failed in {name}")
            finally:
                linked.unlink()
        finally:
            source.unlink()


def get_json(port, path):
    # A direct connection rules out proxy/redirect routing off the local endpoint.
    with contextlib.closing(http.client.HTTPConnection("127.0.0.1", port, timeout=2)) as conn:
        conn.request("GET", path)
        response = conn.getresponse()
        if response.status != 200:
            raise ValueError(f"{path} returned HTTP {response.status}")
        limit = 1024 * 1024
        document = response.read(limit + 1)
        if len(document) > limit:
            raise ValueError(f"{path} response exceeded 1 MiB")
        return json.loads(document)


def check_http(role, port):
    if role == "comfy":
        devices = get_json(port, "/system_stats")["devices"]
        if any(device.get("type") == "cuda" and "RTX 4070 Ti" in device.get("name", "")
               for device in devices):
            return
        raise ValueError("ComfyUI has not reported the RTX 4070 Ti CUDA device")
    if get_json(port, "/health").get("status") != "healthy":
        raise ValueError("Backend health is not ready")
    gallery = get_json(port, "/api/gallery/?limit=1")
    if type(gallery.get("total")) is not int or not isinstance(gallery.get("items"), list):
        raise ValueError("Backend did not return a database-backed Gallery result")


@contextlib.contextmanager
def startup_lock(port):
    """Serialize service and interactive starts even before the child binds."""
    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    create = win_function(kernel, "CreateMutexW", wintypes.HANDLE, ctypes.c_void_p,
                          wintypes.BOOL, wintypes.LPCWSTR)
    close = win_function(kernel, "CloseHandle", wintypes.BOOL, wintypes.HANDLE)
    ctypes.set_last_error(0)
    handle = create(None, False, rf"Global\AIDrawingServicePort{port}")
    error = ctypes.get_last_error()
    if not handle:
        raise ctypes.WinError(error)
    try:
        if error == 183:  # ERROR_ALREADY_EXISTS
            raise RuntimeError(f"Another supervisor already holds port {port}")
        yield
    finally:
        close(handle)


def supervise(role, config, managed_release=None):
    port = config["port"]
    if type(port) is not int or not 0 < port < 65536:
        raise ValueError("Expected a TCP port in [1, 65535]")
    with startup_lock(port):
        if existing := listeners(port):
            raise RuntimeError(f"Port {port} is already owned by {existing}")
        if managed_release is None:
            run_child(role, port, config)
        else:
            monitor, hooks = managed_release
            monitor.run(config, hooks)


def run_child(role, port, config):
    argv = config["args"]
    absolute(argv[0])
    cwd = absolute(config["cwd"])
    check_storage(config)
    stop = False

    def stopping(_signal, _frame):
        nonlocal stop
        stop = True

    # WinSW sends Ctrl+C to the shared console. The child receives it directly
    # and can drain its workers while the supervisor waits.
    signal.signal(signal.SIGINT, stopping)
    signal.signal(signal.SIGBREAK, stopping)
    environment = {**os.environ, **config["env"], "PYTHONNOUSERSITE": "1"}
    with child_job() as attach:
        child = subprocess.Popen(argv, cwd=cwd, env=environment)
        try:
            attach(child)
            emit(event="starting", role=role, port=port, pid=child.pid)
            end = time.monotonic() + 180
            detail = "waiting for the child listener"
            while not stop:
                if child.poll() is not None:
                    raise RuntimeError(f"{role} child exited during startup with code {child.returncode}")
                owners = listeners(port)
                if owners:
                    if owners != [("127.0.0.1", child.pid)]:
                        raise RuntimeError(f"Unexpected listener on port {port}: {owners}")
                    try:
                        check_http(role, port)
                    except (ValueError, KeyError, TypeError, AttributeError, OSError, http.client.HTTPException) as exc:
                        detail = str(exc)
                    else:
                        if child.poll() is None and listeners(port) == owners:
                            emit(event="ready", role=role, port=port, pid=child.pid)
                            break
                if time.monotonic() >= end:
                    raise RuntimeError(f"{role} startup timed out: {detail}")
                time.sleep(0.5)
            # Startup has succeeded. A slow HTTP response during a job is no
            # reason to terminate it. Only the tracked child exit ends service.
            while not stop and child.poll() is None:
                time.sleep(0.25)
            if not stop:
                raise RuntimeError(f"{role} child exited unexpectedly with code {child.returncode}")
            try:
                child.wait(timeout=35)
            except subprocess.TimeoutExpired:
                emit(event="stop-timeout", role=role, pid=child.pid)
        finally:
            if child.poll() is None:
                child.terminate()
                child.wait(timeout=5)


def load_release_monitor():
    install_path = Path(__file__).resolve().parent
    options = install_path / "windows-release.json"
    try:
        options.stat()
    except FileNotFoundError:
        return None
    # WinSW runs Python with -I. Only the administrator-managed launcher
    # directory is added, never the operator's inbox or a release checkout.
    sys.path.insert(0, str(install_path))
    try:
        from release_child import RuntimeHooks
        from release_monitor import ReleaseMonitor

        monitor = ReleaseMonitor(options, emit, process_job=child_job)
        hooks = RuntimeHooks(startup_lock, child_job, listeners, check_storage,
                             get_json, check_http,
                             lambda path: check_idle_database(path, unified=monitor.unified is not None),
                             emit)
        return monitor, hooks
    except Exception as error:
        emit(event="release_management_disabled", error_type=type(error).__name__)
        # Once installed, the protected journal, not the bootstrap manifest,
        # owns the live binding. Never silently select the legacy executable.
        raise RuntimeError("Installed release management could not be loaded") from None
    finally:
        sys.path.pop(0)


@contextlib.contextmanager
def database(path):
    uri = absolute(path).as_uri() + "?mode=ro"
    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=5)) as db:
        db.execute("PRAGMA query_only = ON")
        db.execute("BEGIN")
        status = db.execute("PRAGMA quick_check").fetchall()
        if status != [("ok",)]:
            raise RuntimeError(f"SQLite quick_check failed for {path}")
        yield db


def require_idle_jobs(db, database_role, *, unified=False):
    # Only registration reconciliation records an explicit interrupted outcome.
    # Historical LoRA queue entries have a separate live trainer dispatch check.
    for table in ("resource_registration_jobs", "download_jobs", "download_components",
                  "generation_batches", "generation_batch_members"):
        terminal = ("completed", "failed")
        if unified and table == "resource_registration_jobs":
            terminal += ("interrupted",)
        placeholders = ",".join("?" for _ in terminal)
        active = db.execute(
            f"SELECT 1 FROM {table} WHERE status IS NULL OR "
            f"status COLLATE BINARY NOT IN ({placeholders}) LIMIT 1", terminal
        ).fetchone()
        if active:
            raise RuntimeError(f"{database_role} has unfinished or unknown job status in {table}")
    # An incumbent may predate series. Paused runs, queued rows and reviews can
    # survive a release. A held GPU slot must drain before the database moves.
    if db.execute("SELECT 1 FROM sqlite_schema WHERE type='table' AND name='series_attempts'").fetchone():
        if db.execute("SELECT 1 FROM series_attempts WHERE slot IS NOT NULL LIMIT 1").fetchone():
            raise RuntimeError(f"{database_role} has an active series attempt")


def check_idle_database(path, *, unified=False):
    with database(path) as current:
        require_idle_jobs(current, "Incumbent", unified=unified)


def compare_databases(old, backup, candidate):
    with database(old) as left, database(backup) as right, database(candidate) as next_db:
        require_idle_jobs(left, "Incumbent")
        require_idle_jobs(next_db, "Candidate")
        schema = "SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name"
        definitions = left.execute(schema).fetchall()
        if definitions != right.execute(schema).fetchall():
            raise RuntimeError("Incumbent and migration backup have different schemas")
        for kind, name, _, definition in definitions:
            if kind != "table":
                continue
            table = '"' + name.replace('"', '""') + '"'
            # A SQLite backup preserves every rowid, including unaliased rowids.
            # WITHOUT ROWID tables are ordered by their declared primary key.
            if "WITHOUT ROWID" in definition.upper():
                keys = sorted((col[5], col[1]) for col in left.execute(f"PRAGMA table_info({table})") if col[5])
                order = ", ".join('"' + key.replace('"', '""') + '"' for _, key in keys)
                query = f"SELECT * FROM {table} ORDER BY {order}"
            else:
                query = f"SELECT rowid, * FROM {table} ORDER BY rowid"
            missing = object()
            for a, b in itertools.zip_longest(left.execute(query), right.execute(query), fillvalue=missing):
                if a != b or any(type(x) is not type(y) for x, y in zip(a, b)):
                    raise RuntimeError(f"Incumbent and migration backup differ in table {name}")
    emit(incumbent_matches_backup=True, candidate_quick_check="ok", durable_jobs_idle=True)


def backup_database(source, destination):
    target = absolute(destination)
    if target.exists():
        raise FileExistsError(target)
    fd, name = tempfile.mkstemp(dir=target.parent, prefix=".aidraw-backup-", suffix=".db")
    os.close(fd)
    scratch = Path(name)
    try:
        deadline = time.monotonic() + 120

        def progress(_status, _left, _total):
            if time.monotonic() >= deadline:
                raise TimeoutError("SQLite backup exceeded 120 seconds")

        with database(source) as db, contextlib.closing(sqlite3.connect(scratch)) as copy:
            db.backup(copy, pages=128, progress=progress)
        with database(scratch):
            pass
        # On Windows rename atomically publishes the file and refuses to replace
        # an existing destination, even if another caller wins after our check.
        os.rename(scratch, target)
    finally:
        scratch.unlink(missing_ok=True)
    emit(backup=str(target), quick_check="ok")


def main():
    if sys.argv[1:2] == ["comfy-bootstrap"]:
        comfy, packages = map(absolute, sys.argv[2:4])
        main_file = comfy / "main.py"
        if not packages.is_dir():
            raise FileNotFoundError(packages)
        sys.path[:0] = [str(packages), str(comfy)]
        sys.argv = [str(main_file), *sys.argv[4:]]
        runpy.run_path(str(main_file), run_name="__main__")
        return
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run")
    run.add_argument("role", choices=("backend", "comfy"))
    run.add_argument("config", type=Path)
    check = commands.add_parser("check-databases")
    for key in ("old", "backup", "candidate"):
        check.add_argument(key)
    idle = commands.add_parser("check-idle-db")
    idle.add_argument("path")
    copy = commands.add_parser("backup")
    copy.add_argument("source")
    copy.add_argument("destination")
    access = commands.add_parser("service-access")
    access.add_argument("name")
    args = parser.parse_args()
    if args.command == "run":
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        managed_release = load_release_monitor() if args.role == "backend" else None
        supervise(args.role, config[args.role], managed_release)
    elif args.command == "backup":
        backup_database(args.source, args.destination)
    elif args.command == "check-databases":
        compare_databases(args.old, args.backup, args.candidate)
    elif args.command == "check-idle-db":
        check_idle_database(args.path)
        emit(state="idle")
    else:
        service_access(args.name)


if __name__ == "__main__":
    try:
        main()
    except Exception as error:
        emit(event="failed", error=str(error))
        sys.exit(1)
