import pytest

from than.core.growth import MAX_LEVEL, Growth


def test_only_time_together_counts():
    growth = Growth()
    growth.spend(1000, together=True)
    growth.spend(1003, together=True)
    growth.spend(1006, together=False)
    growth.spend(1009, together=True)
    growth.spend(9000, together=True)  # the PC was asleep
    growth.spend(8000, together=True)  # the clock went back
    assert growth.seconds == 6


@pytest.mark.parametrize(
    ("hours", "level", "ready"), [(9.9, 1, False), (10, 1, True), (49, 2, False), (50, 2, True)]
)
def test_ready_at_the_right_hour(hours, level, ready):
    assert Growth(hours * 3600, level).ready is ready


def test_grows_one_level_at_a_time_up_to_the_top():
    growth = Growth(999 * 3600)
    assert growth.level_up() == 1
    assert growth.ready
    assert growth.level_up() == 2
    assert (growth.level, growth.ready, growth.hours_to_next) == (MAX_LEVEL, False, None)


def test_saved_and_loaded(tmp_path):
    path = tmp_path / "growth.json"
    Growth(4321.4, 2).save(path)
    loaded = Growth.load(path)
    assert (loaded.seconds, loaded.level) == (4321, 2)


@pytest.mark.parametrize(
    "text",
    [
        "",
        "[]",
        "{}",
        '{"seconds": "x", "level": 1}',
        '{"seconds": NaN, "level": 1}',
        '{"seconds": -5, "level": 1}',
    ],
)
def test_broken_file_starts_over(tmp_path, text):
    path = tmp_path / "growth.json"
    path.write_text(text, encoding="utf-8")
    assert (Growth.load(path).seconds, Growth.load(path).level) == (0, 1)


def test_missing_file_starts_over(tmp_path):
    assert Growth.load(tmp_path / "growth.json").level == 1


def test_level_in_file_is_clamped(tmp_path):
    path = tmp_path / "growth.json"
    path.write_text('{"seconds": 1, "level": 99}', encoding="utf-8")
    assert Growth.load(path).level == MAX_LEVEL
