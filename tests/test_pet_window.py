import math
import os
import subprocess
import sys

import pytest
import shiboken6
from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, Qt
from PySide6.QtGui import QMouseEvent, QWheelEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from than.core.config import Config
from than.ui import bubble as bubble_module
from than.ui import pet_window
from than.ui.pet_window import PetWindow, State, device_scale
from than.ui.sprites import SpriteBook
from than.ui.turntable import Turntable

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
FRAME = 50  # ms, at 20 frames per second
SCREEN = QRect(0, 0, 1000, 700)
SECOND = QRect(1000, 0, 800, 600)


class Screens:
    """Stands in for the real screens: the area with the point, or else the nearest."""

    def __init__(self):
        self.areas = [QRect(SCREEN)]

    def __call__(self, point):
        def distance(area):
            inside = QPoint(
                max(area.left(), min(point.x(), area.right())), max(area.top(), min(point.y(), area.bottom()))
            )
            return (inside - point).manhattanLength()

        return QRect(min(self.areas, key=distance))


@pytest.fixture(scope="module")
def book(qapp):
    return SpriteBook()


@pytest.fixture
def screens(monkeypatch):
    fake = Screens()
    monkeypatch.setattr(pet_window, "screen_area", fake)
    monkeypatch.setattr(bubble_module, "screen_area", fake)
    return fake


@pytest.fixture
def make_pet(qtbot, book, screens):
    def make(level=1, **settings):
        pet = PetWindow(book, Config(**{"pos_x": 500, "scale": 1} | settings), level)
        qtbot.addWidget(pet)
        pet.show()
        pet._timer.stop()  # tests call tick themselves
        return pet

    return make


@pytest.fixture
def pet(make_pet):
    return make_pet()


def skip_lead(pet):
    """Go to the first frame of the animation itself."""
    while pet._bridge:
        pet.tick(FRAME)


def feet_x(pet):
    return pet.geometry().x() + pet.width() / 2


def feet_y(pet):
    return pet.y() + pet._foot_line()


def body(pet):
    """A point that surely hits Than's belly."""
    return QPoint(pet.width() // 2, round(pet._foot_line() * 0.7))


def drag_to(pet, target, start=None):
    QTest.mousePress(pet, LEFT, pos=start or body(pet))
    move(pet, target)


def send_mouse(pet, kind, target, button, buttons):
    local = QPointF(pet.mapFromGlobal(target))
    event = QMouseEvent(kind, local, QPointF(target), button, buttons, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(pet, event)


def move(pet, target, buttons=LEFT):
    send_mouse(pet, QEvent.Type.MouseMove, target, Qt.MouseButton.NoButton, buttons)


def release(pet):
    QTest.mouseRelease(pet, LEFT, pos=body(pet))


def tick_until(pet, state, ms=16, limit=2000):
    for _ in range(limit):
        if pet.state is state:
            return
        pet.tick(ms)
    pytest.fail(f"never reached {state}, still {pet.state}")


# --- window and position ---


def test_window_never_takes_focus_or_a_taskbar_entry(pet):
    flags = pet.windowFlags()
    assert flags & Qt.WindowType.Tool == Qt.WindowType.Tool
    for flag in ("FramelessWindowHint", "WindowStaysOnTopHint", "WindowDoesNotAcceptFocus"):
        assert flags & getattr(Qt.WindowType, flag), flag
    assert pet.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
    assert pet.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)


@pytest.mark.parametrize("scale", [1, 2, 3])
def test_feet_stand_on_the_work_area_bottom(make_pet, scale):
    pet = make_pet(scale=scale)
    assert feet_y(pet) == SCREEN.bottom() + 1
    assert feet_x(pet) == 500
    assert pet.width() == 120 * scale


def test_visible_feet_do_not_reach_the_taskbar(pet):
    image = pet.grab().toImage()
    lowest = max(
        y for y in range(image.height()) for x in range(image.width()) if image.pixelColor(x, y).alpha() > 128
    )
    assert pet.y() + lowest == SCREEN.bottom()


def test_default_position_is_near_the_right_edge(make_pet, qapp):
    area = qapp.primaryScreen().availableGeometry()
    pet = PetWindow(SpriteBook(), Config())
    assert area.right() - 60 < pet.geometry().right() <= area.right()


@pytest.mark.parametrize("pos_x, expected", [(-5000, 60), (99999, 940)])
def test_offscreen_position_is_clamped(make_pet, pos_x, expected):
    assert feet_x(make_pet(pos_x=pos_x)) == expected


def test_bigger_frames_keep_the_feet_in_place(pet):
    pet.set_base("evolve")
    assert pet.width() == 144
    assert (feet_x(pet), feet_y(pet)) == (500, SCREEN.bottom() + 1)


def test_taskbar_growing_pushes_pet_up(pet, screens):
    screens.areas = [QRect(0, 0, 1000, 650)]
    pet.reclamp()
    assert feet_y(pet) == 650


def test_unplugged_monitor_brings_pet_back(make_pet, screens):
    screens.areas = [QRect(SCREEN), QRect(SECOND)]
    pet = make_pet(pos_x=1500)
    assert (feet_x(pet), feet_y(pet)) == (1500, 600)
    screens.areas.pop()
    pet.reclamp()
    assert (feet_x(pet), feet_y(pet)) == (940, 700)


def test_no_screen_at_all_keeps_position(pet, monkeypatch):
    before = pet.pos()
    monkeypatch.setattr(pet_window, "screen_area", lambda point: QRect())
    pet.reclamp()
    assert pet.pos() == before


def test_real_screen_signal_triggers_reclamp(pet, qapp, screens, qtbot):
    screens.areas = [QRect(0, 0, 1000, 640)]
    qapp.primaryScreen().availableGeometryChanged.emit(QRect())
    qtbot.waitUntil(lambda: feet_y(pet) == 640)


@pytest.mark.parametrize(
    "point, expected",
    [((500, 720), "left"), ((1500, 10), "right"), ((1500, 900), "right"), ((-900, 0), "left")],
)
def test_screen_area_picks_the_containing_or_nearest_screen(monkeypatch, point, expected):
    class FakeScreen:
        def __init__(self, geometry):
            self.geometry = lambda: geometry
            self.availableGeometry = lambda: geometry.adjusted(0, 0, 0, -40)

    left, right = FakeScreen(QRect(0, 0, 1000, 740)), FakeScreen(QRect(1000, 0, 800, 600))
    monkeypatch.setattr(bubble_module.QGuiApplication, "screens", lambda: [left, right])
    want = left if expected == "left" else right
    assert bubble_module.screen_area(QPoint(*point)) == want.availableGeometry()


def test_destroyed_window_stops_listening_to_screens(book, qapp, qtbot):
    pet = PetWindow(book, Config(scale=1))
    shiboken6.delete(pet)
    qapp.primaryScreen().availableGeometryChanged.emit(QRect())
    qtbot.wait(10)  # pytest-qt fails the test if the event loop saw an error


# --- animation ---


@pytest.mark.parametrize(
    "scale, dpr, expected", [(1, 1, 1), (1, 1.25, 1), (1, 1.5, 2), (2, 1.25, 3), (3, 1.5, 5), (1, 0.4, 1)]
)
def test_device_scale_is_a_whole_number(scale, dpr, expected):
    assert device_scale(scale, dpr) == expected


def test_pixels_stay_crisp_at_150_percent():
    """At 150% each sprite pixel must be exactly a 2x2 block of real pixels."""
    code = """
from PySide6.QtWidgets import QApplication
from than.core.config import Config
from than.ui.pet_window import PetWindow
from than.ui.sprites import SpriteBook
app = QApplication([])
book = SpriteBook()
pet = PetWindow(book, Config(scale=1))
pet.show()
image = pet.grab().toImage()
sprite = book.frames("idle", 1)[0].toImage()
assert pet.devicePixelRatioF() == 1.5 and image.width() == 240, image.width()
for y in range(sprite.height()):
    for x in range(sprite.width()):
        want = sprite.pixelColor(x, y)
        for dx, dy in ((0, 0), (1, 0), (0, 1), (1, 1)):
            got = image.pixelColor(2 * x + dx, 2 * y + dy)
            assert got == want or got.alpha() == want.alpha() == 0, (x, y)
"""
    env = os.environ | {"QT_SCALE_FACTOR": "1.5", "QT_QPA_PLATFORM": "offscreen"}
    done = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr


def test_repaints_only_when_the_frame_changes(pet, monkeypatch):
    updates = []
    monkeypatch.setattr(pet, "update", lambda: updates.append(pet._frame))
    for _ in range(10):
        pet.tick(16)  # 160 ms at 20 frames per second
    assert updates == [1, 2, 3]


def test_same_base_does_not_restart(pet):
    pet.tick(3 * FRAME)
    pet.set_base("idle")
    assert pet._frame == 3


def test_base_loops(pet):
    pet.tick(97 * FRAME)  # 'idle' has 96 frames
    assert (pet.state, pet._frame) == (State.BASE, 1)


def test_play_once_returns_to_the_latest_base(pet):
    pet.play_once("petted")
    pet.set_base("sleep")
    assert (pet.state, pet.anim) == (State.ONCE, "petted")
    skip_lead(pet)
    pet.tick(1550)
    assert pet.state is State.ONCE
    pet.tick(FRAME)
    assert (pet.state, pet.anim) == (State.BASE, "sleep")


def test_unknown_anim_does_not_break_the_window(pet):
    pet.set_base("khong-co")
    pet.tick(100)
    assert not pet.grab().isNull()


def test_timer_runs_only_while_visible(pet):
    pet.hide()
    assert not pet._timer.isActive()
    pet.show()
    assert pet._timer.isActive()


# --- mouse ---


def test_click_pets(pet, qtbot):
    with qtbot.waitSignal(pet.petted), qtbot.assertNotEmitted(pet.clicked):
        QTest.mouseClick(pet, LEFT, pos=body(pet))
    assert (pet.state, pet.anim) == (State.ONCE, "petted")


def test_small_hand_shake_is_still_a_click(pet, qtbot):
    start = pet.mapToGlobal(body(pet))
    QTest.mousePress(pet, LEFT, pos=body(pet))
    move(pet, start + QPoint(4, 2))
    with qtbot.waitSignal(pet.petted):
        release(pet)


def test_double_click_opens_panel_without_a_stuck_state(pet, qtbot):
    petted = []
    pet.petted.connect(lambda: petted.append(1))
    with qtbot.waitSignal(pet.clicked):
        QTest.mouseClick(pet, LEFT, pos=body(pet))
        # Qt's real order is press, release, DblClick, release. QTest.mouseDClick sends one press too many.
        send_mouse(pet, QEvent.Type.MouseButtonDblClick, pet.mapToGlobal(body(pet)), LEFT, LEFT)
        release(pet)
    assert petted == [1]
    assert (pet.state, pet._press_at) == (State.BASE, None)
    move(pet, QPoint(100, 100))
    assert pet.state is State.BASE


def test_right_click_asks_for_menu_at_cursor(pet, qtbot):
    with qtbot.waitSignal(pet.menu_requested) as signal, qtbot.assertNotEmitted(pet.petted):
        QTest.mouseClick(pet, RIGHT, pos=body(pet))
    assert signal.args == [pet.mapToGlobal(body(pet))]
    assert pet.state is State.BASE


def test_transparent_pixels_ignore_clicks(pet, qtbot):
    with (
        qtbot.assertNotEmitted(pet.petted),
        qtbot.assertNotEmitted(pet.clicked),
        qtbot.assertNotEmitted(pet.menu_requested),
    ):
        QTest.mouseClick(pet, LEFT, pos=QPoint(2, 2))
        QTest.mouseClick(pet, RIGHT, pos=QPoint(2, 2))
        QTest.mouseDClick(pet, LEFT, pos=QPoint(2, 2))
    assert pet.state is State.BASE


def test_hit_test_follows_the_mirrored_image(pet):
    pet.set_base("walk")
    skip_lead(pet)
    pet._turn = 0.0  # done turning into the side view
    image = pet._book.frames("walk", 1)[0].toImage()
    x, y = next(
        (x, y)
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha() > 128 and not image.pixelColor(image.width() - 1 - x, y).alpha()
    )
    assert pet._is_solid(QPointF(x, y))
    pet._direction = -1
    assert not pet._is_solid(QPointF(x, y))
    assert pet._is_solid(QPointF(image.width() - 1 - x, y))


# --- dragging and falling ---


def test_drag_fall_land_then_base(pet, qtbot):
    moved = []
    pet.moved.connect(moved.append)
    drag_to(pet, QPoint(300, 200))
    assert (pet.state, pet.anim) == (State.DRAG, "held")
    assert feet_x(pet) == 300
    assert pet.geometry().contains(300, 200)
    pet.set_base("hot")
    release(pet)
    assert (pet.state, pet.anim) == (State.FALL, "held")
    heights = []
    while pet.state is State.FALL:
        heights.append(pet.y())
        pet.tick(16)
    assert heights == sorted(heights) and len(heights) > 5
    assert (pet.state, pet.anim) == (State.ONCE, "land")
    assert feet_y(pet) == SCREEN.bottom() + 1
    assert moved == [300]
    tick_until(pet, State.BASE, ms=100)
    assert pet.anim == "hot"


def test_play_once_is_ignored_while_held(pet):
    drag_to(pet, QPoint(300, 200))
    pet.play_once("hello")
    assert pet.anim == "held"


def test_dropped_below_the_floor_lands_at_once(pet):
    drag_to(pet, QPoint(300, 698))
    release(pet)
    pet.tick(16)
    assert (pet.anim, feet_y(pet)) == ("land", 700)


def test_dropped_past_the_edge_comes_back_inside(pet):
    drag_to(pet, QPoint(998, 300))
    release(pet)
    assert feet_x(pet) == 940


def test_dropped_on_another_monitor_uses_its_floor(pet, screens):
    screens.areas.append(QRect(SECOND))
    drag_to(pet, QPoint(1400, 100))
    release(pet)
    tick_until(pet, State.ONCE)
    assert (feet_x(pet), feet_y(pet)) == (1400, 600)


def test_can_be_caught_mid_fall(pet, qtbot):
    drag_to(pet, QPoint(300, 100))
    release(pet)
    pet.tick(100)
    drag_to(pet, QPoint(600, 100))
    assert (pet.state, feet_x(pet)) == (State.DRAG, 600)


def test_click_mid_fall_does_not_stop_the_fall(pet, qtbot):
    drag_to(pet, QPoint(300, 100))
    release(pet)
    with qtbot.assertNotEmitted(pet.petted):
        QTest.mouseClick(pet, LEFT, pos=body(pet))
    assert pet.state is State.FALL


def test_lost_release_event_still_drops(pet):
    drag_to(pet, QPoint(300, 200))
    move(pet, QPoint(310, 200), buttons=Qt.MouseButton.NoButton)
    assert pet.state is State.FALL


def test_hidden_while_held_is_back_on_the_floor(pet):
    drag_to(pet, QPoint(300, 200))
    pet.hide()
    assert (pet.state, feet_x(pet), feet_y(pet)) == (State.BASE, 300, 700)


# --- strolling ---


def test_stroll_walks_then_reports_position(pet, qtbot):
    pet._rng.seed(1)
    pet.stroll()
    assert (pet.state, pet.anim) == (State.STROLL, "walk")
    with qtbot.waitSignal(pet.moved) as signal:
        tick_until(pet, State.BASE, ms=33)
    assert signal.args == [round(pet._feet.x())]
    assert 119 <= abs(signal.args[0] - 500) <= 361


def test_stroll_turns_at_the_edge(make_pet):
    pet = make_pet(pos_x=65)
    pet.stroll()
    pet._direction, pet._walk_left = -1, 100.0
    while pet.state is State.STROLL:
        pet.tick(33)
        assert pet.x() >= 0
    assert pet._direction == 1
    assert feet_x(pet) > 100


def test_walking_left_is_mirrored(pet):
    pet.set_base("walk")
    right = pet.grab().toImage()
    pet._direction = -1
    assert pet.grab().toImage() == right.flipped(Qt.Orientation.Horizontal)


def test_new_mood_interrupts_stroll(pet):
    pet.stroll()
    pet.set_base("idle")  # no change, so keep walking
    assert pet.state is State.STROLL
    pet.set_base("hot")
    assert (pet.state, pet.anim) == (State.BASE, "hot")


@pytest.mark.parametrize("reason", ["walk_off", "quiet", "once", "narrow"])
def test_stroll_refused(make_pet, screens, reason):
    if reason == "narrow":
        screens.areas = [QRect(0, 0, 100, 700)]
    pet = make_pet(walk=reason != "walk_off")
    if reason == "quiet":
        pet.set_quiet(True)
    if reason == "once":
        pet.play_once("hello")
    pet.stroll()
    assert pet.state is not State.STROLL


def test_press_stops_stroll(pet):
    pet.stroll()
    QTest.mousePress(pet, LEFT, pos=body(pet))
    assert pet.state is State.BASE


# --- quiet, settings, speech ---


def test_quiet_is_dim_and_click_through_then_restored(pet, qtbot):
    pet.say("Hello")
    pet.stroll()
    pet.set_quiet(True)
    assert pet.isVisible() and pet.windowOpacity() == pytest.approx(0.55, abs=0.01)
    assert pet.windowFlags() & Qt.WindowType.WindowTransparentForInput
    assert pet.state is State.BASE and not pet._bubble.isVisible()
    assert feet_y(pet) == 700
    with qtbot.assertNotEmitted(pet.petted):
        QTest.mouseClick(pet, LEFT, pos=body(pet))
    pet.say("Too hot")
    assert pet._bubble.isVisible()
    pet.set_quiet(False)
    assert pet.isVisible() and pet.windowOpacity() == 1
    assert not pet.windowFlags() & Qt.WindowType.WindowTransparentForInput


def test_quiet_does_not_reveal_a_hidden_pet(pet):
    pet.hide()
    pet.set_quiet(True)
    assert not pet.isVisible()


def test_quiet_while_held_lets_go(pet):
    drag_to(pet, QPoint(300, 200))
    pet.set_quiet(True)
    tick_until(pet, State.BASE)
    assert feet_y(pet) == 700


def test_set_config_resizes_without_moving(pet):
    pet.set_base("fall")
    pet.tick(2100)
    pet.set_config(Config(scale=2, look=1, pos_x=100))
    assert feet_x(pet) == 500
    assert feet_y(pet) == 700
    assert not pet.grab().isNull()


def test_bubble_stays_on_screen_and_follows(make_pet):
    pet = make_pet(pos_x=0)
    pet.say("A fairly long line, so the bubble is wider than a dragon standing at the edge of the screen")
    bubble = pet._bubble
    assert SCREEN.contains(bubble.geometry())
    drag_to(pet, QPoint(600, 400))
    assert bubble.geometry().center().x() == pytest.approx(600, abs=2)
    assert bubble.geometry().bottom() < 420


def test_bubble_hides_by_itself(pet, qtbot):
    pet.say("Hello", ms=20)
    assert pet._bubble.isVisible()
    qtbot.waitUntil(lambda: not pet._bubble.isVisible(), timeout=1000)


def test_bubble_goes_away_with_the_pet(pet):
    pet.say("Hello")
    pet.hide()
    assert not pet._bubble.isVisible()
    pet.say("Anyone there?")
    assert not pet._bubble.isVisible()


def test_blank_text_shows_nothing(pet):
    pet.say("  ")
    assert not pet._bubble.isVisible()


def test_long_word_is_wrapped(pet):
    pet.say("x" * 200)
    assert pet._bubble.width() <= bubble_module.MAX_TEXT_WIDTH + 2 * bubble_module.PADDING + 2


# --- the way in and out ---


def watch(pet, ms=FRAME, until=lambda: False):
    """The pictures shown, in order."""
    seen = [pet._shown()]
    while not until():
        pet.tick(ms)
        if pet._shown() != seen[-1]:
            seen.append(pet._shown())
    return seen


def test_than_moves_into_a_trick_and_back_out(pet):
    info = pet._book.info("punchingbag", 1)
    pet.play_once("punchingbag")
    lead = [("punchingbag", 1, i) for i in range(info.frames, info.frames + info.lead)]
    seen = watch(pet, until=lambda: pet.state is State.BASE and not pet._bridge)
    assert seen[: info.lead + 1] == [*lead, ("punchingbag", 1, 0)]
    assert seen[-info.lead - 2 :] == [("punchingbag", 1, info.frames - 1), *reversed(lead), ("idle", 1, 0)]


def test_a_change_of_mind_goes_back_the_same_way(pet):
    pet.set_base("charging")
    pet.tick(4 * FRAME)
    halfway = pet._shown()
    pet.set_base("idle")
    assert pet._shown() == halfway
    seen = watch(pet, until=lambda: not pet._bridge)
    frames = [frame for anim, _, frame in seen if anim == "charging"]
    assert frames == list(range(halfway[2], halfway[2] - 5, -1)) and seen[-1][0] == "idle"


def test_from_one_mood_to_another_through_the_resting_pose(pet):
    pet.set_base("charging")
    skip_lead(pet)
    pet.set_base("hot")
    seen = watch(pet, until=lambda: not pet._bridge)
    assert [s[0] for s in seen].count("charging") == [s[0] for s in seen[:-1]].count("hot") == 10


def test_sudden_things_have_no_way_in(pet):
    pet.set_base("charging")
    pet._enter(State.DRAG, "held")
    assert not pet._bridge
    pet._enter(State.ONCE, "chase_rabbit")
    assert not pet._bridge


def test_than_stays_put_until_it_has_turned(pet):
    pet.stroll()
    start = pet._feet.x()
    while pet._bridge:
        pet.tick(16)
        assert pet._feet.x() == start
    pet.tick(100)
    assert pet._feet.x() != start


# --- tricks, hunting ---


def test_short_tricks_repeat_whole_loops_for_eight_seconds(pet):
    pet.play_once("juggling", min_ms=8000)
    skip_lead(pet)
    elapsed = 0
    while pet.state is State.ONCE:
        pet.tick(100)
        elapsed += 100
    info = pet._book.info("juggling", 1)
    loop = info.frames * 1000 / info.fps
    assert 8000 <= elapsed < 8000 + loop + 100
    assert elapsed % loop < 100


def hunt_scenes(pet):
    scenes = [pet.anim]
    for _ in range(3000):
        pet.tick(33)
        if pet.anim != scenes[-1]:
            scenes.append(pet.anim)
        if pet.state is State.BASE:
            return scenes
    pytest.fail("the hunt never ended")


@pytest.mark.parametrize("pos_x, direction", [(100, 1), (900, -1)])
def test_hunt_sneaks_chases_then_pounces(make_pet, pos_x, direction):
    pet = make_pet(pos_x=pos_x)
    assert pet.hunt()
    sneak, chase, end, base = hunt_scenes(pet)
    prey = sneak.removeprefix("sneak_")
    assert chase == f"chase_{prey}" and end in (f"catch_{prey}", f"miss_{prey}") and base == "idle"
    assert (feet_x(pet) - pos_x) * direction > 300
    assert SCREEN.contains(pet.geometry().center())


@pytest.mark.parametrize("reason", ["walk_off", "quiet", "busy", "narrow"])
def test_hunt_refused(make_pet, screens, reason):
    if reason == "narrow":
        screens.areas = [QRect(0, 0, 500, 700)]
    pet = make_pet(pos_x=100, walk=reason != "walk_off")
    if reason == "quiet":
        pet.set_quiet(True)
    if reason == "busy":
        pet.play_once("hello")
    anim = pet.anim
    assert not pet.hunt()
    assert pet.anim == anim


@pytest.mark.parametrize("how", ["press", "quiet", "mood", "walk_off", "hide"])
def test_hunt_can_be_interrupted(make_pet, how):
    pet = make_pet(pos_x=100)
    pet.hunt()
    tick_until(pet, State.STROLL, ms=33)
    if how == "press":
        QTest.mousePress(pet, LEFT, pos=body(pet))
    elif how == "quiet":
        pet.set_quiet(True)
    elif how == "mood":
        pet.set_base("hot")
    elif how == "walk_off":
        pet.set_config(Config(walk=False, scale=1))
    else:
        pet.hide()
    assert pet.state is State.BASE and not pet._queue


def test_feet_do_not_slide_while_walking(pet):
    pet.stroll()
    skip_lead(pet)
    pet._walk_left, start = 1000.0, pet._feet.x()
    pet.tick(1000)
    info = pet._book.info("walk", 1)
    assert abs(pet._feet.x() - start) == pytest.approx(info.speed * pet._book.view["unit"])


# --- turning ---


def wheel(pet, notches):
    where = QPointF(body(pet))
    event = QWheelEvent(
        where,
        QPointF(pet.mapToGlobal(body(pet))),
        QPoint(),
        QPoint(0, 120 * notches),
        Qt.MouseButton.NoButton,
        Qt.KeyboardModifier.NoModifier,
        Qt.ScrollPhase.NoScrollPhase,
        False,
    )
    pet.wheelEvent(event)


def test_wheel_turns_than_and_it_faces_front_again(pet):
    front = pet.grab().toImage()
    wheel(pet, 4)
    assert pet._turn == pytest.approx(math.radians(80))
    assert pet.grab().toImage() != front
    for _ in range(300):
        pet.tick(33)
    assert pet._turn == 0


def test_an_act_plays_at_its_own_angle_then_the_pose_returns(pet):
    wheel(pet, 4)
    pose = pet._turn
    pet.play_once("juggling", min_ms=2000)
    for _ in range(50):
        pet.tick(16)
    assert pet._turn == 0
    tick_until(pet, State.BASE, ms=16)
    for _ in range(80):
        pet.tick(16)
    assert pet._turn == pytest.approx(pose)
    for _ in range(600):
        pet.tick(16)
    assert pet._turn == 0


def test_turning_during_an_act_goes_back_soon(pet):
    pet.play_once("juggling", min_ms=8000)
    wheel(pet, 3)
    assert pet._turn
    for _ in range(100):
        pet.tick(16)
    assert pet.anim == "juggling" and pet._turn == 0


def test_moods_are_shown_at_their_own_angle(pet):
    wheel(pet, 9)
    pet.set_base("charging")
    for _ in range(60):
        pet.tick(16)
    assert pet._turn == 0


def test_right_drag_turns_instead_of_opening_the_menu(pet, qtbot):
    start = body(pet)
    with qtbot.assertNotEmitted(pet.menu_requested):
        QTest.mousePress(pet, RIGHT, pos=start)
        move = QMouseEvent(
            QEvent.Type.MouseMove,
            QPointF(start + QPoint(60, 0)),
            QPointF(pet.mapToGlobal(start + QPoint(60, 0))),
            Qt.MouseButton.NoButton,
            RIGHT,
            Qt.KeyboardModifier.NoModifier,
        )
        pet.mouseMoveEvent(move)
        QTest.mouseRelease(pet, RIGHT, pos=start)
    assert pet._turn == pytest.approx(1.0)


def test_body_turns_smoothly_into_a_side_view(pet):
    pet.stroll()
    pet._direction = 1
    assert abs(pet._facing()) < 0.3  # still facing the user at first
    for _ in range(20):
        pet.tick(33)
    assert pet._facing() == pytest.approx(pet._book.look("walk", 1, 0)[1], abs=0.05)


@pytest.mark.parametrize("stage", [1, 2, 3])
def test_drawn_voxels_match_the_sprite(book, stage):
    """Turned by nothing, the voxel drawing must look like the ready-made picture."""
    drawn = Turntable(book).image("idle", stage, 0, 0.0)
    sprite = book.frames("idle", stage)[0].toImage()
    points = [(x, y) for y in range(sprite.height()) for x in range(sprite.width())]
    wrong = sum(
        abs(a.lightness() - b.lightness()) > 40 or (a.alpha() > 128) != (b.alpha() > 128)
        for a, b in ((drawn.pixelColor(x, y), sprite.pixelColor(x, y)) for x, y in points)
    )
    assert wrong < 0.06 * len(points)


# --- growing up ---


@pytest.mark.parametrize(
    "level, look, shown", [(1, 0, 1), (2, 0, 2), (3, 0, 3), (3, 1, 1), (3, 2, 2), (1, 3, 1)]
)
def test_shown_form(make_pet, level, look, shown):
    assert make_pet(level=level, look=look)._stage() == shown


def test_evolving_uses_the_real_level_then_returns_to_the_picked_look(make_pet):
    pet = make_pet(level=2, look=1)
    assert pet._stage() == 1
    assert pet.evolve(2)
    assert (pet.anim, pet._stage()) == ("evolve", 2)
    assert not pet.grab().isNull()
    tick_until(pet, State.BASE, ms=100)
    assert (pet._level, pet._stage()) == (3, 1)


def test_evolving_shows_the_new_form_by_default(make_pet):
    pet = make_pet(level=1)
    assert pet.evolve(1)
    tick_until(pet, State.BASE, ms=100)
    assert pet._stage() == 2
    assert feet_x(pet) == 500


def test_no_evolving_while_quiet_busy_or_hidden(make_pet):
    quiet, busy, hidden = make_pet(), make_pet(), make_pet()
    quiet.set_quiet(True)
    busy.play_once("hello")
    hidden.hide()
    assert not any(pet.evolve(1) for pet in (quiet, busy, hidden))


def test_late_ticks_do_not_slow_the_animation(pet, monkeypatch):
    """The timer may fire late; the animation must follow the real clock."""
    seen = []
    monkeypatch.setattr(pet, "tick", seen.append)
    monkeypatch.setattr(pet._clock, "nsecsElapsed", lambda: 150_000_000, raising=False)
    pet._on_timer()
    monkeypatch.setattr(pet._clock, "nsecsElapsed", lambda: 9_000_000_000, raising=False)
    pet._on_timer()
    assert seen == [150, pet_window.MAX_TICK_MS]


def test_slightly_early_ticks_still_change_the_frame(pet):
    for _ in range(10):
        pet.tick(FRAME - 1)
    assert pet._frame == 10
