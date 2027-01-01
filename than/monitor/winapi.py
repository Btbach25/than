"""Every Win32 call through ctypes lives here.

Each function returns a safe value off Windows or when the call fails, so callers never need to
check the operating system.
"""

from __future__ import annotations

import ctypes
import logging
from ctypes import wintypes
from functools import cache
from typing import Any

log = logging.getLogger(__name__)

_TICK_RANGE = 1 << 32  # GetTickCount wraps to 0 after about 49.7 days
_TICK_JITTER_MS = 60_000

_SM_CMONITORS = 80
_MOD_CTRL_ALT_ONCE = 0x0001 | 0x0002 | 0x4000  # holding it down doesn't repeat
_QUNS_BUSY = 2
_QUNS_RUNNING_D3D_FULL_SCREEN = 3
_QUNS_PRESENTATION_MODE = 4
_FULLSCREEN_STATES = frozenset({_QUNS_BUSY, _QUNS_RUNNING_D3D_FULL_SCREEN, _QUNS_PRESENTATION_MODE})


class _LastInputInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint32), ("dwTime", ctypes.c_uint32)]


@cache
def _function(dll: str, name: str, restype: Any, *argtypes: Any) -> Any | None:
    """A typed Win32 function, or None if this PC doesn't have it."""
    loader = getattr(ctypes, "WinDLL", None)
    if loader is None:
        return None
    try:
        func = getattr(loader(dll), name)
    except (OSError, AttributeError) as exc:
        log.warning("Could not load %s.%s: %s", dll, name, exc)
        return None
    func.restype = restype
    func.argtypes = list(argtypes)
    return func


def idle_seconds() -> float:
    """Seconds since the last input. Reads a single timestamp and never learns which key it was."""
    last_input = _function("user32", "GetLastInputInfo", wintypes.BOOL, ctypes.POINTER(_LastInputInfo))
    tick_count = _function("kernel32", "GetTickCount", wintypes.DWORD)
    if last_input is None or tick_count is None:
        return 0.0
    info = _LastInputInfo(cbSize=ctypes.sizeof(_LastInputInfo))
    try:
        if not last_input(ctypes.byref(info)):
            return 0.0
        elapsed = (tick_count() - info.dwTime) % _TICK_RANGE
    except OSError:
        return 0.0
    # An input a few ms ahead of the clock would wrap to nearly 49.7 days: treat it as just now
    if elapsed > _TICK_RANGE - _TICK_JITTER_MS:
        return 0.0
    return elapsed / 1000


def is_fullscreen_app() -> bool:
    """True when Windows reports a game, full-screen video or presentation mode."""
    query = _function("shell32", "SHQueryUserNotificationState", ctypes.c_long, ctypes.POINTER(ctypes.c_int))
    if query is None:
        return False
    state = ctypes.c_int(0)
    try:
        hresult = query(ctypes.byref(state))
    except OSError:
        return False
    return hresult == 0 and state.value in _FULLSCREEN_STATES


def screen_count() -> int | None:
    """How many displays the desktop is spread over."""
    metrics = _function("user32", "GetSystemMetrics", ctypes.c_int, ctypes.c_int)
    return (metrics(_SM_CMONITORS) or None) if metrics else None


def register_hotkey(hotkey_id: int) -> bool:
    """Ask Windows to report Ctrl+Alt+M to this thread. False if another app has it."""
    register = _function(
        "user32", "RegisterHotKey", wintypes.BOOL, wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT
    )
    return bool(register and register(None, hotkey_id, _MOD_CTRL_ALT_ONCE, ord("M")))


def unregister_hotkey(hotkey_id: int) -> None:
    if remove := _function("user32", "UnregisterHotKey", wintypes.BOOL, wintypes.HWND, ctypes.c_int):
        remove(None, hotkey_id)


def short_path(path: str) -> str:
    """The space-free 8.3 name of an existing path, or the path itself if there isn't one."""
    query = _function(
        "kernel32", "GetShortPathNameW", wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPWSTR, wintypes.DWORD
    )
    if query is None:
        return path
    buffer = ctypes.create_unicode_buffer(1024)
    try:
        length = query(path, buffer, len(buffer))
    except OSError:
        return path
    return buffer.value if 0 < length < len(buffer) else path
