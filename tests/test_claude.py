"""The Claude Code link: hooks, mailbox, session tracking and editing settings.json."""

import io
import json
import os
import random
import subprocess
import sys
import time
from dataclasses import asdict

import pytest

from than.claude import connect as c
from than.claude import hook
from than.claude.inbox import MAX_PENDING, STALE_S, ClaudeInbox
from than.core.claude import (
    LINES,
    LONG_TURN_S,
    WAITING_TIMEOUT_S,
    WORKING_ANIM,
    WORKING_TIMEOUT_S,
    ClaudeEvent,
    ClaudeMessage,
    ClaudeTracker,
    ClaudeUsage,
    Notice,
    UsageWindow,
    current,
)

T0 = 1_800_000_000.0
SECRET = "the password is 1234"


def msg(event, ts=T0, session="a"):
    return ClaudeMessage(event, session, ts)


@pytest.fixture
def tracker():
    return ClaudeTracker(random.Random(1))


@pytest.fixture
def inbox(tmp_path):
    return ClaudeInbox(tmp_path)


# --- following sessions ---


def test_working_then_done_after_a_long_turn(tracker):
    assert tracker.handle(msg(ClaudeEvent.STARTED)) is None
    assert tracker.base_anim(T0 + 5) == WORKING_ANIM
    assert tracker.handle(msg(ClaudeEvent.DONE, T0 + LONG_TURN_S)) is Notice.DONE
    assert tracker.base_anim(T0 + 25) is None


@pytest.mark.parametrize("started, seconds", [(True, LONG_TURN_S - 1), (False, 999)])
def test_quick_or_unknown_turn_is_not_announced(tracker, started, seconds):
    if started:
        tracker.handle(msg(ClaudeEvent.STARTED))
    assert tracker.handle(msg(ClaudeEvent.DONE, T0 + seconds)) is None


def test_waiting_ends_when_answered_seen_or_timed_out(tracker):
    assert tracker.handle(msg(ClaudeEvent.WAITING)) is Notice.WAITING
    assert tracker.base_anim(T0 + 1) == Notice.WAITING.value
    tracker.handle(msg(ClaudeEvent.STARTED, T0 + 2))
    assert tracker.base_anim(T0 + 3) == WORKING_ANIM
    tracker.handle(msg(ClaudeEvent.WAITING, T0 + 4))
    tracker.seen()
    assert tracker.base_anim(T0 + 5) == WORKING_ANIM
    tracker.handle(msg(ClaudeEvent.WAITING, T0 + 6, "b"))
    assert tracker.base_anim(T0 + 6 + WAITING_TIMEOUT_S) == WORKING_ANIM


def test_sessions_are_independent(tracker):
    tracker.handle(msg(ClaudeEvent.STARTED, session="a"))
    tracker.handle(msg(ClaudeEvent.STARTED, session="b"))
    tracker.handle(msg(ClaudeEvent.CLOSED, T0 + 1, "a"))
    assert tracker.base_anim(T0 + 2) == WORKING_ANIM
    tracker.handle(msg(ClaudeEvent.FAILED, T0 + 3, "b"))
    assert tracker.base_anim(T0 + 4) is None


def test_session_that_never_reports_back_is_forgotten(tracker):
    tracker.handle(msg(ClaudeEvent.STARTED))
    assert tracker.base_anim(T0 + WORKING_TIMEOUT_S) is None


def test_limit_is_announced(tracker):
    assert tracker.handle(msg(ClaudeEvent.LIMIT)) is Notice.LIMIT


def test_weekly_warning_once_per_level_and_period(tracker):
    def used(percent, period=T0 + 9999):
        return tracker.update_usage(ClaudeUsage(T0, UsageWindow(percent, period)))

    assert used(79) is None
    assert "81%" in used(81)
    assert used(85) is None
    assert "96%" in used(96)
    assert used(90) is None and used(97) is None
    assert used(10, T0 + 99999) is None  # a new week
    assert used(80, T0 + 99999) is not None


def test_usage_without_a_week_window(tracker):
    assert tracker.update_usage(ClaudeUsage(T0, None, UsageWindow(99))) is None


def test_window_expires_at_reset():
    window = UsageWindow(50, T0)
    assert current(window, T0 - 1) is window
    assert current(window, T0) is None
    assert current(None, T0) is None
    assert current(UsageWindow(5), T0) is not None


def test_every_notice_has_short_lines(tracker):
    for notice in Notice:
        assert tracker.line_for(notice) in LINES[notice]
        assert all(len(line) < 60 for line in LINES[notice])


# --- mailbox ---


def test_messages_come_out_once_in_order(inbox):
    for i in (2, 0, 1):
        inbox.post(msg(ClaudeEvent.DONE, T0 + i, str(i)))
    assert [m.session for m in inbox.take(T0)] == ["0", "1", "2"]
    assert inbox.take(T0) == []


def test_old_and_broken_messages_are_dropped(inbox, tmp_path):
    inbox.post(msg(ClaudeEvent.DONE, T0 - STALE_S - 1))
    for i, bad in enumerate(["{", "[]", "null", '{"event": "ufo", "session": "a", "ts": 1}', "{}"]):
        (tmp_path / "claude" / "events" / f"x{i}.json").write_text(bad)
    assert inbox.take(T0) == []
    assert list((tmp_path / "claude" / "events").iterdir()) == []


def test_inbox_does_not_grow_when_than_is_closed(inbox, tmp_path):
    for i in range(MAX_PENDING * 2):
        inbox.post(msg(ClaudeEvent.DONE, T0 + i))
    assert len(list((tmp_path / "claude" / "events").iterdir())) == MAX_PENDING


def test_usage_is_reported_only_when_it_changes(inbox):
    assert inbox.new_usage() is None
    usage = ClaudeUsage(T0, UsageWindow(41.5, T0 + 9), None)
    inbox.post_usage(usage)
    assert inbox.new_usage() == usage
    assert inbox.new_usage() is None


# --- Hook ---


@pytest.mark.parametrize(
    "data, event",
    [
        ({"hook_event_name": "UserPromptSubmit", "prompt": SECRET}, ClaudeEvent.STARTED),
        ({"hook_event_name": "Stop", "last_assistant_message": SECRET}, ClaudeEvent.DONE),
        ({"hook_event_name": "SessionEnd", "reason": "other"}, ClaudeEvent.CLOSED),
        ({"hook_event_name": "StopFailure", "error": "rate_limit"}, ClaudeEvent.LIMIT),
        ({"hook_event_name": "StopFailure", "error": "server_error"}, ClaudeEvent.FAILED),
        ({"hook_event_name": "Notification", "notification_type": "permission_prompt"}, ClaudeEvent.WAITING),
        ({"hook_event_name": "Notification", "notification_type": "idle_prompt"}, None),
        ({"hook_event_name": "PreToolUse"}, None),
        ({}, None),
    ],
)
def test_hook_translates_events_and_keeps_nothing_else(inbox, tmp_path, data, event):
    out = hook.run("event", json.dumps(data | {"session_id": "s1", "cwd": SECRET}), inbox, T0)
    assert out == ""  # Claude reads what UserPromptSubmit prints
    files = list((tmp_path / "claude" / "events").glob("*")) if event else []
    assert all("1234" not in f.read_text(encoding="utf-8") for f in files)
    assert [m.event for m in inbox.take(T0)] == ([event] if event else [])


def limits(**windows):
    return json.dumps(
        {"rate_limits": {k: {"used_percentage": v, "resets_at": T0 + 60} for k, v in windows.items()}}
    )


def test_status_line_saves_and_prints_usage(inbox):
    assert hook.run("statusline", limits(seven_day=41.2, five_hour=7), inbox, T0) == "Than | week 41% | 5h 7%"
    assert inbox.new_usage() == ClaudeUsage(T0, UsageWindow(41.2, T0 + 60), UsageWindow(7.0, T0 + 60))


@pytest.mark.parametrize(
    "text", ["{}", '{"rate_limits": null}', '{"rate_limits": {"seven_day": {"used_percentage": null}}}']
)
def test_status_line_without_limits_keeps_the_old_numbers(inbox, text):
    hook.run("statusline", limits(seven_day=41), inbox, T0)
    inbox.new_usage()
    assert hook.run("statusline", text, inbox, T0) == "Than"
    assert inbox.new_usage() is None


@pytest.mark.parametrize("text", ["", "{", "[1]", "\x00"])
def test_hook_never_fails(monkeypatch, tmp_path, capsys, text):
    monkeypatch.setenv("THAN_HOME", str(tmp_path))
    monkeypatch.setattr(sys, "stdin", io.TextIOWrapper(io.BytesIO(text.encode())))
    assert hook.main(["event"]) == 0
    assert capsys.readouterr().out == ""


def test_hook_as_a_real_process_from_a_folder_with_a_fake_than(tmp_path):
    """A folder named `than` in the open project must not get in the way."""
    (tmp_path / "than").mkdir()
    (tmp_path / "than" / "__init__.py").write_text("raise SystemExit(9)")
    home = tmp_path / "home"
    env = os.environ | {"THAN_HOME": str(home), "PYTHONPATH": str(c.Path(hook.__file__).parents[2])}
    began = time.time()
    done = subprocess.run(
        [sys.executable, "-P", "-m", "than.claude.hook", "statusline"],
        input=limits(seven_day=50).encode(),
        cwd=tmp_path,
        env=env,
        capture_output=True,
        timeout=30,
    )
    assert (done.returncode, done.stdout.decode(), done.stderr) == (0, "Than | week 50%", b"")
    assert ClaudeInbox(home).new_usage().ts >= began


def test_hook_does_not_load_heavy_modules():
    heavy = {"PySide6", "psutil", "pynvml"}
    code = f"import sys, than.claude.hook; print({heavy} & set(sys.modules))"
    done = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert done.stdout.strip() == "set()"


# --- settings.json ---


@pytest.fixture
def settings(tmp_path, monkeypatch):
    monkeypatch.setattr(c, "_hook_works", lambda: True)
    folder = tmp_path / ".claude"
    folder.mkdir()
    return folder / "settings.json"


OTHER = {"type": "command", "command": "beep.exe"}


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_connect_creates_settings(settings):
    assert c.connect(settings) is c.Outcome.OK
    data = read(settings)
    assert set(data["hooks"]) == set(c.EVENTS)
    handler = data["hooks"]["Stop"][0]["hooks"][0]
    assert handler["async"] is True and handler["args"] == ["-P", "-m", c.MARK, "event"]
    assert c.MARK in data["statusLine"]["command"]


def test_connect_twice_keeps_one_copy(settings):
    c.connect(settings)
    first = settings.read_text(encoding="utf-8")
    c.connect(settings)
    assert settings.read_text(encoding="utf-8") == first


def test_disconnect_restores_exactly_what_was_there(settings):
    before = {
        "model": "opus",
        "hooks": {
            "Stop": [{"hooks": [OTHER]}],
            "PreToolUse": [{"matcher": "Bash", "hooks": [OTHER]}],
            "Setup": [],
        },
        "note": "tiếng Việt",
    }
    settings.write_text(json.dumps(before), encoding="utf-8")
    assert c.connect(settings) is c.Outcome.OK
    assert read(settings)["hooks"]["Stop"][0] == {"hooks": [OTHER]}
    assert c.disconnect(settings) is c.Outcome.OK
    assert read(settings) == before


def test_disconnect_spares_a_neighbour_in_the_same_group(settings):
    c.connect(settings)
    data = read(settings)
    data["hooks"]["Stop"][0]["hooks"].append(OTHER)
    settings.write_text(json.dumps(data), encoding="utf-8")
    c.disconnect(settings)
    assert read(settings) == {"hooks": {"Stop": [{"hooks": [OTHER]}]}}


def test_existing_status_line_is_never_replaced(settings):
    mine = {"type": "command", "command": "my-line.sh"}
    settings.write_text(json.dumps({"statusLine": mine}), encoding="utf-8")
    assert c.connect(settings) is c.Outcome.OK_WITHOUT_USAGE
    assert read(settings)["statusLine"] == mine
    c.disconnect(settings)
    assert read(settings) == {"statusLine": mine}


@pytest.mark.parametrize(
    "text", ["{broken", "[]", '{"hooks": []}', '{"hooks": {"Stop": {}}}', '{"a": 1, // comment\n}']
)
def test_strange_settings_are_left_untouched(settings, text):
    settings.write_text(text, encoding="utf-8")
    assert c.connect(settings) is c.Outcome.BAD_SETTINGS
    assert c.disconnect(settings) is c.Outcome.BAD_SETTINGS
    assert settings.read_text(encoding="utf-8") == text


def test_a_backup_is_kept(settings):
    settings.write_text('{"model": "opus"}', encoding="utf-8")
    c.connect(settings)
    assert read(settings.with_name("settings.json.than-backup")) == {"model": "opus"}


def test_no_claude_folder(tmp_path):
    path = tmp_path / "none" / "settings.json"
    assert c.connect(path) is c.Outcome.NO_CLAUDE
    assert c.disconnect(path) is c.Outcome.OK
    assert not path.parent.exists()


def test_broken_hook_is_not_installed(settings, monkeypatch):
    monkeypatch.setattr(c, "_hook_works", lambda: False)
    assert c.connect(settings) is c.Outcome.HOOK_BROKEN
    assert not settings.exists()


def test_write_failure_is_reported(settings, monkeypatch):
    monkeypatch.setattr(c.os, "replace", lambda *_: (_ for _ in ()).throw(PermissionError()))
    assert c.connect(settings) is c.Outcome.WRITE_FAILED
    assert not settings.exists()


def test_symlinked_settings_stay_a_symlink(settings, tmp_path):
    real = tmp_path / "dotfiles.json"
    real.write_text("{}")
    try:
        settings.symlink_to(real)
    except OSError:
        pytest.skip("Windows needs a privilege for symlinks")
    c.connect(settings)
    assert settings.is_symlink() and "hooks" in read(real)


@pytest.mark.parametrize(
    "python, short, expected",
    [
        (r"C:\Py\python.exe", None, "C:/Py/python.exe -P -m"),
        (r"C:\Nguyen Van\python.exe", r"C:\NGUYEN~1\python.exe", "C:/NGUYEN~1/python.exe -P -m"),
        (r"C:\Nguyen Van\python.exe", r"C:\Nguyen Van\python.exe", '"C:/Nguyen Van/python.exe" -P -m'),
    ],
)
def test_status_command_suits_bash_and_powershell(monkeypatch, python, short, expected):
    monkeypatch.setattr(c, "_python", lambda: python)
    monkeypatch.setattr(c, "short_path", lambda _: short)
    assert c._status_command().startswith(expected)


def test_config_dir_can_be_moved(monkeypatch, tmp_path):
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path))
    assert c.settings_path() == tmp_path / "settings.json"


def test_real_hook_command_works(monkeypatch):
    monkeypatch.setenv("PYTHONPATH", str(c.Path(hook.__file__).parents[2]))
    assert c._hook_works()


def test_messages_are_plain_data():
    assert set(asdict(msg(ClaudeEvent.DONE))) == {"event", "session", "ts"}


# --- breaking settings.json, and rare cases ---


@pytest.mark.parametrize(
    "content",
    [b"", '{"a": 1}'.encode("utf-16"), b'{"a": "\xe9"}', b'{"hooks": null}', b'{"hooks": {"Stop": null}}'],
)
def test_unreadable_bytes_are_never_rewritten(settings, content):
    settings.write_bytes(content)
    assert c.connect(settings) is c.Outcome.BAD_SETTINGS
    assert settings.read_bytes() == content
    assert [p.name for p in settings.parent.iterdir()] == ["settings.json"]


def test_bom_accents_and_big_numbers_survive(settings):
    settings.write_bytes('\ufeff{"note": "Đỗ Phủ", "big": 12345678901234567890123}'.encode())
    assert c.connect(settings) is c.Outcome.OK
    c.disconnect(settings)
    assert read(settings) == {"note": "Đỗ Phủ", "big": 12345678901234567890123}


def test_handlers_of_unknown_shape_are_kept(settings):
    strange = {"Stop": ["x", None, 7, {"hooks": "q"}, {"hooks": [1, None, c.MARK]}, {"matcher": "*"}]}
    settings.write_text(json.dumps({"hooks": strange}), encoding="utf-8")
    c.connect(settings)
    c.disconnect(settings)
    assert read(settings) == {"hooks": strange}


@pytest.mark.parametrize("line", ["my-line.sh", 5, [], {"type": "static"}])
def test_status_line_of_unknown_shape_is_kept(settings, line):
    settings.write_text(json.dumps({"statusLine": line}), encoding="utf-8")
    assert c.connect(settings) is c.Outcome.OK_WITHOUT_USAGE
    c.disconnect(settings)
    assert read(settings) == {"statusLine": line}


def test_reconnecting_replaces_a_moved_python(settings, monkeypatch):
    monkeypatch.setattr(c, "_python", lambda: "/old/python")
    c.connect(settings)
    monkeypatch.setattr(c, "_python", lambda: "/new with spaces/python")
    c.connect(settings)
    text = settings.read_text(encoding="utf-8")
    assert "/old/" not in text
    assert text.count(c.MARK) == len(c.EVENTS) + 1


def test_edit_made_while_the_hook_is_being_checked_is_kept(settings, monkeypatch):
    """The test run takes from a few hundred ms to 15 s, time enough for the user to allow a command."""
    settings.write_text('{"model": "opus"}', encoding="utf-8")

    def slow_check():
        settings.write_text('{"model": "opus", "permissions": {"allow": ["Bash"]}}', encoding="utf-8")
        return True

    monkeypatch.setattr(c, "_hook_works", slow_check)
    c.connect(settings)
    assert read(settings).get("permissions") == {"allow": ["Bash"]}


def test_settings_are_flushed_before_replacing(settings, monkeypatch):
    order = []
    fsync, replace_file = c.os.fsync, c.os.replace
    monkeypatch.setattr(c.os, "fsync", lambda fd: (order.append("fsync"), fsync(fd))[1])
    monkeypatch.setattr(c.os, "replace", lambda a, b: (order.append("replace"), replace_file(a, b))[1])
    settings.write_text("{}", encoding="utf-8")
    c.connect(settings)
    assert "fsync" in order[: order.index("replace")]


def test_half_an_emoji_in_settings(settings):
    settings.write_text('{"note": "\\ud83d"}', encoding="utf-8")
    assert c.connect(settings) in (c.Outcome.OK, c.Outcome.WRITE_FAILED)


def test_a_very_long_turn_is_announced(tracker):
    tracker.handle(msg(ClaudeEvent.STARTED, ts=0))
    for now in range(0, 2400, 60):
        tracker.base_anim(now)
    assert tracker.handle(msg(ClaudeEvent.DONE, ts=2400)) is Notice.DONE


def test_no_warning_for_a_week_that_is_over(tracker):
    assert tracker.update_usage(ClaudeUsage(5000.0, UsageWindow(96, resets_at=4000.0))) is None
