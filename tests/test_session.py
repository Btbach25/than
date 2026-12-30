import json
import subprocess
import sys
from types import SimpleNamespace

import pytest

from than.core.types import CrashInfo
from than.monitor import session as session_module
from than.monitor.session import BEAT_S, SessionGuard, find_unexpected_shutdown

BOOT = 1_000.0
NEXT_BOOT = 9_000.0


class Lookup:
    """A fake Windows event log that remembers the time it was asked about."""

    def __init__(self, answer):
        self.answer = answer
        self.asked = []

    def __call__(self, since):
        self.asked.append(since)
        return self.answer


def guard(folder, boot=BOOT, answer=None):
    return SessionGuard(folder, lookup=Lookup(answer), boot_time=lambda: boot)


def killed_run(folder):
    """A run that was killed, with its last beat at second 2100."""
    first = guard(folder)
    first.start(2000.0)
    first.beat(2100.0)


def read(folder):
    return json.loads((folder / "session.json").read_text(encoding="utf-8"))


def test_first_run(tmp_path):
    assert guard(tmp_path / "new").start(1.0) is None


def test_clean_exit(tmp_path):
    first = guard(tmp_path)
    first.start(2000.0)
    first.close()
    second = guard(tmp_path, boot=NEXT_BOOT, answer=True)
    assert second.start(9100.0) is None
    assert second._lookup.asked == []


def test_app_killed_without_reboot(tmp_path):
    killed_run(tmp_path)
    second = guard(tmp_path, answer=True)
    assert second.start(2200.0) == CrashInfo(last_seen=2100.0, unexpected_shutdown=False)
    assert second._lookup.asked == []


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (True, CrashInfo(2100.0, True)),
        (False, None),  # Windows shut down normally and killed the app
        (None, CrashInfo(2100.0, True)),  # the event log can't be read
    ],
)
def test_reboot(tmp_path, answer, expected):
    killed_run(tmp_path)
    second = guard(tmp_path, boot=NEXT_BOOT, answer=answer)
    assert second.start(9100.0) == expected
    assert second._lookup.asked == [2100.0]


@pytest.mark.parametrize(("drift", "rebooted"), [(-60, False), (60, False), (61, True)])
def test_clock_drift_is_not_a_reboot(tmp_path, drift, rebooted):
    killed_run(tmp_path)
    info = guard(tmp_path, boot=BOOT + drift, answer=True).start(2200.0)
    assert info.unexpected_shutdown is rebooted


def test_slow_drift_is_followed_by_beats(tmp_path):
    clock = SimpleNamespace(boot=BOOT)
    first = SessionGuard(tmp_path, lookup=Lookup(True), boot_time=lambda: clock.boot)
    first.start(2000.0)
    clock.boot += 50
    first.beat(2100.0)
    info = guard(tmp_path, boot=BOOT + 100, answer=True).start(2200.0)
    assert info.unexpected_shutdown is False


@pytest.mark.parametrize(
    "content",
    [
        "",
        "{",
        "[]",
        "null",
        "{}",
        '{"start": 1, "last_beat": "x", "boot_time": 1, "clean": false}',
        "\x00\x00",
    ],
)
def test_corrupt_file(tmp_path, content):
    (tmp_path / "session.json").write_text(content, encoding="utf-8")
    assert guard(tmp_path, answer=True).start(5.0) is None
    assert read(tmp_path)["start"] == 5.0


def test_file_content_and_no_leftover(tmp_path):
    first = guard(tmp_path)
    first.start(2000.0)
    assert read(tmp_path) == {"start": 2000.0, "last_beat": 2000.0, "boot_time": BOOT, "clean": False}
    first.close()
    assert read(tmp_path)["clean"] is True
    assert [p.name for p in tmp_path.iterdir()] == ["session.json"]


def test_beats_are_throttled(tmp_path):
    first = guard(tmp_path)
    first.start(2000.0)
    first.beat(2000.0 + BEAT_S - 1)
    assert read(tmp_path)["last_beat"] == 2000.0
    first.beat(2000.0 + BEAT_S)
    assert read(tmp_path)["last_beat"] == 2000.0 + BEAT_S
    first.beat(500.0)  # the clock was set back
    assert read(tmp_path)["last_beat"] == 500.0


def test_beat_after_close_does_not_undo_it(tmp_path):
    first = guard(tmp_path)
    first.start(2000.0)
    first.close()
    first.beat(3000.0)
    first.close()
    assert read(tmp_path)["clean"] is True


def test_calls_before_start_do_nothing(tmp_path):
    idle = guard(tmp_path)
    idle.beat(1.0)
    idle.close()
    assert list(tmp_path.iterdir()) == []


def test_write_error_keeps_old_file_and_recovers(tmp_path, monkeypatch, caplog):
    first = guard(tmp_path)
    first.start(2000.0)

    def locked(*_):
        raise PermissionError("held by another program")

    with monkeypatch.context() as patch:
        patch.setattr(session_module.os, "replace", locked)
        first.beat(2100.0)
        first.beat(2101.0)
    assert len(caplog.records) == 1
    assert read(tmp_path)["last_beat"] == 2000.0
    first.beat(2102.0)
    assert read(tmp_path)["last_beat"] == 2102.0


def test_unreadable_boot_time(tmp_path):
    def broken():
        raise RuntimeError("no btime")

    killed_run(tmp_path)
    info = SessionGuard(tmp_path, lookup=Lookup(True), boot_time=broken).start(2200.0)
    assert info == CrashInfo(last_seen=2100.0, unexpected_shutdown=False)


@pytest.fixture
def wevtutil(monkeypatch):
    """A fake subprocess.run on a fake Windows PC."""
    fake = SimpleNamespace(stdout=b"", error=None, command=None, options=None)

    def run(command, **options):
        fake.command, fake.options = command, options
        if fake.error:
            raise fake.error
        return SimpleNamespace(stdout=fake.stdout)

    monkeypatch.setattr(session_module, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(session_module.subprocess, "run", run)
    return fake


@pytest.mark.parametrize(
    ("stdout", "expected"), [(b"<Event xmlns='...'></Event>\r\n", True), (b"", False), (b"\r\n", False)]
)
def test_event_log_answer(wevtutil, stdout, expected):
    wevtutil.stdout = stdout
    assert find_unexpected_shutdown(0.0) is expected


def test_event_log_command(wevtutil):
    find_unexpected_shutdown(86_400.0)
    assert wevtutil.command[0].endswith("wevtutil.exe")
    assert wevtutil.command[1:3] == ["qe", "System"]
    query = wevtutil.command[-1]
    assert query.startswith("/q:*[System[")
    assert "EventID=41" in query
    assert "EventID=6008" in query
    assert "@SystemTime>='1970-01-02T00:00:00.000Z'" in query
    assert query.count("[") == query.count("]")
    assert query.count("(") == query.count(")")
    assert wevtutil.options["timeout"] > 0
    assert "shell" not in wevtutil.options


@pytest.mark.parametrize(
    "error",
    [
        FileNotFoundError(),
        subprocess.TimeoutExpired("wevtutil", 5),
        subprocess.CalledProcessError(5, "wevtutil"),
    ],
)
def test_event_log_failure(wevtutil, error):
    wevtutil.error = error
    assert find_unexpected_shutdown(0.0) is None


def test_absurd_timestamp(wevtutil):
    assert find_unexpected_shutdown(1e30) is None


@pytest.mark.skipif(sys.platform == "win32", reason="only for the non-Windows branch")
def test_event_log_off_windows():
    assert find_unexpected_shutdown(0.0) is None


@pytest.mark.skipif(sys.platform != "win32", reason="needs the real wevtutil")
def test_real_event_log_accepts_the_query():
    """A time far in the future: the query must be valid and match nothing."""
    assert find_unexpected_shutdown(4_000_000_000.0) is False


def test_a_beat_cannot_undo_a_clean_exit(tmp_path, monkeypatch):
    """The UI thread closes the session while the monitor thread may be about to beat."""
    guard = SessionGuard(tmp_path, boot_time=lambda: 0.0)
    guard.start(1000)
    monkeypatch.setattr(guard, "mark_clean", lambda: pytest.fail("close must be a single step"))
    guard.close()
    guard.beat(5000)
    assert json.loads((tmp_path / "session.json").read_text())["clean"] is True
