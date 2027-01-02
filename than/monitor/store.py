"""Measurement history in one SQLite file.

A Store belongs to the thread that made it: sqlite3 refuses connections used across threads.
In the app, the monitor thread creates it, writes, reads and closes it.
"""

from __future__ import annotations

import logging
import os
import sqlite3
from collections.abc import Callable
from dataclasses import fields
from pathlib import Path
from typing import TypeVar

from than.core.types import Snapshot
from than.core.week import Row

log = logging.getLogger(__name__)
T = TypeVar("T")

SCHEMA_VERSION = 1
_DAY_S = 86_400

_SCHEMA = f"""
BEGIN;
CREATE TABLE IF NOT EXISTS samples (
    ts REAL NOT NULL,
    cpu_percent REAL,
    cpu_temp REAL,
    gpu_percent REAL,
    gpu_temp REAL,
    ram_percent REAL,
    ram_used_gb REAL,
    ram_total_gb REAL,
    battery_percent REAL,
    plugged INTEGER,
    disk_free_percent REAL,
    net_ok INTEGER,
    idle_seconds REAL NOT NULL,
    fullscreen INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS samples_ts ON samples (ts);
PRAGMA user_version = {SCHEMA_VERSION};
COMMIT;
"""

_COLUMNS = tuple(f.name for f in fields(Snapshot))
# Added later. Older versions name their columns, so they can still use a file that has these.
_NEW_COLUMNS = {"heat": "INTEGER", "screens": "INTEGER"}
_BOOL_COLUMNS = frozenset({"plugged", "net_ok", "fullscreen"})  # SQLite returns 0/1
_INSERT = f"INSERT INTO samples ({', '.join(_COLUMNS)}) VALUES ({', '.join('?' * len(_COLUMNS))})"
_SELECT = f"SELECT {', '.join(_COLUMNS)} FROM samples WHERE ts BETWEEN ? AND ? ORDER BY ts"


_LOCAL_DAY = "date(?, 'unixepoch', 'localtime')"
_WEEK = "SELECT ts, gpu_temp, heat, ram_percent FROM samples WHERE ts >= ? ORDER BY ts"
_ADD_APP = f"""
INSERT INTO apps (day, name, minutes) VALUES ({_LOCAL_DAY}, ?, ?)
ON CONFLICT (day, name) DO UPDATE SET minutes = minutes + excluded.minutes
"""
_APPS = f"""
SELECT name, sum(minutes) FROM apps WHERE day >= {_LOCAL_DAY} GROUP BY name
"""


class _UnknownSchemaError(Exception):
    """A file made by a different version of Than."""


class Store:
    """Disk errors are only logged: losing history isn't worth crashing Than."""

    def __init__(self, path: Path) -> None:
        self._path = path
        self._failing = False
        self._db = self._open()

    def add(self, snap: Snapshot) -> None:
        self._run(lambda db: db.execute(_INSERT, tuple(getattr(snap, name) for name in _COLUMNS)), None)

    def recent(self, seconds: float, now: float) -> list[Snapshot]:
        """Samples within [now - seconds, now], oldest first."""
        rows = self._run(lambda db: db.execute(_SELECT, (now - seconds, now)).fetchall(), [])
        return [_to_snapshot(row) for row in rows]

    def week_rows(self, since: float) -> list[Row]:
        """Only what the weekly report needs, because a week has around 200,000 samples."""
        return self._run(lambda db: db.execute(_WEEK, (since,)).fetchall(), [])

    def add_heaviest(self, name: str, minutes: float, now: float) -> None:
        """Note which app used the most RAM. One row per app and day."""
        self._run(lambda db: db.execute(_ADD_APP, (now, name, minutes)), None)

    def heaviest_apps(self, since: float) -> dict[str, float]:
        """Minutes each app was the heaviest."""
        return dict(self._run(lambda db: db.execute(_APPS, (since,)).fetchall(), []))

    def prune(self, keep_days: int, now: float) -> int:
        """Delete samples older than keep_days and return how many went."""
        limit = now - keep_days * _DAY_S
        self._run(lambda db: db.execute(f"DELETE FROM apps WHERE day < {_LOCAL_DAY}", (limit,)), None)
        return self._run(lambda db: db.execute("DELETE FROM samples WHERE ts < ?", (limit,)).rowcount, 0)

    def close(self) -> None:
        if self._db is not None:
            self._db.close()
            self._db = None

    def _run(self, action: Callable[[sqlite3.Connection], T], default: T) -> T:
        """Run one operation. On error return the default and log once per streak."""
        if self._db is None:
            return default
        try:
            result = action(self._db)
        except sqlite3.Error as exc:
            if not self._failing:
                self._failing = True
                log.warning("History file error %s: %s", self._path, exc)
            if _is_corrupt(exc):
                self.close()
                self._db = self._start_over()
            return default
        self._failing = False
        return result

    def _open(self) -> sqlite3.Connection | None:
        """Open the file, replacing it if corrupt. None means no history this session."""
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            return _connect(self._path)
        except (sqlite3.Error, OSError, _UnknownSchemaError) as exc:
            log.warning("Could not open history file %s: %s", self._path, exc)
            return self._start_over() if _is_corrupt(exc) else None

    def _start_over(self) -> sqlite3.Connection | None:
        try:
            _set_aside(self._path)
            return _connect(self._path)
        except (sqlite3.Error, OSError) as exc:
            log.warning("Could not recreate the history file, not recording this session: %s", exc)
            return None


def _connect(path: Path) -> sqlite3.Connection:
    db = sqlite3.connect(path, isolation_level=None)  # every statement commits by itself
    try:
        version = db.execute("PRAGMA user_version").fetchone()[0]
        if version not in (0, SCHEMA_VERSION):
            raise _UnknownSchemaError(f"version {version}")
        db.execute("PRAGMA journal_mode = WAL")
        db.execute("PRAGMA synchronous = NORMAL")  # safe enough with WAL, without an fsync per write
        if version == 0:
            db.executescript(_SCHEMA)
        _add_missing(db)
    except BaseException:
        db.close()  # Windows won't rename an open file
        raise
    return db


def _add_missing(db: sqlite3.Connection) -> None:
    present = {row[1] for row in db.execute("PRAGMA table_info(samples)")}
    for name, kind in _NEW_COLUMNS.items():
        if name not in present:
            db.execute(f"ALTER TABLE samples ADD COLUMN {name} {kind}")
    db.execute(
        "CREATE TABLE IF NOT EXISTS apps"
        " (day TEXT NOT NULL, name TEXT NOT NULL, minutes REAL NOT NULL, PRIMARY KEY (day, name))"
    )


def _is_corrupt(exc: Exception) -> bool:
    if isinstance(exc, _UnknownSchemaError):
        return True
    code = getattr(exc, "sqlite_errorcode", 0) & 0xFF  # the low byte is the primary error code
    return code in (sqlite3.SQLITE_CORRUPT, sqlite3.SQLITE_NOTADB)


def _set_aside(path: Path) -> None:
    """Rename to *.bad along with the WAL, so it isn't applied to the new database."""
    for suffix in ("", "-wal", "-shm"):
        source = path.with_name(path.name + suffix)
        if source.exists():
            os.replace(source, path.with_name(f"{path.name}.bad{suffix}"))


def _to_snapshot(row: tuple) -> Snapshot:
    values = dict(zip(_COLUMNS, row, strict=True))
    for name in _BOOL_COLUMNS:
        if values[name] is not None:
            values[name] = bool(values[name])
    return Snapshot(**values)
