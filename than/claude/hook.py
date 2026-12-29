"""The command Claude Code calls: `python -P -m than.claude.hook event` or `... statusline`.

Only the event type, session id, time and usage percentages are kept. Chat text, project paths and
every other field are dropped right here. Always exits with 0 so it can never block Claude.
"""

from __future__ import annotations

import json
import sys
import time
from typing import Any

from than.claude.inbox import ClaudeInbox, parse_window
from than.core.claude import ClaudeEvent, ClaudeMessage, ClaudeUsage
from than.core.config import data_dir

WAITING_TYPES = {"permission_prompt", "agent_needs_input", "elicitation_dialog", "elicitation_url_dialog"}
SIMPLE_EVENTS = {
    "UserPromptSubmit": ClaudeEvent.STARTED,
    "Stop": ClaudeEvent.DONE,
    "SessionEnd": ClaudeEvent.CLOSED,
}


def to_event(data: dict[str, Any]) -> ClaudeEvent | None:
    """Translate a Claude Code event. None means it doesn't concern Than."""
    name = data.get("hook_event_name")
    if name == "Notification":
        return ClaudeEvent.WAITING if data.get("notification_type") in WAITING_TYPES else None
    if name == "StopFailure":
        return ClaudeEvent.LIMIT if data.get("error") == "rate_limit" else ClaudeEvent.FAILED
    return SIMPLE_EVENTS.get(str(name))


def to_usage(data: dict[str, Any], now: float) -> ClaudeUsage | None:
    limits = data.get("rate_limits")
    if not isinstance(limits, dict):
        return None
    week = parse_window(limits.get("seven_day"), "used_percentage")
    five_hour = parse_window(limits.get("five_hour"), "used_percentage")
    return ClaudeUsage(now, week, five_hour) if week or five_hour else None


def status_text(usage: ClaudeUsage | None) -> str:
    if usage is None:
        return "Than"
    parts = [("week", usage.week), ("5h", usage.five_hour)]
    return "Than | " + " | ".join(f"{name} {window.used:.0f}%" for name, window in parts if window)


def run(mode: str, text: str, inbox: ClaudeInbox, now: float) -> str:
    """Handle one call and return the text to print. Hooks print nothing: Claude reads their output."""
    data = json.loads(text)
    if mode == "statusline":
        usage = to_usage(data, now)
        if usage:
            inbox.post_usage(usage)
        return status_text(usage)
    if event := to_event(data):
        inbox.post(ClaudeMessage(event, str(data.get("session_id", "")), now))
    return ""


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else argv
    mode = args[0] if args else "event"
    if mode == "check":
        print("ok")
        return 0
    try:
        text = sys.stdin.buffer.read().decode("utf-8", errors="replace")
        if output := run(mode, text, ClaudeInbox(data_dir()), time.time()):
            sys.stdout.buffer.write(output.encode("utf-8"))
    except Exception:  # stay silent whatever breaks: Than must not disturb a Claude session
        return 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
