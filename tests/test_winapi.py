import ctypes
from ctypes import wintypes

import pytest

from than.monitor import winapi


class FakeFunction:
    """A fake Win32 function that takes argtypes/restype like the real thing."""

    def __init__(self, body):
        self._body = body

    def __call__(self, *args):
        return self._body(*args)


@pytest.fixture(autouse=True)
def fresh_cache():
    winapi._function.cache_clear()
    yield
    winapi._function.cache_clear()


def install(monkeypatch, **functions):
    """Replaces ctypes.WinDLL with a DLL that only has the given functions."""
    dll = type("FakeDll", (), {})()
    for name, body in functions.items():
        setattr(dll, name, FakeFunction(body))
    monkeypatch.setattr(ctypes, "WinDLL", lambda name: dll, raising=False)
    return dll


def install_input(monkeypatch, last_input, now, ok=1):
    def get_last_input(ref):
        assert ref._obj.cbSize == 8
        ref._obj.dwTime = last_input
        return ok

    return install(monkeypatch, GetLastInputInfo=get_last_input, GetTickCount=lambda: now)


def install_state(monkeypatch, state, hresult=0):
    def query(ref):
        ref._obj.value = state
        return hresult

    return install(monkeypatch, SHQueryUserNotificationState=query)


@pytest.mark.parametrize(
    ("last_input", "now", "expected"),
    [
        (10_000, 12_500, 2.5),
        (5_000, 5_000, 0.0),
        (2**32 - 1_000, 2_000, 3.0),  # the counter just wrapped
        (5_010, 5_000, 0.0),  # the input is a little ahead of the clock
    ],
)
def test_idle_seconds(monkeypatch, last_input, now, expected):
    install_input(monkeypatch, last_input, now)
    assert winapi.idle_seconds() == expected


def test_idle_seconds_when_call_fails(monkeypatch):
    install_input(monkeypatch, 0, 99_000, ok=0)
    assert winapi.idle_seconds() == 0.0


@pytest.mark.parametrize(("state", "expected"), [(s, s in (2, 3, 4)) for s in range(1, 8)])
def test_fullscreen_states(monkeypatch, state, expected):
    install_state(monkeypatch, state)
    assert winapi.is_fullscreen_app() is expected


def test_fullscreen_when_call_fails(monkeypatch):
    install_state(monkeypatch, 3, hresult=-2147467259)
    assert winapi.is_fullscreen_app() is False


def test_os_error_is_safe(monkeypatch):
    def broken(*_):
        raise OSError("access violation")

    install(monkeypatch, GetLastInputInfo=broken, GetTickCount=broken, SHQueryUserNotificationState=broken)
    assert winapi.idle_seconds() == 0.0
    assert winapi.is_fullscreen_app() is False


def test_missing_function_is_safe(monkeypatch):
    install(monkeypatch)
    assert winapi.idle_seconds() == 0.0
    assert winapi.is_fullscreen_app() is False


def test_off_windows_is_safe(monkeypatch):
    monkeypatch.delattr(ctypes, "WinDLL", raising=False)
    assert winapi.idle_seconds() == 0.0
    assert winapi.is_fullscreen_app() is False


def test_types_are_declared(monkeypatch):
    dll = install_input(monkeypatch, 0, 0)
    winapi.idle_seconds()
    assert dll.GetTickCount.restype is wintypes.DWORD
    assert dll.GetTickCount.argtypes == []
    assert dll.GetLastInputInfo.argtypes == [ctypes.POINTER(winapi._LastInputInfo)]


def test_real_machine_returns_right_types():
    assert winapi.idle_seconds() >= 0.0
    assert isinstance(winapi.is_fullscreen_app(), bool)
