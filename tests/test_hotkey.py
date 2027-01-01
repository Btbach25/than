"""The shortcut for adding an expense."""

import ctypes
import sys

import pytest

from than.ui.hotkey import Hotkey


@pytest.mark.skipif(sys.platform == "win32", reason="Windows has the real thing")
def test_no_shortcut_off_windows(qapp):
    hotkey = Hotkey()
    assert not hotkey.set_active(True) and not hotkey.active
    assert hotkey.set_active(False)


@pytest.mark.skipif(sys.platform != "win32", reason="Windows only")
def test_windows_reports_the_shortcut(qtbot):
    hotkey = Hotkey()
    assert hotkey.set_active(True)
    try:
        with qtbot.waitSignal(hotkey.pressed, timeout=3000):
            thread = ctypes.windll.kernel32.GetCurrentThreadId()
            ctypes.windll.user32.PostThreadMessageW(thread, 0x0312, 1, 0)
    finally:
        hotkey.set_active(False)
    assert not hotkey.active
