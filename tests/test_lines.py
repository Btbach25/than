"""The lines: enough of them, and short enough for the bubble."""

from __future__ import annotations

import random
import unicodedata

import pytest

from than.core.lines import APP_CRASH_LINES, LINES, mood_text, pick_line
from than.core.types import Mood

SILENT_MOODS = {Mood.IDLE, Mood.SLEEPING, Mood.GAMING, Mood.MUTED, Mood.BUSY}
TALKING_MOODS = [mood for mood in Mood if mood not in SILENT_MOODS]
ALL_LINES = [line for lines in (*LINES.values(), APP_CRASH_LINES) for line in lines]


def picked_lines(mood: Mood, **kwargs: bool) -> set[str | None]:
    """Every line drawn over many tries."""
    rng = random.Random(1)
    return {pick_line(mood, rng, **kwargs) for _ in range(200)}


@pytest.mark.parametrize("mood", sorted(SILENT_MOODS))
def test_silent_moods_have_no_line(mood: Mood) -> None:
    assert picked_lines(mood) == {None}


@pytest.mark.parametrize("mood", TALKING_MOODS)
def test_every_variant_can_be_picked(mood: Mood) -> None:
    assert 3 <= len(LINES[mood]) <= 4
    assert picked_lines(mood) == set(LINES[mood])


def test_same_seed_gives_same_line() -> None:
    assert pick_line(Mood.HOT, random.Random(7)) == pick_line(Mood.HOT, random.Random(7))


def test_app_crash_uses_its_own_lines() -> None:
    assert picked_lines(Mood.CRASHED, app_crash=True) == set(APP_CRASH_LINES)


def test_app_crash_flag_does_not_affect_other_moods() -> None:
    assert picked_lines(Mood.HOT, app_crash=True) == set(LINES[Mood.HOT])


def test_lines_are_unique() -> None:
    assert len(ALL_LINES) == len(set(ALL_LINES))


@pytest.mark.parametrize("line", ALL_LINES)
def test_line_is_short_and_clean(line: str) -> None:
    assert 0 < len(line) < 60
    assert line == line.strip()
    assert line == unicodedata.normalize("NFC", line)
    assert not any(unicodedata.category(char) in {"So", "Cs", "Cn"} for char in line), "no emoji"


@pytest.mark.parametrize("line", LINES[Mood.HOT])
def test_hot_lines_name_the_graphics_card(line: str) -> None:
    assert "graphics card" in line.lower()


@pytest.mark.parametrize("mood", list(Mood))
def test_every_mood_has_a_short_label(mood: Mood) -> None:
    assert 0 < len(mood_text(mood)) <= 20


def test_mood_labels_are_distinct() -> None:
    assert len({mood_text(mood) for mood in Mood}) == len(Mood)
