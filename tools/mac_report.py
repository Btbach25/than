"""Prints what Than can read on this Mac and where its windows are. For CI and bug reports.

It lists Than's own windows only, and contains no personal data.
"""

import ctypes
import json
import platform
import subprocess
import time

import PySide6

from than import macos
from than.core.config import data_dir
from than.monitor.sampler import Sampler
from than.monitor.session import find_unexpected_shutdown

ALL_WINDOWS = 0


def number(window: int, key: str) -> int | None:
    lookup = macos._function(
        "CoreFoundation", "CFDictionaryGetValue", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )
    convert = macos._function(
        "CoreFoundation", "CFNumberGetValue", ctypes.c_bool, ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p
    )
    value, result = lookup(window, macos._cg_string(key)), ctypes.c_int64()
    return result.value if value and convert(value, 4, ctypes.byref(result)) else None


def windows(pids: set[int]) -> None:
    listing = macos._function(
        "ApplicationServices", "CGWindowListCopyWindowInfo", ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32
    )(ALL_WINDOWS, 0)
    count = macos._function("CoreFoundation", "CFArrayGetCount", ctypes.c_long, ctypes.c_void_p)(listing)
    item = macos._function(
        "CoreFoundation", "CFArrayGetValueAtIndex", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long
    )
    lookup = macos._function(
        "CoreFoundation", "CFDictionaryGetValue", ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p
    )
    to_rect = macos._function(
        "ApplicationServices",
        "CGRectMakeWithDictionaryRepresentation",
        ctypes.c_bool,
        ctypes.c_void_p,
        ctypes.c_void_p,
    )
    for i in range(count):
        window, rect = item(listing, i), macos._Rect()
        if number(window, "kCGWindowOwnerPID") not in pids:
            continue
        to_rect(lookup(window, macos._cg_string("kCGWindowBounds")), ctypes.byref(rect))
        shown = lookup(window, macos._cg_string("kCGWindowIsOnscreen")) is not None
        layer = number(window, "kCGWindowLayer")
        print(f"  window at {rect.x:.0f},{rect.y:.0f} size {rect.width:.0f}x{rect.height:.0f}", end=" ")
        print(f"layer {layer} {'on screen' if shown else 'HIDDEN'}")


def main() -> None:
    print("macOS", platform.mac_ver()[0], platform.machine(), "PySide", PySide6.__version__)
    print("displays:", sorted(macos._displays()))
    found = subprocess.run(
        ["/usr/bin/pgrep", "-f", "--", "Than.app/Contents/MacOS/Than|-m than$"],
        capture_output=True,
        text=True,
    )
    pids = {int(pid) for pid in found.stdout.split()}
    print("Than is running as:", sorted(pids) or "NOT RUNNING")
    windows(pids)
    try:
        config = json.loads((data_dir() / "config.json").read_text(encoding="utf-8"))
        print("settings:", {key: config.get(key) for key in ("scale", "look", "pos_x", "muted", "walk")})
    except (OSError, ValueError) as exc:
        print("settings:", exc)
    sampler = Sampler()
    sampler.sample()
    time.sleep(1)
    print(sampler.sample())
    print("abnormal shutdown:", find_unexpected_shutdown(0))


if __name__ == "__main__":
    main()
