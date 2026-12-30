"""Decides Than's mood. The full rules are in docs/ARCHITECTURE.md."""

from __future__ import annotations

import random
from collections.abc import Callable
from dataclasses import dataclass

from than.core.config import Config
from than.core.lines import pick_line
from than.core.types import CrashInfo, Decision, Mood, Snapshot

GAP_RESET_S = 60.0  # samples further apart than this mean the PC just woke up
COOLED_S = 5.0
NETWORK_HOLD_S = 10.0
BUSY_HOLD_S = 5.0

TEMP_MARGIN = 5
RAM_MARGIN = 5
DISK_MARGIN = 2
BATTERY_MARGIN = 2
CPU_MARGIN = 10

# News worth telling once: shown briefly, then back to normal even if it's still true.
BRIEF_S = 8.0
BRIEF_MOODS = frozenset({Mood.RAM_FULL, Mood.DISK_FULL, Mood.NO_NETWORK, Mood.WARM, Mood.CHARGING, Mood.BUSY})
REMIND_MOODS = BRIEF_MOODS - {Mood.CHARGING, Mood.BUSY}  # if these drag on, remind now and then

URGENT_MOODS = frozenset({Mood.HOT, Mood.LOW_BATTERY})

# idle animation -> weight: small gestures are common, tricks with props are rarer
IDLE_WEIGHTS: dict[str, int] = {
    "lookaround": 10,
    "stretch": 8,
    "scratch": 8,
    "swinglegs": 8,
    "nodoff": 6,
    "tailchase": 5,
    "sneeze": 5,
    "butterfly": 5,
    "dance": 5,
    "bubblegum": 3,
    "headphones": 3,
    "ball": 3,
    "lift": 3,
    "read": 3,
    "typing": 3,
    "marshmallow": 3,
    "coffee": 3,
    "gardening": 3,
    "jumprope": 3,
    "hulahoop": 3,
    "yoyo": 3,
    "guitar": 3,
    "painting": 3,
    "fishing": 3,
    "umbrella": 3,
    "kite": 3,
    "paperplane": 3,
    "icecream": 3,
    "juggling": 3,
    "drums": 3,
    "cooking": 3,
    "sweeping": 3,
    "stargazing": 3,
    "cupcake": 3,
    "noodles": 3,
    "balloon": 3,
    "snowman": 3,
    "punchingbag": 3,
    "soapbubbles": 3,
    "basketball": 3,
    "skateboard": 3,
    "sandcastle": 3,
}
HEAT_FAIR, HEAT_SERIOUS = 1, 2  # macOS heat levels
MOVING_TRICKS = frozenset({"skateboard"})  # these carry Than across the screen


class Latch:
    """A debounced switch: on after the enter condition holds long enough, off when stay fails."""

    def __init__(self) -> None:
        self.active = False
        self._since: float | None = None  # when the enter condition last became true

    def update(self, now: float, *, enter: bool, stay: bool, hold: float) -> bool:
        if self.active:
            self.active = stay
        elif not enter:
            self._since = None
        else:
            if self._since is None:
                self._since = now
            self.active = now - self._since >= hold
        if self.active:
            self._since = None
        return self.active

    def restart_hold(self) -> None:
        """Restart the countdown. A switch that is on stays on."""
        self._since = None


Condition = Callable[[Snapshot, Config], bool]


@dataclass(frozen=True, slots=True)
class Rule:
    """When to enter, when to stay, and how many seconds to hold before entering."""

    enter: Condition
    stay: Condition
    hold: Callable[[Config], float] = lambda _: 0.0


def _at_least(value: float | None, limit: float) -> bool:
    return value is not None and value >= limit


def _below(value: float | None, limit: float) -> bool:
    return value is not None and value < limit


def _on_battery_up_to(snap: Snapshot, limit: float) -> bool:
    return snap.plugged is False and snap.battery_percent is not None and snap.battery_percent <= limit


def _offline(snap: Snapshot, _: Config) -> bool:
    return snap.net_ok is False


def _charging(snap: Snapshot, _: Config) -> bool:
    return snap.plugged is True and _below(snap.battery_percent, 100)


def _user_away(snap: Snapshot, config: Config) -> bool:
    return snap.idle_seconds >= config.idle_sleep_s


# Every condition is false when its field is None, so that rule switches itself off.
RULES: dict[Mood, Rule] = {
    Mood.HOT: Rule(
        enter=lambda s, c: _at_least(s.gpu_temp, c.gpu_hot) or _at_least(s.heat, HEAT_SERIOUS),
        stay=lambda s, c: _at_least(s.gpu_temp, c.gpu_hot - TEMP_MARGIN) or _at_least(s.heat, HEAT_SERIOUS),
        hold=lambda c: c.hot_hold_s,
    ),
    Mood.LOW_BATTERY: Rule(
        enter=lambda s, c: _on_battery_up_to(s, c.battery_low),
        stay=lambda s, c: _on_battery_up_to(s, c.battery_low + BATTERY_MARGIN),
    ),
    Mood.RAM_FULL: Rule(
        enter=lambda s, c: _at_least(s.ram_percent, c.ram_full),
        stay=lambda s, c: _at_least(s.ram_percent, c.ram_full - RAM_MARGIN),
    ),
    Mood.DISK_FULL: Rule(
        enter=lambda s, c: _below(s.disk_free_percent, c.disk_low),
        stay=lambda s, c: _below(s.disk_free_percent, c.disk_low + DISK_MARGIN),
    ),
    Mood.NO_NETWORK: Rule(enter=_offline, stay=_offline, hold=lambda _: NETWORK_HOLD_S),
    Mood.WARM: Rule(
        enter=lambda s, c: _at_least(s.gpu_temp, c.gpu_warm) or _at_least(s.heat, HEAT_FAIR),
        stay=lambda s, c: _at_least(s.gpu_temp, c.gpu_warm - TEMP_MARGIN) or _at_least(s.heat, HEAT_FAIR),
        hold=lambda c: c.warm_hold_s,
    ),
    Mood.CHARGING: Rule(enter=_charging, stay=_charging),
    Mood.BUSY: Rule(
        enter=lambda s, c: _at_least(s.cpu_percent, c.cpu_busy),
        stay=lambda s, c: _at_least(s.cpu_percent, c.cpu_busy - CPU_MARGIN),
        hold=lambda _: BUSY_HOLD_S,
    ),
    Mood.SLEEPING: Rule(enter=_user_away, stay=_user_away),
}


class Brain:
    """Takes each sample and returns the mood, the animation and the line to say."""

    def __init__(self, config: Config, rng: random.Random | None = None) -> None:
        self._config = config
        self._rng = rng if rng is not None else random.Random()
        self._latches = {mood: Latch() for mood in RULES}
        self._crash: CrashInfo | None = None
        self._last_ts: float | None = None
        self._now = 0.0  # our own clock, forward only: it stands still if the system time jumps back
        self._cooled_at: float | None = None
        self._mood: Mood | None = None
        self._said_at: dict[Mood, float] = {}
        self._shown_at: dict[Mood, float] = {}  # when it was first shown; cleared once it's over
        self._last_idle: str | None = None

    def update(self, snap: Snapshot) -> Decision:
        first = self._last_ts is None
        after_gap = self._advance_clock(snap.ts)
        self._update_latches(snap, after_gap)
        if first and self._latches[Mood.CHARGING].active:
            self._shown_at[Mood.CHARGING] = -BRIEF_S  # already plugged in at startup is not news
        mood = self._choose_mood(snap)
        changed = mood is not self._mood
        self._mood = mood
        return Decision(
            mood=mood,
            anim=mood.value,
            say=self._line_for(mood) if changed else None,
            urgent=mood in URGENT_MOODS,
        )

    def set_config(self, config: Config) -> None:
        """New thresholds apply from the next sample. Countdowns and the current mood are kept."""
        self._config = config

    def report_crash(self, info: CrashInfo) -> None:
        self._crash = info

    def ack_crash(self) -> None:
        self._crash = None

    def next_idle(self) -> str:
        """The name of an idle animation, never the same one twice in a row."""
        skip = {self._last_idle} if self._config.walk else {self._last_idle, *MOVING_TRICKS}
        names = [name for name in IDLE_WEIGHTS if name not in skip]
        weights = [IDLE_WEIGHTS[name] for name in names]
        self._last_idle = self._rng.choices(names, weights)[0]
        return self._last_idle

    def _advance_clock(self, ts: float) -> bool:
        """Add the elapsed time to our own clock. True if a long gap just passed."""
        elapsed = 0.0 if self._last_ts is None else max(0.0, ts - self._last_ts)
        self._last_ts = ts
        self._now += elapsed
        return elapsed > GAP_RESET_S

    def _update_latches(self, snap: Snapshot, after_gap: bool) -> None:
        was_hot = self._latches[Mood.HOT].active
        for mood, rule in RULES.items():
            latch = self._latches[mood]
            if after_gap:
                latch.restart_hold()
            latch.update(
                self._now,
                enter=rule.enter(snap, self._config),
                stay=rule.stay(snap, self._config),
                hold=rule.hold(self._config),
            )
        # After losing the sensor or waking up we can't be sure the PC "just cooled down".
        just_cooled = was_hot and not self._latches[Mood.HOT].active
        knows_heat = snap.gpu_temp is not None or snap.heat is not None
        if just_cooled and knows_heat and not after_gap:
            self._cooled_at = self._now

    def _choose_mood(self, snap: Snapshot) -> Mood:
        active = {mood for mood, latch in self._latches.items() if latch.active}
        if self._crash is not None:
            active.add(Mood.CRASHED)
        if self._cooled_at is not None and self._now - self._cooled_at < COOLED_S:
            active.add(Mood.COOLED)
            # Right after HOT it is nearly always still WARM, so without this COOLED would never show.
            active.discard(Mood.WARM)

        quiet = self._quiet_mood(snap)
        if quiet is not None:
            active = (active & URGENT_MOODS) | {quiet}
        self._shown_at = {mood: at for mood, at in self._shown_at.items() if self._latches[mood].active}
        mood = next((mood for mood in Mood if mood in active and self._may_show(mood)), Mood.IDLE)
        if mood in BRIEF_MOODS:
            self._shown_at.setdefault(mood, self._now)
        return mood

    def _may_show(self, mood: Mood) -> bool:
        """Brief news gives way once shown long enough. If something else covered it, it keeps its turn."""
        shown_at = self._shown_at.get(mood)
        if mood not in BRIEF_MOODS or shown_at is None:
            return True
        elapsed = self._now - shown_at
        if mood in REMIND_MOODS and elapsed >= max(self._config.say_cooldown_s, BRIEF_S):
            del self._shown_at[mood]
            return True
        return elapsed < BRIEF_S

    def _quiet_mood(self, snap: Snapshot) -> Mood | None:
        """The mood that only urgent news may interrupt, if there is one."""
        if snap.fullscreen:
            return Mood.GAMING
        return Mood.MUTED if self._config.muted else None

    def _line_for(self, mood: Mood) -> str | None:
        """The line for a change to `mood`, or None if we talked about it recently."""
        said_at = self._said_at.get(mood)
        if said_at is not None and self._now - said_at < self._config.say_cooldown_s:
            return None
        app_crash = self._crash is not None and not self._crash.unexpected_shutdown
        line = pick_line(mood, self._rng, app_crash=app_crash)
        if line is not None:
            self._said_at[mood] = self._now
        return line
