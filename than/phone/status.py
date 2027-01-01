"""What the phone gets to see: numbers and moods. No app names, files, chats or expenses."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from than.core.claude import ClaudeUsage, UsageWindow, current
from than.core.tokens import TokenReport, ToolTokens
from than.core.types import Snapshot


@dataclass(frozen=True, slots=True)
class News:
    id: int  # grows with time
    kind: str  # an animation name
    text: str

    def as_dict(self) -> dict[str, Any]:
        return {"id": self.id, "kind": self.kind, "text": self.text}


def build_status(
    now: float,
    snap: Snapshot | None,
    mood: str,
    label: str,
    level: int,
    claude_state: str | None,
    usage: ClaudeUsage | None,
    tokens: TokenReport | None,
) -> dict[str, Any]:
    """Left out means unknown, as everywhere in Than."""
    status: dict[str, Any] = {"ts": round(now), "mood": mood, "label": label, "level": level}
    if snap:
        pc = {
            "gpu_temp": snap.gpu_temp,
            "gpu": snap.gpu_percent,
            "cpu": snap.cpu_percent,
            "ram": snap.ram_percent,
            "battery": snap.battery_percent,
            "plugged": snap.plugged,
            "disk_free": snap.disk_free_percent,
            "heat": snap.heat,
        }
        status["pc"] = {k: round(v, 1) if isinstance(v, float) else v for k, v in pc.items() if v is not None}
    claude: dict[str, Any] = {}
    if claude_state:
        claude["state"] = claude_state
    if usage:
        claude["ts"] = round(usage.ts)
        claude |= _window("session", usage.five_hour, now) | _window("week", usage.week, now)
    if tokens and tokens.claude:
        claude["tokens"] = _tokens(tokens.claude)
    if claude:
        status["claude"] = claude
    if tokens and tokens.codex and tokens.codex.week.total:
        codex: dict[str, Any] = {"tokens": _tokens(tokens.codex)}
        codex |= _window("session", tokens.codex_five_hour, now) | _window("week", tokens.codex_week, now)
        status["codex"] = codex
    return status


def _window(name: str, window: UsageWindow | None, now: float) -> dict[str, Any]:
    window = current(window, now)
    if window is None:
        return {}
    return {name: {"used": round(window.used, 1), "resets_at": window.resets_at}}


def _tokens(used: ToolTokens) -> dict[str, int]:
    return {"session": used.session.total, "today": used.today.total, "week": used.week.total}
