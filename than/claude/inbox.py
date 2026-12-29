"""The mailbox between the hook process and Than: a few small JSON files in the data folder.

Files rather than a port, so nothing is opened on the PC and the firewall has nothing to ask.
"""

from __future__ import annotations

import json
import logging
import os
import uuid
from dataclasses import asdict
from pathlib import Path
from typing import Any

from than.core.claude import ClaudeEvent, ClaudeMessage, ClaudeUsage, UsageWindow

log = logging.getLogger(__name__)

MAX_PENDING = 50  # mail must not pile up forever while Than isn't running
STALE_S = 60.0  # anything older than this at startup is old news


class ClaudeInbox:
    def __init__(self, folder: Path) -> None:
        self._events = folder / "claude" / "events"
        self._usage = folder / "claude" / "usage.json"
        self._usage_stamp: int | None = None

    # --- hook side ---

    def post(self, message: ClaudeMessage) -> None:
        self._events.mkdir(parents=True, exist_ok=True)
        pending = sorted(self._events.glob("*.json"))
        for old in pending[: max(0, len(pending) - MAX_PENDING + 1)]:
            old.unlink(missing_ok=True)
        name = f"{message.ts:017.6f}-{uuid.uuid4().hex[:8]}.json"
        _write(self._events / name, asdict(message))

    def post_usage(self, usage: ClaudeUsage) -> None:
        self._usage.parent.mkdir(parents=True, exist_ok=True)
        _write(self._usage, asdict(usage))

    # --- Than side ---

    def take(self, now: float) -> list[ClaudeMessage]:
        """Take all mail in time order and delete it. Corrupt or stale mail is dropped."""
        messages = []
        for path in sorted(self._events.glob("*.json")):
            message = _parse_message(_read(path))
            try:
                path.unlink()
            except OSError as exc:  # using mail we can't delete would repeat it forever
                log.debug("Could not take %s yet: %s", path.name, exc)
                continue
            if message and abs(now - message.ts) <= STALE_S:
                messages.append(message)
        return messages

    def new_usage(self) -> ClaudeUsage | None:
        """The latest usage if the file just changed, None if it's the same as last time."""
        try:
            stamp = self._usage.stat().st_mtime_ns
        except OSError:
            return None
        if stamp == self._usage_stamp:
            return None
        self._usage_stamp = stamp
        return _parse_usage(_read(self._usage))


def _write(path: Path, data: dict[str, Any]) -> None:
    """Write a temp file, then rename, so the reader never sees half a file."""
    tmp = path.with_name(f"{path.name}.{uuid.uuid4().hex[:8]}.tmp")
    tmp.write_text(json.dumps(data), encoding="utf-8")
    os.replace(tmp, path)


def _read(path: Path) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        log.debug("Could not read %s: %s", path.name, exc)
        return None


def _parse_message(raw: Any) -> ClaudeMessage | None:
    try:
        return ClaudeMessage(ClaudeEvent(raw["event"]), str(raw["session"]), float(raw["ts"]))
    except (TypeError, KeyError, ValueError):
        return None


def _parse_usage(raw: Any) -> ClaudeUsage | None:
    try:
        return ClaudeUsage(
            float(raw["ts"]), parse_window(raw.get("week")), parse_window(raw.get("five_hour"))
        )
    except (TypeError, KeyError, ValueError, AttributeError):
        return None


def parse_window(raw: Any, used_key: str = "used") -> UsageWindow | None:
    """One usage window. A missing or mistyped value counts as no window."""
    try:
        resets = raw.get("resets_at")
        return UsageWindow(
            min(100.0, max(0.0, float(raw[used_key]))), None if resets is None else float(resets)
        )
    except (TypeError, KeyError, ValueError, AttributeError):
        return None
