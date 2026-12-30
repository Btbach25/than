"""Opens and closes the stats panel on a real Mac and checks that no window stays behind."""

import os
import subprocess
import sys
import time

import Quartz
from PySide6.QtCore import QEvent, QPoint, QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from than import macos
from than.core.config import Config
from than.core.types import Snapshot
from than.ui.panel import StatsPanel

app = QApplication(sys.argv)
app.setQuitOnLastWindowClosed(False)
macos.hide_from_dock()
panel = StatsPanel(Config())
snap = Snapshot(ts=time.time(), cpu_percent=7, ram_percent=80, heat=0, net_ok=True)


def wait(seconds):
    QTest.qWait(int(seconds * 1000))


def left_behind():
    windows = Quartz.CGWindowListCopyWindowInfo(Quartz.kCGWindowListOptionOnScreenOnly, 0)
    return [
        (dict(w["kCGWindowBounds"]), w.get("kCGWindowAlpha"), w.get("kCGWindowLayer"))
        for w in windows
        if w["kCGWindowOwnerPID"] == os.getpid() and w["kCGWindowBounds"]["Height"] > 100
    ]


def finder():
    subprocess.run(["osascript", "-e", 'tell application "Finder" to activate'], capture_output=True)


def click_close():
    c = panel.close_button
    QTest.mouseClick(c, Qt.MouseButton.LeftButton, pos=QPoint(10, 10))


def deactivate():
    QApplication.sendEvent(panel, QEvent(QEvent.Type.WindowDeactivate))


bad = 0
ways = {
    "close button": click_close,
    "finder": finder,
    "sent deactivate": deactivate,
    "escape": lambda: QTest.keyClick(panel, Qt.Key.Key_Escape),
    "button then finder": lambda: (click_close(), finder()),
    "finder then activate": lambda: (finder(), wait(0.3), macos.activate()),
}
for name, leave in ways.items():
    for late in (False, True):
        panel.update_stats(snap, "Feeling great")
        panel.show_near(QRect(500, 700, 120, 100))
        wait(0.8)
        shown, active = left_behind(), panel.isActiveWindow()
        if len(shown) != 1 or shown[0][1] != 1:
            print("NOT SHOWN", shown)
            bad += 1
        leave()
        wait(0.5)
        if late:
            panel.update_stats(snap, "Feeling great")
            wait(0.3)
            panel.update_processes([])
        wait(0.7)
        after = left_behind()
        ghost = bool(after) and not panel.isVisible()
        bad += ghost
        print(f"{name}, late={late}: active {active}, {'LEFT BEHIND ' + str(after) if ghost else 'gone'}")
        if panel.isVisible() and name != "sent deactivate":
            print("NOT CLOSED")
            bad += 1
        panel.close()
        wait(0.3)
print("macOS", subprocess.run(["sw_vers", "-productVersion"], capture_output=True, text=True).stdout.strip())
sys.exit(1 if bad else 0)
