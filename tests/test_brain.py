"""Tests the mood rules with a fake clock. Each group matches a rule in docs/ARCHITECTURE.md."""

from __future__ import annotations

import random
from collections import Counter
from dataclasses import replace
from typing import Any

import pytest

from than.core import brain as brain_module
from than.core.brain import BRIEF_MOODS, BRIEF_S, IDLE_WEIGHTS, MOVING_TRICKS, Brain, Latch
from than.core.config import Config
from than.core.lines import APP_CRASH_LINES, LINES
from than.core.types import CrashInfo, Decision, Mood, Snapshot

START = 1_800_000_000.0
CRASH = CrashInfo(last_seen=START - 100, unexpected_shutdown=True)

# A healthy PC with every sensor and no rule active.
HEALTHY: dict[str, Any] = {
    "cpu_percent": 5.0,
    "gpu_temp": 45.0,
    "ram_percent": 40.0,
    "battery_percent": 100.0,
    "plugged": True,
    "disk_free_percent": 50.0,
    "net_ok": True,
}

# Samples that trigger each mood, when no hold time applies.
TRIGGERS: dict[Mood, dict[str, Any]] = {
    Mood.HOT: {"gpu_temp": 90.0},
    Mood.LOW_BATTERY: {"battery_percent": 10.0, "plugged": False},
    Mood.RAM_FULL: {"ram_percent": 95.0},
    Mood.DISK_FULL: {"disk_free_percent": 3.0},
    Mood.NO_NETWORK: {"net_ok": False},
    Mood.WARM: {"gpu_temp": 75.0},
    Mood.CHARGING: {"battery_percent": 60.0, "plugged": True},
    Mood.BUSY: {"cpu_percent": 95.0},
    Mood.SLEEPING: {"idle_seconds": 900.0},
}
LONG_ENOUGH = 30  # seconds, enough for every default countdown


def make_snap(ts: float = START, **changes: Any) -> Snapshot:
    """A sample from a healthy PC with only the given fields changed."""
    return Snapshot(ts=ts, **{**HEALTHY, **changes})


class Sim:
    """A Brain with a fake clock."""

    def __init__(self, **config: Any) -> None:
        self.config = Config(**config)
        self.brain = Brain(self.config, random.Random(0))
        self.now = START

    def at(self, second: float, **changes: Any) -> Decision:
        """Sample `second` seconds after the start."""
        self.now = START + second
        return self.brain.update(make_snap(self.now, **changes))

    def after(self, seconds: float, **changes: Any) -> Decision:
        """Sample `seconds` after the previous one."""
        return self.at(self.now - START + seconds, **changes)

    def hold(self, seconds: float, **changes: Any) -> Decision:
        """Keep one condition for `seconds`, starting from a healthy PC."""
        if self.now == START:
            self.at(0)
        self.after(1, **changes)
        return self.after(seconds, **changes)

    def set(self, **changes: Any) -> None:
        self.config = replace(self.config, **changes)
        self.brain.set_config(self.config)


@pytest.fixture
def lasting_news(monkeypatch: pytest.MonkeyPatch) -> None:
    """Switch off the "show it briefly" rule, for tests about when each rule is on."""
    monkeypatch.setattr(brain_module, "BRIEF_S", float("inf"))


# --- Latch -----------------------------------------------------------------


def test_latch_waits_for_hold_then_needs_stay() -> None:
    latch = Latch()
    assert not latch.update(0, enter=True, stay=True, hold=10)
    assert not latch.update(9.9, enter=True, stay=True, hold=10)
    assert latch.update(10, enter=True, stay=True, hold=10)
    assert latch.update(11, enter=False, stay=True, hold=10)
    assert not latch.update(12, enter=False, stay=False, hold=10)


def test_latch_must_hold_again_after_leaving() -> None:
    latch = Latch()
    latch.update(0, enter=True, stay=True, hold=0)
    latch.update(1, enter=False, stay=False, hold=5)
    assert not latch.update(2, enter=True, stay=True, hold=5)
    assert latch.update(7, enter=True, stay=True, hold=5)


def test_latch_restart_hold_keeps_active_state() -> None:
    latch = Latch()
    latch.update(0, enter=True, stay=True, hold=0)
    latch.restart_hold()
    assert latch.active


# --- each mood ---


def test_healthy_machine_is_idle_and_silent() -> None:
    assert Sim().at(0) == Decision(mood=Mood.IDLE, anim="idle", say=None, urgent=False)


@pytest.mark.parametrize("mood", list(TRIGGERS))
@pytest.mark.usefixtures("lasting_news")
def test_each_trigger_gives_its_mood_and_animation(mood: Mood) -> None:
    decision = Sim().hold(LONG_ENOUGH, **TRIGGERS[mood])
    assert decision.mood is mood
    assert decision.anim == mood.value
    assert decision.urgent is (mood in {Mood.HOT, Mood.LOW_BATTERY})


@pytest.mark.parametrize(
    ("mood", "field", "at_limit", "outside"),
    [
        (Mood.HOT, "gpu_temp", 83, 82.9),
        (Mood.WARM, "gpu_temp", 72, 71.9),
        (Mood.RAM_FULL, "ram_percent", 88, 87.9),
        (Mood.DISK_FULL, "disk_free_percent", 9.9, 10),
        (Mood.BUSY, "cpu_percent", 70, 69.9),
        (Mood.SLEEPING, "idle_seconds", 300, 299.9),
    ],
)
@pytest.mark.usefixtures("lasting_news")
def test_enter_threshold(mood: Mood, field: str, at_limit: float, outside: float) -> None:
    assert Sim().hold(LONG_ENOUGH, **{field: at_limit}).mood is mood
    assert Sim().hold(LONG_ENOUGH, **{field: outside}).mood is not mood


@pytest.mark.parametrize(
    ("mood", "field", "still_in", "out"),
    [
        (Mood.HOT, "gpu_temp", 78, 77.9),
        (Mood.WARM, "gpu_temp", 67, 66.9),
        (Mood.RAM_FULL, "ram_percent", 83, 82.9),
        (Mood.DISK_FULL, "disk_free_percent", 11.9, 12),
        (Mood.BUSY, "cpu_percent", 60, 59.9),
        (Mood.SLEEPING, "idle_seconds", 300, 0),
    ],
)
@pytest.mark.usefixtures("lasting_news")
def test_exit_threshold(mood: Mood, field: str, still_in: float, out: float) -> None:
    sim = Sim()
    sim.hold(LONG_ENOUGH, **TRIGGERS[mood])
    assert sim.after(3, **{field: still_in}).mood is mood
    assert sim.after(3, **{field: out}).mood is not mood


@pytest.mark.parametrize(
    ("mood", "seconds"), [(Mood.HOT, 30), (Mood.WARM, 10), (Mood.NO_NETWORK, 10), (Mood.BUSY, 5)]
)
def test_hold_time_boundary(mood: Mood, seconds: float) -> None:
    sim = Sim()
    trigger = TRIGGERS[mood]
    assert sim.at(0, **trigger).mood is not mood
    assert sim.at(seconds - 0.5, **trigger).mood is not mood
    assert sim.at(seconds, **trigger).mood is mood


@pytest.mark.parametrize("mood", [Mood.HOT, Mood.WARM, Mood.NO_NETWORK, Mood.BUSY])
def test_a_dip_restarts_the_hold(mood: Mood) -> None:
    sim = Sim()
    trigger = TRIGGERS[mood]
    hold = {Mood.HOT: 30, Mood.WARM: 10, Mood.NO_NETWORK: 10, Mood.BUSY: 5}[mood]
    sim.at(0, **trigger)
    sim.at(hold - 1)
    sim.at(hold, **trigger)
    assert sim.at(2 * hold - 1, **trigger).mood is not mood
    assert sim.at(2 * hold, **trigger).mood is mood


@pytest.mark.parametrize("mood", [Mood.LOW_BATTERY, Mood.RAM_FULL, Mood.DISK_FULL, Mood.SLEEPING])
def test_moods_without_hold_are_immediate(mood: Mood) -> None:
    assert Sim().at(0, **TRIGGERS[mood]).mood is mood


def test_network_recovers_at_once() -> None:
    sim = Sim()
    sim.hold(10, net_ok=False)
    assert sim.after(3).mood is Mood.IDLE


@pytest.mark.parametrize(
    ("percent", "plugged", "expected"),
    [
        (15, False, Mood.LOW_BATTERY),
        (15.1, False, Mood.IDLE),
        (15, True, Mood.CHARGING),
        (99.9, True, Mood.CHARGING),
        (100, True, Mood.IDLE),
        (60, False, Mood.IDLE),
    ],
)
def test_battery_and_charging(percent: float, plugged: bool, expected: Mood) -> None:
    sim = Sim()
    sim.at(0)
    assert sim.at(3, battery_percent=percent, plugged=plugged).mood is expected


def test_low_battery_exit() -> None:
    sim = Sim()
    sim.at(0, battery_percent=15, plugged=False)
    assert sim.at(3, battery_percent=17, plugged=False).mood is Mood.LOW_BATTERY
    assert sim.at(6, battery_percent=17.1, plugged=False).mood is Mood.IDLE


def test_plugging_in_ends_low_battery() -> None:
    sim = Sim()
    sim.at(0, battery_percent=10, plugged=False)
    assert sim.at(3, battery_percent=10, plugged=True).mood is Mood.CHARGING


# --- None values ---


def test_snapshot_without_any_sensor_is_idle() -> None:
    brain = Brain(Config())
    assert [brain.update(Snapshot(ts=START + i)).mood for i in range(0, 60, 3)] == [Mood.IDLE] * 20


@pytest.mark.parametrize(
    ("mood", "field"),
    [
        (Mood.HOT, "gpu_temp"),
        (Mood.WARM, "gpu_temp"),
        (Mood.LOW_BATTERY, "battery_percent"),
        (Mood.LOW_BATTERY, "plugged"),
        (Mood.CHARGING, "battery_percent"),
        (Mood.CHARGING, "plugged"),
        (Mood.RAM_FULL, "ram_percent"),
        (Mood.DISK_FULL, "disk_free_percent"),
        (Mood.NO_NETWORK, "net_ok"),
        (Mood.BUSY, "cpu_percent"),
    ],
)
@pytest.mark.usefixtures("lasting_news")
def test_losing_a_sensor_turns_its_rule_off(mood: Mood, field: str) -> None:
    sim = Sim()
    assert sim.hold(LONG_ENOUGH, **TRIGGERS[mood]).mood is mood
    assert sim.after(3, **{**TRIGGERS[mood], field: None}).mood is Mood.IDLE


# --- priority ---


@pytest.mark.usefixtures("lasting_news")
def test_priority_follows_declaration_order() -> None:
    """Turn everything on, then remove from the top: the next mood must show each time."""
    # WARM shares a sensor with HOT, and CHARGING excludes LOW_BATTERY: both have their own tests.
    order = [
        Mood.HOT,
        Mood.LOW_BATTERY,
        Mood.RAM_FULL,
        Mood.DISK_FULL,
        Mood.NO_NETWORK,
        Mood.BUSY,
        Mood.SLEEPING,
    ]
    for index, expected in enumerate(order):
        fields = {k: v for mood in order[index:] for k, v in TRIGGERS[mood].items()}
        assert Sim().hold(LONG_ENOUGH, **fields).mood is expected


@pytest.mark.parametrize(
    ("higher", "lower"),
    [
        (Mood.NO_NETWORK, Mood.WARM),
        (Mood.WARM, Mood.CHARGING),
        (Mood.CHARGING, Mood.BUSY),
        (Mood.CHARGING, Mood.SLEEPING),
    ],
)
@pytest.mark.usefixtures("lasting_news")
def test_priority_pairs(higher: Mood, lower: Mood) -> None:
    assert Sim().hold(LONG_ENOUGH, **TRIGGERS[higher], **TRIGGERS[lower]).mood is higher


# --- brief news ---


@pytest.mark.parametrize("mood", sorted(BRIEF_MOODS))
def test_news_is_shown_briefly_then_back_to_normal(mood: Mood) -> None:
    sim = Sim()
    sim.at(0)
    seen = [sim.after(1, **TRIGGERS[mood]).mood for _ in range(60)]
    assert seen.count(mood) == BRIEF_S
    assert seen[-1] is Mood.IDLE


def test_already_plugged_in_at_startup_is_not_news() -> None:
    sim = Sim()
    assert all(sim.at(n * 3, battery_percent=60, plugged=True).mood is Mood.IDLE for n in range(20))


def test_plugging_in_again_is_news_again() -> None:
    sim = Sim()
    sim.hold(60, battery_percent=60, plugged=True)
    sim.after(3, battery_percent=60, plugged=False)
    assert sim.after(3, battery_percent=60, plugged=True).mood is Mood.CHARGING


def test_lasting_problems_are_repeated_after_the_cooldown() -> None:
    sim = Sim()
    seen = [sim.at(n, ram_percent=95).mood for n in range(1300)]
    assert [n for n in range(1, 1300) if seen[n] is Mood.RAM_FULL and seen[n - 1] is Mood.IDLE] == [600, 1200]


def test_charging_is_never_repeated() -> None:
    sim = Sim()
    sim.at(0)
    seen = [sim.after(3, battery_percent=60, plugged=True).mood for _ in range(1000)]
    assert seen.count(Mood.CHARGING) == 3


# --- COOLED ----------------------------------------------------------------


def test_cooled_lasts_five_seconds() -> None:
    sim = Sim()
    sim.at(0, gpu_temp=90)
    sim.at(30, gpu_temp=90)
    assert sim.at(33, gpu_temp=50).mood is Mood.COOLED
    assert sim.at(37.5, gpu_temp=50).mood is Mood.COOLED
    assert sim.at(38, gpu_temp=50).mood is Mood.IDLE


def test_cooled_goes_before_warm() -> None:
    sim = Sim()
    sim.hold(30, gpu_temp=90)
    assert sim.after(3, gpu_temp=75).mood is Mood.COOLED
    assert sim.after(5, gpu_temp=75).mood is Mood.WARM


def test_cooled_yields_to_more_important_moods() -> None:
    sim = Sim()
    sim.hold(30, gpu_temp=90)
    assert sim.after(3, ram_percent=95).mood is Mood.RAM_FULL


def test_cooled_never_follows_warm() -> None:
    sim = Sim()
    sim.hold(10, gpu_temp=75)
    assert sim.after(3).mood is Mood.IDLE


def test_no_cooled_when_waking_from_sleep() -> None:
    sim = Sim()
    sim.hold(30, gpu_temp=90)
    assert sim.after(3600).mood is Mood.IDLE


def test_hot_interrupts_cooled() -> None:
    sim = Sim(hot_hold_s=0)
    sim.at(0, gpu_temp=90)
    assert sim.at(3).mood is Mood.COOLED
    assert sim.at(4, gpu_temp=90).mood is Mood.HOT


# --- games, mute, crashes ---


@pytest.mark.parametrize("quiet", [Mood.GAMING, Mood.MUTED])
@pytest.mark.parametrize("mood", list(TRIGGERS))
def test_only_urgent_moods_interrupt_quiet(quiet: Mood, mood: Mood) -> None:
    sim = Sim(muted=quiet is Mood.MUTED)
    fullscreen = quiet is Mood.GAMING
    decision = sim.hold(LONG_ENOUGH, fullscreen=fullscreen, **TRIGGERS[mood])
    if mood in {Mood.HOT, Mood.LOW_BATTERY}:
        assert (decision.mood, decision.urgent) == (mood, True)
    else:
        assert decision == Decision(mood=quiet, anim=quiet.value)


@pytest.mark.parametrize("mood", [Mood.HOT, Mood.LOW_BATTERY])
def test_urgent_moods_still_speak_while_quiet(mood: Mood) -> None:
    sim = Sim(muted=True, hot_hold_s=0)
    assert sim.at(0, fullscreen=True, **TRIGGERS[mood]).say in LINES[mood]


def test_gaming_wins_over_muted() -> None:
    assert Sim(muted=True).at(0, fullscreen=True).mood is Mood.GAMING


@pytest.mark.parametrize("quiet", [Mood.GAMING, Mood.MUTED])
def test_cooled_is_hidden_while_quiet(quiet: Mood) -> None:
    sim = Sim(muted=quiet is Mood.MUTED)
    fullscreen = quiet is Mood.GAMING
    sim.hold(30, gpu_temp=90, fullscreen=fullscreen)
    assert sim.after(3, fullscreen=fullscreen).mood is quiet


def test_rules_keep_counting_during_a_game() -> None:
    sim = Sim()
    sim.hold(10, net_ok=False, fullscreen=True)
    decision = sim.after(1, net_ok=False)
    assert decision.mood is Mood.NO_NETWORK
    assert decision.say in LINES[Mood.NO_NETWORK]


def test_crash_beats_everything_until_acknowledged() -> None:
    sim = Sim()
    sim.brain.report_crash(CRASH)
    first = sim.hold(30, gpu_temp=90)
    assert (first.mood, first.urgent) == (Mood.CRASHED, False)
    assert sim.after(50, gpu_temp=90).mood is Mood.CRASHED
    sim.brain.ack_crash()
    assert sim.after(3, gpu_temp=90).mood is Mood.HOT


def test_ack_without_crash_is_harmless() -> None:
    sim = Sim()
    sim.brain.ack_crash()
    assert sim.at(0).mood is Mood.IDLE


def test_crash_waits_for_the_game_to_end() -> None:
    sim = Sim()
    sim.brain.report_crash(CRASH)
    assert sim.at(0, fullscreen=True) == Decision(mood=Mood.GAMING, anim="gaming")
    decision = sim.at(3)
    assert decision.mood is Mood.CRASHED
    assert decision.say in LINES[Mood.CRASHED]


def test_crash_waits_while_muted() -> None:
    sim = Sim(muted=True)
    sim.brain.report_crash(CRASH)
    assert sim.at(0).mood is Mood.MUTED
    sim.set(muted=False)
    assert sim.at(3).mood is Mood.CRASHED


def test_app_only_crash_does_not_blame_the_machine() -> None:
    sim = Sim()
    sim.brain.report_crash(replace(CRASH, unexpected_shutdown=False))
    assert sim.at(0).say in APP_CRASH_LINES


# --- lines ---


def test_speaks_only_when_the_mood_changes() -> None:
    sim = Sim()
    assert sim.at(0, ram_percent=95).say in LINES[Mood.RAM_FULL]
    assert all(sim.after(3, ram_percent=95).say is None for _ in range(190))


@pytest.mark.parametrize(("second", "speaks"), [(599, False), (600, True)])
def test_say_cooldown_boundary(second: float, speaks: bool) -> None:
    sim = Sim()
    sim.at(0, ram_percent=95)
    sim.at(10)
    decision = sim.at(second, ram_percent=95)
    assert decision.mood is Mood.RAM_FULL
    assert (decision.say is not None) is speaks


def test_silenced_change_does_not_extend_the_cooldown() -> None:
    sim = Sim()
    sim.at(0, ram_percent=95)
    sim.at(10)
    assert sim.at(500, ram_percent=95).say is None
    sim.at(510)
    assert sim.at(600, ram_percent=95).say is not None


def test_cooldown_is_separate_for_each_mood() -> None:
    sim = Sim()
    assert sim.at(0, ram_percent=95).say in LINES[Mood.RAM_FULL]
    assert sim.at(3, disk_free_percent=3).say in LINES[Mood.DISK_FULL]


# --- clock ---


@pytest.mark.parametrize(("gap", "expected"), [(60, Mood.HOT), (60.5, Mood.IDLE)])
def test_long_gap_restarts_hold(gap: float, expected: Mood) -> None:
    sim = Sim(warm_hold_s=300)
    sim.at(0, gpu_temp=90)
    assert sim.at(gap, gpu_temp=90).mood is expected


def test_hold_completes_after_a_gap() -> None:
    sim = Sim(warm_hold_s=300)
    sim.at(0, gpu_temp=90)
    sim.at(1000, gpu_temp=90)
    assert sim.at(1029, gpu_temp=90).mood is Mood.IDLE
    assert sim.at(1030, gpu_temp=90).mood is Mood.HOT


def test_active_mood_survives_a_gap_if_still_true() -> None:
    sim = Sim()
    sim.hold(30, gpu_temp=90)
    assert sim.after(3600, gpu_temp=90).mood is Mood.HOT


def test_backwards_clock_does_not_stall_the_hold() -> None:
    sim = Sim(warm_hold_s=300)
    sim.at(0, gpu_temp=90)
    sim.at(20, gpu_temp=90)
    assert sim.at(-86_400, gpu_temp=90).mood is Mood.IDLE
    assert sim.after(9, gpu_temp=90).mood is Mood.IDLE
    assert sim.after(1, gpu_temp=90).mood is Mood.HOT


def test_backwards_clock_does_not_stretch_cooled() -> None:
    sim = Sim()
    sim.hold(30, gpu_temp=90)
    assert sim.after(3).mood is Mood.COOLED
    assert sim.after(-86_400).mood is Mood.COOLED
    assert sim.after(5).mood is Mood.IDLE


def test_backwards_clock_does_not_mute_than_for_a_day() -> None:
    sim = Sim()
    sim.at(0, ram_percent=95)
    sim.at(-86_400)
    assert sim.after(600, ram_percent=95).say is not None


# --- changing settings ---


def test_new_threshold_applies_to_the_next_sample() -> None:
    sim = Sim()
    assert sim.at(0, ram_percent=80).mood is Mood.IDLE
    sim.set(ram_full=75)
    assert sim.at(3, ram_percent=80).mood is Mood.RAM_FULL


def test_set_config_keeps_hold_progress() -> None:
    sim = Sim()
    sim.at(0, net_ok=False)
    sim.set(scale=2)
    assert sim.at(10, net_ok=False).mood is Mood.NO_NETWORK


def test_shorter_hold_counts_time_already_waited() -> None:
    sim = Sim(warm_hold_s=300)
    sim.at(0, gpu_temp=90)
    sim.set(hot_hold_s=5)
    assert sim.at(5, gpu_temp=90).mood is Mood.HOT


def test_set_config_keeps_mood_and_does_not_repeat_the_line() -> None:
    sim = Sim()
    sim.at(0, ram_percent=95)
    sim.set(ram_full=90)
    assert sim.at(3, ram_percent=86) == Decision(mood=Mood.RAM_FULL, anim="ram")


# --- idle animations ---


def draw_idles(count: int, seed: int = 0) -> list[str]:
    brain = Brain(Config(), random.Random(seed))
    return [brain.next_idle() for _ in range(count)]


def test_idle_never_repeats_back_to_back() -> None:
    names = draw_idles(5000)
    assert all(first != second for first, second in zip(names, names[1:], strict=False))


def test_every_idle_animation_shows_up() -> None:
    assert set(draw_idles(5000)) == set(IDLE_WEIGHTS)
    assert len(IDLE_WEIGHTS) >= 41  # hunting makes it 42


def test_small_gestures_are_more_frequent_than_big_props() -> None:
    counts = Counter(draw_idles(5000))
    small = ("lookaround", "stretch", "scratch", "swinglegs")
    big = ("read", "typing", "marshmallow", "coffee", "gardening")
    assert min(counts[name] for name in small) > 2 * max(counts[name] for name in big)


def test_only_tricks_on_the_spot_when_staying_in_place() -> None:
    brain = Brain(Config(walk=False), random.Random(0))
    assert {brain.next_idle() for _ in range(5000)} == set(IDLE_WEIGHTS) - MOVING_TRICKS


def test_idle_sequence_is_reproducible() -> None:
    assert draw_idles(50, seed=3) == draw_idles(50, seed=3)


def test_brain_works_without_an_rng() -> None:
    assert Brain(Config()).next_idle() in IDLE_WEIGHTS
