"""Care points, snacks, the collection and reminders."""

from dataclasses import replace
from datetime import datetime

import pytest
from PySide6.QtCore import Qt
from PySide6.QtTest import QTest

from than.core.care import (
    COLLECTION,
    FOODS,
    HOUR_S,
    Care,
    WaterClock,
    bedtime_evening,
    name_of,
)
from than.core.config import Config
from than.core.types import Snapshot
from than.ui.collection_dialog import UNKNOWN, CollectionDialog
from than.ui.sprites import SpriteBook

CONFIG = Config()
FINE = Snapshot(ts=0, gpu_temp=50, ram_percent=40, battery_percent=90, plugged=True, disk_free_percent=50)


def run(care, seconds, start=0.0, step=10, **changes):
    """Feed samples and return the points earned and what was fixed."""
    points, fixed = 0, []
    for i in range(0, int(seconds) + 1, step):
        earned, done = care.update(replace(FINE, ts=start + i, **changes), CONFIG)
        points += earned
        fixed += [done] if done else []
    return points, fixed


def test_one_point_for_each_healthy_hour():
    care = Care()
    assert run(care, 2 * HOUR_S) == (2, [])
    assert run(care, HOUR_S, 2 * HOUR_S, idle_seconds=9999.0)[0] == 0
    assert run(care, HOUR_S, 3 * HOUR_S, gpu_temp=90)[0] == 0


@pytest.mark.parametrize(
    ("bad", "trouble"),
    [
        ({"gpu_temp": 90}, "heat"),
        ({"heat": 2, "gpu_temp": None}, "heat"),
        ({"ram_percent": 95}, "ram"),
        ({"disk_free_percent": 4}, "disk"),
        ({"battery_percent": 8, "plugged": False}, "battery"),
    ],
)
def test_fixing_trouble_pays(bad, trouble):
    care = Care()
    run(care, 60, **bad)
    assert run(care, 60, 70) == (3, [trouble])


def test_trouble_pays_once_an_hour_and_not_for_spikes():
    care = Care()
    run(care, 10, ram_percent=95)
    assert run(care, 20, 20)[1] == []
    total = 0
    for n in range(4):
        run(care, 60, 100 + n * 200, ram_percent=95)
        total += len(run(care, 60, 200 + n * 200)[1])
    assert total == 1


def test_trouble_that_ended_while_asleep_pays_nothing():
    care = Care()
    run(care, 60, gpu_temp=90)
    assert run(care, 60, 8 * HOUR_S) == (0, [])


def test_snacks_cost_points():
    care = Care(points=4)
    cheap, dear = FOODS[0], FOODS[-1]
    assert not care.buy(dear) and care.points == 4
    assert care.buy(cheap) and care.points == 4 - cheap.price


def test_round_trip_and_damage(tmp_path):
    path = tmp_path / "care.json"
    assert Care.load(path) == Care()
    care = Care(points=7, healthy_s=120, seen={"yoyo"}, bed_told="2027-01-01")
    care.save(path)
    assert Care.load(path) == care
    for bad in ("{", "[]", '{"points": "x", "healthy_s": 0, "seen": [], "bed_told": ""}', '{"points": 1}'):
        path.write_text(bad)
        assert Care.load(path) == Care()


def test_collection_only_counts_real_tricks():
    care = Care()
    assert care.see("yoyo") and not care.see("yoyo") and not care.see("idle")
    book = SpriteBook()
    for stage in (1, 2, 3):
        assert all(book._resolve(anim, stage) == anim for anim in COLLECTION)
    assert len({name_of(anim) for anim in COLLECTION}) == len(COLLECTION)


def test_water_after_an_hour_of_work():
    clock = WaterClock()
    due = [clock.due(Snapshot(ts=i * 30), 60) for i in range(121)]
    assert due.index(True) == 120
    clock.reset()
    assert not clock.due(Snapshot(ts=3630), 60)


def test_a_break_starts_the_water_clock_again():
    clock = WaterClock()
    for i in range(100):
        clock.due(Snapshot(ts=i * 30), 60)
    clock.due(Snapshot(ts=3000, idle_seconds=301), 60)
    assert not any(clock.due(Snapshot(ts=3000 + i * 30), 60) for i in range(1, 110))
    assert not clock.due(Snapshot(ts=99_999), 60)  # the PC was asleep


@pytest.mark.parametrize(
    ("clock", "bed_at", "evening"),
    [
        ((2027, 1, 1, 23, 29), 1410, None),
        ((2027, 1, 1, 23, 30), 1410, "2027-01-01"),
        ((2027, 1, 2, 1, 0), 1410, "2027-01-01"),
        ((2027, 1, 2, 3, 0), 1410, None),
        ((2027, 1, 2, 0, 45), 30, "2027-01-02"),
    ],
)
def test_bedtime_across_midnight(clock, bed_at, evening):
    assert bedtime_evening(datetime(*clock).timestamp(), bed_at) == evening


def test_collection_window_hides_what_is_new(qtbot):
    dialog = CollectionDialog({"yoyo"}, SpriteBook(), 1)
    qtbot.addWidget(dialog)
    dialog.show()
    assert dialog.tiles["drums"].toolTip() == UNKNOWN and not dialog.tiles["drums"].isEnabled()
    with qtbot.waitSignal(dialog.play_requested) as sent:
        QTest.mouseClick(dialog.tiles["yoyo"], Qt.MouseButton.LeftButton)
    assert sent.args == ["yoyo"]
