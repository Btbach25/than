"""The phone link, spoken to over a real local connection."""

import base64
import contextlib
import json
import socket
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
from PySide6.QtNetwork import QHostAddress
from PySide6.QtWidgets import QMessageBox

from than.core.claude import ClaudeUsage, UsageWindow
from than.core.tokens import TokenReport, Tokens, ToolTokens
from than.core.types import Snapshot
from than.phone import server as server_module
from than.phone.protocol import ANSWER, ASK, FIND, FOUND, new_key, pair_link, seal, unseal
from than.phone.server import PhoneServer, is_nearby
from than.phone.status import build_status
from than.ui.phone_dialog import PhoneDialog, qr_picture

NOW = 1_800_000_000.0
VECTOR = Path(__file__).parent / "shared" / "phone.json"


@pytest.fixture
def server(qtbot, tmp_path):
    server = PhoneServer(tmp_path, lambda: {"mood": "idle"}, "My PC", port=0)
    assert server.start()
    yield server
    server.stop()


class Phone(threading.Thread):
    """Asks one question like the app does."""

    def __init__(self, server, question=None, raw=None, key=None):
        super().__init__(daemon=True)
        self.key = key or server._key
        data = seal(self.key, ASK, question or {"n": "abc"})
        self.request = raw if raw is not None else len(data).to_bytes(4, "big") + data
        self.port = server.port
        self.reply = b""
        self.start()

    def run(self):
        with socket.create_connection(("127.0.0.1", self.port), timeout=10) as link:
            link.sendall(self.request)
            try:
                while chunk := link.recv(65536):
                    self.reply += chunk
            except OSError:
                pass

    def answer(self, qtbot):
        qtbot.waitUntil(lambda: not self.is_alive(), timeout=10_000)
        if not self.reply:
            return None
        assert int.from_bytes(self.reply[:4], "big") == len(self.reply) - 4
        return unseal(self.key, ANSWER, self.reply[4:])


def test_a_paired_phone_gets_an_answer(server, qtbot):
    answer = Phone(server, {"n": "xyz"}).answer(qtbot)
    assert (answer["n"], answer["name"], answer["mood"], answer["news"]) == ("xyz", "My PC", "idle", [])
    assert server.last_asked
    qtbot.waitUntil(lambda: not server._guests)


@pytest.mark.parametrize(
    "raw",
    [
        b"GET / HTTP/1.1\r\n\r\n",
        b"\x00\x00\x00\x05hello",
        b"\xff\xff\xff\xff",
        b"\x00\x00\x00\x00",
        b"\x00" * 2000,
    ],
)
def test_strangers_get_silence(server, qtbot, raw):
    assert Phone(server, raw=raw).answer(qtbot) is None
    assert Phone(server, key=new_key()).answer(qtbot) is None
    assert server.last_asked is None and not server._guests


def test_a_silent_guest_is_shown_out(server, qtbot, monkeypatch):
    monkeypatch.setattr(server_module, "ASK_TIMEOUT_MS", 50)
    assert Phone(server, raw=b"\x00").answer(qtbot) is None


def test_too_many_guests_are_turned_away(server, qtbot, monkeypatch):
    monkeypatch.setattr(server_module, "MAX_GUESTS", 1)
    waiting = Phone(server, {"n": 1, "after": 0, "wait": 30})
    qtbot.waitUntil(lambda: any(g.question is not None for g in server._guests))
    assert Phone(server).answer(qtbot) is None
    server.tell("claudedone", "Done!")
    assert waiting.answer(qtbot)["news"][0]["text"] == "Done!"


def test_news_arrives_at_once_and_only_once(server, qtbot):
    phone = Phone(server, {"n": 1, "after": 0, "wait": 30})
    qtbot.waitUntil(lambda: any(g.question is not None for g in server._guests))
    began = time.monotonic()
    server.tell("claudedone", "Done!")
    answer = phone.answer(qtbot)
    assert time.monotonic() - began < 5
    assert [n["kind"] for n in answer["news"]] == ["claudedone"]
    later = Phone(server, {"n": 2, "after": answer["newest"]}).answer(qtbot)
    assert later["news"] == [] and later["newest"] == answer["newest"]


def test_a_waiting_phone_hears_that_claude_started(server, qtbot):
    state = {"claude": {"state": "idle"}}
    server._status = lambda: state
    phone = Phone(server, {"n": 1, "after": 0, "seen": "idle", "wait": 30})
    qtbot.waitUntil(lambda: any(g.question is not None for g in server._guests))
    server.refresh()
    assert phone.is_alive()
    state["claude"] = {"state": "working"}
    server.refresh()
    assert phone.answer(qtbot)["claude"]["state"] == "working"
    again = Phone(server, {"n": 2, "after": 0, "seen": "idle", "wait": 30})
    assert again.answer(qtbot)["claude"]["state"] == "working"


def test_waiting_ends_without_news(server, qtbot):
    assert Phone(server, {"n": 1, "after": 0, "wait": 0.1}).answer(qtbot)["news"] == []


def test_old_news_is_dropped(server, monkeypatch):
    server.tell("hot", "Hot!")
    monkeypatch.setattr(time, "time", lambda real=time.time: real() + 3600)
    assert server._unheard({"after": 0}) == []


def test_unpairing_locks_old_phones_out(server, qtbot, tmp_path):
    old = server._key
    server.forget_phones()
    assert Phone(server, key=old).answer(qtbot) is None
    assert Phone(server).answer(qtbot)
    assert PhoneServer(tmp_path, dict, "x", port=0)._key == server._key  # kept for next time


def test_a_damaged_key_file_is_replaced(tmp_path, qtbot):
    for bad in ("{", '{"key": "short"}', '{"key": 5}', "[]"):
        (tmp_path / "phone.json").write_text(bad)
        assert len(PhoneServer(tmp_path, dict, "x")._key) == 32


def test_the_phone_finds_a_pc_that_moved(server, qtbot):
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as call:
        call.settimeout(0.05)
        for key, heard in ((new_key(), False), (server._key, True)):
            call.sendto(seal(key, FIND, {"n": "q"}), ("127.0.0.1", server._udp.localPort()))
            replies = []

            def listen(replies=replies):
                with contextlib.suppress(TimeoutError):
                    replies.append(call.recv(1024))
                return bool(replies)

            if heard:
                qtbot.waitUntil(listen)
                assert unseal(key, FOUND, replies[0]) == {"n": "q", "p": server.port}
            else:
                qtbot.wait(200)
                assert not listen()


@pytest.mark.parametrize(
    ("address", "near"),
    [
        ("127.0.0.1", True),
        ("192.168.1.9", True),
        ("10.1.2.3", True),
        ("172.20.0.5", True),
        ("8.8.8.8", False),
    ],
)
def test_only_the_local_network(address, near):
    assert is_nearby(QHostAddress(address)) is near


def test_messages_are_bound_to_their_purpose():
    key = new_key()
    sealed = seal(key, ASK, {"a": "ế"})
    assert unseal(key, ASK, sealed) == {"a": "ế"}
    assert unseal(key, ANSWER, sealed) is None
    assert unseal(key, ASK, sealed[:-1]) is None and unseal(key, ASK, b"") is None


def test_shared_example_with_the_android_app():
    """android/app/src/test/.../ProtocolTest.kt reads the same file."""
    example = json.loads(VECTOR.read_text(encoding="utf-8"))
    key = base64.b64decode(example["key"])
    assert unseal(key, ANSWER, base64.b64decode(example["sealed"])) == example["message"]
    assert pair_link(key, ["192.168.1.5", "10.0.0.2"], 47821, "Bàn làm việc") == example["link"]


def test_pair_link_and_qr(server, qapp):
    query = parse_qs(urlparse(server.link()).query)
    assert query["p"] == [str(server.port)] and query["n"] == ["My PC"]
    assert base64.urlsafe_b64decode(query["k"][0] + "=") == server._key
    picture = qr_picture(server.link())
    assert picture.width() == picture.height() >= 180


def test_status_has_numbers_and_nothing_personal():
    snap = Snapshot(ts=NOW, gpu_temp=61.23, ram_percent=70.0, plugged=False)
    usage = ClaudeUsage(NOW, UsageWindow(39, NOW + 9e4), UsageWindow(35, NOW - 1))
    tokens = TokenReport(claude=ToolTokens(Tokens(1), Tokens(2), Tokens(3)), codex=ToolTokens())
    status = build_status(NOW, snap, "idle", "Feeling great", 2, "working", usage, tokens)
    assert status["pc"] == {"gpu_temp": 61.2, "ram": 70.0, "plugged": False}
    assert status["claude"] == {
        "state": "working",
        "ts": NOW,
        "week": {"used": 39, "resets_at": NOW + 9e4},
        "tokens": {"session": 1, "today": 2, "week": 3},
    }
    assert "codex" not in status
    assert set(build_status(NOW, None, "idle", "x", 1, None, None, None)) == {"ts", "mood", "label", "level"}


def test_window_turns_sharing_on_and_off(qtbot, tmp_path, monkeypatch):
    server = PhoneServer(tmp_path, dict, "My PC", port=0)
    dialog = PhoneDialog(server)
    qtbot.addWidget(dialog)
    dialog.sharing_changed.connect(lambda on: server.start() if on else server.stop())
    dialog.show()
    assert not dialog.code.isVisible()
    dialog.switch.click()
    assert server.running and dialog.code.isVisible() and "Waiting" in dialog.state.text()
    server.last_asked = time.time()
    dialog._show_state()
    assert "Connected" in dialog.state.text()
    key = server._key
    monkeypatch.setattr(QMessageBox, "question", lambda *_: QMessageBox.StandardButton.Yes)
    dialog.again.click()
    assert server._key != key
    dialog.switch.click()
    assert not server.running and not dialog.code.isVisible()
