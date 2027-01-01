import sqlite3
from dataclasses import fields

import pytest

from than.core.types import Snapshot
from than.monitor import store as store_module
from than.monitor.store import SCHEMA_VERSION, Store

DAY = 86_400


@pytest.fixture
def path(tmp_path):
    return tmp_path / "data" / "than.db"


@pytest.fixture
def store(path):
    store = Store(path)
    yield store
    store.close()


class FailingDb:
    """A fake connection where every command raises the given error."""

    def __init__(self, error):
        self.error = error

    def execute(self, *_):
        raise self.error

    def close(self):
        pass


def sqlite_error(message, code):
    error = sqlite3.OperationalError(message)
    error.sqlite_errorcode = code
    return error


def break_db(store, error):
    store._db.close()
    store._db = FailingDb(error)


def test_round_trip_keeps_types(store):
    full = Snapshot(1.5, 1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.0, True, 9.0, False, 10.0, True)
    empty = Snapshot(ts=2.5)
    store.add(full)
    store.add(empty)
    result = store.recent(10, now=5)
    assert result == [full, empty]
    assert result[0].plugged is True
    assert result[0].net_ok is False
    assert result[1].plugged is None
    assert result[1].fullscreen is False


def test_columns_match_snapshot(store):
    columns = [row[1] for row in store._db.execute("PRAGMA table_info(samples)")]
    assert set(columns) == {f.name for f in fields(Snapshot)}


def test_recent_is_a_sorted_window(store):
    for ts in (30, 10, 20, 40):
        store.add(Snapshot(ts=ts))
    assert [s.ts for s in store.recent(15, now=35)] == [20, 30]


def test_prune_returns_deleted_rows(store):
    now = 100 * DAY
    for age in (0, 6.9, 7.1, 50):
        store.add(Snapshot(ts=now - age * DAY))
    assert store.prune(7, now) == 2
    assert store.prune(7, now) == 0
    assert len(store.recent(100 * DAY, now)) == 2


def test_database_settings(store):
    def pragma(name):
        return store._db.execute(f"PRAGMA {name}").fetchone()[0]

    assert pragma("journal_mode") == "wal"
    assert pragma("synchronous") == 1  # NORMAL
    assert pragma("user_version") == SCHEMA_VERSION
    plan = store._db.execute(f"EXPLAIN QUERY PLAN {store_module._SELECT}", (0, 1)).fetchall()
    assert "samples_ts" in str(plan)


def test_reopen_keeps_data(path):
    first = Store(path)
    first.add(Snapshot(ts=1))
    first.close()
    second = Store(path)
    assert [s.ts for s in second.recent(10, now=5)] == [1]
    second.close()


@pytest.mark.parametrize("suffixes", [("",), ("", "-wal", "-shm")])
def test_corrupt_file_is_set_aside(path, suffixes):
    path.parent.mkdir()
    for suffix in suffixes:
        path.with_name(path.name + suffix).write_bytes(b"khong phai sqlite" * 100)
    store = Store(path)
    store.add(Snapshot(ts=1))
    assert len(store.recent(10, now=5)) == 1
    store.close()
    assert path.with_name("than.db.bad").read_bytes().startswith(b"khong phai")


def test_unknown_schema_is_set_aside(path):
    path.parent.mkdir()
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 99")
    db.close()
    store = Store(path)
    store.add(Snapshot(ts=1))
    assert len(store.recent(10, now=5)) == 1
    store.close()
    assert path.with_name("than.db.bad").exists()


def test_write_error_is_logged_once_per_episode(store, caplog):
    good = store._db
    store._db = FailingDb(sqlite_error("database or disk is full", sqlite3.SQLITE_FULL))
    for _ in range(3):
        store.add(Snapshot(ts=1))
    assert store.recent(10, now=5) == []
    assert store.prune(1, now=5) == 0
    assert len(caplog.records) == 1

    store._db = good
    store.add(Snapshot(ts=2))
    assert [s.ts for s in store.recent(10, now=5)] == [2]


def test_corruption_while_running_starts_over(store, path):
    # SQLITE_CORRUPT_INDEX: an extended code whose low byte is still SQLITE_CORRUPT
    break_db(store, sqlite_error("malformed", sqlite3.SQLITE_CORRUPT | (3 << 8)))
    store.add(Snapshot(ts=1))
    store.add(Snapshot(ts=2))
    assert [s.ts for s in store.recent(10, now=5)] == [2]
    assert path.with_name("than.db.bad").exists()


def assert_disabled(store):
    store.add(Snapshot(ts=1))
    assert store.recent(10, now=5) == []
    assert store.prune(1, now=5) == 0
    store.close()


def test_unusable_folder_disables_history(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("")
    assert_disabled(Store(blocker / "than.db"))


def test_locked_corrupt_file_disables_history(path, monkeypatch):
    path.parent.mkdir()
    path.write_bytes(b"khong phai sqlite" * 100)

    def locked(*_):
        raise PermissionError("held by another program")

    monkeypatch.setattr(store_module.os, "replace", locked)
    assert_disabled(Store(path))


def test_close_twice(store):
    store.close()
    assert_disabled(store)


def test_a_file_from_an_older_version_gets_the_new_columns(path):
    path.parent.mkdir(parents=True)
    old = sqlite3.connect(path, isolation_level=None)
    old.executescript(store_module._SCHEMA)
    old.execute("INSERT INTO samples (ts, idle_seconds, fullscreen) VALUES (10, 0, 0)")
    old.close()
    for _ in range(2):  # opening it again changes nothing
        store = Store(path)
        store.add(Snapshot(ts=20, heat=1, screens=2))
        store.close()
    store = Store(path)
    snaps = store.recent(100, now=50)
    store.close()
    assert [(s.ts, s.heat, s.screens) for s in snaps] == [(10, None, None), (20, 1, 2), (20, 1, 2)]


def test_heaviest_apps_add_up_and_are_pruned(store):
    now = 100 * DAY
    for name, age in (("Chrome", 0), ("Chrome", 0), ("Code", 1), ("Old", 40)):
        store.add_heaviest(name, 5, now - age * DAY)
    assert store.heaviest_apps(now - 3 * DAY) == {"Chrome": 10, "Code": 5}
    store.prune(30, now)
    assert "Old" not in store.heaviest_apps(0)
