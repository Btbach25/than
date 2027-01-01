"""The weekly report window."""

from __future__ import annotations

import time

from PySide6.QtWidgets import QDialog, QGridLayout, QHBoxLayout, QPushButton, QVBoxLayout, QWidget

from than import macos
from than.core.week import Week
from than.ui import theme
from than.ui.charts import DayBars
from than.ui.panel import number, plain_label

WIDTH = 440
NOTHING = "Nothing to show yet. Come back after Than has run for a while."


def facts(week: Week) -> list[tuple[str, str]]:
    """Label and value of every line that has something to say."""
    rows = [("Mac on" if macos.ON_MAC else "PC on", f"{week.hours:.1f} hours")]
    if week.hot_spells:
        times = "Once" if week.hot_spells == 1 else f"{week.hot_spells} times"
        rows.append(("Too hot", f"{times}, {max(1, round(week.hot_minutes))} min in total"))
    else:
        rows.append(("Too hot", "Never"))
    if week.gpu_max is not None and week.gpu_max_at is not None:
        when = time.strftime("%a %H:%M", time.localtime(week.gpu_max_at))
        rows.append(("Hottest GPU", f"{number(week.gpu_max)} °C, {when}"))
    if week.ram_average is not None:
        rows.append(("RAM in use", f"{number(week.ram_average)}% on average"))
    if week.heaviest_app:
        rows.append(("Most RAM", f"{week.heaviest_app}, {number(week.heaviest_share * 100)}% of the time"))
    cuts = "Never" if not week.pc_crashes else "Once" if week.pc_crashes == 1 else f"{week.pc_crashes} times"
    rows.append(("Mac cut out" if macos.ON_MAC else "PC cut out", cuts))
    return rows


class WeekDialog(QDialog):
    def __init__(self, week: Week, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Your last 7 days")
        self.setStyleSheet(theme.STYLESHEET)
        self.setFont(theme.font())
        self.setFixedWidth(WIDTH)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        if week.hours:
            layout.addWidget(plain_label("Hours a day", bold=True))
            layout.addWidget(DayBars(week.days))
            layout.addLayout(self._facts(week))
        else:
            layout.addWidget(plain_label(NOTHING))
        close = QPushButton("Close", objectName="primary")
        close.clicked.connect(self.accept)
        line = QHBoxLayout()
        line.addStretch()
        line.addWidget(close)
        layout.addLayout(line)

    @staticmethod
    def _facts(week: Week) -> QGridLayout:
        grid = QGridLayout()
        grid.setHorizontalSpacing(20)
        grid.setVerticalSpacing(6)
        grid.setColumnStretch(1, 1)
        for i, (name, value) in enumerate(facts(week)):
            grid.addWidget(plain_label(name), i, 0)
            text = plain_label(value, bold=True)
            text.setWordWrap(True)
            grid.addWidget(text, i, 1)
        return grid
