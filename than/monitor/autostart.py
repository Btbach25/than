"""Start Than at login or not, for the current user only, so no Administrator rights are needed."""

from __future__ import annotations

import contextlib
import logging
import plistlib
import sys
from pathlib import Path
from typing import Any

log = logging.getLogger(__name__)

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
VALUE_NAME = "Than"
LAUNCH_AGENT = Path("Library", "LaunchAgents", "than-pet.plist")  # under the home folder, on a Mac


def set_autostart(enabled: bool) -> bool:
    """Turn it on or off. True on success; always False on systems other than Windows and macOS."""
    if sys.platform == "darwin":
        return _set_launch_agent(enabled)
    try:
        import winreg
    except ImportError:
        return False
    try:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, VALUE_NAME, 0, winreg.REG_SZ, _command())
            else:
                _delete_value(winreg, key)
    except OSError as exc:
        log.warning("Could not change startup entry: %s", exc)
        return False
    return True


def _set_launch_agent(enabled: bool) -> bool:
    """macOS starts everything in LaunchAgents at the next login."""
    path = Path.home() / LAUNCH_AGENT
    agent = {
        "Label": "than-pet",
        "ProgramArguments": [sys.executable]
        if getattr(sys, "frozen", False)
        else [sys.executable, "-m", "than"],
        "RunAtLoad": True,
        "LimitLoadToSessionType": "Aqua",
    }
    try:
        if enabled:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(plistlib.dumps(agent))
        else:
            path.unlink(missing_ok=True)
    except OSError as exc:
        log.warning("Could not change startup entry: %s", exc)
        return False
    return True


def _delete_value(winreg: Any, key: Any) -> None:
    with contextlib.suppress(FileNotFoundError):  # it was already off
        winreg.DeleteValue(key, VALUE_NAME)


def _command() -> str:
    """The command that opens Than. The path is always quoted because it may contain spaces."""
    if getattr(sys, "frozen", False):
        return f'"{sys.executable}"'
    # pythonw opens no console window
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    python = pythonw if pythonw.exists() else sys.executable
    return f'"{python}" -m than'


def is_autostart() -> bool:
    """Whether the Run key, or LaunchAgents on a Mac, has Than in it."""
    if sys.platform == "darwin":
        return (Path.home() / LAUNCH_AGENT).exists()
    try:
        import winreg

        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as key:
            winreg.QueryValueEx(key, VALUE_NAME)
    except (ImportError, OSError):
        return False
    return True
