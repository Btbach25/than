"""Pairing with the phone app."""

from __future__ import annotations

import time

import segno
from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from than.phone.server import PhoneServer
from than.ui import theme
from than.ui.panel import plain_label

WIDTH = 380
QR_SIZE = 260
ABOUT = (
    "Shows your PC and Claude numbers in the Than app on your phone. Both must be on the same Wi-Fi. "
    "Everything is encrypted, and nothing goes through the internet."
)
SCAN = "In the phone app, tap Pair with a PC and scan this. Don't share a picture of it."
FIREWALL = "If Windows asks about the firewall, allow private networks."
RECENT_S = 20 * 60


class PhoneDialog(QDialog):
    sharing_changed = Signal(bool)

    def __init__(self, server: PhoneServer, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._server = server
        self.setWindowTitle("Than on your phone")
        self.setStyleSheet(theme.STYLESHEET)
        self.setFont(theme.font())
        self.setFixedWidth(WIDTH)
        self.switch = QCheckBox("Share with my phone")
        self.switch.setChecked(server.running)
        self.switch.toggled.connect(self._toggle)
        self.code = QLabel(alignment=Qt.AlignmentFlag.AlignCenter)
        self.code.setAccessibleName("Pairing code")
        self.scan = self._text(SCAN)
        self.state = plain_label(bold=True)
        self.again = QPushButton("Unpair all phones")
        self.again.setAutoDefault(False)
        self.again.clicked.connect(self._forget)
        close = QPushButton("Close", objectName="primary")
        close.clicked.connect(self.accept)
        buttons = QHBoxLayout()
        buttons.addWidget(self.again)
        buttons.addStretch()
        buttons.addWidget(close)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        for widget in (self._text(ABOUT), self.switch, self.code, self.scan, self.state):
            layout.addWidget(widget)
        layout.addLayout(buttons)
        self._timer = QTimer(self, interval=2000)
        self._timer.timeout.connect(self._show_state)
        self._timer.start()
        server.asked.connect(self._show_state)
        self.refresh()

    @staticmethod
    def _text(text: str) -> QLabel:
        label = plain_label(text)
        label.setWordWrap(True)
        label.setFixedWidth(WIDTH - 32)
        return label

    def refresh(self) -> None:
        on = self._server.running
        self.switch.blockSignals(True)
        self.switch.setChecked(on)
        self.switch.blockSignals(False)
        for widget in (self.code, self.scan, self.again):
            widget.setVisible(on)
        if on:
            self.code.setPixmap(qr_picture(self._server.link()))
        self._show_state()
        self.adjustSize()

    def _show_state(self) -> None:
        last = self._server.last_asked
        if not self._server.running:
            text = ""
        elif last is None:
            text = f"Waiting for your phone. {FIREWALL}"
        elif time.time() - last < RECENT_S:
            text = f"Connected. Last seen at {time.strftime('%H:%M', time.localtime(last))}."
        else:
            text = f"Last seen on {time.strftime('%d %b at %H:%M', time.localtime(last))}."
        if text != self.state.text():
            self.state.setWordWrap(True)
            self.state.setText(text)
            self.state.setVisible(bool(text))
            self.adjustSize()

    def _toggle(self, on: bool) -> None:
        self.sharing_changed.emit(on)
        self.refresh()

    def _forget(self) -> None:
        question = "Paired phones will stop getting numbers until you scan the new code. Continue?"
        if QMessageBox.question(self, "Than", question) == QMessageBox.StandardButton.Yes:
            self._server.forget_phones()
            self.refresh()


def qr_picture(link: str) -> QPixmap:
    """Always black on white with a margin, or cameras can't read it."""
    matrix = [bytes(row) for row in segno.make(link, error="m").matrix_iter(border=4)]
    image = QImage(QSize(len(matrix[0]), len(matrix)), QImage.Format.Format_RGB32)
    for y, row in enumerate(matrix):
        for x, dark in enumerate(row):
            image.setPixelColor(x, y, QColor(Qt.GlobalColor.black if dark else Qt.GlobalColor.white))
    whole = max(1, QR_SIZE // len(matrix))  # whole steps keep the squares sharp
    return QPixmap.fromImage(image.scaled(image.size() * whole))
