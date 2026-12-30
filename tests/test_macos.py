"""The Mac side. The last group needs a real Mac and runs in CI."""

import plistlib
import subprocess
import sys
from types import SimpleNamespace

import pytest

from than import bundle, macos
from than.claude import connect
from than.core import lines
from than.core.brain import Brain
from than.core.config import Config, data_dir
from than.core.growth import Growth
from than.core.types import Mood, Snapshot
from than.monitor import autostart, session
from than.ui import settings_dialog
from than.ui.panel import StatsPanel


@pytest.fixture
def mac(monkeypatch, tmp_path):
    monkeypatch.setattr(sys, "platform", "darwin")
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    return tmp_path


def test_login_item(mac):
    assert not autostart.is_autostart()
    assert autostart.set_autostart(True) and autostart.is_autostart()
    agent = plistlib.loads((mac / autostart.LAUNCH_AGENT).read_bytes())
    assert agent["ProgramArguments"] == [sys.executable, "-m", "than"] and agent["RunAtLoad"]
    assert autostart.set_autostart(False) and not autostart.is_autostart()
    assert autostart.set_autostart(False)


@pytest.mark.parametrize(
    "output, abnormal",
    [
        ("reboot time    Wed Dec 30 08:00\nshutdown time    Tue Dec 29 23:00\n", False),
        ("reboot time    Wed Dec 30 08:00\nreboot time    Mon Dec 28 09:00\n", True),
        ("reboot time    Wed Dec 30 08:00\n\nwtmp begins Mon Dec 28\n", None),
        ("", None),
    ],
)
def test_abnormal_shutdown(mac, monkeypatch, output, abnormal):
    monkeypatch.setattr(session.subprocess, "run", lambda *a, **k: SimpleNamespace(stdout=output))
    assert session.find_unexpected_shutdown(0) is abnormal


def test_login_history_unavailable(mac, monkeypatch):
    def fail(*args, **kwargs):
        raise subprocess.TimeoutExpired("last", 5)

    monkeypatch.setattr(session.subprocess, "run", fail)
    assert session.find_unexpected_shutdown(0) is None


def test_folders(mac, monkeypatch):
    for name in ("THAN_HOME", "LOCALAPPDATA", "APPDATA"):
        monkeypatch.delenv(name, raising=False)
    support = mac / "Library" / "Application Support"
    assert data_dir() == support / "Than"
    (support / "Claude").mkdir(parents=True)
    (support / "Claude" / "config.json").touch()
    assert connect.desktop_configs() == [support / "Claude" / "claude_desktop_config.json"]


def test_lines_name_the_right_computer(mac):
    texts = [line for group in lines.LINES.values() for line in group] + list(lines.MOOD_TEXTS.values())
    spoken = [lines._for_this_computer(text) for text in texts]
    assert not [text for text in spoken if "graphics card" in text or "Recycle Bin" in text or "PC" in text]


@pytest.mark.parametrize("heat, mood", [(0, Mood.IDLE), (1, Mood.WARM), (2, Mood.HOT), (3, Mood.HOT)])
def test_heat_levels(heat, mood):
    brain = Brain(Config(hot_hold_s=5, warm_hold_s=5))
    seen = [brain.update(Snapshot(ts=ts, heat=heat)).mood for ts in range(8)]
    assert seen[-1] is mood


def test_cools_down_from_heat():
    brain = Brain(Config(hot_hold_s=0))
    brain.update(Snapshot(ts=0, heat=2))
    assert brain.update(Snapshot(ts=3, heat=0)).mood is Mood.COOLED


def test_panel_shows_heat_instead_of_degrees(qtbot):
    panel = StatsPanel()
    qtbot.addWidget(panel)
    panel.update_stats(Snapshot(ts=0, heat=2), "")
    assert panel.gpu_temp.title.text() == "Heat"
    assert (panel.gpu_temp.value.text(), panel.gpu_temp.state.text()) == ("Serious", "Too hot")
    assert panel.gpu_load.isHidden()


def test_settings_hide_the_degree_limits(qtbot, monkeypatch):
    monkeypatch.setattr(settings_dialog, "UNUSED", {"gpu_warm", "gpu_hot"})
    dialog = settings_dialog.SettingsDialog(Config(), Growth())
    qtbot.addWidget(dialog)
    dialog.show()
    assert not dialog._numbers["gpu_hot"].isVisible() and dialog._numbers["ram_full"].isVisible()
    assert dialog.config() == Config()


@pytest.mark.skipif(macos.ON_MAC, reason="checks the fallbacks")
def test_safe_values_elsewhere():
    assert macos.idle_seconds() == 0.0
    assert macos.is_online() is None and macos.heat_level() is None
    assert macos.is_fullscreen_app() is False
    macos.hide_from_dock()
    macos.activate()
    macos.show_on_every_space(1234)


@pytest.mark.skipif(not macos.ON_MAC, reason="needs a Mac")
def test_real_mac():
    assert macos.idle_seconds() >= 0
    assert macos.is_online() is True
    assert macos.heat_level() in range(4)
    assert macos._displays()
    assert macos.is_fullscreen_app() in (True, False)


def test_packaged_app_starts_itself_at_login(mac, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    autostart.set_autostart(True)
    assert plistlib.loads((mac / autostart.LAUNCH_AGENT).read_bytes())["ProgramArguments"] == [sys.executable]


def test_packaged_app_answers_the_commands_claude_uses(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["Than", *connect._arguments("check")])
    assert bundle.main() == 0
    assert capsys.readouterr().out.strip() == "ok"
    assert (bundle.HOOK, bundle.SERVER) == (connect.MARK, connect.SERVER_MARK)


def test_packaged_app_opens_than_otherwise(monkeypatch):
    monkeypatch.setattr("than.app.main", lambda: 7)
    for args in ([], ["-P", "-m", "os"], ["--hidden"]):
        monkeypatch.setattr(sys, "argv", ["Than", *args])
        assert bundle.main() == 7
