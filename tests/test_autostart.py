import sys
from types import ModuleType

import pytest

from than.monitor import autostart
from than.monitor.autostart import RUN_KEY, set_autostart


class FakeWinreg(ModuleType):
    """A fake winreg: no test touches the real registry."""

    HKEY_CURRENT_USER = "HKCU"
    KEY_SET_VALUE = 2
    REG_SZ = 1

    def __init__(self):
        super().__init__("winreg")
        self.values = {}
        self.error = None

    def CreateKeyEx(self, root, path, reserved, access):
        if self.error:
            raise self.error
        assert (root, path, reserved, access) == ("HKCU", RUN_KEY, 0, self.KEY_SET_VALUE)
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def SetValueEx(self, key, name, reserved, kind, value):
        assert kind == self.REG_SZ
        self.values[name] = value

    def DeleteValue(self, key, name):
        if name not in self.values:
            raise FileNotFoundError(name)
        del self.values[name]


@pytest.fixture
def winreg(monkeypatch):
    fake = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", fake)
    return fake


@pytest.fixture
def python(monkeypatch, tmp_path):
    """A fake python.exe in a folder with spaces."""
    folder = tmp_path / "Program Files"
    folder.mkdir()
    exe = folder / "python.exe"
    monkeypatch.setattr(sys, "executable", str(exe))
    monkeypatch.delattr(sys, "frozen", raising=False)
    return exe


def test_uses_pythonw(winreg, python):
    pythonw = python.with_name("pythonw.exe")
    pythonw.touch()
    assert set_autostart(True) is True
    assert winreg.values == {"Than": f'"{pythonw}" -m than'}


def test_falls_back_to_python(winreg, python):
    assert set_autostart(True) is True
    assert winreg.values == {"Than": f'"{python}" -m than'}


def test_frozen_exe(winreg, python, monkeypatch):
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    assert set_autostart(True) is True
    assert winreg.values == {"Than": f'"{python}"'}


def test_disable(winreg, python):
    set_autostart(True)
    winreg.values["Other app"] = "keep me"
    assert set_autostart(False) is True
    assert winreg.values == {"Other app": "keep me"}


def test_disable_when_already_off(winreg):
    assert set_autostart(False) is True


@pytest.mark.parametrize("enabled", [True, False])
def test_registry_error(winreg, enabled, caplog):
    winreg.error = PermissionError("blocked by policy")
    assert set_autostart(enabled) is False
    assert len(caplog.records) == 1


def test_off_windows(monkeypatch):
    monkeypatch.setitem(sys.modules, "winreg", None)  # importing it raises ImportError
    assert set_autostart(True) is False
    assert autostart.VALUE_NAME == "Than"
