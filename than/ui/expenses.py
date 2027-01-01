"""Typing an expense in one line, and looking at the month."""

from __future__ import annotations

import logging
import sqlite3
import time
from collections import Counter
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import QEvent, QRect, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeyEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QDialog,
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from than.core.money import Expense, parse_expense, show_amount
from than.ledger import Entry, Ledger, month_bounds
from than.ui import theme
from than.ui.bubble import place_above, screen_area
from than.ui.panel import plain_label

log = logging.getLogger(__name__)
HINT = "Type what and how much, such as: coffee 35k"
LOST = "Could not open the expenses file."


class ExpenseBox(QFrame):
    """One line above Than. Enter saves it, Esc or a click elsewhere closes it."""

    entered = Signal(object)  # Expense

    def __init__(self) -> None:
        super().__init__(None, Qt.WindowType.Tool | Qt.WindowType.FramelessWindowHint)
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setStyleSheet(theme.STYLESHEET)
        self.setFixedWidth(320)
        self.line = QLineEdit(placeholderText="coffee 35k")
        self.line.setFont(theme.font(15))
        self.line.setAccessibleName("New expense")
        self.hint = plain_label(HINT, size=12)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(12, 12, 12, 10)
        layout.setSpacing(6)
        layout.addWidget(self.line)
        layout.addWidget(self.hint)
        self.line.textChanged.connect(self._preview)
        self.line.returnPressed.connect(self._enter)

    def show_near(self, than: QRect) -> None:
        self.line.clear()
        self._preview("")
        self.adjustSize()
        self.move(place_above(self.size(), than, screen_area(than), 8))
        self.show()
        self.raise_()
        self.activateWindow()
        self.line.setFocus()

    def _preview(self, text: str) -> None:
        expense = parse_expense(text)
        self.hint.setText(
            f"{expense.note}, {show_amount(expense.amount)}, {expense.category}" if expense else HINT
        )

    def _enter(self) -> None:
        if expense := parse_expense(self.line.text()):
            self.close()
            self.entered.emit(expense)

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.WindowDeactivate:
            QTimer.singleShot(0, self.close)
        return super().event(event)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)


class CategoryBar(QWidget):
    def __init__(self, share: float) -> None:
        super().__init__()
        self._share = share
        self.setFixedHeight(12)
        self.setMinimumWidth(120)

    def paintEvent(self, _event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(QRectF(0, 0, max(3, self.width() * self._share), 12), QColor(theme.INDIGO))


class ExpensesDialog(QDialog):
    """One month: the total, the categories and every entry."""

    add_requested = Signal()

    def __init__(self, ledger: Ledger, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._ledger = ledger
        self._back = 0  # months before this one
        self.setWindowTitle("Expenses")
        self.setStyleSheet(theme.STYLESHEET)
        self.setFont(theme.font())
        self.resize(440, 560)
        earlier, self._later = QPushButton("Earlier"), QPushButton("Later")
        earlier.clicked.connect(lambda: self._move(1))
        self._later.clicked.connect(lambda: self._move(-1))
        self.title = plain_label(size=18, bold=True)
        top = QHBoxLayout()
        top.addWidget(self.title, 1)
        top.addWidget(earlier)
        top.addWidget(self._later)
        self._area = QScrollArea()
        self._area.setWidgetResizable(True)
        self._area.setFrameShape(QFrame.Shape.NoFrame)
        self._area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        export = QPushButton("Save as CSV")
        export.clicked.connect(self._export)
        add = QPushButton("Add", objectName="primary")
        add.clicked.connect(self.add_requested)
        bottom = QHBoxLayout()
        bottom.addWidget(export)
        bottom.addStretch()
        bottom.addWidget(add)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addWidget(self._area, 1)
        layout.addLayout(bottom)
        self.refresh()

    def refresh(self) -> None:
        start, end = month_bounds(time.time(), self._back)
        try:
            entries = self._ledger.between(start, end)
            problem = None
        except (sqlite3.Error, OSError) as exc:
            log.warning("Could not read expenses: %s", exc)
            entries, problem = [], LOST
        month = datetime.fromtimestamp(start).strftime("%B %Y")
        self.title.setText(f"{month}: {show_amount(sum(e.amount for e in entries))}")
        self._later.setEnabled(self._back > 0)
        body = QWidget()
        rows = QVBoxLayout(body)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(12)
        if entries:
            rows.addLayout(self._categories(entries))
            rows.addLayout(self._entries(entries))
        else:
            empty = plain_label(problem or f"Nothing this month. {HINT}")
            empty.setWordWrap(True)
            rows.addWidget(empty)
        rows.addStretch()
        self._area.setWidget(body)

    @staticmethod
    def _categories(entries: list[Entry]) -> QGridLayout:
        sums: Counter[str] = Counter()
        for entry in entries:
            sums[entry.category] += entry.amount  # type: ignore[assignment]
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setHorizontalSpacing(12)
        most = max(sums.values())
        for i, (category, amount) in enumerate(sums.most_common()):
            grid.addWidget(plain_label(category.capitalize()), i, 0)
            grid.addWidget(CategoryBar(amount / most), i, 1)
            grid.addWidget(plain_label(show_amount(amount), bold=True), i, 2, Qt.AlignmentFlag.AlignRight)
        return grid

    def _entries(self, entries: list[Entry]) -> QGridLayout:
        grid = QGridLayout()
        grid.setColumnStretch(1, 1)
        grid.setHorizontalSpacing(12)
        for i, entry in enumerate(entries):
            day = datetime.fromtimestamp(entry.ts).strftime("%d %b")
            note = plain_label(entry.note)
            note.setWordWrap(True)
            remove = QPushButton("Delete")
            remove.setAccessibleName(f"Delete {entry.note}")
            remove.clicked.connect(lambda _checked, e=entry: self._delete(e))
            grid.addWidget(plain_label(day), i, 0)
            grid.addWidget(note, i, 1)
            grid.addWidget(plain_label(show_amount(entry.amount)), i, 2, Qt.AlignmentFlag.AlignRight)
            grid.addWidget(remove, i, 3)
        return grid

    def _move(self, months: int) -> None:
        self._back = max(0, self._back + months)
        self.refresh()

    def _delete(self, entry: Entry) -> None:
        try:
            self._ledger.delete(entry.id)
        except (sqlite3.Error, OSError) as exc:
            log.warning("Could not delete an expense: %s", exc)
        QTimer.singleShot(0, self.refresh)  # not while the button that was clicked is still in use

    def _export(self) -> None:
        name, _ = QFileDialog.getSaveFileName(self, "Save expenses", "expenses.csv", "CSV (*.csv)")
        if not name:
            return
        try:
            self._ledger.export(Path(name))
        except (sqlite3.Error, OSError) as exc:
            log.warning("Could not save the CSV: %s", exc)
            self.title.setText("Could not save the file.")


def receipt_line(expense: Expense) -> str:
    return f"Yum, a receipt! {expense.note}: {show_amount(expense.amount)}."
