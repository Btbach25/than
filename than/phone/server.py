"""Answers the paired phone on the local network. The only part of Than that opens a port."""

from __future__ import annotations

import base64
import binascii
import json
import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QTimer, Signal
from PySide6.QtNetwork import (
    QAbstractSocket,
    QHostAddress,
    QNetworkInterface,
    QTcpServer,
    QTcpSocket,
    QUdpSocket,
)

from than.core.growth import write_json
from than.phone.protocol import (
    ANSWER,
    ASK,
    FIND,
    FOUND,
    KEY_BYTES,
    MAX_REQUEST,
    PORT,
    new_key,
    pair_link,
    seal,
    unseal,
)
from than.phone.status import News

log = logging.getLogger(__name__)

MAX_GUESTS = 8
ASK_TIMEOUT_MS = 5000
MAX_WAIT_S = 50.0
KEEP_NEWS_S = 600.0  # a phone that was out of reach still hears what happened in the last 10 minutes


class _Guest:
    """One connection: one question, one answer."""

    def __init__(self, socket: QTcpSocket) -> None:
        self.socket = socket
        self.data = b""
        self.question: dict[str, Any] | None = None
        self.timer = QTimer(socket, singleShot=True)


class PhoneServer(QObject):
    """Runs in the UI thread without blocking it, because Qt calls back when there is something to read."""

    asked = Signal()  # the phone was here

    def __init__(
        self, folder: Path, status: Callable[[], dict[str, Any]], name: str, port: int = PORT
    ) -> None:
        super().__init__()
        self._path = folder / "phone.json"
        self._status = status
        self._name = name
        self._wanted_port = port
        self._key = self._load_key()
        self._guests: list[_Guest] = []
        self._news: list[News] = []
        self._tcp = QTcpServer(self)
        self._tcp.newConnection.connect(self._welcome)
        self._udp = QUdpSocket(self)
        self._udp.readyRead.connect(self._answer_search)
        self.last_asked: float | None = None

    @property
    def running(self) -> bool:
        return self._tcp.isListening()

    @property
    def port(self) -> int:
        return self._tcp.serverPort()

    def start(self) -> bool:
        if self.running:
            return True
        anywhere = QHostAddress(QHostAddress.SpecialAddress.AnyIPv4)
        if not self._tcp.listen(anywhere, self._wanted_port) and not self._tcp.listen(anywhere, 0):
            log.warning("Could not open a port for the phone: %s", self._tcp.errorString())
            return False
        if not self._udp.bind(anywhere, self._wanted_port):  # only used when the PC's address has changed
            log.info("The phone can't search for this PC: %s", self._udp.errorString())
        return True

    def stop(self) -> None:
        self._tcp.close()
        self._udp.close()
        for guest in list(self._guests):
            self._dismiss(guest)

    def tell(self, kind: str, text: str) -> None:
        """Pass on news. A phone that is waiting hears it right away."""
        now = time.time()
        newest = self._news[-1].id if self._news else 0
        self._news = [n for n in self._news if now - n.id / 1000 < KEEP_NEWS_S]
        self._news.append(News(max(round(now * 1000), newest + 1), kind, text))
        self.refresh()

    def refresh(self) -> None:
        """Answer waiting phones that now have something new to hear."""
        for guest in [g for g in self._guests if g.question is not None and self._has_news(g.question)]:
            self._answer(guest)

    def link(self) -> str:
        return pair_link(self._key, local_addresses(), self.port or self._wanted_port, self._name)

    def forget_phones(self) -> None:
        """A new key. Phones paired with the old one get no answer any more."""
        self._key = new_key()
        self._save_key()
        self.last_asked = None
        for guest in list(self._guests):
            self._dismiss(guest)

    # --- connections ---

    def _welcome(self) -> None:
        while socket := self._tcp.nextPendingConnection():
            if len(self._guests) >= MAX_GUESTS or not is_nearby(socket.peerAddress()):
                socket.abort()
                socket.deleteLater()
                continue
            guest = _Guest(socket)
            self._guests.append(guest)
            socket.readyRead.connect(lambda g=guest: self._read(g))
            socket.disconnected.connect(lambda g=guest: self._dismiss(g))
            guest.timer.timeout.connect(lambda g=guest: self._time_is_up(g))
            guest.timer.start(ASK_TIMEOUT_MS)

    def _read(self, guest: _Guest) -> None:
        if guest not in self._guests:
            return
        if guest.question is not None:  # nothing more is expected
            self._dismiss(guest)
            return
        guest.data += bytes(guest.socket.read(MAX_REQUEST + 4 - len(guest.data)).data())
        if len(guest.data) < 4:
            return
        size = int.from_bytes(guest.data[:4], "big")
        if size > MAX_REQUEST:
            self._dismiss(guest)
        elif len(guest.data) >= 4 + size:
            question = unseal(self._key, ASK, guest.data[4 : 4 + size])
            if question is None:
                self._dismiss(guest)
            else:
                self._hear(guest, question)

    def _hear(self, guest: _Guest, question: dict[str, Any]) -> None:
        guest.question = question
        self.last_asked = time.time()
        self.asked.emit()
        wait = question.get("wait")
        wait = min(MAX_WAIT_S, wait) if type(wait) in (int, float) and wait > 0 else 0.0
        if wait and not self._has_news(question):
            guest.timer.start(round(wait * 1000))
        else:
            self._answer(guest)

    def _has_news(self, question: dict[str, Any]) -> bool:
        state = self._status().get("claude", {}).get("state")
        return bool(self._unheard(question)) or ("seen" in question and question["seen"] != state)

    def _unheard(self, question: dict[str, Any]) -> list[News]:
        after = question.get("after")
        fresh = [n for n in self._news if time.time() - n.id / 1000 < KEEP_NEWS_S]
        return [n for n in fresh if n.id > after] if type(after) is int else []

    def _answer(self, guest: _Guest) -> None:
        question = guest.question or {}
        news = [n.as_dict() for n in self._unheard(question)]
        newest = self._news[-1].id if self._news else 0
        message = {"v": 1, "n": question.get("n"), "name": self._name, "news": news, "newest": newest}
        data = seal(self._key, ANSWER, message | self._status())
        guest.socket.write(len(data).to_bytes(4, "big") + data)
        guest.socket.disconnectFromHost()  # once everything is sent
        guest.timer.start(ASK_TIMEOUT_MS)
        guest.question = None
        guest.data = b"\xff\xff\xff\xff"  # any further input closes the connection

    def _time_is_up(self, guest: _Guest) -> None:
        if guest.question is not None:
            self._answer(guest)
        else:
            self._dismiss(guest)

    def _dismiss(self, guest: _Guest) -> None:
        if guest in self._guests:
            self._guests.remove(guest)
            guest.timer.stop()
            if guest.socket.state() != QAbstractSocket.SocketState.UnconnectedState:
                guest.socket.abort()
            guest.socket.deleteLater()

    def _answer_search(self) -> None:
        """The phone calls out on the network when the PC isn't at its old address."""
        while self._udp.hasPendingDatagrams():
            call = self._udp.receiveDatagram(MAX_REQUEST)
            question = unseal(self._key, FIND, bytes(call.data().data()))
            if question is not None and is_nearby(call.senderAddress()):
                reply = seal(self._key, FOUND, {"n": question.get("n"), "p": self.port})
                self._udp.writeDatagram(call.makeReply(reply))

    # --- the key ---

    def _load_key(self) -> bytes:
        try:
            key = base64.b64decode(json.loads(self._path.read_text(encoding="utf-8"))["key"], validate=True)
            if len(key) == KEY_BYTES:
                return key
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError, binascii.Error) as exc:
            log.warning("Could not read the phone key, making a new one: %s", type(exc).__name__)
        self._key = new_key()
        self._save_key()
        return self._key

    def _save_key(self) -> None:
        try:
            write_json(self._path, {"key": base64.b64encode(self._key).decode()})
            self._path.chmod(0o600)
        except OSError as exc:
            log.warning("Could not save the phone key: %s", exc)


def is_nearby(address: QHostAddress) -> bool:
    """Only this computer and private networks, never the internet."""
    return address.isLoopback() or address.isPrivateUse() or address.isLinkLocal()


def local_addresses() -> list[str]:
    """This computer's own IPv4 addresses, real adapters first."""
    found: list[tuple[bool, str]] = []
    flags = QNetworkInterface.InterfaceFlag
    for adapter in QNetworkInterface.allInterfaces():
        if not adapter.flags() & flags.IsRunning or adapter.flags() & flags.IsLoopBack:
            continue
        real = adapter.type() in (
            QNetworkInterface.InterfaceType.Wifi,
            QNetworkInterface.InterfaceType.Ethernet,
        )
        for entry in adapter.addressEntries():
            address = entry.ip()
            if (
                address.protocol() == QAbstractSocket.NetworkLayerProtocol.IPv4Protocol
                and address.isPrivateUse()
            ):
                virtual = "ethernet (" in adapter.humanReadableName().lower()  # Hyper-V and WSL
                found.append((virtual or not real, address.toString()))
    return [ip for _, ip in sorted(found, key=lambda item: item[0])][:6]
