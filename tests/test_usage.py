"""Asking Claude Code for the limits. A stand-in plays Claude Code, so no real one ever starts."""

import json
import os
import shutil
import sys
import time

import pytest

from than.claude import usage
from than.claude.inbox import ClaudeInbox
from than.claude.usage import ARGUMENTS, Problem, UsageCheck, ask_claude, parse_answer

NOW = 1_798_685_294.0


def row(kind, percent, resets="2026-12-31T06:10:00Z"):
    return {"kind": kind, "group": "x", "percent": percent, "resets_at": resets, "severity": "normal"}


def answer(rows, **extra):
    """One line like those of `claude -p /usage --output-format stream-json`."""
    report = {"session": {}, "rate_limits": None if rows is None else {"limits": rows}}
    return json.dumps({"type": "assistant", "message": {}, "usage_report": report, **extra})


FULL = [row("session", 28), row("weekly_all", 38.5, "2027-01-02T05:00:00+00:00"), row("weekly_scoped", 90)]


def test_both_limits_are_read():
    found = parse_answer(['{"type": "system"}', "not json", answer(FULL), '{"type": "result"}'], NOW)
    assert (found.ts, found.five_hour.used, found.week.used) == (NOW, 28, 38.5)
    assert found.five_hour.resets_at == 1_798_697_400.0


def test_one_limit_is_enough():
    found = parse_answer([answer([row("weekly_all", 5, None), row("session", "?")])], NOW)
    assert found.week.used == 5 and found.week.resets_at is None and found.five_hour is None


@pytest.mark.parametrize(
    ("lines", "problem"),
    [
        ([], Problem.OUTDATED),
        (['{"type": "result", "result": "Unknown skill: usage"}'], Problem.OUTDATED),
        (['{"type": "assistant", "message": {}}'], Problem.NO_PLAN),  # signed out, or an API key
        ([answer(None)], Problem.FAILED),
        ([answer([])], Problem.FAILED),
        ([answer([None, 3, {"kind": ["session"]} | {"kind": "new"}])], Problem.FAILED),
        (["[]", "3", '{"type": "assistant", "usage_report": 5}'], Problem.NO_PLAN),
    ],
)
def test_no_limits(lines, problem):
    assert parse_answer(lines, NOW) is problem


def stand_in(tmp_path, monkeypatch, output):
    """A `claude` that notes its arguments and prints `output`."""
    script = tmp_path / "fake.py"
    script.write_text(
        "import json, os, sys\n"
        f"json.dump([sys.argv[1:], os.getcwd()], open({str(tmp_path / 'asked.json')!r}, 'w'))\n"
        f"print({output!r})\n",
        encoding="utf-8",
    )
    folder = tmp_path / "with space"
    folder.mkdir()
    if os.name == "nt":
        claude = folder / "claude.cmd"  # like an npm install
        claude.write_text(f'@"{sys.executable}" "{script}" %*\n')
    else:
        claude = folder / "claude"
        claude.write_text(f'#!/bin/sh\nexec "{sys.executable}" "{script}" "$@"\n')
        claude.chmod(0o755)
    monkeypatch.setattr(usage, "find_claude", lambda: str(claude))


def test_claude_code_is_run_with_nothing_but_the_question(tmp_path, monkeypatch):
    stand_in(tmp_path, monkeypatch, answer(FULL))
    home = tmp_path / "than"
    home.mkdir()
    assert ask_claude(home).week.used == 38.5
    arguments, folder = json.loads((tmp_path / "asked.json").read_text())
    assert arguments == list(ARGUMENTS)
    assert os.path.samefile(folder, home)
    assert not list(home.iterdir())


def test_missing_and_broken_claude(tmp_path, monkeypatch):
    assert ask_claude(tmp_path) is Problem.MISSING
    monkeypatch.setattr(usage, "find_claude", lambda: str(tmp_path / "gone"))
    assert ask_claude(tmp_path) is Problem.FAILED


def test_the_answer_reaches_the_inbox(tmp_path, monkeypatch, qtbot):
    stand_in(tmp_path, monkeypatch, answer(FULL))
    inbox = ClaudeInbox(tmp_path)
    check = UsageCheck(inbox, tmp_path)
    check.ask(0)
    qtbot.waitUntil(lambda: not check.busy, timeout=20_000)
    assert check.problem is None
    assert inbox.new_usage().five_hour.used == 28


def test_questions_do_not_pile_up(tmp_path, monkeypatch, qtbot):
    asked = []
    monkeypatch.setattr(usage, "ask_claude", lambda _: asked.append(1) or time.sleep(0.1) or Problem.FAILED)
    check = UsageCheck(ClaudeInbox(tmp_path), tmp_path)
    check.ask(0)
    check.ask(0)
    qtbot.waitUntil(lambda: not check.busy)
    check.ask(60)
    assert len(asked) == 1 and check.problem is Problem.FAILED
    monkeypatch.setattr(usage, "ask_claude", lambda _: 1 / 0)
    check.ask(0)
    qtbot.waitUntil(lambda: not check.busy)
    assert check.problem is Problem.FAILED


@pytest.mark.skipif(os.name == "nt", reason="looks for a Mac or Linux file")
def test_claude_is_found_outside_the_path(tmp_path, monkeypatch):
    monkeypatch.undo()
    claude = tmp_path / ".local" / "bin" / "claude"
    claude.parent.mkdir(parents=True)
    claude.write_text("#!/bin/sh\n")
    claude.chmod(0o755)
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", "/nowhere")
    assert usage.find_claude() == str(claude)
    assert shutil.which("claude") is None


def program(path):
    path.parent.mkdir(parents=True)
    path.write_text("")
    path.chmod(0o755)
    return path


@pytest.fixture
def bare_home(tmp_path, monkeypatch):
    """A home folder without an installed Claude Code."""
    monkeypatch.undo()
    monkeypatch.setattr(usage.Path, "home", lambda: tmp_path)
    monkeypatch.setattr(usage.shutil, "which", lambda *_args, **_kwargs: None)
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    return tmp_path


def test_the_newest_copy_in_an_editor_or_the_app_is_found(bare_home, monkeypatch):
    monkeypatch.setattr(usage.sys, "platform", "darwin")
    assert usage.find_claude() is None
    extensions = bare_home / ".vscode" / "extensions"
    app = bare_home / "Library" / "Application Support" / "Claude"
    inside = "claude.app/Contents/MacOS/claude"
    program(app / "claude-code-vm" / "3.0.0" / "claude")  # a Linux program, not for this computer
    assert usage.find_claude() is None
    program(app / "claude-code" / "2.1.9" / "2e91923ba1d1" / inside)
    program(extensions / "anthropic.claude-code-2.1.99-darwin-arm64" / "resources/native-binary/claude")
    newest = program(extensions / "anthropic.claude-code-2.1.358-darwin-arm64/resources/native-binary/claude")
    assert usage.find_claude() == str(newest)
    newest = program(app / "claude-code" / "2.2.0" / inside)
    assert usage.find_claude() == str(newest)


def test_copies_are_found_on_windows(bare_home, monkeypatch):
    monkeypatch.setattr(usage.sys, "platform", "win32")
    in_app = program(bare_home / "roaming" / "Claude" / "claude-code" / "2.1.300" / "claude.exe")
    assert usage.find_claude() == str(in_app)
    name = "anthropic.claude-code-2.1.358-win32-x64"
    in_editor = program(bare_home / ".cursor/extensions" / name / "resources/native-binary/claude.exe")
    assert usage.find_claude() == str(in_editor)


def test_an_installed_claude_code_comes_first(bare_home, monkeypatch):
    program(bare_home / ".vscode/extensions/anthropic.claude-code-9.9.9/resources/native-binary/claude")
    monkeypatch.setattr(usage.shutil, "which", lambda *_args, **_kwargs: "/bin/claude")
    assert usage.find_claude() == "/bin/claude"
