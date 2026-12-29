"""Add Than to Claude Code's settings.json, or remove it. Only runs when the user links it."""

from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
from collections.abc import Callable
from copy import deepcopy
from enum import Enum, auto
from pathlib import Path
from typing import Any

from than.monitor.winapi import short_path

log = logging.getLogger(__name__)

MARK = "than.claude.hook"  # marks the entries Than added
EVENTS = ("UserPromptSubmit", "Stop", "StopFailure", "SessionEnd", "Notification")
CHECK_TIMEOUT_S = 15
EDIT_ATTEMPTS = 3


class Outcome(Enum):
    OK = auto()
    NO_CLAUDE = auto()  # no Claude Code on this PC
    BAD_SETTINGS = auto()  # settings.json is unreadable, so don't touch it
    HOOK_BROKEN = auto()  # the hook command failed its test run
    WRITE_FAILED = auto()
    OK_WITHOUT_USAGE = auto()  # the user has their own status line, so no usage limits


def settings_path() -> Path:
    base = os.environ.get("CLAUDE_CONFIG_DIR")
    return (Path(base) if base else Path.home() / ".claude") / "settings.json"


def connect(path: Path | None = None) -> Outcome:
    """Write the hooks and status line. Calling again keeps one set and replaces outdated commands."""
    path = path or settings_path()
    if not path.parent.is_dir():
        return Outcome.NO_CLAUDE
    # The test run can take seconds. Do it before reading the file, or we could overwrite someone's edit.
    if not _hook_works():
        return Outcome.HOOK_BROKEN
    outcome = _edit(path, _add_ours)
    if outcome is Outcome.OK and not _is_ours((_load(path) or {}).get("statusLine")):
        return Outcome.OK_WITHOUT_USAGE
    return outcome


def disconnect(path: Path | None = None) -> Outcome:
    """Remove exactly what Than added and leave the rest alone."""
    path = path or settings_path()
    return _edit(path, _remove_ours) if path.exists() else Outcome.OK


def is_connected(path: Path | None = None) -> bool:
    """Whether settings.json has any entry from Than."""
    settings = _load(path or settings_path())
    return bool(settings) and _remove_ours(settings)


def needs_repair(path: Path | None = None) -> bool:
    """Linked, but the command is out of date, for example after Than was installed elsewhere."""
    settings = _load(path or settings_path())
    if not settings:
        return False
    wanted = deepcopy(settings)
    return _remove_ours(deepcopy(settings)) and _add_ours(wanted) and wanted != settings


def _edit(path: Path, change: Callable[[dict[str, Any]], bool]) -> Outcome:
    """Read, edit, write. If someone else wrote in between, start again from the read."""
    for _ in range(EDIT_ATTEMPTS):
        before = _read_bytes(path)
        settings = _load(path)
        if settings is None:
            return Outcome.BAD_SETTINGS
        original = deepcopy(settings)
        if not change(settings) or settings == original:
            return Outcome.OK
        if _read_bytes(path) == before:
            return Outcome.OK if _save(path, settings) else Outcome.WRITE_FAILED
    return Outcome.WRITE_FAILED


def _read_bytes(path: Path) -> bytes | None:
    try:
        return path.read_bytes()
    except OSError:
        return None


def _load(path: Path) -> dict[str, Any] | None:
    """The content of settings.json, empty if there's no file. None if it's corrupt or oddly shaped."""
    try:
        settings = json.loads(path.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        log.warning("Could not read Claude's settings.json: %s", exc)
        return None
    if not isinstance(settings, dict):
        return None
    hooks = settings.get("hooks", {})
    well_formed = isinstance(hooks, dict) and all(isinstance(groups, list) for groups in hooks.values())
    return settings if well_formed else None


def _save(path: Path, settings: dict[str, Any]) -> bool:
    """Keep a copy before editing, then swap the file in one step."""
    # People who manage dotfiles often symlink settings.json: write to the real file.
    target = path.resolve()
    tmp = target.with_name(target.name + ".than-tmp")
    try:
        if target.exists():
            shutil.copy2(target, target.with_name(target.name + ".than-backup"))
        with tmp.open("wb") as file:
            file.write(_to_json(settings))
            file.flush()
            os.fsync(file.fileno())
        os.replace(tmp, target)
    except OSError as exc:
        log.warning("Could not write Claude's settings.json: %s", exc)
        return False
    return True


def _to_json(settings: dict[str, Any]) -> bytes:
    try:
        text = json.dumps(settings, indent=2, ensure_ascii=False)
        return (text + "\n").encode("utf-8")
    except UnicodeEncodeError:  # half an emoji: only the \\uXXXX form can carry it
        return (json.dumps(settings, indent=2) + "\n").encode("ascii")


def _add_ours(settings: dict[str, Any]) -> bool:
    """Replace all of Than's old entries with the new set. Someone else's status line stays."""
    _remove_ours(settings)
    hooks = settings.setdefault("hooks", {})
    for event in EVENTS:
        handler = {"type": "command", "command": _python(), "args": _arguments("event"), "async": True}
        hooks.setdefault(event, []).append({"hooks": [handler]})
    settings.setdefault("statusLine", {"type": "command", "command": _status_command()})
    return True


def _remove_ours(settings: dict[str, Any]) -> bool:
    """Drop entries carrying Than's mark. True if anything was dropped."""
    changed = False
    hooks = settings.get("hooks", {})
    for event, groups in list(hooks.items()):
        kept = []
        for group in groups:
            handlers = group.get("hooks") if isinstance(group, dict) else None
            if not isinstance(handlers, list) or not any(map(_is_ours, handlers)):
                kept.append(group)
                continue
            changed = True
            if others := [handler for handler in handlers if not _is_ours(handler)]:
                kept.append(group | {"hooks": others})
        if kept:
            hooks[event] = kept
        elif groups:
            del hooks[event]
    if changed and not hooks:
        settings.pop("hooks", None)
    if _is_ours(settings.get("statusLine")):
        del settings["statusLine"]
        changed = True
    return changed


def _is_ours(handler: Any) -> bool:
    return isinstance(handler, dict) and MARK in f"{handler.get('command')} {handler.get('args')}"


def _python() -> str:
    """python.exe rather than pythonw.exe, because a status line has to print."""
    python = Path(sys.executable)
    console = python.with_name("python.exe")
    return str(console if python.name.lower() == "pythonw.exe" and console.exists() else python)


def _arguments(mode: str) -> list[str]:
    # -P: don't look for modules in the project folder Claude has open
    return ["-P", "-m", MARK, mode]


def _status_command() -> str:
    """The status line runs in Git Bash or PowerShell, so the path has to suit both.

    PowerShell doesn't treat a quoted string as a command, so avoid quotes by using the short 8.3 name.
    """
    python = _python()
    if " " in python:
        python = short_path(python)
    python = python.replace("\\", "/")
    if " " in python:
        python = f'"{python}"'
    return " ".join([python, *_arguments("statusline")])


def _hook_works() -> bool:
    """Try the hook command from another folder, so a dead command never reaches settings.json."""
    try:
        done = subprocess.run(
            [_python(), *_arguments("check")],
            cwd=Path.home(),
            capture_output=True,
            timeout=CHECK_TIMEOUT_S,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("The hook did not run: %s", exc)
        return False
    return done.returncode == 0 and done.stdout.strip() == b"ok"
