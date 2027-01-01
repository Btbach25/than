"""Typing expenses, keeping them, and the month window."""

import csv
import sqlite3
import time
from datetime import datetime

import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from than.core.money import Expense, parse_expense, show_amount
from than.ledger import Ledger, month_bounds
from than.ui.expenses import ExpenseBox, ExpensesDialog

NOON = datetime(2027, 1, 15, 12).timestamp()


@pytest.mark.parametrize(
    ("text", "note", "amount", "category"),
    [
        ("cafe 35k", "cafe", 35_000, "food"),
        ("35k cà phê", "cà phê", 35_000, "other"),
        ("Phở bò 45.000", "Phở bò", 45_000, "food"),
        ("điện 1tr2", "điện", 1_200_000, "bills"),
        ("rent 3.5tr", "rent", 3_500_000, "bills"),
        ("laptop 1,200,000", "laptop", 1_200_000, "other"),
        ("coffee 4.50", "coffee", 4.5, "food"),
        ("2 pizza 120 nghìn", "2 pizza nghìn", 120, "food"),
        ("2 pizza 120k", "2 pizza", 120_000, "food"),
        ("grab 52k #work", "grab", 52_000, "work"),
        ("50k", "Something", 50_000, "other"),
    ],
)
def test_understands(text, note, amount, category):
    assert parse_expense(text) == Expense(note, amount, category)


@pytest.mark.parametrize("text", ["", "coffee", "mp3", "0k", "a 1tr2tr", "9" * 40, "#35k", "k 5k5", "..."])
def test_not_an_expense(text):
    assert parse_expense(text) is None


def test_amounts_are_shown_without_a_currency():
    assert (show_amount(35000), show_amount(4.5)) == ("35,000", "4.50")


@pytest.fixture
def ledger(tmp_path):
    return Ledger(tmp_path / "data" / "expenses.db")


def test_kept_by_month_and_deleted_one_by_one(ledger):
    assert ledger.between(0, 1e12) == []
    for month, note in ((1, "a"), (1, "b"), (2, "c")):
        ledger.add(Expense(note, 10), datetime(2027, month, 15, 12).timestamp())
    january = ledger.between(*month_bounds(NOON))
    assert sorted(e.note for e in january) == ["a", "b"]
    ledger.delete(january[0].id)
    assert len(ledger.between(0, 1e12)) == 2


def test_month_bounds_over_new_year():
    start, end = month_bounds(NOON, back=1)
    assert (datetime.fromtimestamp(start), datetime.fromtimestamp(end)) == (
        datetime(2026, 12, 1),
        datetime(2027, 1, 1),
    )


def test_csv_keeps_accents_and_defuses_formulas(ledger, tmp_path):
    ledger.add(Expense("phở", 45000, "food"), NOON)
    ledger.add(Expense("=1+1", 5), NOON + 1)
    assert ledger.export(tmp_path / "out.csv") == 2
    with (tmp_path / "out.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.reader(file))
    assert rows[1] == ["2027-01-15 12:00", "phở", "45000", "food"]
    assert rows[2][1] == "'=1+1"


def test_box_previews_and_saves_on_enter(qtbot):
    box = ExpenseBox()
    qtbot.addWidget(box)
    box.show_near(QRect(400, 500, 100, 100))
    QTest.keyClicks(box.line, "coffee")
    QTest.keyClick(box.line, Qt.Key.Key_Return)
    assert box.isVisible()  # no amount yet
    QTest.keyClicks(box.line, " 35k")
    assert box.hint.text() == "coffee, 35,000, food"
    with qtbot.waitSignal(box.entered) as sent:
        QTest.keyClick(box.line, Qt.Key.Key_Return)
    assert sent.args == [Expense("coffee", 35_000, "food")] and not box.isVisible()


def test_month_window(ledger, qtbot):
    ledger.add(Expense("<b>lunch</b>", 50_000, "food"), time.time())
    dialog = ExpensesDialog(ledger)
    qtbot.addWidget(dialog)
    dialog.show()
    assert "50,000" in dialog.title.text()
    next(b for b in dialog.findChildren(QPushButton) if b.text() == "Delete").click()
    qtbot.waitUntil(lambda: dialog.title.text().endswith(": 0"))
    dialog._move(1)
    assert dialog._later.isEnabled()


def test_a_broken_file_shows_a_message(ledger, qtbot):
    ledger._path.parent.mkdir(parents=True)
    ledger._path.write_bytes(b"junk" * 500)
    dialog = ExpensesDialog(ledger)
    qtbot.addWidget(dialog)
    assert dialog.title.text().endswith(": 0")
    with pytest.raises(sqlite3.Error):
        ledger.add(Expense("x", 1), 1.0)
