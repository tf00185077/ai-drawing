"""Win32 file operations used by the private delivery journal."""
import ctypes
from ctypes import wintypes
import msvcrt
import os
from pathlib import Path

from .config import path_key


_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
_open = _kernel32.CreateFileW
_open.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID,
    wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]
_open.restype = wintypes.HANDLE
_close = _kernel32.CloseHandle
_close.argtypes = [wintypes.HANDLE]
_close.restype = wintypes.BOOL
_final_path = _kernel32.GetFinalPathNameByHandleW
_final_path.argtypes = [wintypes.HANDLE, wintypes.LPWSTR, wintypes.DWORD, wintypes.DWORD]
_final_path.restype = wintypes.DWORD
_move = _kernel32.MoveFileExW
_move.argtypes = [wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD]
_move.restype = wintypes.BOOL

_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_SHARE_READ_WRITE = 0x3  # Deny delete/rename while the owner holds its handle.
_OPEN_EXISTING = 3
_OPEN_ALWAYS = 4
_OPEN_REPARSE_POINT = 0x00200000
_REPLACE_EXISTING = 0x1
_WRITE_THROUGH = 0x8


def open_state_file(path: Path, owner: bool) -> int:
    handle = _open(str(path), _GENERIC_READ | (_GENERIC_WRITE if owner else 0),
                   _SHARE_READ_WRITE, None, _OPEN_ALWAYS if owner else _OPEN_EXISTING,
                   _OPEN_REPARSE_POINT, None)
    if handle == wintypes.HANDLE(-1).value:
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        # Check the actual opened path, including intermediate directory swaps.
        buffer = ctypes.create_unicode_buffer(32768)
        size = _final_path(handle, buffer, len(buffer), 0)
        if not 0 < size < len(buffer):
            raise OSError("state handle path unavailable")
        if path_key(buffer.value) != path_key(path):
            raise OSError("state handle path mismatch")
        return msvcrt.open_osfhandle(handle, os.O_BINARY | (os.O_RDWR if owner else os.O_RDONLY))
    except BaseException:
        _close(handle)
        raise


def durable_replace(temporary: Path, path: Path) -> None:
    if not _move(str(temporary), str(path), _REPLACE_EXISTING | _WRITE_THROUGH):
        raise ctypes.WinError(ctypes.get_last_error())
