"""Looking after the PC and after yourself: care points, snacks, things seen, and reminders."""

from __future__ import annotations

import json
import logging
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from than.core.brain import IDLE_WEIGHTS
from than.core.config import Config
from than.core.growth import MAX_STEP_S, write_json
from than.core.types import Snapshot

log = logging.getLogger(__name__)

HOUR_S = 3600.0
FIX_POINTS = 3
FIX_AGAIN_S = HOUR_S  # the same trouble pays once an hour, so it can't be farmed
TROUBLE_MIN_S = 30.0  # shorter spikes end by themselves
GROWTH_PER_POINT_S = 600.0  # a snack also helps Than grow
MAX_POINTS = 9999
BREAK_S = 300.0  # five minutes away from the PC counts as a break
BED_WINDOW_MIN = 180  # don't send anyone to bed in the morning


@dataclass(frozen=True, slots=True)
class Food:
    anim: str
    name: str
    price: int


FOODS = (
    Food("treat", "Treat", 1),
    Food("marshmallow", "Marshmallow", 3),
    Food("icecream", "Ice cream", 5),
    Food("cupcake", "Cupcake", 5),
    Food("noodles", "Noodles", 8),
)
# Everything Than can be seen doing for fun, in the order of the collection window.
COLLECTION = (*IDLE_WEIGHTS, "catch_chicken", "catch_rabbit", "catch_crab", "treat", "water", "bedtime")
NAMES = {
    "lookaround": "Looking around",
    "swinglegs": "Swinging legs",
    "nodoff": "Nodding off",
    "tailchase": "Chasing its tail",
    "bubblegum": "Bubble gum",
    "ball": "Playing ball",
    "lift": "Lifting weights",
    "read": "Reading",
    "jumprope": "Jumping rope",
    "hulahoop": "Hula hoop",
    "paperplane": "Paper plane",
    "icecream": "Ice cream",
    "punchingbag": "Punching bag",
    "soapbubbles": "Soap bubbles",
    "sandcastle": "Sandcastle",
    "catch_chicken": "Caught a chicken",
    "catch_rabbit": "Caught a rabbit",
    "catch_crab": "Caught a crab",
    "water": "Water break",
}


def name_of(anim: str) -> str:
    return NAMES.get(anim, anim.capitalize())


def troubles(snap: Snapshot, config: Config, *, relaxed: bool = False) -> set[str]:
    """What is wrong with the PC now. `relaxed` also counts what is only just better."""
    slack = 5 if relaxed else 0
    found = set()
    if (snap.gpu_temp or 0) >= config.gpu_hot - slack or (snap.heat or 0) >= 2:
        found.add("heat")
    if (snap.ram_percent or 0) >= config.ram_full - slack:
        found.add("ram")
    if snap.disk_free_percent is not None and snap.disk_free_percent < config.disk_low + slack / 2:
        found.add("disk")
    low = snap.battery_percent is not None and snap.battery_percent <= config.battery_low
    if low and snap.plugged is False:
        found.add("battery")
    return found


@dataclass(slots=True)
class Care:
    """Points, and what the user has seen so far. Nothing is ever taken away except for snacks."""

    points: int = 0
    healthy_s: float = 0.0  # towards the next point
    seen: set[str] = field(default_factory=set)
    bed_told: str = ""  # the evening Than last mentioned bedtime
    _last_ts: float | None = None
    _trouble_since: dict[str, float] = field(default_factory=dict)
    _paid_at: dict[str, float] = field(default_factory=dict)

    def update(self, snap: Snapshot, config: Config) -> tuple[int, str | None]:
        """Points earned by this sample, and the trouble that was just fixed, if any."""
        elapsed = 0.0 if self._last_ts is None else snap.ts - self._last_ts
        self._last_ts = snap.ts
        if not 0 < elapsed <= MAX_STEP_S:  # the PC was asleep: nobody fixed anything
            self._trouble_since.clear()
            elapsed = 0.0
        before = self.points
        now, still = troubles(snap, config), troubles(snap, config, relaxed=True)
        if not now and snap.idle_seconds < config.idle_sleep_s:
            self.healthy_s += elapsed
        if self.healthy_s >= HOUR_S:
            self.healthy_s -= HOUR_S
            self._earn(1)
        fixed = None
        for trouble in list(self._trouble_since):
            if trouble in still:
                continue
            lasted = snap.ts - self._trouble_since.pop(trouble)
            if lasted >= TROUBLE_MIN_S and snap.ts - self._paid_at.get(trouble, -math.inf) >= FIX_AGAIN_S:
                self._paid_at[trouble] = snap.ts
                self._earn(FIX_POINTS)
                fixed = trouble
        for trouble in now:
            self._trouble_since.setdefault(trouble, snap.ts)
        return self.points - before, fixed

    def _earn(self, points: int) -> None:
        self.points = min(MAX_POINTS, self.points + points)

    def buy(self, food: Food) -> bool:
        if self.points < food.price:
            return False
        self.points -= food.price
        return True

    def see(self, anim: str) -> bool:
        """True if this is something new for the collection."""
        if anim not in COLLECTION or anim in self.seen:
            return False
        self.seen.add(anim)
        return True

    @classmethod
    def load(cls, path: Path) -> Care:
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            healthy = float(raw["healthy_s"])
            return cls(
                points=max(0, min(MAX_POINTS, int(raw["points"]))),
                healthy_s=healthy if 0 <= healthy < HOUR_S else 0.0,
                seen={anim for anim in raw["seen"] if anim in COLLECTION},
                bed_told=str(raw["bed_told"]),
            )
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
            log.warning("Could not read care points, starting over: %s", exc)
            return cls()

    def save(self, path: Path) -> None:
        data = {"points": self.points, "healthy_s": round(self.healthy_s), "bed_told": self.bed_told}
        write_json(path, data | {"seen": sorted(self.seen)})


class WaterClock:
    """Counts time at the PC. A break starts the count again, because the user got up."""

    def __init__(self) -> None:
        self._worked_s = 0.0
        self._last_ts: float | None = None

    def due(self, snap: Snapshot, every_min: int) -> bool:
        elapsed = 0.0 if self._last_ts is None else snap.ts - self._last_ts
        self._last_ts = snap.ts
        if snap.idle_seconds >= BREAK_S or not 0 <= elapsed <= MAX_STEP_S:
            self._worked_s = 0.0
        else:
            self._worked_s += elapsed
        return self._worked_s >= every_min * 60

    def reset(self) -> None:
        self._worked_s = 0.0


def bedtime_evening(now: float, bed_at: int) -> str | None:
    """Which evening's bedtime it is, or None if it isn't. Works across midnight."""
    local = datetime.fromtimestamp(now)
    late = (local.hour * 60 + local.minute - bed_at) % 1440
    return (local - timedelta(minutes=late)).date().isoformat() if late < BED_WINDOW_MIN else None
