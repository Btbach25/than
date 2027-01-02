"""The transparent window Than lives in: animations, mouse, strolls and falls."""

from __future__ import annotations

import math
import random
from enum import Enum, auto

from PySide6.QtCore import QElapsedTimer, QEvent, QPoint, QPointF, QRect, QSize, Qt, QTimer, Signal, Slot
from PySide6.QtGui import (
    QGuiApplication,
    QHideEvent,
    QMouseEvent,
    QMoveEvent,
    QPainter,
    QPaintEvent,
    QPixmap,
    QScreen,
    QShowEvent,
    QWheelEvent,
)
from PySide6.QtWidgets import QWidget

from than.core.config import Config
from than.ui.bubble import SpeechBubble, pin_to_every_space, screen_area
from than.ui.sprites import AnimInfo, SpriteBook
from than.ui.turntable import Turntable

DRAG_THRESHOLD = 6  # the mouse must move further than this to count as a drag
QUIET_OPACITY = 0.55
EDGE_MARGIN = 24  # distance from the right edge on the first run

# In sprite pixels.
FOOT_DEPTH = 6  # the ground line runs between the feet; the front one reaches this much lower
GRIP_Y = 8  # how far the gripping hand is from the top of the frame in 'held'
HEAD_Y = 24  # where the bubble points

# In logical pixels and seconds.
WALK_DISTANCE = (120.0, 360.0)
GRAVITY = 2600.0
MAX_FALL_SPEED = 2000.0

SMOOTH_TICK_MS = 16  # while moving, falling or turning
MAX_TICK_MS = 200.0  # after a hiccup, carry on instead of jumping ahead
EARLY_MS = 3.0  # a tick this close to the next frame counts as on time
SPIN_PER_NOTCH = math.radians(20)  # per wheel notch
SPIN_PER_PIXEL = 1 / 60  # radians, while dragging sideways with the right button
SPIN_REST_MS = 700.0  # when turned during an act, go back to the right angle this soon
SPIN_HOLD_MS = 6000.0  # after the user turns Than, keep the angle this long before easing back
SPIN_HALF_LIFE_MS = 70.0  # the remaining angle halves every this many ms
PREY = ("chicken", "rabbit", "crab")
HUNT_DISTANCE = (350.0, 900.0)
HUNT_MARGIN = 150.0  # room for the final pounce
CATCH_CHANCE = 0.55


class State(Enum):
    BASE = auto()  # looping the base animation
    ONCE = auto()  # playing something, then back to BASE
    DRAG = auto()  # held by the mouse
    FALL = auto()  # just dropped, falling
    STROLL = auto()  # walking


def device_scale(scale: int, dpr: float) -> int:
    """Physical pixels per sprite pixel, always whole so the art stays crisp.

    At 125% size 1x becomes 1 physical pixel, at 150% it becomes 2: as close to the asked size as it gets.
    """
    return max(1, math.floor(scale * dpr + 0.5))


class PetWindow(QWidget):
    """Than on the screen.

    The position is kept as the point under the feet (`_feet`), so an animation with a bigger frame
    doesn't move them. `config.pos_x` is only used at startup; after that this window owns the
    position and reports it through `moved`.

    Clicks on transparent parts: Windows lets them through where a layered window has alpha 0,
    so there's no need for a mask per frame. Other systems still send the event here, and it's
    ignored after checking the picture being drawn.
    """

    petted = Signal()
    clicked = Signal()
    moved = Signal(int)
    menu_requested = Signal(QPoint)

    def __init__(self, book: SpriteBook, config: Config, level: int = 1) -> None:
        super().__init__(
            None,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)  # or it hides behind other apps
        self.setMouseTracking(True)  # notices a released button even if another window took the release event
        self.setWindowTitle("Than")

        self._book = book
        self._turntable = Turntable(book)
        self._config = config.sanitized()
        self._level = level  # the level really reached; config.look may show an older form
        self._evolving_from: int | None = None
        self._rng = random.Random()
        self._bubble = SpeechBubble()

        self._state = State.BASE
        self._queue: list[str] = []  # scenes left in a multi-part act such as a hunt
        self._cycles = 1  # how many loops are left in ONCE
        self._base = "idle"
        self._anim = self._base
        self._frame = 0
        self._frame_ms = 0.0  # how long the current frame has been up
        # Frames to show before the animation starts: out of the last one, then into this one.
        self._bridge: list[tuple[str, int]] = []
        self._direction = 1  # 1: right, -1: left
        self._walk_left = 0.0
        self._fall_speed = 0.0
        self._quiet = False
        self._press_at: QPoint | None = None  # global position where the left button went down
        self._turn = 0.0  # extra angle on top of the animation's own, in radians
        self._pose = 0.0  # the turn the user left Than in, restored after each act
        self._pose_ms = 0.0  # how much longer to keep it
        self._spin_rest_ms = 0.0
        self._spin_at: QPoint | None = None  # last right-button position while it's held
        self._spun = False  # whether this right-button press has become a turn
        self._picture_key: tuple[object, ...] = ()
        self._picture_cache = QPixmap()

        self._area = self._starting_area()
        x = self._config.pos_x
        if x is None:
            x = self._area.right() - EDGE_MARGIN - self._half_width()
        self._feet = QPointF(x, self._floor())

        # Precise, because Windows rounds ordinary timers to about 16 ms, which shows as stutter.
        self._timer = QTimer(self, timerType=Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._on_timer)
        self._clock = QElapsedTimer()
        self._reclamp_timer = QTimer(self, singleShot=True, interval=0)
        self._reclamp_timer.timeout.connect(self.reclamp)
        self._watch_screens()
        self._stand_on_floor()

    # --- for the app ---

    @property
    def state(self) -> State:
        return self._state

    @property
    def anim(self) -> str:
        """The animation on screen."""
        return self._anim

    @property
    def base(self) -> str:
        """What Than does between everything else."""
        return self._base

    def set_base(self, anim: str) -> None:
        """Change the base animation. If busy, it's kept for later; a stroll stops."""
        changed, self._base = anim != self._base, anim
        if changed:
            self._queue.clear()  # something new came up, so drop the hunt
        if self._state is State.STROLL and changed:
            self._end_stroll()
        elif self._state is State.BASE and changed:
            self._enter(State.BASE, anim)

    def play_once(self, anim: str, min_ms: float = 0) -> None:
        """Play whole loops for at least `min_ms`, then return to base. Ignored while held or falling."""
        if self._state in (State.DRAG, State.FALL):
            return
        if self._state is State.STROLL:
            self._end_stroll()
        self._queue.clear()
        self._start_once(anim, min_ms)

    def stop_act(self) -> None:
        """Cut a trick or a hunt short and go back to base."""
        self._queue.clear()
        if self._state is State.STROLL:
            self._end_stroll()
        elif self._state is State.ONCE:
            self._enter(State.BASE, self._base)

    def evolve(self, before: int) -> bool:
        """Play the growth from level `before` to the next. False if there's no good moment for it now.

        This always shows Than's real level, then returns to whichever form the user picked.
        """
        if self._state is not State.BASE or self._quiet or not self.isVisible():
            return False
        facing = self._facing()
        self._level = before + 1
        self._evolving_from = before
        self._enter(State.ONCE, "evolve", facing)
        self._cycles = 1
        return True

    def _start_once(self, anim: str, min_ms: float = 0) -> None:
        info = self._book.info(anim, self._stage())
        self._cycles = max(1, math.ceil(min_ms * info.fps / 1000 / info.frames))
        self._enter(State.ONCE, anim)

    def hunt(self) -> bool:
        """Stalk, chase and pounce on a random critter. False if busy or there's no room to run."""
        low, high = self._walk_range()
        rooms = {1: high - self._feet.x() - HUNT_MARGIN, -1: self._feet.x() - low - HUNT_MARGIN}
        direction = max(rooms, key=lambda d: rooms[d])
        if self._state is not State.BASE or self._quiet or not self._config.walk:
            return False
        if rooms[direction] < HUNT_DISTANCE[0]:
            return False
        prey = self._rng.choice(PREY)
        ending = "catch" if self._rng.random() < CATCH_CHANCE else "miss"
        self._direction = direction
        self._walk_left = min(rooms[direction], self._rng.uniform(*HUNT_DISTANCE))
        self._queue = [f"chase_{prey}", f"{ending}_{prey}"]
        self._start_once(f"sneak_{prey}")
        return True

    def _next_scene(self) -> None:
        """One scene ended: go to the next one, or back to base."""
        if not self._queue:
            self._enter(State.BASE, self._base)
            return
        anim = self._queue.pop(0)
        if anim.startswith("chase_"):
            self._enter(State.STROLL, anim)
        else:
            self._start_once(anim)

    def say(self, text: str, ms: int = 6000) -> None:
        """Say a line. Nothing shows while Than is hidden."""
        if self.isVisible():
            self._bubble.show_text(text, self._bubble_anchor(), ms)

    def set_quiet(self, quiet: bool) -> None:
        """For games: fade, let clicks through, stay put, and drop the current line."""
        if quiet == self._quiet:
            return
        self._quiet = quiet
        self._press_at = self._spin_at = None
        if quiet:
            self._bubble.hide()
            self._queue.clear()
            if self._state is State.DRAG:
                self._drop()  # the release event won't reach us any more
            elif self._state is State.STROLL:
                self._end_stroll()
        self.setWindowOpacity(QUIET_OPACITY if quiet else 1.0)
        # Qt always hides a window when its flags change, so show it again.
        was_visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowTransparentForInput, quiet)
        if was_visible:
            self.show()

    def stroll(self) -> None:
        """Walk a random distance. Only when idle and allowed in settings."""
        low, high = self._walk_range()
        if self._state is not State.BASE or self._quiet or not self._config.walk or low >= high:
            return
        self._walk_left = self._rng.uniform(*WALK_DISTANCE)
        self._direction = self._rng.choice((-1, 1))
        self._enter(State.STROLL, "walk")

    def set_config(self, config: Config) -> None:
        """Apply size, look and walking. Doesn't move Than to `pos_x`."""
        self._config = config.sanitized()
        if not self._config.walk and self._moves() and self._state in (State.STROLL, State.ONCE):
            self._end_stroll()
        self._frame = min(self._frame, self._info().frames - 1)
        self._bridge.clear()
        self.reclamp()
        self.update()

    # --- time ---

    def _on_timer(self) -> None:
        """Advance by the time that really passed, so a late tick doesn't slow Than down."""
        ms = self._clock.nsecsElapsed() / 1e6
        self._clock.restart()
        self.tick(min(ms, MAX_TICK_MS))

    def tick(self, ms: float) -> None:
        """Advance by `ms` milliseconds. The timer calls this; tests call it by hand."""
        if self._bridge:
            pass  # stays put until the animation itself starts
        elif self._state is State.STROLL:
            self._walk(ms / 1000)
        elif self._state is State.ONCE:
            self._step(ms / 1000)
        elif self._state is State.FALL:
            self._fall(ms / 1000)
        self._unwind(ms)
        self._advance_frame(ms)

    def _goal(self) -> float:
        """Where the turn should settle: the user's angle while idle, the art's own angle for any act."""
        return self._pose if self._anim == "idle" else 0.0

    def _unwind(self, ms: float) -> None:
        """Ease towards the goal. The pose the user chose survives acts, and is dropped after a while idle."""
        if self._spin_at is not None:
            return
        off = math.remainder(self._turn - self._goal(), math.tau)
        if not off:
            if self._anim == "idle" and self._pose:
                self._pose_ms -= ms
                if self._pose_ms <= 0:
                    self._pose = 0.0
                    self._timer.setInterval(self._interval())
            return
        if self._spin_rest_ms > 0:
            self._spin_rest_ms -= ms
            return
        off *= 0.5 ** (ms / SPIN_HALF_LIFE_MS)
        self._turn = self._goal() + (off if abs(off) >= 0.03 else 0.0)
        if self._turn == self._goal():
            self._timer.setInterval(self._interval())
        self.update()

    def _spin(self, angle: float) -> None:
        self._turn = math.remainder(self._turn + angle, math.tau)
        if self._anim == "idle":
            self._pose, self._pose_ms = self._turn, SPIN_HOLD_MS
        else:
            self._spin_rest_ms = SPIN_REST_MS
        self._timer.setInterval(self._interval())
        self.update()

    def _facing(self) -> float:
        """The direction seen on screen, mirroring included."""
        _, yaw = self._book.look(*self._shown())
        return -(yaw + self._turn) if self._mirrored() else yaw + self._turn

    def _turn_from(self, facing: float) -> None:
        """Set the turn so the new picture still faces `facing`; _unwind then eases it to its own angle."""
        _, yaw = self._book.look(*self._shown())
        self._turn = math.remainder((-facing if self._mirrored() else facing) - yaw, math.tau)

    def _advance_frame(self, ms: float) -> None:
        info = self._info()
        self._frame_ms += ms
        steps = (self._frame_ms + EARLY_MS) // (1000 / info.fps)
        if not steps:
            return
        self._frame_ms = max(0.0, self._frame_ms - steps * 1000 / info.fps)
        if self._bridge:
            last = self._bridge[0][0]
            del self._bridge[: int(steps)]
            if self._shown()[0] != last:
                self._place()  # the next picture may have another size
            self.update()
            return
        frame = self._frame + int(steps)
        if self._state is State.ONCE and frame >= info.frames and self._cycles <= 1:
            moved = self._moves()
            self._next_scene()
            if moved:
                self.moved.emit(round(self._feet.x()))
        elif frame % info.frames != self._frame:
            if frame >= info.frames:
                self._cycles -= 1
            self._frame = frame % info.frames
            self.update()

    def _enter(self, state: State, anim: str, facing: float | None = None) -> None:
        """The only way to change state. Animations start from their first frame, after the way into it."""
        if facing is None:
            facing = self._facing()
        if anim != "evolve":
            self._evolving_from = None
        self._bridge = self._way_to(state, anim)
        self._state, self._anim = state, anim
        self._frame, self._frame_ms = 0, 0.0
        self._turn_from(facing)
        self._spin_rest_ms = 0.0
        self._timer.setInterval(self._interval())
        self._place()
        self.update()

    def _way_to(self, state: State, anim: str) -> list[tuple[str, int]]:
        """The frames that lead from what's on screen to the new animation. None when something is sudden."""
        if {state, self._state} & {State.DRAG, State.FALL} or not self.isVisible():
            return []
        stage = self._stage()
        new = self._book.info(anim, stage)
        if anim == "evolve" or anim.startswith("chase_") or not new.enters:
            return []  # the next part of a hunt follows at once
        if self._bridge:  # still on the way: turn back from here
            shown, frame = self._bridge[0]
            out = [(shown, i) for i in range(frame, self._book.info(shown, stage).frames - 1, -1)]
        elif anim != self._anim:
            out = [(self._anim, i) for i in self._info().way_out()]
        else:
            return []
        return out + [(anim, i) for i in new.way_in()]

    def _shown(self) -> tuple[str, int, int]:
        """The animation, form and frame on screen."""
        anim, frame = self._bridge[0] if self._bridge else (self._anim, self._frame)
        return anim, self._stage(), frame

    def _shown_info(self) -> AnimInfo:
        return self._book.info(self._shown()[0], self._stage())

    def _interval(self) -> int:
        if self._state is State.STROLL or self._moves():
            return SMOOTH_TICK_MS
        if self._state is State.FALL or self._turn != self._goal():
            return SMOOTH_TICK_MS
        return round(1000 / self._info().fps)

    def _moves(self) -> bool:
        return self._info().speed != 0

    def _speed(self) -> float:
        """Logical pixels per second, matching the steps in the art so the feet don't slide."""
        info = self._info()
        return info.speed_at(self._frame) * self._book.view["unit"] * self._unit()

    def _step(self, seconds: float) -> None:
        """Move along with the action, stopping at the screen edge."""
        speed = self._speed()
        if not speed:
            return
        low, high = self._walk_range()
        self._feet.setX(max(low, min(self._feet.x() + speed * seconds * self._direction, high)))
        self._place()

    def _walk(self, seconds: float) -> None:
        low, high = self._walk_range()
        step = min(self._speed() * seconds, self._walk_left)
        self._walk_left -= step
        x = self._feet.x() + step * self._direction
        if not low <= x <= high:
            x = max(low, min(x, high))
            facing = self._facing()
            self._direction = -self._direction
            self._turn_from(facing)
            self.update()
        self._feet.setX(x)
        self._place()
        if self._walk_left > 0:
            return
        if self._queue:
            self._next_scene()
        else:
            self._end_stroll()

    def _end_stroll(self) -> None:
        self._queue.clear()
        self._enter(State.BASE, self._base)
        self.moved.emit(round(self._feet.x()))

    def _fall(self, seconds: float) -> None:
        self._fall_speed = min(MAX_FALL_SPEED, self._fall_speed + GRAVITY * seconds)
        self._feet.setY(self._feet.y() + self._fall_speed * seconds)
        if self._feet.y() < self._floor():
            self._place()
            return
        self._feet.setY(self._floor())
        self._enter(State.ONCE, "land")
        self.moved.emit(round(self._feet.x()))

    # --- size and position ---

    def _stage(self) -> int:
        """The form being drawn: 1 baby, 2 teen, 3 grown-up."""
        return self._evolving_from or min(self._config.look or self._level, self._level)

    def _info(self) -> AnimInfo:
        return self._book.info(self._anim, self._stage())

    def _dpr(self) -> float:
        return self.devicePixelRatioF()

    def _unit(self) -> float:
        """How many logical pixels one sprite pixel takes."""
        return device_scale(self._config.scale, self._dpr()) / self._dpr()

    def _foot_line(self) -> float:
        """From the top of the window down to the feet, in logical pixels."""
        info = self._shown_info()
        return (info.h - info.ground + FOOT_DEPTH) * self._unit()

    def _half_width(self) -> float:
        # Uses 'idle' rather than the current animation, so a wider frame doesn't push Than sideways.
        return self._book.info("idle", self._stage()).w * self._unit() / 2

    def _floor(self) -> int:
        return self._area.bottom() + 1

    def _walk_range(self) -> tuple[float, float]:
        half = self._half_width()
        return self._area.left() + half, self._area.right() + 1 - half

    def _place(self) -> None:
        """Place the window so the feet are exactly at `_feet`."""
        info = self._shown_info()
        unit = self._unit()
        size = QSize(math.ceil(info.w * unit), math.ceil(info.h * unit))
        corner = QPoint(round(self._feet.x() - info.w * unit / 2), round(self._feet.y() - self._foot_line()))
        if size == self.size():
            self.move(corner)
            return
        # Resize, move and draw in one go, or the old picture flashes in the wrong place.
        self.setGeometry(QRect(corner, size))
        self.repaint()

    def _stand_on_floor(self) -> None:
        low, high = self._walk_range()
        x = (low + high) / 2 if low > high else max(low, min(self._feet.x(), high))
        self._feet = QPointF(x, self._floor())
        self._place()

    def _starting_area(self) -> QRect:
        primary = QGuiApplication.primaryScreen()
        home = primary.availableGeometry() if primary else QRect()
        if self._config.pos_x is None:
            return home
        return screen_area(QPoint(self._config.pos_x, home.center().y()))

    # --- screen changes ---

    def _watch_screens(self) -> None:
        app = QGuiApplication.instance()
        for screen in QGuiApplication.screens():
            self._watch_screen(screen)
        app.screenAdded.connect(self._watch_screen)
        # Wait for this event to finish: Qt hasn't updated its screen list when the signal fires.
        app.screenRemoved.connect(self._reclamp_later)
        app.primaryScreenChanged.connect(self._reclamp_later)

    # Must be a real Slot so Qt disconnects it with the window: a QScreen outlives us.
    @Slot(QScreen)
    def _watch_screen(self, screen: QScreen) -> None:
        screen.availableGeometryChanged.connect(self._reclamp_later)
        screen.geometryChanged.connect(self._reclamp_later)

    @Slot()
    def _reclamp_later(self) -> None:
        self._reclamp_timer.start()

    def reclamp(self) -> None:
        """Work out which screen Than is on and pull it back inside."""
        if self._state is State.DRAG:
            self._place()
            return
        area = screen_area(self._body_point())
        if area.isEmpty():
            return  # no screens for the moment; wait for the next signal
        self._area = area
        if self._state is State.FALL:
            low, high = self._walk_range()
            self._feet.setX(max(low, min(self._feet.x(), high)))
            self._place()
        else:
            self._stand_on_floor()

    def _body_point(self) -> QPoint:
        """A point mid-body. The feet touch the bottom edge and could count as another screen."""
        return QPoint(round(self._feet.x()), round(self._feet.y() - self._foot_line() / 2))

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.DevicePixelRatioChange:
            self._reclamp_later()
        return super().event(event)

    def showEvent(self, event: QShowEvent) -> None:
        super().showEvent(event)
        pin_to_every_space(self)
        self.reclamp()
        self._clock.start()
        self._timer.start(self._interval())

    def hideEvent(self, event: QHideEvent) -> None:
        super().hideEvent(event)
        self._timer.stop()
        self._bubble.hide()
        self._press_at = self._spin_at = None
        if self._state in (State.DRAG, State.FALL):  # nobody sees the fall, so go straight to the ground
            self._enter(State.BASE, self._base)
            self.reclamp()
            self.moved.emit(round(self._feet.x()))
        elif self._state is State.STROLL:
            self._end_stroll()

    def moveEvent(self, event: QMoveEvent) -> None:
        super().moveEvent(event)
        if self._bubble.isVisible():
            self._bubble.follow(self._bubble_anchor())

    def _bubble_anchor(self) -> QRect:
        return self.geometry().adjusted(0, round(HEAD_Y * self._unit()), 0, 0)

    # --- drawing ---

    def _mirrored(self) -> bool:
        return self._direction < 0 and self._shown_info().speed != 0  # the art always moves right

    def paintEvent(self, event: QPaintEvent) -> None:
        info = self._shown_info()
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, False)
        painter.scale(self._unit(), self._unit())
        if self._mirrored():
            painter.translate(info.w, 0)
            painter.scale(-1, 1)
        picture = self._picture()
        painter.drawPixmap(0, 0, picture)

    def _picture(self) -> QPixmap:
        """The current frame: the ready-made sprite, or drawn from voxels while turned."""
        anim, stage, frame = self._shown()
        key = (anim, stage, frame, round(self._turn, 2) if self._turn else None)
        if key != self._picture_key:
            self._picture_key = key
            if self._turn:
                self._picture_cache = QPixmap.fromImage(self._turntable.image(anim, stage, frame, key[3]))
            else:
                self._picture_cache = self._book.frame(anim, stage, frame)
        return self._picture_cache

    def _is_solid(self, position: QPointF) -> bool:
        """Whether this point (window coordinates) hits Than's body. The shadow doesn't count."""
        pixmap = self._picture()
        x, y = int(position.x() / self._unit()), int(position.y() / self._unit())
        if self._mirrored():
            x = pixmap.width() - 1 - x
        if not pixmap.rect().contains(x, y):
            return False
        return pixmap.toImage().pixelColor(x, y).alpha() > 128

    # --- mouse ---

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if self._quiet or not self._is_solid(event.position()):
            event.ignore()
            return
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_at = event.globalPosition().toPoint()
            self._queue.clear()
            if self._state is State.STROLL:
                self._end_stroll()  # stand still so the user needn't chase
        elif event.button() == Qt.MouseButton.RightButton and self._state is not State.DRAG:
            self._spin_at, self._spun = event.globalPosition().toPoint(), False

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._spin_at is not None:
            self._drag_spin(event)
        if self._press_at is None:
            return
        cursor = event.globalPosition().toPoint()
        if not event.buttons() & Qt.MouseButton.LeftButton:
            self._release()
            return
        if self._state is not State.DRAG:
            if (cursor - self._press_at).manhattanLength() <= DRAG_THRESHOLD:
                return
            self._enter(State.DRAG, "held")
        self._hang_from(cursor)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self._press_at is not None:
            self._release()
        elif event.button() == Qt.MouseButton.RightButton and self._spin_at is not None:
            self._spin_at = None
            if not self._spun:
                self.menu_requested.emit(event.globalPosition().toPoint())

    def _drag_spin(self, event: QMouseEvent) -> None:
        """Right-drag sideways to turn Than. Releasing without a drag opens the menu."""
        cursor = event.globalPosition().toPoint()
        if not event.buttons() & Qt.MouseButton.RightButton:
            self._spin_at = None
            return
        moved = cursor.x() - self._spin_at.x()
        if not self._spun and abs(moved) <= DRAG_THRESHOLD:
            return
        self._spun, self._spin_at = True, cursor
        self._spin(moved * SPIN_PER_PIXEL * (-1 if self._mirrored() else 1))

    def wheelEvent(self, event: QWheelEvent) -> None:
        if self._quiet or not self._is_solid(event.position()):
            event.ignore()
            return
        self._spin(event.angleDelta().y() / 120 * SPIN_PER_NOTCH)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        """The first click already petted Than; the second interrupts it to open the stats."""
        if event.button() != Qt.MouseButton.LeftButton:
            self.mousePressEvent(event)
            return
        # While being petted the picture differs from the first click, so skip the transparency check.
        if self._quiet or not (self._state is State.ONCE or self._is_solid(event.position())):
            event.ignore()
            return
        self._press_at = None  # the coming release must not count as another click
        if self._state is State.ONCE:
            self._enter(State.BASE, self._base)
        self.clicked.emit()

    def _hang_from(self, cursor: QPoint) -> None:
        self._feet = QPointF(cursor.x(), cursor.y() + self._foot_line() - GRIP_Y * self._unit())
        self._place()

    def _release(self) -> None:
        self._press_at = None
        if self._state is State.DRAG:
            self._drop()
        elif self._state is not State.FALL:
            self.play_once("petted")
            self.petted.emit()

    def _drop(self) -> None:
        self._fall_speed = 0.0
        self._enter(State.FALL, "held")
        self.reclamp()
