"""Integration tests: the real ThanApp and MonitorWorker, with only the measurements faked."""

import json
import os
import platform
import random
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

import pytest
from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QThread
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QCheckBox, QPushButton

import than.app
import than.claude.connect as connect_module
import than.claude.usage
import than.worker
from than.app import HUNT_CHANCE, STROLL_CHANCE, ThanApp, call_back
from than.claude.connect import Outcome
from than.claude.usage import Problem
from than.core import config as config_module
from than.core.brain import IDLE_WEIGHTS
from than.core.care import FOODS, Care
from than.core.claude import ClaudeEvent, ClaudeMessage, ClaudeUsage, UsageWindow
from than.core.config import Config, load_config, save_config
from than.core.lines import LINES, WATER_LINES, _for_this_computer, mood_text
from than.core.types import CrashInfo, Mood, ProcInfo, Snapshot
from than.ledger import Ledger
from than.monitor.incidents import IncidentLog
from than.monitor.session import SessionGuard
from than.monitor.store import Store
from than.ui.incidents_dialog import IncidentsDialog
from than.ui.pet_window import QUIET_OPACITY, State
from than.worker import MonitorWorker

ROOT = Path(__file__).resolve().parent.parent
BOOT = 1_000_000.0
T0 = 1_800_000_000.0
CRASH = CrashInfo(last_seen=T0 - 3600, unexpected_shutdown=True)
CLICK_THROUGH = Qt.WindowType.WindowTransparentForInput

HEALTHY = Snapshot(
    ts=T0,
    cpu_percent=5.0,
    gpu_percent=3.0,
    gpu_temp=45.0,
    ram_percent=40.0,
    ram_used_gb=6.4,
    ram_total_gb=16.0,
    battery_percent=100.0,
    plugged=True,
    disk_free_percent=50.0,
    net_ok=True,
)


class FakeMachine:
    """Stands in for Sampler, shared by the test and the monitor thread."""

    def __init__(self):
        self.snap = HEALTHY
        self.delay = 0.0
        self.samples = 0
        self.asked = []  # every request for the process list
        self.closed = 0
        self.thread = None

    def sample(self):
        time.sleep(self.delay)
        self.thread = QThread.currentThread()
        self.samples += 1
        return replace(self.snap, ts=time.time())

    def top_processes(self, by="ram", n=5):
        self.asked.append(by)
        return [ProcInfo("game.exe", 7, 2048.0, 12.0)]

    def close(self):
        self.closed += 1


@pytest.fixture
def machine(monkeypatch):
    fake = FakeMachine()
    monkeypatch.setattr(than.worker, "Sampler", lambda: fake)
    monkeypatch.setattr(
        than.worker, "SessionGuard", lambda folder: SessionGuard(folder, lambda _: None, lambda: BOOT)
    )
    return fake


@pytest.fixture
def registry(monkeypatch):
    """A fake Run key, so no test ever touches the real registry."""
    state = {"enabled": False, "works": True, "calls": []}

    def fake(enabled):
        state["calls"].append(enabled)
        if state["works"]:
            state["enabled"] = enabled
        return state["works"]

    monkeypatch.setattr(than.app, "set_autostart", fake)
    monkeypatch.setattr(than.app, "is_autostart", lambda: state["enabled"])
    return state


@pytest.fixture
def make_app(qtbot, machine, registry, tmp_path):
    apps = []

    def make(folder=tmp_path):
        app = ThanApp(folder, random.Random(1))
        apps.append(app)
        qtbot.addWidget(app.pet)
        qtbot.addWidget(app.panel)
        return app

    yield make
    for app in apps:
        app.stop()
        assert app._thread.wait(5000)
        if app._dialog:
            app._dialog.close()
        app.pet.hide()
        app.panel.hide()


@pytest.fixture
def shown(make_app):
    """The app is up but the monitor thread isn't: tests feed on_snapshot themselves."""
    app = make_app()
    app.pet.show()
    return app


@pytest.fixture
def tray_messages(monkeypatch):
    messages = []
    monkeypatch.setattr(than.app.Tray, "showMessage", lambda _self, title, text, *_: messages.append(text))
    return messages


def session_file(folder):
    return json.loads((folder / "session.json").read_text(encoding="utf-8"))


def write_crashed_session(folder, boot_time=BOOT - 5000):
    raw = {"start": T0 - 7200, "last_beat": T0 - 3600, "boot_time": boot_time, "clean": False}
    (folder / "session.json").write_text(json.dumps(raw), encoding="utf-8")


def feed(app, start=T0, seconds=0, step=3, **changes):
    """Feed samples `step` seconds apart and return the time of the next one."""
    ts = start
    while ts <= start + seconds:
        app.on_snapshot(replace(HEALTHY, ts=ts, **changes))
        ts += step
    return ts


def crash_label():
    return time.strftime("%H:%M on %d %b", time.localtime(CRASH.last_seen))


# --- starting and stopping ---


def test_start_samples_in_the_background_thread(make_app, machine, qtbot):
    app = make_app()
    app.start()
    assert app.pet.isVisible()
    assert app.pet.anim == "hello"
    qtbot.waitUntil(lambda: app._snap is not None)
    assert machine.thread is app._thread
    assert machine.thread is not QThread.currentThread()


def test_stop_is_fast_and_clean(make_app, machine, qtbot, tmp_path):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: machine.samples > 0)
    assert session_file(tmp_path)["clean"] is False
    began = time.monotonic()
    app.stop()
    assert time.monotonic() - began < 1
    assert not app._thread.isRunning()
    assert session_file(tmp_path)["clean"] is True
    assert machine.closed == 1
    assert not app._idle_timer.isActive()


def test_stop_right_after_start(make_app, tmp_path):
    """Quit before the monitor thread has run: stop must wait behind start."""
    app = make_app()
    app.start()
    app.stop()
    assert not app._thread.isRunning()
    # Stopping before the first write leaves no file at all, which is clean too.
    assert not (tmp_path / "session.json").exists() or session_file(tmp_path)["clean"] is True


def test_stop_twice(make_app, machine, qtbot, tmp_path):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: machine.samples > 0)
    app.stop()
    app.stop()
    assert machine.closed == 1
    assert session_file(tmp_path)["clean"] is True


def test_stop_before_start(make_app, tmp_path):
    app = make_app()
    app.stop()
    assert not app._thread.isRunning()
    assert not (tmp_path / "session.json").exists()


def test_stop_with_panel_and_dialog_open(make_app, machine, qtbot, tmp_path):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: machine.samples > 0)
    app.open_panel()
    app.open_settings()
    app.stop()
    assert not app._process_timer.isActive()
    assert session_file(tmp_path)["clean"] is True


def test_no_sampling_after_stop(make_app, machine, qtbot):
    save = Config(sample_s=1)
    app = make_app()
    app.apply_config(save)
    app.start()
    qtbot.waitUntil(lambda: machine.samples > 0)
    app.stop()
    count = machine.samples
    qtbot.wait(1200)
    assert machine.samples == count


# --- the real main() in its own process ---

RUNNER = """
import sys, time
from PySide6.QtCore import QTimer
import than.app as app, than.worker as worker
{setup}
original = app.ThanApp.start
def start(self):
    original(self)
    print("started", flush=True)
    {after}
app.ThanApp.start = start
sys.exit(app.main())
"""
QUIT_SOON = "QTimer.singleShot(400, app.QApplication.quit)"


def main_process(folder, setup="", after=QUIT_SOON):
    env = os.environ | {"THAN_HOME": str(folder), "QT_QPA_PLATFORM": "offscreen", "PYTHONIOENCODING": "utf-8"}
    code = RUNNER.format(setup=setup, after=after)
    return subprocess.Popen(
        [sys.executable, "-c", code],
        cwd=ROOT,
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
    )


def run_main(folder, setup="", after=QUIT_SOON):
    process = main_process(folder, setup, after)
    out, _ = process.communicate(timeout=30)
    return process.returncode, out


def test_main_runs_and_exits_cleanly(tmp_path):
    code, out = run_main(tmp_path)
    assert code == 0, out
    assert "started" in out
    assert "Traceback" not in out
    assert "QThread" not in out
    assert session_file(tmp_path)["clean"] is True


def test_second_instance_exits_and_a_killed_one_does_not_block(tmp_path):
    first = main_process(tmp_path, after="")
    try:
        assert any(line.strip() == "started" for line in first.stdout)
        # QLockFile thinks a lock older than 30 seconds may be abandoned; it still must not be stolen.
        old = time.time() - 600
        os.utime(tmp_path / "than.lock", (old, old))
        code, out = run_main(tmp_path)
        assert code == 0
        assert "started" not in out
        assert first.poll() is None
        log = tmp_path / "than.log"
        deadline = time.time() + 10
        while "Called back" not in log.read_text(encoding="utf-8") and time.time() < deadline:
            time.sleep(0.1)
        assert "Called back" in log.read_text(encoding="utf-8")
    finally:
        first.kill()
        first.communicate(timeout=10)
    code, out = run_main(tmp_path)
    assert code == 0, out
    assert "started" in out
    assert "already running" in (tmp_path / "than.log").read_text(encoding="utf-8")


def test_opening_than_again_brings_a_hidden_one_back(shown, qtbot, tmp_path):
    shown.toggle_pet()
    assert not shown.pet.isVisible()
    call_back(tmp_path)
    qtbot.waitUntil(shown.pet.isVisible, timeout=5000)
    assert shown.pet.anim == "hello"
    assert not list((tmp_path / "calls").glob("*"))
    assert shown.tray._visible_action.text() == "Hide Than"


def test_activation_on_a_mac_brings_it_back_but_our_own_windows_do_not(shown):
    active = Qt.ApplicationState.ApplicationActive
    shown.toggle_pet()
    shown.open_panel()
    shown.on_activation(active)
    assert not shown.pet.isVisible()
    shown._activated_at = -100.0
    shown.on_activation(Qt.ApplicationState.ApplicationInactive)
    assert not shown.pet.isVisible()
    shown.on_activation(active)
    assert shown.pet.isVisible()


SLOW_SAMPLER = """
class Slow(worker.Sampler):
    def sample(self):
        time.sleep(4)
        return super().sample()
worker.Sampler = Slow
"""


def test_quit_while_a_measurement_is_stuck(tmp_path):
    """wevtutil may take up to 5 seconds, and NVML and psutil can hang for a few as well."""
    # Quit once the measurement has begun, which takes a while on a slow computer.
    after = f"""
    from pathlib import Path
    def quit_when_measuring():
        ready = Path({str(tmp_path)!r}, "session.json").exists()
        QTimer.singleShot(200 if ready else 50, app.QApplication.quit if ready else quit_when_measuring)
    quit_when_measuring()
"""
    code, out = run_main(tmp_path, SLOW_SAMPLER, after)
    assert code == 0, out
    assert session_file(tmp_path)["clean"] is True


# QSessionManager can't be created from Python, so replace Qt's signal with one of the same name.
FAKE_SHUTDOWN_SIGNAL = """
from PySide6.QtCore import Signal
class FakeQt(app.QApplication):
    commitDataRequest = Signal(object)
app.QApplication = FakeQt
"""


def test_cancelled_windows_shutdown_keeps_than_alive(tmp_path):
    """Windows asks before shutdown, another app refuses, and the session goes on."""
    after = """
    self.apply_config(app.replace(self.config, sample_s=1))
    def ask():
        app.QApplication.instance().commitDataRequest.emit(None)
        self._snap = None
    def report():
        print("alive", self._snap is not None, self.tray.isVisible(), flush=True)
        app.QApplication.quit()
    QTimer.singleShot(500, ask)
    QTimer.singleShot(2500, report)
"""
    code, out = run_main(tmp_path, FAKE_SHUTDOWN_SIGNAL, after)
    assert code == 0, out
    assert "alive True" in out


@pytest.mark.parametrize("blocked", ["than.log", "than.lock"])
def test_main_starts_when_data_files_cannot_be_written(tmp_path, blocked):
    (tmp_path / blocked).mkdir()  # opening it for writing fails on every OS, even as root
    code, out = run_main(tmp_path)
    assert code == 0, out
    assert "started" in out


def test_read_only_data_folder(qtbot, make_app, machine, tmp_path):
    """A file sits where the folder should be: every write fails and Than lives on."""
    blocked = tmp_path / "blocked"
    blocked.write_text("", encoding="utf-8")
    app = make_app(blocked)
    app.start()
    qtbot.waitUntil(lambda: app._snap is not None)
    app.set_muted(True)
    assert app.config.muted is True
    app.stop()
    assert not app._thread.isRunning()


# --- the PC cutting out ---


def test_crash_is_shown_until_petted(make_app, qtbot, tmp_path):
    write_crashed_session(tmp_path)
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: app._mood is Mood.CRASHED)
    assert crash_label() in app._mood_label
    assert app.pet._bubble.text in LINES[Mood.CRASHED]
    app.pet.petted.emit()
    app.on_snapshot(replace(HEALTHY, ts=time.time()))
    assert app._mood is Mood.IDLE


def test_crash_time_is_shown_when_panel_opens(shown):
    shown.on_crash(CRASH)
    feed(shown)
    shown.open_panel()
    assert crash_label() in shown.panel.mood.text()
    feed(shown, T0 + 3)
    assert shown._mood is Mood.IDLE


def test_crash_time_stays_while_panel_is_open(shown):
    """The spoken line has no time in it, so the panel must keep showing it until closed."""
    shown.on_crash(CRASH)
    feed(shown)
    shown.open_panel()
    feed(shown, T0 + 3)
    assert shown.panel.isVisible()
    assert crash_label() in shown.panel.mood.text()


def test_unseen_crash_is_not_lost_while_muted(shown):
    """While muted the panel only says "Do not disturb", so the user hasn't been told yet."""
    shown.set_muted(True)
    shown.on_crash(CRASH)
    ts = feed(shown)
    shown.open_panel()
    seen = crash_label() in shown.panel.mood.text()
    shown.set_muted(False)
    feed(shown, ts)
    assert seen or shown._mood is Mood.CRASHED


def test_app_only_crash_is_ignored(make_app, qtbot, tmp_path):
    write_crashed_session(tmp_path, boot_time=BOOT)
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: app._snap is not None)
    assert app._mood is Mood.IDLE
    assert app._crash is None


def test_petting_without_a_crash_is_harmless(shown):
    feed(shown)
    shown.pet.petted.emit()
    feed(shown, T0 + 3)
    assert shown._mood is Mood.IDLE


# --- speech and the tray ---


def test_urgent_line_goes_to_tray_when_hidden(shown, tray_messages):
    feed(shown)
    shown.toggle_pet()
    feed(shown, T0 + 3, seconds=60, gpu_temp=95.0)
    assert len(tray_messages) == 1
    assert tray_messages[0] in map(_for_this_computer, LINES[Mood.HOT])
    assert not shown.pet._bubble.isVisible()


def test_ordinary_line_is_dropped_when_hidden(shown, tray_messages):
    feed(shown)
    shown.toggle_pet()
    feed(shown, T0 + 3, ram_percent=95.0)
    assert shown._mood is Mood.RAM_FULL
    assert tray_messages == []


def test_urgent_line_uses_bubble_when_visible(shown, tray_messages):
    feed(shown, plugged=False, battery_percent=5.0)
    assert shown.pet._bubble.text in LINES[Mood.LOW_BATTERY]
    assert tray_messages == []


def test_hide_and_show_from_tray(shown):
    actions = {a.text(): a for a in shown.tray.menu.actions()}
    actions["Hide Than"].trigger()
    assert not shown.pet.isVisible()
    assert not shown.pet._timer.isActive()
    assert actions["Hide Than"].text() == "Show Than"
    actions["Hide Than"].trigger()
    assert shown.pet.isVisible()


def test_quit_from_tray_reaches_qt(make_app, monkeypatch):
    class FakeQt:
        quits = 0

        @classmethod
        def quit(cls):
            cls.quits += 1

    monkeypatch.setattr(than.app, "QApplication", FakeQt)
    app = make_app()
    next(a for a in app.tray.menu.actions() if a.text() == "Quit").trigger()
    assert FakeQt.quits == 1


# --- gaming ---


def test_game_makes_pet_quiet_then_restores(shown):
    ts = feed(shown, fullscreen=True)
    assert shown._mood is Mood.GAMING
    assert shown.pet.windowOpacity() == pytest.approx(QUIET_OPACITY, abs=0.01)
    assert shown.pet.windowFlags() & CLICK_THROUGH
    feed(shown, ts)
    assert shown.pet.windowOpacity() == 1.0
    assert not shown.pet.windowFlags() & CLICK_THROUGH


@pytest.mark.parametrize("trouble", [{"gpu_temp": 95.0}, {"plugged": False, "battery_percent": 5.0}])
def test_urgent_mood_in_game_stays_click_through(shown, trouble):
    ts = feed(shown, fullscreen=True)
    feed(shown, ts, seconds=60, fullscreen=True, **trouble)
    assert shown._mood in (Mood.HOT, Mood.LOW_BATTERY)
    assert shown.pet.windowFlags() & CLICK_THROUGH
    assert shown.pet.windowOpacity() < 1.0


def test_game_while_hidden_does_not_reveal_pet(shown):
    shown.toggle_pet()
    ts = feed(shown, fullscreen=True)
    feed(shown, ts)
    assert not shown.pet.isVisible()


# --- idle tricks ---


def play_idle(app, monkeypatch, chance):
    monkeypatch.setattr(app._rng, "random", lambda: chance)
    app.pet._enter(State.BASE, app.pet._base)
    app._play_idle()


@pytest.mark.parametrize("changes", [{}, {"battery_percent": 60.0}])
def test_idle_tricks_when_healthy_or_charging(shown, monkeypatch, changes):
    feed(shown, **changes)
    play_idle(shown, monkeypatch, 0.9)
    assert shown.pet.anim in IDLE_WEIGHTS
    play_idle(shown, monkeypatch, 0.0)
    assert shown.pet.state is State.STROLL
    assert shown._idle_timer.isActive()


@pytest.mark.parametrize(
    "changes",
    [
        {"fullscreen": True},
        {"idle_seconds": 9999.0},
        {"ram_percent": 95.0},
        {"plugged": False, "battery_percent": 5.0},
    ],
)
def test_no_idle_tricks_in_other_moods(shown, monkeypatch, changes):
    feed(shown, **changes)
    play_idle(shown, monkeypatch, 0.9)
    assert shown.pet.state is State.BASE
    assert shown._idle_timer.isActive(), "the schedule must go on so it can play later"


def test_no_idle_tricks_while_hidden(shown, monkeypatch):
    feed(shown)
    shown.toggle_pet()
    play_idle(shown, monkeypatch, 0.9)
    assert shown.pet.state is State.BASE


def test_walk_switched_off_never_strolls(shown, monkeypatch):
    shown.apply_config(replace(shown.config, walk=False))
    feed(shown)
    play_idle(shown, monkeypatch, 0.0)
    assert shown.pet.state is State.ONCE


def test_idle_gap_is_within_range(shown):
    for _ in range(50):
        shown._schedule_idle()
        assert 15_000 <= shown._idle_timer.interval() <= 45_000


def test_sometimes_than_goes_hunting(shown, monkeypatch):
    monkeypatch.setattr(shown.pet, "hunt", lambda: hunts.append(1) or True)
    hunts = []
    feed(shown)
    play_idle(shown, monkeypatch, STROLL_CHANCE + HUNT_CHANCE / 2)
    assert hunts
    assert shown.pet.state is State.BASE


# --- growing up ---


def test_ten_hours_together_unlock_the_next_form(shown):
    shown.growth.seconds = 10 * 3600 - 4
    feed(shown, seconds=6)
    assert shown.growth.level == 2
    assert shown.pet.anim == "evolve"
    assert json.loads(shown._growth_path.read_text())["level"] == 2


def test_growing_waits_until_the_user_can_see_it(shown):
    shown.growth.seconds = 10 * 3600
    ts = feed(shown, seconds=6, fullscreen=True)
    assert shown.growth.level == 1
    feed(shown, start=ts, seconds=3)
    assert shown.growth.level == 2


@pytest.mark.parametrize("changes", [{"idle_seconds": 9999.0}, {"gpu_temp": 95.0}])
def test_time_away_or_overheating_does_not_count(shown, changes):
    shown.apply_config(replace(shown.config, hot_hold_s=0))
    feed(shown, seconds=60, **changes)
    assert shown.growth.seconds == 0


def test_growth_survives_a_restart(make_app):
    first = make_app()
    first.pet.show()
    feed(first, seconds=60)
    first.stop()
    assert make_app().growth.seconds == 60


def test_an_older_look_can_be_picked_and_kept(make_app):
    app = make_app()
    app.growth.level = app.pet._level = 3
    app._save_growth()
    app.open_settings()
    app._dialog._looks.button(1).click()
    app._dialog.accept()
    assert app.pet._stage() == 1
    assert make_app().pet._stage() == 1


# --- stats panel ---


def test_panel_refreshes_processes_only_while_open(make_app, machine, qtbot):
    app = make_app()
    app._process_timer.setInterval(20)
    app.panel.show_tab("apps")
    app.start()
    qtbot.waitUntil(lambda: app._snap is not None)
    app.open_panel()
    qtbot.waitUntil(lambda: len(machine.asked) >= 3)
    assert "game.exe" in app.panel._proc_labels[0][0].text()
    app.panel.close()
    qtbot.waitUntil(lambda: not app._process_timer.isActive())
    qtbot.wait(50)
    count = len(machine.asked)
    qtbot.wait(100)
    assert len(machine.asked) == count


def test_sort_button_asks_for_cpu(make_app, machine, qtbot):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: app._snap is not None)
    app.open_panel()
    app.panel.show_tab("apps")
    app.panel.sort_buttons["cpu"].click()
    qtbot.waitUntil(lambda: machine.asked == ["ram", "cpu"])


def test_double_click_opens_panel_with_numbers(shown):
    feed(shown)
    pos = QPoint(shown.pet.width() // 2, shown.pet.height() * 2 // 3)
    assert shown.pet._is_solid(QPointF(pos))
    QTest.mouseClick(shown.pet, Qt.MouseButton.LeftButton, pos=pos)
    QTest.mouseDClick(shown.pet, Qt.MouseButton.LeftButton, pos=pos)
    assert shown.panel.isVisible()
    assert "45" in shown.panel.gpu_temp.value.text()


def test_open_panel_before_the_first_sample(shown):
    shown.open_panel()
    assert shown.panel.isVisible()


def test_panel_uses_new_thresholds(shown):
    feed(shown)
    shown.open_panel()
    shown.apply_config(replace(shown.config, ram_full=50))
    feed(shown, T0 + 3, ram_percent=60.0)
    assert shown.panel.ram.state.text() == "Nearly full"


# --- settings ---


def save_dialog(app):
    next(b for b in app._dialog.findChildren(QPushButton) if b.text() == "Save").click()


def test_mute_from_tray_survives_open_dialog(shown, tmp_path):
    shown.open_settings()
    shown.tray.mute_changed.emit(True)
    shown.pet.moved.emit(321)
    shown._dialog._numbers["ram_full"].setValue(70)
    save_dialog(shown)
    assert shown.config.muted is True
    assert shown.config.pos_x == 321
    assert shown.config.ram_full == 70
    assert load_config(tmp_path / "config.json") == shown.config


def test_stay_in_place_from_the_menu(shown, monkeypatch, tmp_path):
    feed(shown)
    shown.pet.play_once("skateboard")
    shown.tray.stay_changed.emit(True)
    assert shown.pet.state is State.BASE
    where = shown.pet._feet.x()
    for chance in (0.0, 0.3, 0.9) * 20:
        play_idle(shown, monkeypatch, chance)
        for _ in range(50):
            shown.pet.tick(100)
    assert shown.pet._feet.x() == where
    assert shown.tray._stay_action.isChecked()
    assert load_config(tmp_path / "config.json").walk is False


def test_stay_in_place_survives_open_dialog(shown):
    shown.open_settings()
    shown.tray.stay_changed.emit(True)
    save_dialog(shown)
    assert shown.config.walk is False


def test_only_one_dialog_and_it_can_reopen(shown):
    shown.open_settings()
    first = shown._dialog
    shown.open_settings()
    assert shown._dialog is first
    first.reject()
    assert shown._dialog is None
    shown.open_settings()
    assert shown._dialog is not None


def test_config_is_kept_between_runs(make_app, tmp_path):
    first = make_app()
    first.set_muted(True)
    first.apply_config(replace(first.config, scale=3, gpu_hot=90))
    first._remember_position(222)
    second = make_app()
    assert second.config == first.config
    assert (second.config.scale, second.config.gpu_hot, second.config.pos_x) == (3, 90, 222)
    assert second.tray._mute_action.isChecked()


@pytest.mark.parametrize("content", [b"", b"\0" * 300, b"{", b"[]", b'{"scale": "big", "pos_x": "left"}'])
def test_corrupt_config_starts_with_defaults(make_app, tmp_path, content):
    (tmp_path / "config.json").write_bytes(content)
    assert make_app().config == Config()


def test_absurd_position_in_config(make_app, tmp_path):
    (tmp_path / "config.json").write_text('{"pos_x": 1000000000000}', encoding="utf-8")
    make_app().pet.show()


def test_config_is_flushed_before_replacing(tmp_path, monkeypatch):
    order = []
    fsync, replace_file = os.fsync, os.replace
    monkeypatch.setattr(config_module.os, "fsync", lambda fd: (order.append("fsync"), fsync(fd))[1])
    monkeypatch.setattr(
        config_module.os, "replace", lambda a, b: (order.append("replace"), replace_file(a, b))[1]
    )
    save_config(tmp_path / "config.json", Config())
    assert order == ["fsync", "replace"]


def test_autostart_failure_is_not_saved(shown, registry, tmp_path):
    registry["works"] = False
    shown.apply_config(replace(shown.config, autostart=True))
    assert shown.config.autostart is False
    assert load_config(tmp_path / "config.json").autostart is False


def test_autostart_is_written_only_when_it_changes(shown, registry):
    shown.apply_config(replace(shown.config, autostart=True))
    shown.apply_config(replace(shown.config, scale=1))
    shown.apply_config(replace(shown.config, autostart=False))
    assert registry["calls"] == [True, False]


def test_autostart_can_be_turned_off_after_config_is_lost(shown, registry):
    """The Run key is there but the settings were reset: the box must be on, or Save must clear the key."""
    registry["enabled"] = True
    shown.open_settings()
    box = shown._dialog._switches["autostart"]
    ticked = box.isChecked()
    save_dialog(shown)
    assert ticked or registry["enabled"] is False


def test_dialog_changes_reach_pet_and_worker(make_app, qtbot):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: app._snap is not None)
    width = app.pet.width()
    app.open_settings()
    app._dialog._sizes.button(3).click()
    app._dialog._numbers["sample_s"].setValue(9)
    save_dialog(app)
    assert app.pet.width() > width
    qtbot.waitUntil(lambda: app.worker._timer.interval() == 9000)


# --- the monitor worker, called directly without a QThread ---


@pytest.fixture
def worker(qtbot, machine, tmp_path):
    parent = QObject()
    made = MonitorWorker(tmp_path, 3, 30)
    made.setParent(parent)
    yield made
    made.stop()


def tick_at(worker, machine, monkeypatch, ts):
    monkeypatch.setattr(machine, "sample", lambda: replace(HEALTHY, ts=ts))
    worker._tick()


def test_worker_records_and_beats(worker, machine, monkeypatch, tmp_path):
    worker.start()
    now = time.time()
    for i in range(1, 41):
        tick_at(worker, machine, monkeypatch, now + 3 * i)
    assert now + 90 <= session_file(tmp_path)["last_beat"] <= now + 120
    assert len(worker._store.recent(1000, now + 500)) == 41


def test_worker_prunes_once_a_day(worker, machine, monkeypatch):
    calls = []
    worker.start()
    monkeypatch.setattr(worker._store, "prune", lambda days, now: calls.append(days))
    now = time.time()
    for hour in range(0, 73):
        tick_at(worker, machine, monkeypatch, now + hour * 3600 + 60)
    assert calls == [30, 30, 30]


def test_worker_survives_clock_going_back(worker, machine, monkeypatch, tmp_path):
    worker.start()
    earlier = time.time() - 7200
    tick_at(worker, machine, monkeypatch, earlier)
    assert session_file(tmp_path)["last_beat"] == earlier


def test_worker_calls_before_start_and_after_stop(worker, tmp_path):
    worker.configure(5, 10)
    worker.fetch_processes("ram")
    worker._tick()
    worker.start()
    assert worker._timer.interval() == 5000
    worker.stop()
    worker.fetch_processes("ram")
    worker._tick()
    worker.stop()
    assert session_file(tmp_path)["clean"] is True


def test_history_survives_a_restart(worker, tmp_path):
    worker.start()
    worker.stop()
    store = Store(tmp_path / "history.db")
    assert len(store.recent(3600, time.time() + 1)) == 1
    store.close()


# --- a long scenario ---


def test_a_long_day(shown, monkeypatch):
    """Over 12 simulated hours: idle, working, gaming, hot, low battery, asleep, back to work."""
    lines = []
    say = shown.pet.say
    monkeypatch.setattr(shown.pet, "say", lambda text, ms=6000: (lines.append(text), say(text, ms)))
    script = [
        (3600, {}, Mood.IDLE),
        (1800, {"cpu_percent": 95.0}, Mood.IDLE),  # being busy is shown briefly
        (7200, {"fullscreen": True, "gpu_temp": 78.0}, Mood.GAMING),
        (600, {"fullscreen": True, "gpu_temp": 90.0}, Mood.HOT),
        (600, {"gpu_temp": 74.0}, Mood.IDLE),
        (1800, {}, Mood.IDLE),
        (3600, {"plugged": False, "battery_percent": 50.0, "gpu_temp": None}, Mood.IDLE),
        (900, {"plugged": False, "battery_percent": 9.0, "gpu_temp": None}, Mood.LOW_BATTERY),
        (3600, {"battery_percent": 40.0}, Mood.IDLE),
        (300, {"net_ok": False}, Mood.IDLE),
        (14400, {"idle_seconds": 5000.0}, Mood.SLEEPING),
        (28800, None, None),  # lid closed, no samples
        (1800, {}, Mood.IDLE),
    ]
    ts = T0
    for seconds, changes, mood in script:
        if changes is None:
            ts += seconds
            continue
        end = ts + seconds
        while ts < end:
            shown.on_snapshot(replace(HEALTHY, ts=ts, **changes))
            shown.pet.tick(3000)
            if ts % 30 < 3:
                shown._play_idle()
            ts += 3
        assert shown._mood is mood
        assert shown._mood_label == mood_text(mood)
        assert shown.pet._base == mood.value
        area = shown.pet._area
        assert area.left() <= shown.pet._feet.x() <= area.right()
    assert lines, "there must be something to say"
    assert len(lines) <= 8, "each thing may be mentioned only once"
    assert len(shown.pet._book._cache) <= 6


# --- Claude ---


@pytest.fixture
def linked(shown, monkeypatch):
    """The app linked with Claude Code, without touching the real settings.json."""
    monkeypatch.setattr(than.app, "connect", lambda: Outcome.OK)
    monkeypatch.setattr(than.app, "disconnect", lambda: Outcome.OK)
    monkeypatch.setattr(than.app.QMessageBox, "information", lambda *_: None)
    shown.apply_config(replace(shown.config, claude=True))
    feed(shown, time.time())
    return shown


def from_claude(app, event, ago=0.0):
    app._inbox.post(ClaudeMessage(event, "s", time.time() - ago))
    app.poll_claude()


def test_claude_working_waiting_and_done(linked):
    from_claude(linked, ClaudeEvent.STARTED, ago=30)
    assert linked.pet.anim == "claudeworking"
    from_claude(linked, ClaudeEvent.WAITING)
    assert linked.pet.anim == "claudewaiting"
    assert linked.pet._bubble.isVisible()
    linked.pet.petted.emit()
    linked.poll_claude()
    linked._claude_said_at = 0
    from_claude(linked, ClaudeEvent.DONE)
    assert linked.pet.anim == "claudedone"


@pytest.mark.parametrize("event", [ClaudeEvent.STARTED, ClaudeEvent.WAITING])
def test_no_playing_while_claude_is_busy(linked, monkeypatch, event):
    linked.pet.play_once("juggling", 8000)
    from_claude(linked, event)  # cuts the trick short
    scene = linked.pet.anim
    assert scene.startswith("claude")
    for chance in (0.0, STROLL_CHANCE + HUNT_CHANCE / 2, 0.9):
        monkeypatch.setattr(linked._rng, "random", lambda c=chance: c)
        linked._play_idle()
        assert linked.pet.anim == scene
    linked.claude.reset()
    linked.poll_claude()
    play_idle(linked, monkeypatch, 0.9)
    assert not linked.pet.anim.startswith("claude")


def test_the_done_sign_is_not_replaced_by_a_trick(linked, monkeypatch):
    from_claude(linked, ClaudeEvent.REPORTED)
    assert linked.pet.anim == "claudedone"
    monkeypatch.setattr(linked._rng, "random", lambda: 0.9)
    linked._play_idle()
    assert linked.pet.anim == "claudedone"


def test_petting_still_works_while_claude_is_busy(linked):
    from_claude(linked, ClaudeEvent.STARTED)
    linked.pet.play_once("petted")
    linked.poll_claude()
    assert linked.pet.anim == "petted"


def test_machine_trouble_beats_claude(linked):
    feed(linked, time.time(), ram_percent=95.0)
    from_claude(linked, ClaudeEvent.WAITING)
    assert linked.pet.anim == "ram"
    assert linked.pet._bubble.isVisible()


@pytest.mark.parametrize("quiet", ["muted", "gaming"])
def test_claude_is_silent_when_the_user_wants_quiet(linked, quiet):
    if quiet == "muted":
        linked.set_muted(True)
    feed(linked, time.time(), fullscreen=quiet == "gaming")
    linked.pet._bubble.hide()
    from_claude(linked, ClaudeEvent.WAITING)
    assert not linked.pet._bubble.isVisible()
    assert linked.pet.anim in ("muted", "gaming")


def test_claude_uses_the_tray_when_than_is_hidden(linked, tray_messages):
    linked.pet.hide()
    from_claude(linked, ClaudeEvent.WAITING)
    assert len(tray_messages) == 1


def test_weekly_usage_reaches_the_panel_and_warns(linked):
    linked._inbox.post_usage(ClaudeUsage(time.time(), UsageWindow(82, time.time() + 3 * 86400)))
    linked.poll_claude()
    linked.open_panel()
    linked.panel.show_tab("claude")
    assert linked.panel.claude_week.isVisible()
    assert linked.panel.claude_week.value.text() == "82%"
    assert linked.panel.claude_week.state.text() == "3 days left"
    assert linked.panel.claude_five_hour.value.text() == "Not available yet"
    assert linked.pet._bubble.isVisible()


def test_limits_are_asked_for_when_the_claude_tab_opens(linked, monkeypatch, qtbot):
    answer = ClaudeUsage(time.time(), UsageWindow(38, time.time() + 9e4), UsageWindow(28, time.time() + 900))
    asked = []
    monkeypatch.setattr(than.claude.usage, "ask_claude", lambda folder: asked.append(folder) or answer)
    linked._usage_check.asked_at = float("-inf")
    linked.open_panel()
    assert not asked
    linked.panel.show_tab("claude")
    qtbot.waitUntil(lambda: bool(asked) and not linked._usage_check.busy)
    linked.poll_claude()
    assert linked.panel.claude_five_hour.value.text() == "28%"
    linked.panel.show_tab("apps")
    linked.panel.show_tab("claude")  # still fresh
    assert len(asked) == 1


@pytest.mark.parametrize("changes", [{"fullscreen": True}, {"idle_seconds": 9999.0}])
def test_limits_are_not_asked_for_during_a_game_or_a_nap(linked, monkeypatch, changes):
    asked = []
    monkeypatch.setattr(linked._usage_check, "ask", asked.append)
    feed(linked, time.time(), **changes)
    linked._ask_usage()
    assert not asked
    feed(linked, time.time() + 3)
    linked._ask_usage()
    assert asked


def test_limits_are_not_asked_for_without_the_link(shown, monkeypatch):
    monkeypatch.setattr(shown._usage_check, "ask", lambda _: pytest.fail("asked"))
    feed(shown)
    shown._ask_usage()


def test_the_panel_says_why_there_are_no_limits(linked):
    linked._usage_check.problem = Problem.MISSING
    linked.poll_claude()
    assert "isn't installed" in linked.panel.claude_note.text()


def test_claude_tab_before_linking(shown):
    shown.open_panel()
    shown.panel.show_tab("claude")
    assert shown.panel.claude_week.value.text() == "Not linked"
    assert shown.panel.claude_button.isVisible()


@pytest.mark.parametrize("outcome, linked_after", [(Outcome.OK, True), (Outcome.NO_CLAUDE, False)])
def test_linking_from_settings_reports_the_real_state(shown, monkeypatch, outcome, linked_after):
    shown_texts = []
    monkeypatch.setattr(than.app, "connect", lambda: outcome)
    monkeypatch.setattr(than.app.QMessageBox, "information", lambda *args: shown_texts.append(args[-1]))
    shown.open_settings()
    next(b for b in shown._dialog.findChildren(QCheckBox) if "Claude" in b.text()).setChecked(True)
    save_dialog(shown)
    assert shown.config.claude is linked_after
    assert shown._claude_timer.isActive() is linked_after
    assert bool(shown_texts) is not linked_after


def test_unlinking_that_fails_keeps_the_switch_on(linked, monkeypatch):
    monkeypatch.setattr(than.app, "disconnect", lambda: Outcome.WRITE_FAILED)
    linked._apply_dialog(replace(linked.config, claude=False))
    assert linked.config.claude is True
    assert linked._claude_timer.isActive()


# --- crash log ---


def test_machine_crash_is_saved_with_the_state_before_it(make_app, qtbot, tmp_path):
    write_crashed_session(tmp_path)
    store = Store(tmp_path / "history.db")
    for ago, temp in ((300, 92.0), (5, 81.0)):
        store.add(replace(HEALTHY, ts=T0 - 3600 - ago, gpu_temp=temp))
    store.close()
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: app._crash is not None)
    (incident,) = IncidentLog(tmp_path / "incidents.jsonl").recent()
    assert (incident.kind, incident.gpu_temp, incident.gpu_temp_max) == ("machine", 81.0, 92.0)
    app.open_incidents()
    assert app._incidents.isVisible()
    app._incidents.close()
    qtbot.waitUntil(lambda: app._incidents is None)


def test_app_crash_is_saved_with_its_error(tmp_path):
    session = str(tmp_path / "session.json")
    crash = (  # as soon as the session has begun, however slow the computer is
        "import faulthandler, os; crash = QTimer(self, interval=100); crash.start(); "
        f"crash.timeout.connect(lambda: os.path.exists({session!r}) and faulthandler._sigsegv())"
    )
    code, _ = run_main(tmp_path, after=crash)
    assert code != 0
    code, out = run_main(tmp_path, after="QTimer.singleShot(1500, app.QApplication.quit)")
    assert code == 0, out
    (incident,) = IncidentLog(tmp_path / "incidents.jsonl").recent()
    assert incident.kind == "app"
    assert incident.detail


def test_an_error_in_one_part_does_not_stop_than(tmp_path):
    after = """
    self.panel.update_stats = None
    self.open_panel = lambda: 1 / 0
    QTimer.singleShot(100, lambda: self.open_panel())
    QTimer.singleShot(800, lambda: (print("still alive", flush=True), app.QApplication.quit()))
"""
    code, out = run_main(tmp_path, after=after)
    assert code == 0 and "still alive" in out
    assert "ZeroDivisionError" in (tmp_path / "than.log").read_text(encoding="utf-8")


# --- second round of breaking things ---

SLOW_LOOKUP = """
from than.monitor.session import SessionGuard
def slow(since):
    time.sleep(5)
worker.SessionGuard = lambda folder: SessionGuard(folder, slow, lambda: 1_000_000.0)
"""


def test_quit_while_windows_log_is_being_read(tmp_path):
    write_crashed_session(tmp_path)
    code, out = run_main(tmp_path, SLOW_LOOKUP)
    assert code == 0, out
    # Until the lookup finishes the old session must stay, so the next start can check again.
    assert session_file(tmp_path)["last_beat"] == T0 - 3600


def test_crash_is_recorded_even_if_the_user_quits_early(tmp_path):
    write_crashed_session(tmp_path)
    run_main(tmp_path, SLOW_LOOKUP)
    run_main(tmp_path, SLOW_LOOKUP.replace("sleep(5)", "sleep(0)"))
    assert len(IncidentLog(tmp_path / "incidents.jsonl").recent()) == 1


def test_power_loss_after_a_cancelled_shutdown_is_noticed(worker, machine, monkeypatch, tmp_path):
    worker.start()
    now = time.time()
    worker.mark_clean()
    assert session_file(tmp_path)["clean"] is True
    tick_at(worker, machine, monkeypatch, now + 11)
    crash = SessionGuard(tmp_path, lambda _: None, lambda: BOOT + 9000).start(now + 9000)
    assert crash is not None and crash.unexpected_shutdown


def test_lock_of_a_dead_process_is_taken_over(tmp_path):
    dead = subprocess.Popen([sys.executable, "-c", ""])
    dead.wait()
    (tmp_path / "than.lock").write_text(f"{dead.pid}\npython\n{platform.node()}\n\n\n", encoding="utf-8")
    _, out = run_main(tmp_path)
    assert "started" in out


def test_old_lock_from_before_the_computer_was_renamed(tmp_path):
    lock = tmp_path / "than.lock"
    lock.write_text("99999\npython\nTEN-MAY-CU\n\n\n", encoding="utf-8")
    old = time.time() - 3600
    os.utime(lock, (old, old))
    _, out = run_main(tmp_path)
    assert "started" in out


def test_corrupt_lock_still_allows_only_one_than(tmp_path):
    lock = tmp_path / "than.lock"
    lock.write_bytes(b"\0" * 60)
    old = time.time() - 3600
    os.utime(lock, (old, old))
    first = main_process(tmp_path, after="")
    try:
        assert any(line.strip() == "started" for line in first.stdout)
        _, out = run_main(tmp_path)
    finally:
        first.kill()
        first.communicate(timeout=10)
    assert "started" not in out


def test_only_one_incidents_window(shown, qtbot):
    """The old window is destroyed late and used to drop the reference to the one just opened."""
    for _ in range(3):
        shown.open_incidents()
        qtbot.wait(20)
    windows = [w for w in QApplication.topLevelWidgets() if isinstance(w, IncidentsDialog) and w.isVisible()]
    for window in windows:
        window.close()
    assert len(windows) == 1


def test_weekly_warning_waits_until_than_may_speak(linked):
    week_end = time.time() + 86400
    linked.set_muted(True)
    linked._inbox.post_usage(ClaudeUsage(time.time(), UsageWindow(82, week_end)))
    linked.poll_claude()
    linked.set_muted(False)
    linked.pet._bubble.hide()
    linked._inbox.post_usage(ClaudeUsage(time.time(), UsageWindow(83, week_end)))
    linked.poll_claude()
    assert linked.pet._bubble.isVisible()


@pytest.fixture
def claude_settings(tmp_path, monkeypatch):
    """Really edits settings.json, but in a temp folder."""
    folder = tmp_path / "claude-config"
    folder.mkdir()
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(folder))
    monkeypatch.setattr(connect_module, "_hook_works", lambda: True)
    monkeypatch.setattr(than.app.QMessageBox, "information", lambda *_: None)
    return folder / "settings.json"


def test_claude_can_be_unlinked_after_config_is_lost(shown, claude_settings):
    connect_module.connect()
    shown.open_settings()
    ticked = shown._dialog._switches["claude"].isChecked()
    save_dialog(shown)
    assert ticked or connect_module.MARK not in claude_settings.read_text(encoding="utf-8")


def test_moved_python_is_repaired_on_start(make_app, claude_settings, monkeypatch, tmp_path):
    with monkeypatch.context() as patch:
        patch.setattr(connect_module, "_python", lambda: "/old/python")
        connect_module.connect()
    save_config(tmp_path / "config.json", Config(claude=True))
    make_app().start()
    assert "/old/python" not in claude_settings.read_text(encoding="utf-8")


# --- the weekly report ---


def test_weekly_report_opens_from_the_menu(make_app, machine, qtbot):
    app = make_app()
    app.start()
    qtbot.waitUntil(lambda: machine.samples > 0)
    for _ in range(2):
        app._week = None
        app.tray.open_week.emit()
        qtbot.waitUntil(lambda: app._week is not None and app._week.isVisible())
    app._week.close()


def test_a_new_week_is_mentioned_once(shown):
    feed(shown)
    assert shown.config.week_told and not shown.pet._bubble.isVisible()  # the first week has no past
    week = 7 * 24 * 3600
    feed(shown, T0 + week)
    assert shown.pet._bubble.text == than.app.WEEK_LINE
    shown.pet._bubble.hide()
    feed(shown, T0 + week + 3)
    assert not shown.pet._bubble.isVisible()


def test_heaviest_app_is_noted_every_five_minutes(tmp_path, machine):
    worker = MonitorWorker(tmp_path, 3, 30)
    worker.start()
    clock = [0.0]
    machine.sample = lambda: replace(machine.snap, ts=time.time() + clock[0])
    try:
        for minutes, changes in ((6, {}), (7, {}), (12, {"fullscreen": True}), (13, {"idle_seconds": 900.0})):
            clock[0] = minutes * 60
            machine.snap = replace(HEALTHY, **changes)
            worker._tick()
        assert list(worker._store.heaviest_apps(0).values()) == [5.0]
    finally:
        worker.stop()


# --- care, reminders and expenses ---


def test_feeding_uses_points_and_helps_growth(shown, tmp_path):
    shown.care.points = 5
    before = shown.growth.seconds
    shown.feed(FOODS[0])
    assert shown.care.points == 5 - FOODS[0].price and shown.pet.anim == "treat"
    assert shown.growth.seconds > before
    assert "treat" in Care.load(tmp_path / "care.json").seen
    shown.care.points = 0
    shown.pet.stop_act()
    shown.feed(FOODS[0])
    assert shown.pet.anim != "treat"


def test_water_reminder_waits_for_the_game_to_end(shown):
    shown.apply_config(replace(shown.config, water=True, water_min=15))
    ts = feed(shown, seconds=16 * 60, fullscreen=True)
    assert shown.pet.anim != "water"
    feed(shown, ts, seconds=30)
    assert shown.pet.anim == "water" and shown.pet._bubble.text in map(_for_this_computer, WATER_LINES)


def test_bedtime_is_mentioned_once_a_night(shown):
    now = time.localtime(T0)
    shown.apply_config(replace(shown.config, bedtime=True, bed_at=now.tm_hour * 60 + now.tm_min))
    ts = feed(shown)
    assert shown.pet.anim == "bedtime"
    shown.pet.stop_act()
    feed(shown, ts, seconds=60)
    assert shown.pet.anim != "bedtime"


def test_reminders_are_off_by_default(shown):
    feed(shown, seconds=70 * 60, step=30)
    assert shown.pet.anim not in ("water", "bedtime")


def test_fixing_the_heat_is_celebrated(shown):
    ts = feed(shown, seconds=90, gpu_temp=95.0)
    feed(shown, ts, seconds=30)
    assert shown.care.points == 3


def test_an_expense_from_the_menu(shown, tmp_path):
    shown.tray.add_expense.emit()
    assert shown.expense_box.isVisible()
    shown.expense_box.line.setText("coffee 35k")
    shown.expense_box._enter()
    assert [e.amount for e in Ledger(tmp_path / "expenses.db").between(0, 1e12)] == [35_000]
    assert shown.pet.anim == "treat"
    shown.tray.open_expenses.emit()
    assert "35,000" in shown._expenses.title.text()
    shown._expenses.close()
    assert shown._expenses is None


def test_taken_shortcut_switches_itself_off(shown, monkeypatch, tray_messages):
    monkeypatch.setattr("than.monitor.winapi.register_hotkey", lambda _id: False)
    shown.apply_config(replace(shown.config, hotkey=True))
    assert shown.config.hotkey is False and "expense" in tray_messages[0]


def test_collection_opens_and_plays(shown):
    shown.care.see("yoyo")
    shown.tray.open_collection.emit()
    shown._collection.play_requested.emit("yoyo")
    assert shown.pet.anim == "yoyo"
    shown._collection.close()
    assert shown._collection is None


# --- the phone ---


def test_phone_link_is_off_until_turned_on(shown):
    shown.start()
    assert not shown.phone.running
    shown.tray.open_phone.emit()
    shown.phone._wanted_port = 0
    shown._phone.switch.click()
    assert shown.phone.running and shown.config.phone
    shown.apply_config(replace(shown.config, walk=False))
    assert shown.config.phone
    shown.stop()
    assert not shown.phone.running


def test_phone_hears_about_claude_even_during_a_game(linked):
    feed(linked, time.time(), fullscreen=True)
    from_claude(linked, ClaudeEvent.REPORTED)
    assert [n.kind for n in linked.phone._news] == ["claudedone"]
    linked.set_muted(True)
    from_claude(linked, ClaudeEvent.WAITING)
    assert len(linked.phone._news) == 1


def test_phone_hears_about_overheating(shown):
    feed(shown, seconds=90, gpu_temp=95.0)
    assert [n.kind for n in shown.phone._news] == ["hot"]


def test_phone_status_follows_the_settings(linked):
    feed(linked, time.time())
    from_claude(linked, ClaudeEvent.STARTED)
    linked._remember_tokens(object())
    status = linked._phone_status()
    assert status["claude"]["state"] == "working" and status["pc"]["ram"] == 40.0
    linked.config = replace(linked.config, claude=False)
    assert "claude" not in linked._phone_status()


def test_the_look_of_the_panel_is_remembered(shown):
    shown.open_panel()
    shown.panel.look_changed.emit(7, 2)
    assert (shown.config.panel_look, shown.panel.look.title) == (7, "Desk")
    assert shown.panel.isVisible()
    shown._apply_dialog(replace(Config(), ram_full=80))
    assert (shown.config.panel_look, shown.config.panel_layout, shown.config.ram_full) == (7, 2, 80)
