"""The weekly report."""

from datetime import datetime, timedelta

import pytest

from than.core.week import Week, sum_up, week_number, week_start
from than.ui.week_dialog import NOTHING, WeekDialog, facts

NOW = datetime(2027, 1, 1, 15).timestamp()
HOUR = 3600


def rows(start, seconds, temp=50.0, heat=None, ram=60.0, step=3):
    return [(start + i, temp, heat, ram) for i in range(0, seconds + 1, step)]


def build(samples, crashes=(), apps=None):
    return sum_up(samples, crashes, apps or {}, 83, NOW)


def test_hours_per_day_skip_the_time_it_was_off():
    monday = datetime(2026, 12, 28, 9).timestamp()
    week = build(rows(monday, HOUR) + rows(monday + 5 * HOUR, HOUR) + rows(NOW - HOUR, HOUR))
    assert [round(day.hours, 2) for day in week.days] == [0, 0, 2, 0, 0, 0, 1]
    assert week.days[-1].date == datetime.fromtimestamp(NOW).date()
    assert round(week.hours, 2) == 3


def test_heat_is_counted_in_spells():
    start = NOW - 3 * HOUR
    week = build(
        rows(start, 60, 90.0)
        + rows(start + 120, 60, 88.0)
        + rows(start + 2000, 60)
        + rows(start + 4000, 60, 95)
    )
    assert week.hot_spells == 2  # a two-minute break is still the same spell
    assert (week.gpu_max, week.gpu_max_at) == (95, start + 4000)
    assert week.hot_minutes == pytest.approx(3, abs=0.2)


def test_a_mac_counts_serious_heat():
    assert build(rows(NOW - HOUR, 60, None, 2)).hot_spells == 1
    assert build(rows(NOW - HOUR, 60, None, 1)).hot_spells == 0


def test_crashes_and_the_heaviest_app():
    week = build([], [NOW - 30, NOW - 20 * 24 * HOUR], {"Chrome": 30, "Code": 10})
    assert (week.pc_crashes, week.heaviest_app, week.heaviest_share) == (1, "Chrome", 0.75)


def test_week_number_changes_on_monday():
    monday = datetime(2027, 1, 4, 0, 1)
    assert week_number((monday - timedelta(minutes=2)).timestamp()) == 202653
    assert week_number(monday.timestamp()) == 202701
    assert week_start(NOW) == datetime(2026, 12, 26).timestamp()


def test_the_window_says_only_what_is_known(qtbot):
    known = dict(facts(build(rows(NOW - HOUR, 600, None, None, None))))
    assert known["Too hot"] == "Never" and "Hottest GPU" not in known and "RAM in use" not in known
    dialog = WeekDialog(build(rows(NOW - HOUR, 600, 90.0), [NOW], {"Chrome": 1}))
    qtbot.addWidget(dialog)
    dialog.show()
    assert not dialog.grab().isNull()


def test_an_empty_week(qtbot):
    dialog = WeekDialog(build([]))
    qtbot.addWidget(dialog)
    from PySide6.QtWidgets import QLabel

    assert NOTHING in [label.text() for label in dialog.findChildren(QLabel)]
    assert Week().hours == 0
