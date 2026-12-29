"""The Claude app link: the MCP server and its entry in the app's config."""

import json
import os
import random
import subprocess
import sys
from pathlib import Path

import pytest

from than.claude import connect as c
from than.claude import mcp
from than.claude.inbox import ClaudeInbox
from than.core.claude import ClaudeEvent, ClaudeMessage, ClaudeTracker, Notice

T0 = 1_800_000_000.0


@pytest.fixture
def inbox(tmp_path):
    return ClaudeInbox(tmp_path)


@pytest.fixture
def config(monkeypatch):
    """The Claude app is installed, with a preference of its own already saved."""
    folder = Path(os.environ["APPDATA"]) / "Claude"
    folder.mkdir()
    path = folder / "claude_desktop_config.json"
    path.write_text(json.dumps({"preferences": {"a": 1}}), encoding="utf-8")
    monkeypatch.setattr(c, "_hook_works", lambda: True)
    return path


@pytest.fixture
def settings(tmp_path):
    return tmp_path / "settings.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def request(method, **params):
    return {"jsonrpc": "2.0", "id": 1, "method": method, "params": params}


def notify(inbox, **arguments):
    return mcp.handle(request("tools/call", name="notify", arguments=arguments), inbox, "app", T0)["result"]


@pytest.mark.parametrize("status, event", [("done", ClaudeEvent.REPORTED), ("waiting", ClaudeEvent.WAITING)])
def test_notify_posts_mail(inbox, status, event):
    assert not notify(inbox, status=status, text="private words")["isError"]
    assert inbox.take(T0) == [ClaudeMessage(event, "app", T0)]


@pytest.mark.parametrize("arguments", [{}, {"status": "boom"}, {"status": ["done"]}])
def test_bad_call_posts_nothing(inbox, arguments):
    assert notify(inbox, **arguments)["isError"]
    assert inbox.take(T0) == []


def test_a_report_is_announced_without_a_start():
    tracker = ClaudeTracker(random.Random(1))
    assert tracker.handle(ClaudeMessage(ClaudeEvent.REPORTED, "app", T0)) is Notice.DONE


def test_protocol_basics(inbox):
    answer = mcp.handle(request("initialize", protocolVersion="2025-03-26"), inbox, "app", T0)
    assert answer["result"]["protocolVersion"] == "2025-03-26"
    assert mcp.handle(request("tools/list"), inbox, "app", T0)["result"]["tools"][0]["name"] == "notify"
    assert mcp.handle(request("resources/list"), inbox, "app", T0)["error"]["code"] == mcp.METHOD_NOT_FOUND
    assert mcp.handle({"jsonrpc": "2.0", "method": "notifications/initialized"}, inbox, "app", T0) is None


def test_server_as_a_real_process(tmp_path):
    lines = ["not json", json.dumps(request("tools/call", name="notify", arguments={"status": "done"}))]
    root = Path(__file__).resolve().parent.parent
    done = subprocess.run(
        [sys.executable, "-m", "than.claude.mcp"],
        input="\n".join(lines).encode() + b"\n",
        capture_output=True,
        cwd=root,
        env=os.environ | {"THAN_HOME": str(tmp_path)},
        timeout=30,
    )
    assert done.returncode == 0
    assert json.loads(done.stdout)["result"]["isError"] is False
    assert len(list((tmp_path / "claude" / "events").glob("*.json"))) == 1


def test_link_adds_the_server_and_unlink_removes_it(config, settings):
    before = read(config)
    assert c.connect(settings) is c.Outcome.OK
    assert read(config)["mcpServers"]["than"]["args"] == ["-P", "-m", "than.claude.mcp"]
    assert read(config)["preferences"] == before["preferences"]
    assert c.disconnect(settings) is c.Outcome.OK
    assert read(config) == before


@pytest.mark.parametrize(
    "text", ["not json", '{"mcpServers": []}', '{"mcpServers": {"than": {"command": "other"}}}']
)
def test_odd_or_foreign_app_config_is_left_alone(config, settings, text):
    config.write_text(text, encoding="utf-8")
    assert c.connect(settings) is c.Outcome.OK
    assert c.disconnect(settings) is c.Outcome.OK
    assert config.read_text(encoding="utf-8") == text


def test_an_older_link_gets_the_server(config, settings):
    before = read(config)
    c.connect(settings)
    config.write_text(json.dumps(before), encoding="utf-8")
    assert c.needs_repair(settings)
    c.connect(settings)
    assert not c.needs_repair(settings)


def test_no_claude_app(settings, monkeypatch):
    monkeypatch.setattr(c, "_hook_works", lambda: True)
    assert c.desktop_configs() == []
    assert c.connect(settings) is c.Outcome.OK


def test_the_app_alone_can_be_linked(config, tmp_path):
    """Many people have the Claude app but not Claude Code."""
    settings = tmp_path / "missing" / "settings.json"
    assert c.connect(settings) is c.Outcome.OK
    assert c.is_connected(settings) and not c.needs_repair(settings)
    assert not settings.exists()
    assert c.disconnect(settings) is c.Outcome.OK
    assert not c.is_connected(settings)
