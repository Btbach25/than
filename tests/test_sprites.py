import json
import logging
import shutil

import pytest

from than.core.brain import IDLE_WEIGHTS, MOVING_TRICKS
from than.core.types import Mood
from than.ui.pet_window import PREY
from than.ui.sprites import SPRITE_DIR, SpriteBook, SpriteError

pytestmark = pytest.mark.usefixtures("qapp")


@pytest.fixture
def folder(tmp_path):
    """A small copy of the sprites to break at will."""
    (tmp_path / "1").mkdir()
    for name in ("manifest.json", "1/idle.png", "1/sleep.png"):
        shutil.copy(SPRITE_DIR / name, tmp_path / name)
    return tmp_path


def test_frames_match_info():
    book = SpriteBook()
    info = book.info("idle", 1)
    frames = book.frames("idle", 1)
    assert len(frames) == info.frames == 96
    assert {(f.width(), f.height()) for f in frames} == {(info.w, info.h)}
    assert info.fps > 0 and 0 < info.ground < info.h


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_every_sheet_loads(stage):
    raw = json.loads((SPRITE_DIR / "manifest.json").read_text(encoding="utf-8"))
    book = SpriteBook(max_anims=1)
    for anim, expected in raw["stages"][str(stage)].items():
        frames = expected["frames"] + expected.get("lead", 0)
        assert book.sheet(anim, stage).width() == frames * expected["w"], anim


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_every_mood_and_window_anim_exists(stage, caplog):
    book = SpriteBook()
    for anim in [*Mood, "held", "land", "petted", "walk", "hello", "evolve", *IDLE_WEIGHTS]:
        book.info(anim, stage)
    assert not caplog.records


def test_sheets_keep_their_small_palette_in_memory():
    sheet = SpriteBook().sheet("idle", 1)
    assert sheet.depth() == 8


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_every_act_has_a_way_in_or_out(stage):
    """Only the resting pose, sudden things and the middle of a hunt do without."""
    raw = json.loads((SPRITE_DIR / "manifest.json").read_text(encoding="utf-8"))["stages"][str(stage)]
    without = {anim for anim, a in raw.items() if not a.get("lead")}
    assert without == {"idle", "held", "fall", "land", "evolve", *(a for a in raw if a.startswith("chase_"))}


def test_frames_are_consecutive_slices_of_the_sheet():
    book = SpriteBook()
    first, second = (f.toImage() for f in book.frames("walk", 1)[:2])
    assert first != second


def test_lru_drops_the_least_recently_used():
    book = SpriteBook(max_anims=2)
    idle, asleep = book.sheet("idle", 1), book.sheet("sleep", 1)
    assert book.sheet("idle", 1) is idle  # idle becomes the most recent
    book.sheet("busy", 1)  # pushes sleep out
    assert book.sheet("idle", 1) is idle
    assert book.sheet("sleep", 1) is not asleep


def test_unknown_anim_falls_back_and_logs_once(caplog):
    book = SpriteBook()
    with caplog.at_level(logging.WARNING):
        assert book.sheet("no-such-anim", 1) is book.sheet("idle", 1)
        assert book.info("no-such-anim", 1) == book.info("idle", 1)
    assert len(caplog.records) == 1


def test_sheet_missing_on_disk_falls_back(folder):
    book = SpriteBook(folder)
    assert book.sheet("busy", 1) is book.sheet("idle", 1)


def test_missing_manifest_is_a_clear_error(tmp_path):
    with pytest.raises(SpriteError, match="manifest.json"):
        SpriteBook(tmp_path)


@pytest.mark.parametrize(
    "content", ["{", "[]", "{}", '{"fps": 10, "ground": 1, "stages": {"1": {"idle": {}}}}']
)
def test_broken_manifest_is_a_clear_error(tmp_path, content):
    (tmp_path / "manifest.json").write_text(content, encoding="utf-8")
    with pytest.raises(SpriteError, match="corrupt"):
        SpriteBook(tmp_path)


def test_corrupt_sheet_is_a_clear_error(folder):
    (folder / "1" / "sleep.png").write_bytes(b"not a png")
    with pytest.raises(SpriteError, match="sleep.png"):
        SpriteBook(folder).frames("sleep", 1)


def test_unknown_stage_is_a_clear_error():
    with pytest.raises(SpriteError, match="stage 9"):
        SpriteBook().frames("idle", 9)


@pytest.mark.parametrize("prey", PREY)
def test_every_hunt_scene_exists_and_moves(prey):
    book = SpriteBook()
    for stage in (1, 2, 3):
        for scene in ("sneak", "chase", "catch", "miss"):
            info = book.info(f"{scene}_{prey}", stage)
            assert max(info.speed_at(frame) for frame in range(info.frames)) > 0


def test_moving_tricks_are_marked():
    book = SpriteBook()
    assert {name for name in IDLE_WEIGHTS if book.info(name, 1).speed} == MOVING_TRICKS


def test_default_pose_faces_the_user():
    book = SpriteBook()
    assert all(book.look("idle", stage, 0)[1] == 0 for stage in (1, 2, 3))
