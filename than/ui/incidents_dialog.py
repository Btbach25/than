"""A window listing past PC and app crashes."""

from __future__ import annotations

import time
from itertools import pairwise
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from than.monitor.incidents import Incident, IncidentKind
from than.ui import theme
from than.ui.charts import TrailChart
from than.ui.panel import number, plain_label

EMPTY_TEXT = "Nothing here yet. If your PC or Than crashes, you'll see it here next time."
TITLES = {
    IncidentKind.MACHINE: "The PC cut out",
    IncidentKind.APP: "Than stopped unexpectedly",
}


def describe(incident: Incident) -> str:
    """The PC just before the crash, listing only what could be read."""
    parts = []
    if incident.gpu_temp is not None:
        peak = incident.gpu_temp_max or incident.gpu_temp
        parts.append(
            f"GPU {number(incident.gpu_temp)} °C, peaked at {number(peak)} °C in the last 10 minutes"
        )
    if incident.gpu_percent is not None:
        parts.append(f"GPU load {number(incident.gpu_percent)}%")
    if incident.cpu_percent is not None:
        parts.append(f"CPU {number(incident.cpu_percent)}%")
    if incident.ram_percent is not None:
        parts.append(f"RAM {number(incident.ram_percent)}%")
    if incident.battery_percent is not None:
        power = "plugged in" if incident.plugged else "on battery"
        parts.append(f"battery {number(incident.battery_percent)}%, {power}")
    if incident.screens is not None:
        parts.append(describe_screens(incident))
    return "; ".join(parts) or "No readings from just before it."


def describe_screens(incident: Incident) -> str:
    """A screen that was plugged in or out just before is worth knowing."""
    count = f"{incident.screens} screen" + ("s" if incident.screens != 1 else "")
    points = [p for p in incident.trail if p.screens is not None]
    for earlier, later in reversed(list(pairwise(points))):
        if earlier.screens != later.screens:
            minutes = max(1, round(later.before_s / 60))
            return f"{count}, changed from {earlier.screens} about {minutes} min before"
    return count


class IncidentsDialog(QDialog):
    def __init__(self, incidents: list[Incident], folder: Path, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Crash log")
        self.setStyleSheet(theme.STYLESHEET)
        self.setFont(theme.font())
        self.resize(520, 520)
        self._folder = folder

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addWidget(self._list(incidents), stretch=1)
        layout.addLayout(self._buttons())

    def _list(self, incidents: list[Incident]) -> QScrollArea:
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(8)
        if not incidents:
            empty = plain_label(EMPTY_TEXT)
            empty.setWordWrap(True)
            rows.addWidget(empty)
        for incident in incidents:
            rows.addWidget(self._row(incident))
        rows.addStretch()

        area = QScrollArea()
        area.setWidgetResizable(True)
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(body)
        return area

    def _row(self, incident: Incident) -> QFrame:
        row = QFrame(objectName="incident")
        layout = QVBoxLayout(row)
        layout.setContentsMargins(12, 10, 12, 10)
        layout.setSpacing(4)
        head = QHBoxLayout()
        head.addWidget(plain_label(TITLES[incident.kind], bold=True))
        head.addStretch()
        head.addWidget(plain_label(_format_time(incident.ended_at)))
        layout.addLayout(head)
        details = plain_label(describe(incident))
        details.setWordWrap(True)
        layout.addWidget(details)
        if len(incident.trail) > 1:
            layout.addWidget(TrailChart(incident.trail))
        if incident.detail:
            last_line = plain_label(incident.detail.strip().splitlines()[-1], size=12)
            last_line.setWordWrap(True)
            last_line.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            layout.addWidget(last_line)
        return row

    def _buttons(self) -> QHBoxLayout:
        line = QHBoxLayout()
        open_folder = QPushButton("Open log folder")
        open_folder.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(self._folder))))
        close = QPushButton("Close", objectName="primary")
        close.clicked.connect(self.accept)
        line.addWidget(open_folder)
        line.addStretch()
        line.addWidget(close)
        return line


def _format_time(ts: float) -> str:
    try:
        return time.strftime("%H:%M:%S, %d %b %Y", time.localtime(ts))
    except (OSError, ValueError, OverflowError):
        return "Unknown time"
