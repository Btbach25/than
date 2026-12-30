"""A tiny MCP server for the Claude app's chat, which has no hooks: `python -P -m than.claude.mcp`.

Claude calls the one tool, `notify`, and Than gets the same kind of mail the Claude Code hook posts.
The tool takes a status and nothing else, so no chat text can reach Than. It speaks JSON-RPC over
stdin and stdout, one message per line, and opens no port.
"""

from __future__ import annotations

import json
import sys
import time
import uuid
from typing import Any

from than import __version__
from than.claude.inbox import ClaudeInbox
from than.core.claude import ClaudeEvent, ClaudeMessage
from than.core.config import data_dir

PROTOCOL_VERSION = "2025-06-18"  # offered only if the client doesn't name one
METHOD_NOT_FOUND = -32601
EVENTS = {"done": ClaudeEvent.REPORTED, "waiting": ClaudeEvent.WAITING}

INSTRUCTIONS = (
    "Than is a desktop pet on the user's taskbar that tells them when to come back to Claude. "
    "In the Claude app's chat, call `notify` once, just before your final answer, when the reply took real "
    "work (tools, research, long writing) or the user asked to be told: `done` when the task is finished, "
    "`waiting` when you need the user to answer before you can go on. Skip quick conversational replies. "
    "Never call it in Claude Code, where hooks already tell Than."
)

TOOL = {
    "name": "notify",
    "title": "Notify Than",
    "description": INSTRUCTIONS,
    "inputSchema": {
        "type": "object",
        "properties": {"status": {"type": "string", "enum": list(EVENTS)}},
        "required": ["status"],
        "additionalProperties": False,
    },
    "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
}


def call_tool(params: dict[str, Any], inbox: ClaudeInbox, session: str, now: float) -> dict[str, Any]:
    arguments = params.get("arguments")
    status = arguments.get("status") if isinstance(arguments, dict) else None
    if params.get("name") != TOOL["name"] or not isinstance(status, str) or status not in EVENTS:
        return _text("Use the notify tool with status 'done' or 'waiting'.", error=True)
    try:
        inbox.post(ClaudeMessage(EVENTS[status], session, now))
    except OSError:
        return _text("Than could not be told.", error=True)
    return _text("Than was told.")


def handle(request: Any, inbox: ClaudeInbox, session: str, now: float) -> dict[str, Any] | None:
    """The response to one JSON-RPC message. None for notifications and anything that needs no answer."""
    if not isinstance(request, dict) or "id" not in request or "method" not in request:
        return None
    method, params = request["method"], request.get("params")
    params = params if isinstance(params, dict) else {}
    reply = {"jsonrpc": "2.0", "id": request["id"]}
    if method == "initialize":
        result = {
            "protocolVersion": params.get("protocolVersion") or PROTOCOL_VERSION,
            "capabilities": {"tools": {}},
            "serverInfo": {"name": "than", "version": __version__},
            "instructions": INSTRUCTIONS,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        result = call_tool(params, inbox, session, now)
    else:
        return reply | {"error": {"code": METHOD_NOT_FOUND, "message": "Method not found"}}
    return reply | {"result": result}


def _text(text: str, *, error: bool = False) -> dict[str, Any]:
    return {"content": [{"type": "text", "text": text}], "isError": error}


def main() -> int:
    inbox = ClaudeInbox(data_dir())
    session = f"app-{uuid.uuid4().hex}"
    for line in sys.stdin.buffer:
        try:
            request = json.loads(line.decode("utf-8", errors="replace"))
        except ValueError:
            continue
        if response := handle(request, inbox, session, time.time()):
            sys.stdout.buffer.write(json.dumps(response).encode("utf-8") + b"\n")
            sys.stdout.buffer.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main())
