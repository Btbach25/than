"""A shortcut that works in every app. Windows only.

Uses RegisterHotKey: Windows tells Than about this one combination and nothing else that is typed.
"""

from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QCoreApplication, QObject, Signal

from than.monitor import winapi

LABEL = "Ctrl+Alt+M"
_ID = 1
_WM_HOTKEY = 0x0312


class Hotkey(QObject):
    pressed = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.active = False
        self._filter = _Filter(self)

    def set_active(self, on: bool) -> bool:
        """False if another app already has the combination."""
        app = QCoreApplication.instance()
        if on == self.active or app is None:
            return True
        if on:
            if not winapi.register_hotkey(_ID):
                return False
            app.installNativeEventFilter(self._filter)
        else:
            winapi.unregister_hotkey(_ID)
            app.removeNativeEventFilter(self._filter)
        self.active = on
        return True


class _Filter(QAbstractNativeEventFilter):
    def __init__(self, owner: Hotkey) -> None:
        super().__init__()
        self._owner = owner

    def nativeEventFilter(self, kind: object, message: int) -> tuple[bool, int]:
        if bytes(kind).startswith(b"windows"):  # type: ignore[call-overload]
            msg = ctypes.cast(int(message), ctypes.POINTER(wintypes.MSG)).contents
            if msg.message == _WM_HOTKEY and msg.wParam == _ID:
                self._owner.pressed.emit()
                return True, 0
        return False, 0
