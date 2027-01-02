"""Keeps the promises in the README: no network, no key logging, no poking at other processes."""

import ast
from pathlib import Path

import pytest

PACKAGE = Path(__file__).resolve().parent.parent / "than"
FILES = sorted(PACKAGE.rglob("*.py"))

NETWORK = {
    "aiohttp",
    "asyncio",
    "ftplib",
    "http",
    "httpx",
    "requests",
    "smtplib",
    "socket",
    "socketserver",
    "ssl",
    "telnetlib",
    "urllib",
    "urllib3",
    "websocket",
    "websockets",
    "xmlrpc",
    "PySide6.QtNetwork",
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebSockets",
}
INPUT_HOOKS = {"keyboard", "mouse", "pyHook", "pyWinhook", "pyautogui", "pynput"}
SCREENSHOT = {"mss", "PIL.ImageGrab", "pyscreenshot"}
WIN32_FORBIDDEN = {
    "BitBlt",
    "CreateRemoteThread",
    "GetAsyncKeyState",
    "GetKeyboardState",
    "GetWindowTextW",
    "OpenProcess",
    "ReadProcessMemory",
    "RegisterRawInputDevices",
    "SetWindowsHookExA",
    "SetWindowsHookExW",
    "WriteProcessMemory",
    "grabWindow",
}
RUNS_PROGRAMS = {"subprocess", "multiprocessing", "pty"}
OS_RUNS_PROGRAMS = {"execv", "execve", "popen", "posix_spawn", "spawnl", "spawnv", "startfile", "system"}


def imports(tree: ast.AST) -> set[str]:
    """Every imported name, including `from PySide6 import QtNetwork`."""
    names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names |= {alias.name for alias in node.names}
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names |= {f"{node.module}.{alias.name}" for alias in node.names}
    return names


def matches(names: set[str], banned: set[str]) -> set[str]:
    return {name for name in names if any(name == bad or name.startswith(f"{bad}.") for bad in banned)}


def words(tree: ast.AST) -> set[str]:
    """Names, attributes and strings, because Win32 functions are looked up by string."""
    found: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute):
            found.add(node.attr)
        elif isinstance(node, ast.Name):
            found.add(node.id)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            found.add(node.value)
    return found


def parse(path: Path) -> ast.AST:
    return ast.parse(path.read_text(encoding="utf-8"))


def test_the_scan_sees_the_code():
    assert len(FILES) > 10


def test_the_scan_catches_every_import_style():
    tree = ast.parse("import urllib.request\nfrom PySide6 import QtNetwork\nfrom http.client import x")
    assert len(matches(imports(tree), NETWORK)) >= 3


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(PACKAGE).as_posix())
def test_no_network_hooks_or_screenshots(path):
    tree = parse(path)
    allowed = {"PySide6.QtNetwork", "urllib"} if path.parent.name == "phone" else set()
    assert not matches(imports(tree), (NETWORK - allowed) | INPUT_HOOKS | SCREENSHOT)
    assert not words(tree) & WIN32_FORBIDDEN


@pytest.mark.parametrize("path", FILES, ids=lambda p: p.relative_to(PACKAGE).as_posix())
def test_no_hidden_imports(path):
    """Dynamic imports would slip past the tests above."""
    tree = parse(path)
    called = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}  # qt.exec() doesn't count
    assert not called & {"__import__", "eval", "exec"}
    assert "import_module" not in words(tree)


def test_only_three_modules_run_programs():
    users = {
        path.relative_to(PACKAGE).as_posix() for path in FILES if matches(imports(parse(path)), RUNS_PROGRAMS)
    }
    # wevtutil at startup, a test run of Than's own hook command, and `claude -p /usage` once linked
    assert users == {"monitor/session.py", "claude/connect.py", "claude/usage.py"}
    for path in FILES:
        assert not words(parse(path)) & OS_RUNS_PROGRAMS, path


def test_the_phone_link_only_listens():
    """It may open a port for the paired phone, but never connects anywhere by itself."""
    calls_out = {"connectToHost", "connectToHostEncrypted", "QNetworkAccessManager", "urlopen"}
    for path in (PACKAGE / "phone").glob("*.py"):
        assert not words(parse(path)) & calls_out
    users = {p.parent.name for p in FILES if "PySide6.QtNetwork" in imports(parse(p))}
    assert users == {"phone"}
