"""Small charts, drawn with hard steps to match Than."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from than.core.week import Day
from than.monitor.incidents import LOOKBACK_S, TRAIL_STEP_S, TrailPoint
from than.ui import theme

GRID = "#D5DAE8"
AXIS_TEXT = 11
TOP = 100.0  # every line is a percentage or °C, so one scale fits all


@dataclass(frozen=True, slots=True)
class Line:
    label: str
    color: str
    unit: str
    read: Callable[[TrailPoint], float | None]


LINES = (
    Line("GPU", "#C2452D", " °C", lambda p: p.gpu_temp),
    Line("RAM", theme.INDIGO, "%", lambda p: p.ram_percent),
    Line("CPU", "#1F8A70", "%", lambda p: p.cpu_percent),
)
HEAT_NAMES = ("normal", "fair", "serious", "critical")


class TrailChart(QWidget):
    """The 10 minutes before a crash. The right edge is the moment it happened."""

    LEFT, RIGHT, HEAD, FOOT = 30, 6, 22, 18

    def __init__(self, trail: Sequence[TrailPoint], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._trail = trail
        self.lines = [line for line in LINES if any(line.read(p) is not None for p in trail)]
        self.setMinimumHeight(140)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(self.summary())
        self.setToolTip(self.summary())

    def summary(self) -> str:
        """The chart in words, for the tooltip and screen readers."""
        parts = []
        for line in self.lines:
            values = [v for p in self._trail if (v := line.read(p)) is not None]
            parts.append(f"{line.label}: {values[-1]:.0f}{line.unit} at the end, {max(values):.0f} at most")
        heats = [p.heat for p in self._trail if p.heat is not None]
        if heats:
            parts.append(f"Heat: {HEAT_NAMES[min(3, max(0, max(heats)))]} at most")
        return "\n".join(parts)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setFont(theme.font(AXIS_TEXT))
        area = QRectF(
            self.LEFT,
            self.HEAD,
            self.width() - self.LEFT - self.RIGHT,
            self.height() - self.HEAD - self.FOOT,
        )
        self._draw_grid(painter, area)
        for line in self.lines:
            self._draw_line(painter, area, line)
        self._draw_legend(painter)

    def _draw_grid(self, painter: QPainter, area: QRectF) -> None:
        for value in (0, 50, 100):
            y = area.bottom() - area.height() * value / TOP
            painter.setPen(QPen(QColor(theme.INK if value == 0 else GRID), 1))
            painter.drawLine(QPointF(area.left(), y), QPointF(area.right(), y))
            painter.setPen(QColor(theme.MUTED_INK))
            box = QRectF(0, y - 8, self.LEFT - 6, 16)
            painter.drawText(box, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter, str(value))
        foot = QRectF(area.left(), area.bottom() + 2, area.width(), self.FOOT)
        painter.drawText(foot, Qt.AlignmentFlag.AlignLeft, "10 min before")
        painter.drawText(foot, Qt.AlignmentFlag.AlignRight, "cut out")

    def _draw_line(self, painter: QPainter, area: QRectF, line: Line) -> None:
        painter.setPen(QPen(QColor(line.color), 2))
        previous: tuple[float, QPointF] | None = None
        for point in self._trail:
            value = line.read(point)
            if value is None:
                previous = None
                continue
            x = area.right() - area.width() * min(1.0, point.before_s / LOOKBACK_S)
            here = QPointF(round(x), round(area.bottom() - area.height() * min(TOP, max(0.0, value)) / TOP))
            # A gap in time stays a gap in the line.
            if previous and previous[0] - point.before_s <= 2 * TRAIL_STEP_S:
                corner = QPointF(here.x(), previous[1].y())
                painter.drawLine(previous[1], corner)
                painter.drawLine(corner, here)
            else:
                painter.drawPoint(here)
            previous = point.before_s, here

    def _draw_legend(self, painter: QPainter) -> None:
        x = float(self.LEFT)
        metrics = painter.fontMetrics()
        for line in self.lines:
            last = next(v for p in reversed(self._trail) if (v := line.read(p)) is not None)
            text = f"{line.label} {last:.0f}{line.unit}"
            painter.fillRect(QRectF(x, 5, 10, 10), QColor(line.color))
            painter.setPen(QColor(theme.INK))
            painter.drawText(QPointF(x + 15, 14), text)
            x += 15 + metrics.horizontalAdvance(text) + 18


class DayBars(QWidget):
    """Hours the PC was on, one bar per day."""

    HEAD, FOOT = 18, 20

    def __init__(self, days: Sequence[Day], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._days = days
        self.setMinimumHeight(130)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        words = ", ".join(f"{day.date:%a} {day.hours:.1f} h" for day in days)
        self.setAccessibleName(f"Hours per day: {words}")

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setFont(theme.font(AXIS_TEXT))
        most = max((day.hours for day in self._days), default=0.0) or 1.0
        slot = self.width() / max(1, len(self._days))
        floor = self.height() - self.FOOT
        for i, day in enumerate(self._days):
            height = round((floor - self.HEAD) * day.hours / most)
            bar = QRectF(round(i * slot + slot * 0.2), floor - height, round(slot * 0.6), height)
            if height:
                painter.fillRect(bar, QColor(theme.INDIGO))
            painter.setPen(QColor(theme.INK))
            center = Qt.AlignmentFlag.AlignCenter
            painter.drawText(QRectF(i * slot, floor + 3, slot, self.FOOT - 3), center, f"{day.date:%a}")
            if day.hours >= 0.05:
                above = QRectF(i * slot, floor - height - 17, slot, 16)
                painter.drawText(above, center, f"{day.hours:.1f} h")
        painter.fillRect(QRectF(0, floor, self.width(), theme.BORDER), QColor(theme.INK))
