"""Counts tokens from the logs that Claude Code and Codex already keep on this computer.

Those logs also hold whole chats. Only times, token counts, message ids and usage percentages are kept,
in memory, and nothing is written or sent. Logins are never touched.
"""

from __future__ import annotations

import json
import logging
import os
import time
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any

from than.core.claude import UsageWindow
from than.core.tokens import TokenReport, Tokens, ToolTokens

log = logging.getLogger(__name__)

DAYS = 7
BUDGET_S = 0.25  # per scan, because the same thread also measures the PC
FORK_GAP_S = 1.0  # a forked Codex session starts with a copy of its parent, written in one burst
WEEK_MIN, FIVE_HOUR_MIN = 7 * 24 * 60, 5 * 60
SESSION_S = FIVE_HOUR_MIN * 60.0


@dataclass(slots=True)
class _Log:
    """How far one file has been read, and what Codex said earlier in it."""

    offset: int = 0
    session: str = ""
    seen_meta: bool = False
    copied_until: float | None = None  # inside the copied start of a forked session
    last_total: object = None
    turn: str = ""
    by_request: bool = False  # this turn has per-request records, so skip its summaries


@dataclass(slots=True)
class _Tool:
    logs: dict[str, _Log] = field(default_factory=dict)
    used: dict[str, tuple[float, Tokens]] = field(default_factory=dict)  # response -> time and tokens

    def add_up(self, now: float, midnight: float) -> ToolTokens:
        session, today, week = Tokens(), Tokens(), Tokens()
        started = float("-inf")
        for ts, tokens in sorted(self.used.values(), key=lambda entry: entry[0]):
            week += tokens
            if ts >= midnight:
                today += tokens
            if ts >= started + SESSION_S:  # the first message after a window ends starts the next one
                started, session = ts, Tokens()
            session += tokens
        return ToolTokens(session if now < started + SESSION_S else Tokens(), today, week)


class TokenCounter:
    def __init__(self, claude: Path | None = None, codex: Path | None = None) -> None:
        self._claude_home = claude or Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
        self._codex_home = codex or Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex")
        self._claude, self._codex = _Tool(), _Tool()
        self._limits: tuple[float, list[Any]] = (0.0, [])

    def scan(self, now: float, budget_s: float = BUDGET_S) -> TokenReport:
        """Read what's new. Stops when the time is up and carries on at the next call."""
        midnight = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
        today, since = midnight.timestamp(), (midnight - timedelta(days=DAYS - 1)).timestamp()
        for tool in (self._claude, self._codex):
            tool.used = {key: entry for key, entry in tool.used.items() if entry[0] >= since}
        deadline = time.monotonic() + budget_s
        claude_folders = [self._claude_home / "projects"]
        codex_folders = [self._codex_home / "sessions", self._codex_home / "archived_sessions"]
        complete = self._read(claude_folders, self._claude, self._claude_line, since, deadline)
        complete &= self._read(codex_folders, self._codex, self._codex_line, since, deadline)
        return TokenReport(
            self._claude.add_up(now, today) if _any_exists(claude_folders) else None,
            self._codex.add_up(now, today) if _any_exists(codex_folders) else None,
            self._limit(WEEK_MIN),
            self._limit(FIVE_HOUR_MIN),
            complete,
        )

    def _read(self, folders: list[Path], tool: _Tool, take: Any, since: float, deadline: float) -> bool:
        """True when every recent file was read to its end."""
        codex = tool is self._codex
        for path, size in _recent_files(folders, since):
            # Codex moves finished sessions to another folder under the same name.
            state = tool.logs.setdefault(path.name if codex else str(path), _Log())
            if size < state.offset:  # rewritten from the start
                state = tool.logs[path.name if codex else str(path)] = _Log()
            if size == state.offset:
                continue
            try:
                with path.open("rb") as file:
                    file.seek(state.offset)
                    for line in file:
                        if not line.endswith(b"\n"):
                            break  # still being written
                        take(line, state, since, path.name)
                        state.offset += len(line)
                        if time.monotonic() > deadline:
                            return False
            except OSError as exc:
                log.debug("Could not read a session log: %s", exc)
        return True

    def _claude_line(self, line: bytes, state: _Log, since: float, name: str) -> None:
        if b'"usage"' not in line or b'"assistant"' not in line:
            return
        data = _load(line)
        message = _dict(data.get("message"))
        usage, ts = _dict(message.get("usage")), _time(data.get("timestamp"))
        if data.get("type") != "assistant" or not usage or ts is None or ts < since:
            return
        # One reply is logged once per part, and again in resumed sessions. The last one is the full count.
        key = (
            f"{message.get('id')}:{data.get('requestId')}" if message.get("id") else f"{name}:{state.offset}"
        )
        cached = _count(usage, "cache_read_input_tokens") + _count(usage, "cache_creation_input_tokens")
        tokens = Tokens(_count(usage, "input_tokens"), cached, _count(usage, "output_tokens"))
        earlier = self._claude.used.get(key)
        if earlier is None or tokens.total >= earlier[1].total:
            self._claude.used[key] = (ts if earlier is None else min(ts, earlier[0]), tokens)

    def _codex_line(self, line: bytes, state: _Log, since: float, name: str) -> None:
        kinds = (b'"token_count"', b'"token_usage_record"', b'"turn_context"', b'"session_meta"')
        if not any(kind in line for kind in kinds):
            return
        data = _load(line)
        kind, payload, ts = data.get("type"), _dict(data.get("payload")), _time(data.get("timestamp"))
        if ts is None:
            return
        if kind == "session_meta":
            if not state.seen_meta:  # a fork repeats its parent's after its own
                state.seen_meta, state.session = True, str(payload.get("id") or name)
                spawned = _dict(_dict(_dict(payload.get("source")).get("subagent")).get("thread_spawn"))
                if payload.get("forked_from_id") or payload.get("parent_thread_id") or spawned:
                    state.copied_until = ts + FORK_GAP_S
            return
        request = kind == "token_usage_record"
        summary = kind == "event_msg" and payload.get("type") == "token_count"
        if not (request or summary or kind == "turn_context"):
            return
        copied = state.copied_until is not None and ts < state.copied_until
        state.copied_until = ts + FORK_GAP_S if copied else None
        if kind == "turn_context":
            turn = str(payload.get("turn_id") or "")
            if not copied and (not turn or turn != state.turn):
                state.turn, state.by_request = turn, False
            return
        if summary:
            self._note_limits(ts, _dict(payload.get("rate_limits")))
        info = _dict(payload.get("info"))
        usage = _dict(payload.get("usage") if request else info.get("last_token_usage"))
        if request:
            if copied or not payload.get("response_id"):
                return
            state.by_request = True
            key = f"{payload.get('session_id') or state.session}:{payload['response_id']}"
        else:
            # The same summary can be logged twice; the running total tells them apart.
            total = _dict(info.get("total_token_usage")).get("total_tokens") or json.dumps(usage)
            repeated, state.last_total = total == state.last_total, total
            if copied or repeated or state.by_request:
                return
            key = f"{name}:{state.offset}"
        given, output = _count(usage, "input_tokens"), _count(usage, "output_tokens")
        cached = _count(usage, "cached_input_tokens") + _count(usage, "cache_write_input_tokens")
        if ts >= since and given + output and cached <= given:
            self._codex.used[key] = (ts, Tokens(given - cached, cached, output))

    def _note_limits(self, ts: float, limits: dict[str, Any]) -> None:
        if limits.get("limit_id") in (None, "codex") and ts >= self._limits[0]:
            windows = [w for w in (limits.get("primary"), limits.get("secondary")) if isinstance(w, dict)]
            if windows:
                self._limits = (ts, windows)

    def _limit(self, minutes: int) -> UsageWindow | None:
        ts, windows = self._limits
        for window in windows:
            length, used = window.get("window_minutes"), window.get("used_percent")
            if not _number(length) or not _number(used) or abs(length - minutes) > minutes * 0.05:
                continue
            resets, wait = window.get("resets_at"), window.get("resets_in_seconds")
            if not _number(resets):
                resets = ts + (wait if _number(wait) else minutes * 60)
            return UsageWindow(min(100.0, max(0.0, float(used))), float(resets))
        return None


def _any_exists(folders: list[Path]) -> bool:
    return any(folder.is_dir() for folder in folders)


def _recent_files(folders: list[Path], since: float) -> Iterator[tuple[Path, int]]:
    """Logs changed since then, newest first so today's number is right early."""
    found = []
    for folder in folders:
        for parent, _, names in os.walk(folder):
            for name in names:
                if name.endswith(".jsonl"):
                    path = Path(parent, name)
                    try:
                        stat = path.stat()
                    except OSError:
                        continue
                    if stat.st_mtime >= since:
                        found.append((stat.st_mtime, path, stat.st_size))
    for _, path, size in sorted(found, key=lambda item: item[0], reverse=True):
        yield path, size


def _load(line: bytes) -> dict[str, Any]:
    try:
        return _dict(json.loads(line))
    except (ValueError, RecursionError):
        return {}


def _dict(value: Any) -> dict[str, Any]:
    return value if isinstance(value, dict) else {}


def _number(value: Any) -> bool:
    return type(value) in (int, float) and abs(value) < 1e15


def _count(usage: dict[str, Any], key: str) -> int:
    value = usage.get(key)
    return int(value) if _number(value) and value > 0 else 0


def _time(value: Any) -> float | None:
    try:
        return datetime.fromisoformat(value).timestamp()
    except (TypeError, ValueError, OverflowError, OSError):
        return None
