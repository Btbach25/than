"""Understands news from Claude Code: working, done, waiting, out of usage. No Qt or files here."""

from __future__ import annotations

import random
from dataclasses import dataclass
from enum import StrEnum

LONG_TURN_S = 20.0  # for quicker answers the user is still watching, so no need to announce
WORKING_TIMEOUT_S = 1800.0  # a session that was killed never reports back, so stop acting busy
FORGET_S = 24 * 3600.0  # but remember the start, because some runs take hours
WAITING_TIMEOUT_S = 60.0  # Claude doesn't say when the user has answered, so don't wave forever
WARN_LEVELS = (80, 95)  # percent of the weekly limit


class ClaudeEvent(StrEnum):
    STARTED = "started"  # the user just sent a request
    DONE = "done"
    WAITING = "waiting"  # Claude needs an answer or a permission
    LIMIT = "limit"  # stopped because usage ran out
    FAILED = "failed"
    CLOSED = "closed"
    REPORTED = "reported"  # the Claude app says it's done; it never says it started


class Notice(StrEnum):
    """News to announce. Values match animation names."""

    DONE = "claudedone"
    WAITING = "claudewaiting"
    LIMIT = "claudelimit"


WORKING_ANIM = "claudeworking"

LINES: dict[Notice, tuple[str, ...]] = {
    Notice.DONE: (
        "Claude's done. Go have a look!",
        "All finished! Claude is waiting for your verdict.",
        "Ta-da! Claude is done.",
    ),
    Notice.WAITING: (
        "Claude is waiting for your answer.",
        "Claude has a question for you.",
        "Psst, Claude needs your OK.",
    ),
    Notice.LIMIT: (
        "Out of Claude usage. Time for a break.",
        "Claude is all used up. Let's wait for the reset.",
    ),
}


@dataclass(frozen=True, slots=True)
class ClaudeMessage:
    event: ClaudeEvent
    session: str
    ts: float


@dataclass(frozen=True, slots=True)
class UsageWindow:
    used: float  # percent used
    resets_at: float | None = None  # Unix seconds


@dataclass(frozen=True, slots=True)
class ClaudeUsage:
    ts: float
    week: UsageWindow | None = None
    five_hour: UsageWindow | None = None


class ClaudeTracker:
    """Follows Claude Code sessions. The caller always supplies the time."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self.usage: ClaudeUsage | None = None
        self._rng = rng or random.Random()
        self._working: dict[str, float] = {}  # session -> start time
        self._waiting: dict[str, float] = {}
        self._warned: tuple[float | None, int] = (None, 0)  # (usage window, level already warned about)

    def handle(self, message: ClaudeMessage) -> Notice | None:
        """Update the state and return the news to announce, if any."""
        session, event = message.session, message.event
        self._waiting.pop(session, None)
        if event is ClaudeEvent.STARTED:
            self._working[session] = message.ts
            return None
        if event is ClaudeEvent.WAITING:
            self._waiting[session] = message.ts
            return Notice.WAITING
        if event is ClaudeEvent.REPORTED:
            return Notice.DONE
        started = self._working.pop(session, None)
        if event is ClaudeEvent.LIMIT:
            return Notice.LIMIT
        if event is ClaudeEvent.DONE and started is not None and message.ts - started >= LONG_TURN_S:
            return Notice.DONE
        return None

    def base_anim(self, now: float) -> str | None:
        """The base animation that suits what Claude is doing, None if it's idle."""
        self._waiting = _recent(self._waiting, now, WAITING_TIMEOUT_S)
        self._working = _recent(self._working, now, FORGET_S)
        if self._waiting:
            return Notice.WAITING.value
        return WORKING_ANIM if _recent(self._working, now, WORKING_TIMEOUT_S) else None

    def seen(self) -> None:
        """The user noticed Than, so stop waving."""
        self._waiting.clear()

    def reset(self) -> None:
        self._waiting.clear()
        self._working.clear()
        self.usage = None

    def update_usage(
        self, usage: ClaudeUsage, now: float | None = None, may_speak: bool = True
    ) -> str | None:
        """Take new usage. Returns a warning when the weekly limit just passed a mark.

        If Than can't speak now (muted, in a game), the mark stays so a later update can warn.
        """
        self.usage = usage
        week = current(usage.week, usage.ts if now is None else now)
        if week is None or not may_speak:
            return None
        period, warned = self._warned
        if period != week.resets_at:
            warned = 0
        level = max((mark for mark in WARN_LEVELS if week.used >= mark), default=0)
        self._warned = (week.resets_at, max(level, warned))
        return f"You've used {week.used:.0f}% of this week's Claude limit." if level > warned else None

    def line_for(self, notice: Notice) -> str:
        return self._rng.choice(LINES[notice])


def current(window: UsageWindow | None, now: float) -> UsageWindow | None:
    """The window if it's still valid at `now`: past its reset time the number means nothing."""
    if window is None or (window.resets_at is not None and now >= window.resets_at):
        return None
    return window


def _recent(sessions: dict[str, float], now: float, limit: float) -> dict[str, float]:
    return {session: ts for session, ts in sessions.items() if now - ts < limit}
