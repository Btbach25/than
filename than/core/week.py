"""The last seven days in numbers. Plain arithmetic, no Qt or files here."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta

DAYS = 7
MAX_STEP_S = 60.0  # a longer gap between samples means the PC or Than was off
SPELL_GAP_S = 300.0  # getting hot again within five minutes is still the same spell
HEAT_SERIOUS = 2

# ts, gpu_temp, heat, ram_percent
Row = tuple[float, float | None, int | None, float | None]


@dataclass(slots=True)
class Day:
    date: date
    hours: float = 0.0
    gpu_max: float | None = None
    hot_spells: int = 0


@dataclass(slots=True)
class Week:
    days: list[Day] = field(default_factory=list)  # oldest first, always seven
    gpu_max: float | None = None
    gpu_max_at: float | None = None
    hot_spells: int = 0
    hot_minutes: float = 0.0
    ram_average: float | None = None
    pc_crashes: int = 0
    heaviest_app: str | None = None
    heaviest_share: float = 0.0  # how much of the checked time it used the most RAM, 0-1

    @property
    def hours(self) -> float:
        return sum(day.hours for day in self.days)


def week_start(now: float) -> float:
    """Midnight six days ago, so today is the seventh day."""
    today = datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0)
    return (today - timedelta(days=DAYS - 1)).timestamp()


def sum_up(
    rows: Iterable[Row], crashes: Iterable[float], apps: dict[str, float], hot_from: float, now: float
) -> Week:
    """`rows` must be in time order. `apps` holds the minutes each app was the heaviest."""
    first = datetime.fromtimestamp(week_start(now)).date()
    week = Week([Day(first + timedelta(days=n)) for n in range(DAYS)])
    by_date = {day.date: day for day in week.days}
    ram_sum = ram_count = 0.0
    last_ts = last_hot = float("-inf")
    for ts, temp, heat, ram in rows:
        day = by_date.get(datetime.fromtimestamp(ts).date())
        if day is None:
            continue
        step = ts - last_ts if 0 < ts - last_ts <= MAX_STEP_S else 0.0
        last_ts = ts
        day.hours += step / 3600
        if ram is not None:
            ram_sum, ram_count = ram_sum + ram, ram_count + 1
        if temp is not None:
            day.gpu_max = max(temp, day.gpu_max or temp)
            if week.gpu_max is None or temp > week.gpu_max:
                week.gpu_max, week.gpu_max_at = temp, ts
        if (temp is not None and temp >= hot_from) or (heat is not None and heat >= HEAT_SERIOUS):
            if ts - last_hot > SPELL_GAP_S:
                day.hot_spells += 1
                week.hot_spells += 1
            last_hot = ts
            week.hot_minutes += step / 60
    week.ram_average = ram_sum / ram_count if ram_count else None
    week.pc_crashes = sum(ts >= week_start(now) for ts in crashes)
    if total := sum(apps.values()):
        week.heaviest_app = max(apps, key=lambda name: apps[name])
        week.heaviest_share = apps[week.heaviest_app] / total
    return week


def week_number(now: float) -> int:
    """One number per calendar week, such as 202701."""
    year, week, _ = datetime.fromtimestamp(now).isocalendar()
    return year * 100 + week
