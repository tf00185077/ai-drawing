"""Start a Windows trainer inside its own process job before it can spawn children."""

import ctypes
import subprocess
import sys
from ctypes import wintypes
from threading import Lock
from time import monotonic, sleep


class _BasicLimits(ctypes.Structure):
    _fields_ = [
        ("per_process_time", ctypes.c_int64), ("per_job_time", ctypes.c_int64),
        ("flags", wintypes.DWORD), ("min_working_set", ctypes.c_size_t),
        ("max_working_set", ctypes.c_size_t), ("active_processes", wintypes.DWORD),
        ("affinity", ctypes.c_size_t), ("priority", wintypes.DWORD), ("schedule", wintypes.DWORD),
    ]


class _ExtendedLimits(ctypes.Structure):
    _fields_ = [("basic", _BasicLimits), ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]


class _Accounting(ctypes.Structure):
    _fields_ = [
        ("times", ctypes.c_int64 * 4), ("page_faults", wintypes.DWORD),
        ("total_processes", wintypes.DWORD), ("active_processes", wintypes.DWORD),
        ("terminated_processes", wintypes.DWORD),
    ]


_kernel = ctypes.WinDLL("kernel32", use_last_error=True)
_handle = wintypes.HANDLE


def _bind(name, result, *args):
    function = getattr(_kernel, name)
    function.argtypes = args
    function.restype = result
    return function


_create = _bind("CreateJobObjectW", _handle, ctypes.c_void_p, wintypes.LPCWSTR)
_close = _bind("CloseHandle", wintypes.BOOL, _handle)
_set_info = _bind("SetInformationJobObject", wintypes.BOOL, _handle, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD)
_query = _bind("QueryInformationJobObject", wintypes.BOOL, _handle, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p)
_assign = _bind("AssignProcessToJobObject", wintypes.BOOL, _handle, _handle)
_terminate = _bind("TerminateJobObject", wintypes.BOOL, _handle, wintypes.UINT)

_GATE = """\
import subprocess
import sys

if sys.stdin.buffer.read(1) != b'1':
    sys.exit(1)
sys.exit(subprocess.call(sys.argv[1:], stdin=subprocess.DEVNULL))
"""


def _check(value):
    if not value:
        raise ctypes.WinError(ctypes.get_last_error())


class WindowsTrainerProcess(subprocess.Popen[str]):
    def __init__(self, argv: tuple[str, ...], *, cwd: str, env: dict[str, str]):
        self._job_lock = Lock()
        self._job_handle = _create(None, None)
        _check(self._job_handle)
        try:
            limits = _ExtendedLimits()
            limits.basic.flags = 0x2000  # JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
            _check(_set_info(self._job_handle, 9, ctypes.byref(limits), ctypes.sizeof(limits)))
            super().__init__(
                (sys.executable, "-I", "-S", "-c", _GATE, *argv),
                cwd=cwd, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, text=True,
            )
        except BaseException:
            self._close_job()
            raise
        try:
            # Popen retains the process handle, so assignment cannot target a reused PID.
            _check(_assign(self._job_handle, int(self._handle)))
            with self.stdin:
                self.stdin.write("1")
        except BaseException:
            self._close_job()
            super().terminate()
            super().wait()
            raise

    def _close_job(self):
        _close(self._job_handle)
        self._job_handle = None

    def _active_processes(self):
        info = _Accounting()
        _check(_query(self._job_handle, 1, ctypes.byref(info), ctypes.sizeof(info), None))
        return info.active_processes

    def terminate(self):
        with self._job_lock:
            if self._job_handle is not None:
                _check(_terminate(self._job_handle, 1))

    kill = terminate

    def wait(self, timeout=None):
        deadline = monotonic() + timeout if timeout is not None else None
        code = super().wait(timeout)
        with self._job_lock:
            if self._job_handle is not None:
                if self._active_processes():
                    _check(_terminate(self._job_handle, 1))
                while self._active_processes():
                    if deadline is not None and monotonic() >= deadline:
                        raise subprocess.TimeoutExpired(self.args, timeout)
                    sleep(0.01)
                self._close_job()
        return code
