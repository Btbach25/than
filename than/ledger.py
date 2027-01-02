"""The user's expenses in their own SQLite file. Nothing deletes them except the user."""

from __future__ import annotations

import csv
import logging
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from than.core.money import Expense

log = logging.getLogger(__name__)

_TABLE = """
CREATE TABLE IF NOT EXISTS expenses
(id INTEGER PRIMARY KEY, ts REAL NOT NULL, note TEXT NOT NULL, amount REAL NOT NULL, category TEXT NOT NULL)
"""


@dataclass(frozen=True, slots=True)
class Entry:
    id: int
    ts: float
    note: str
    amount: float
    category: str


def month_bounds(now: float, back: int = 0) -> tuple[float, float]:
    """Start and end of this month, or of an earlier one."""
    day = datetime.fromtimestamp(now)
    month = day.year * 12 + day.month - 1 - back
    start, end = (datetime(m // 12, m % 12 + 1, 1).timestamp() for m in (month, month + 1))
    return start, end


class Ledger:
    """Opens the file for each action, so a crash can't leave it locked. Errors are for the caller."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def add(self, expense: Expense, now: float) -> None:
        with closing(self._open()) as db, db:
            db.execute(
                "INSERT INTO expenses (ts, note, amount, category) VALUES (?, ?, ?, ?)",
                (now, expense.note, expense.amount, expense.category),
            )

    def between(self, start: float, end: float) -> list[Entry]:
        """Newest first."""
        if not self._path.exists():
            return []
        query = (
            "SELECT id, ts, note, amount, category FROM expenses WHERE ts >= ? AND ts < ? ORDER BY ts DESC"
        )
        with closing(self._open()) as db:
            return [Entry(*row) for row in db.execute(query, (start, end))]

    def delete(self, entry_id: int) -> None:
        with closing(self._open()) as db, db:
            db.execute("DELETE FROM expenses WHERE id = ?", (entry_id,))

    def export(self, target: Path) -> int:
        """All expenses as CSV, oldest first. Returns how many."""
        entries = self.between(0, 1e12)[::-1]
        with target.open("w", newline="", encoding="utf-8-sig") as file:  # Excel needs the mark for accents
            writer = csv.writer(file)
            writer.writerow(["date", "note", "amount", "category"])
            for e in entries:
                stamp = datetime.fromtimestamp(e.ts).strftime("%Y-%m-%d %H:%M")
                writer.writerow([stamp, _safe(e.note), f"{e.amount:g}", _safe(e.category)])
        return len(entries)

    def _open(self) -> sqlite3.Connection:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self._path, timeout=5)
        db.execute(_TABLE)
        return db


def _safe(text: str) -> str:
    """A note that starts like a formula would run in a spreadsheet."""
    return f"'{text}" if text.startswith(("=", "+", "-", "@")) else text
