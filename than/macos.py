"""Every macOS call through ctypes lives here. Only official system frameworks, and no extra permissions.

Each function returns a safe value off macOS or when a call fails, so callers never need to check.
"""

from __future__ import annotations

import ctypes
import logging
import struct
import sys
from functools import cache
from typing import Any

log = logging.getLogger(__name__)

ON_MAC = sys.platform == "darwin"

_FRAMEWORKS = "/System/Library/Frameworks/{0}.framework/{0}"
_ANY_INPUT = 0xFFFFFFFF
_ON_SCREEN_NO_DESKTOP = 1 | 16
_CF_INT64 = 4
_REACHABLE, _NEEDS_CONNECTION = 1 << 1, 1 << 2
_ACCESSORY_APP = 1  # no Dock icon, no menu bar
# on every space, not swept away by "show desktop", allowed next to full-screen apps
_STAY_PUT = 1 | 1 << 4 | 1 << 8


class _Rect(ctypes.Structure):
    _fields_ = [(name, ctypes.c_double) for name in ("x", "y", "width", "height")]


@cache
def _function(framework: str, name: str, restype: Any, *argtypes: Any) -> Any | None:
    if not ON_MAC:
        return None
    path = "/usr/lib/libobjc.A.dylib" if framework == "objc" else _FRAMEWORKS.format(framework)
    try:
        func = getattr(ctypes.CDLL(path), name)
    except (OSError, AttributeError) as exc:
        log.warning("Could not load %s.%s: %s", framework, name, exc)
        return None
    # A fresh prototype, because objc_msgSend is needed with several signatures.
    return ctypes.CFUNCTYPE(restype, *argtypes)(ctypes.cast(func, ctypes.c_void_p).value)


# --- measurements ---


def idle_seconds() -> float:
    """Seconds since the last input. The system returns only this number, never which key it was."""
    query = _function(
        "ApplicationServices",
        "CGEventSourceSecondsSinceLastEventType",
        ctypes.c_double,
        ctypes.c_int32,
        ctypes.c_uint32,
    )
    return max(0.0, query(0, _ANY_INPUT)) if query else 0.0


def is_online() -> bool | None:
    """Whether there is a route to the internet. Asks the system's network settings and sends nothing."""
    create = _function(
        "SystemConfiguration",
        "SCNetworkReachabilityCreateWithAddress",
        ctypes.c_void_p,
        ctypes.c_void_p,
        ctypes.c_char_p,
    )
    flags_of = _function(
        "SystemConfiguration",
        "SCNetworkReachabilityGetFlags",
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.POINTER(ctypes.c_uint32),
    )
    if not create or not flags_of:
        return None
    anywhere = ctypes.create_string_buffer(struct.pack("BB14x", 16, 2), 16)  # sockaddr_in for 0.0.0.0
    target = create(None, ctypes.cast(anywhere, ctypes.c_char_p))
    if not target:
        return None
    flags = ctypes.c_uint32()
    known = flags_of(target, ctypes.byref(flags))
    _release(target)
    return bool(flags.value & _REACHABLE and not flags.value & _NEEDS_CONNECTION) if known else None


def heat_level() -> int | None:
    """How hot the Mac says it is: 0 normal, 1 fair, 2 serious, 3 critical. There is no official °C."""
    info = _send(_class("NSProcessInfo"), "processInfo")
    return _send(info, "thermalState", restype=ctypes.c_long) if info else None


def is_fullscreen_app() -> bool:
    """Whether an ordinary window covers a whole display. Uses window sizes, never titles or pictures."""
    list_windows = _function(
        "ApplicationServices",
        "CGWindowListCopyWindowInfo",
        ctypes.c_void_p,
        ctypes.c_uint32,
        ctypes.c_uint32,
    )
    count = _function("CoreFoundation", "CFArrayGetCount", ctypes.c_long, ctypes.c_void_p)
    item = _function(
        "CoreFoundation", "CFArrayGetValueAtIndex", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long
    )
    if not list_windows or not count or not item:
        return False
    windows = list_windows(_ON_SCREEN_NO_DESKTOP, 0)
    if not windows:
        return False
    try:
        displays = _displays()
        return any(_window_rect(item(windows, i)) in displays for i in range(count(windows)))
    finally:
        _release(windows)


def screen_count() -> int | None:
    """How many displays are in use."""
    return len(_displays()) or None


def _window_rect(window: int) -> tuple[float, ...] | None:
    """The bounds of an ordinary window. None for menus, the Dock and other special layers."""
    lookup = _function(
        "CoreFoundation", "CFDictionaryGetValue", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )
    to_number = _function(
        "CoreFoundation", "CFNumberGetValue", ctypes.c_bool, ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p
    )
    to_rect = _function(
        "ApplicationServices",
        "CGRectMakeWithDictionaryRepresentation",
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )
    layer, rect = ctypes.c_int64(), _Rect()
    number = lookup(window, _cg_string("kCGWindowLayer"))
    if not number or not to_number(number, _CF_INT64, ctypes.byref(layer)) or layer.value:
        return None
    bounds = lookup(window, _cg_string("kCGWindowBounds"))
    if not bounds or not to_rect(bounds, ctypes.byref(rect)):
        return None
    return rect.x, rect.y, rect.width, rect.height


def _displays() -> set[tuple[float, ...]]:
    active = _function(
        "ApplicationServices",
        "CGGetActiveDisplayList",
        ctypes.c_int32,
        ctypes.c_uint32,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )
    bounds = _function("ApplicationServices", "CGDisplayBounds", _Rect, ctypes.c_uint32)
    ids, found = (ctypes.c_uint32 * 16)(), ctypes.c_uint32()
    if not active or not bounds or active(16, ids, ctypes.byref(found)):
        return set()
    rects = [bounds(ids[i]) for i in range(found.value)]
    return {(r.x, r.y, r.width, r.height) for r in rects}


@cache
def _cg_string(name: str) -> int | None:
    library = ctypes.CDLL(_FRAMEWORKS.format("ApplicationServices"))
    return ctypes.c_void_p.in_dll(library, name).value


def _release(thing: int) -> None:
    _function("CoreFoundation", "CFRelease", None, ctypes.c_void_p)(thing)


# --- windows ---


def hide_from_dock() -> None:
    """Than lives in the menu bar and on the screen, not in the Dock."""
    app = _send(_class("NSApplication"), "sharedApplication")
    _send(app, "setActivationPolicy:", _ACCESSORY_APP, restype=ctypes.c_bool, argtypes=[ctypes.c_long])


def activate() -> None:
    """Bring Than's own windows to the front, because an app without a Dock icon isn't activated by itself."""
    app = _send(_class("NSApplication"), "sharedApplication")
    _send(app, "activateIgnoringOtherApps:", True, restype=None, argtypes=[ctypes.c_bool])


def show_on_every_space(view: int) -> None:
    """Keep a window visible on every desktop and next to full-screen apps. `view` is QWidget.winId()."""
    window = _send(view, "window") if ON_MAC else None
    _send(
        window,
        "setCollectionBehavior:",
        _STAY_PUT,
        restype=None,
        argtypes=[ctypes.c_ulong],
    )


def take_off_screen(view: int) -> None:
    """Remove a hidden window for good. macOS 27 was seen leaving an empty box where one had been."""
    window = _send(view, "window") if ON_MAC else None
    _send(window, "orderOut:", None, restype=None, argtypes=[ctypes.c_void_p])


def _class(name: str) -> int | None:
    find = _function("objc", "objc_getClass", ctypes.c_void_p, ctypes.c_char_p)
    return find(name.encode()) if find else None


def _send(
    target: int | None,
    message: str,
    *args: Any,
    restype: Any = ctypes.c_void_p,
    argtypes: list[Any] | None = None,
) -> Any:
    """Call an Objective-C method. Messages to None do nothing."""
    if not target:
        return None
    selector = _function("objc", "sel_registerName", ctypes.c_void_p, ctypes.c_char_p)
    send = _function("objc", "objc_msgSend", restype, ctypes.c_void_p, ctypes.c_void_p, *(argtypes or []))
    return send(target, selector(message.encode()), *args) if selector and send else None
