"""Asks the user's own Claude Code how much of the limits is used, by running its `/usage` command.

Claude Code signs in by itself and prints numbers. Than never sees, reads or stores the login. `/usage` is
answered by Claude Code, not by a model, so asking costs no tokens.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from collections.abc import Iterable
from datetime import datetime
from enum import StrEnum
from pathlib import Path
from typing import Any

from than.claude.inbox import ClaudeInbox, parse_window
from than.core.claude import ClaudeUsage

log = logging.getLogger(__name__)

# No hooks, tools, MCP servers or saved session: only the answer to /usage.
ARGUMENTS = (
    "-p",
    "/usage",
    "--setting-sources=",
    "--tools=",
    "--strict-mcp-config",
    "--output-format",
    "stream-json",
    "--verbose",
    "--no-session-persistence",
)
EDITORS = (".vscode", ".vscode-insiders", ".cursor", ".windsurf")
# Generous, because Claude Code may be renewing its login and should not be cut off halfway.
TIMEOUT_S = 120.0
WINDOWS = {"session": "five_hour", "weekly_all": "week"}  # Claude's names -> ours


class Problem(StrEnum):
    """Why there are no numbers, in words for the panel."""

    MISSING = "Claude Code isn't installed here, and only it can tell your limits."
    OUTDATED = "This Claude Code is too old to tell your limits. Run claude update in a terminal."
    NO_PLAN = "Claude Code gave no limits. Run claude in a terminal and sign in with your Claude plan."
    FAILED = "Claude Code didn't answer. Than will ask again in a few minutes."


class UsageCheck:
    """Runs one question at a time in the background. Numbers go to the inbox, as from the status line."""

    def __init__(self, inbox: ClaudeInbox, folder: Path) -> None:
        self._inbox = inbox
        self._folder = folder  # run here, so no project's settings apply
        self._thread: threading.Thread | None = None
        self.problem: Problem | None = None
        self.asked_at = float("-inf")  # time.monotonic()

    @property
    def busy(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def ask(self, max_age_s: float) -> None:
        """Ask in the background, unless that was done less than `max_age_s` ago."""
        if self.busy or time.monotonic() - self.asked_at < max_age_s:
            return
        self.asked_at = time.monotonic()
        # A daemon: quitting Than doesn't wait for the answer, and Claude Code ends by itself.
        self._thread = threading.Thread(target=self._run, name="claude-usage", daemon=True)
        self._thread.start()

    def _run(self) -> None:
        try:
            answer = ask_claude(self._folder)
            if isinstance(answer, ClaudeUsage):
                self._inbox.post_usage(answer)
            self.problem = answer if isinstance(answer, Problem) else None
        except Exception as exc:
            log.warning("Could not ask Claude Code for usage: %r", exc)
            self.problem = Problem.FAILED


def ask_claude(folder: Path) -> ClaudeUsage | Problem:
    claude = find_claude()
    if claude is None:
        return Problem.MISSING
    # An npm install needs node, which often sits next to it but not on the PATH of a desktop app.
    path = os.pathsep.join([str(Path(claude).parent), os.environ.get("PATH", ""), *_usual_folders()])
    try:
        done = subprocess.run(
            [claude, *ARGUMENTS],
            cwd=folder,
            env=os.environ | {"PATH": path, "DISABLE_AUTOUPDATER": "1"},
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            timeout=TIMEOUT_S,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError) as exc:
        log.info("Claude Code did not answer /usage: %s", type(exc).__name__)
        return Problem.FAILED
    return parse_answer(done.stdout.decode("utf-8", "replace").splitlines(), time.time())


def find_claude() -> str | None:
    """Where Claude Code is: installed by itself, or the copy inside a code editor or the Claude app.

    Desktop apps on a Mac get a bare PATH, so the usual folders are searched too.
    """
    installed = shutil.which("claude") or shutil.which("claude", path=os.pathsep.join(_usual_folders()))
    return installed or max(_bundled(), key=_version, default=None)


def _bundled() -> list[str]:
    name = "claude.exe" if sys.platform == "win32" else "claude"
    home = Path.home()
    editors = [home / editor / "extensions" for editor in EDITORS]
    places = [(folder, f"anthropic.claude-code-*/resources/native-binary/{name}") for folder in editors]
    # The app keeps each version in its own folder, some with one more folder in between.
    if sys.platform == "darwin":
        app = home / "Library/Application Support/Claude/claude-code"
        places += [(app, f"{depth}/claude.app/Contents/MacOS/claude") for depth in ("*", "*/*")]
    elif appdata := os.environ.get("APPDATA"):
        app = Path(appdata) / "Claude/claude-code"
        places += [(app, f"{depth}/{name}") for depth in ("*", "*/*")]
    found = [path for folder, pattern in places for path in folder.glob(pattern)]
    return [str(path) for path in found if path.is_file() and os.access(path, os.X_OK)]


def _version(path: str) -> tuple[int, ...]:
    match = re.search(r"claude-code[-/\\](\d+)\.(\d+)\.(\d+)", path)
    return tuple(map(int, match.groups())) if match else (0,)


def _usual_folders() -> list[str]:
    home = Path.home()
    folders = [home / ".local/bin", home / ".claude/local", home / ".npm-global/bin", home / ".bun/bin"]
    folders += [Path("/opt/homebrew/bin"), Path("/usr/local/bin")]
    folders += sorted((home / ".nvm/versions/node").glob("*/bin"), reverse=True)
    if appdata := os.environ.get("APPDATA"):
        folders.append(Path(appdata) / "npm")
    return [str(folder) for folder in folders]


def parse_answer(lines: Iterable[str], now: float) -> ClaudeUsage | Problem:
    answered = False
    for line in lines:
        try:
            message = json.loads(line)
        except ValueError:
            continue
        if not isinstance(message, dict) or message.get("type") != "assistant":
            continue
        answered = True
        report = message.get("usage_report")
        if not isinstance(report, dict):
            continue
        limits = report.get("rate_limits")
        rows = limits.get("limits") if isinstance(limits, dict) else None
        found = {}
        for row in rows if isinstance(rows, list) else []:
            if isinstance(row, dict) and row.get("kind") in WINDOWS:
                raw = {"used": row.get("percent"), "resets_at": _seconds(row.get("resets_at"))}
                found[WINDOWS[row["kind"]]] = parse_window(raw)
        if any(found.values()):
            return ClaudeUsage(now, found.get("week"), found.get("five_hour"))
        return Problem.FAILED  # it has a plan, but couldn't fetch the numbers this time
    return Problem.NO_PLAN if answered else Problem.OUTDATED


def _seconds(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None
