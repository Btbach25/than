"""The speech bubble, and two helpers for placing windows on screen."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize, Qt, QTimer
from PySide6.QtGui import QFontMetrics, QGuiApplication, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from than import macos
from than.ui import theme

MAX_TEXT_WIDTH = 220
PADDING = 10
STEP = 4  # edge of one step of the tail
TAIL_STEPS = 3
TAIL_HEIGHT = STEP * TAIL_STEPS
WRAP_WORDS = Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap
WRAP_ANYWHERE = Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWrapAnywhere


def screen_area(point: QPoint) -> QRect:
    """The usable area (minus the taskbar) of the screen with this point, or the nearest one."""

    def distance(area: QRect) -> int:
        dx = max(area.left() - point.x(), 0, point.x() - area.right())
        dy = max(area.top() - point.y(), 0, point.y() - area.bottom())
        return dx * dx + dy * dy

    screens = QGuiApplication.screens()
    if not screens:  # Windows sometimes reports no screens while switching ports or sleeping
        return QRect()
    return min(screens, key=lambda s: distance(s.geometry())).availableGeometry()


def place_above(size: QSize, anchor: QRect, area: QRect, gap: int = 0) -> QPoint:
    """Top left so that `size` is centred above `anchor` without leaving `area`."""
    x = anchor.center().x() - size.width() // 2
    y = anchor.top() - gap - size.height()
    x = max(area.left(), min(x, area.right() + 1 - size.width()))
    y = max(area.top(), min(y, area.bottom() + 1 - size.height()))
    return QPoint(x, y)


def pin_to_every_space(window: QWidget) -> None:
    """On a Mac, stay visible on every desktop and next to full-screen apps. Call it once shown."""
    if QGuiApplication.platformName() == "cocoa":
        macos.show_on_every_space(int(window.winId()))


class SpeechBubble(QWidget):
    """A pixel-style bubble. Takes no mouse or focus, and always treats text as plain text."""

    def __init__(self) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.WindowTransparentForInput
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)  # or it hides behind other apps
        self.setFont(theme.font(13))
        self.text = ""
        self._wrap = WRAP_WORDS
        self._tail_x = 0
        self._hide_timer = QTimer(self, singleShot=True)
        self._hide_timer.timeout.connect(self.hide)

    def show_text(self, text: str, anchor: QRect, ms: int) -> None:
        """Show `text` above `anchor` for `ms` milliseconds."""
        self.text = text.strip()
        if not self.text:
            self.hide()
            return
        metrics, limit = QFontMetrics(self.font()), QRect(0, 0, MAX_TEXT_WIDTH, 10_000)
        self._wrap = WRAP_WORDS
        bounds = metrics.boundingRect(limit, self._wrap, self.text)
        if bounds.width() > MAX_TEXT_WIDTH:  # one word is longer than a line, so break inside it
            self._wrap = WRAP_ANYWHERE
            bounds = metrics.boundingRect(limit, self._wrap, self.text)
        self.setFixedSize(bounds.width() + 2 * PADDING + 2, bounds.height() + 2 * PADDING + TAIL_HEIGHT)
        self.setAccessibleName(self.text)
        self.follow(anchor)
        self.update()
        self.show()
        pin_to_every_space(self)
        self._hide_timer.start(max(0, ms))

    def follow(self, anchor: QRect) -> None:
        """Follow Than. At the screen edge the box stops while the tail keeps pointing at Than."""
        position = place_above(self.size(), anchor, screen_area(anchor.center()))
        self.move(position)
        half = STEP * TAIL_STEPS
        tail_x = max(half + STEP, min(anchor.center().x() - position.x(), self.width() - half - STEP))
        if tail_x != self._tail_x:
            self._tail_x = tail_x
            self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        body = self.rect().adjusted(0, 0, 0, -TAIL_HEIGHT)
        inner = body.adjusted(theme.BORDER, theme.BORDER, -theme.BORDER, -theme.BORDER)
        painter.fillRect(body, theme.INK)
        painter.fillRect(inner, theme.WHITE)
        for i in range(TAIL_STEPS):
            half = STEP * (TAIL_STEPS - i)
            step = QRect(self._tail_x - half, body.bottom() + 1 + i * STEP, 2 * half, STEP)
            painter.fillRect(step, theme.INK)
            # The fill overlaps the box's bottom border so the tail joins the body.
            white = step.adjusted(theme.BORDER, -theme.BORDER, -theme.BORDER, -theme.BORDER)
            painter.fillRect(white, theme.WHITE)
        painter.setPen(theme.INK)
        painter.drawText(body.adjusted(PADDING, PADDING, -PADDING, -PADDING), self._wrap, self.text)
