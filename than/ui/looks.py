"""The looks of the stats panel: the same ten as the phone's widgets, and the plain one."""

from __future__ import annotations

import math
import time
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

from PySide6.QtCore import QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontDatabase, QMouseEvent, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import QWidget

from than.ui import theme
from than.ui.sprites import SpriteBook

ART = Path(__file__).resolve().parent.parent / "assets" / "looks" / "widget"
SCENE_W, SCENE_H = 156, 108
LAYOUTS = ("Scene on top", "Full scene", "Wide, like the widget")
SCENE_ON_TOP, FULL_SCENE, WIDE = range(3)
LETTERS = 1.3  # the pixel lettering is small for its size
LCD = (0x0F380F, 0x306230, 0x7C9A1C)  # dark to light


@dataclass(frozen=True)
class Look:
    title: str
    scene: str = ""  # a picture in ART; "" is a plain colour
    body: str = theme.WHITE  # what the scene stands on
    card: str = theme.PAPER
    ink: str = theme.INK
    line: str = theme.INK
    on: str = theme.MINT  # filled blocks and the chosen tab
    on_ink: str = theme.INK
    off: str = theme.PAPER


PLAIN = Look("Plain")
LOOKS = (
    PLAIN,
    Look("Meadow", "meadow", "#B0713F", "#FFF6DC", "#141A33", "#3A2942", "#34468F", "#FFFFFF", "#D8CFB8"),
    Look("Handheld", "", "#A9C23A", "#A9C23A", "#0F380F", "#2B2840", "#0F380F", "#A9C23A", "#7C9A1C"),
    Look("Arena", "arena", "#E9C58C", "#FFFAF0", "#2B2840", "#2B2840", "#8A5AD0", "#FFFFFF", "#CFC8BA"),
    Look("Night city", "city", "#150F2B", "#1B1338", "#FFFFFF", "#5B3F86", "#FFD257", "#150F2B", "#3A2A62"),
    Look("Inventory", "chest", "#6B4226", "#3F2817", "#FFE9C4", "#1F120A", "#FFD257", "#1F120A", "#6B4A2E"),
    Look("Sea", "sea", "#D9B877", "#0D3260", "#FFFFFF", "#96E1F5", "#58B4F0", "#0D3260", "#17406F"),
    Look("Desk", "desk", "#8A5638", "#0F2420", "#7DF0A0", "#1C2038", "#7DF0A0", "#0F2420", "#1D4A3A"),
    Look("Forge", "forge", "#1E161C", "#171017", "#FFE9D0", "#5A3A34", "#FFB02E", "#171017", "#4A302B"),
    Look("Spaceship", "space", "#3B4463", "#071A2B", "#8FF5E0", "#A9B6D3", "#8FF5E0", "#071A2B", "#1B3A50"),
    Look("Dark glass", "glass", "#12141F", "#1B2034", "#EEF2FF", "#3A4468", "#58B4F0", "#12141F", "#2A3150"),
)


@lru_cache(maxsize=1)
def _pixel_family() -> str:
    """The widgets' lettering. Needs a running QApplication. Falls back to the system font."""
    families = QFontDatabase.applicationFontFamilies(
        QFontDatabase.addApplicationFont(str(ART / "jersey10.ttf"))
    )
    return families[0] if families else theme.FONT_FAMILIES[0]


def lettering(look: Look, size: int = 13, bold: bool = False) -> QFont:
    if look is PLAIN:
        return theme.font(size, bold)
    font = theme.font(round(size * LETTERS) + (3 if bold else 0))
    font.setFamilies([_pixel_family(), *theme.FONT_FAMILIES])  # names of apps may need other letters
    return font


def style(look: Look) -> str:
    if look is PLAIN:
        return theme.STYLESHEET
    b = theme.BORDER
    button = f"background: {look.card}; color: {look.ink}; border: {b}px solid {look.line};"
    return f"""
QWidget {{ color: {look.ink}; }}
QScrollArea, #stack, #stack > QWidget, #inside {{ background: transparent; border: 0; }}
#card {{ background: {look.card}; border: {b}px solid {look.line}; }}
#note {{ background: {look.card}; border: {b}px solid {look.line}; padding: 5px 7px; }}
#mood {{ background: {look.card}; border: {b}px solid {look.line}; padding: 4px 9px; }}
QPushButton {{ {button} border-radius: 0; padding: 5px 6px; }}
QPushButton:hover, QPushButton:focus {{ border-color: {look.on}; }}
QPushButton:pressed, QPushButton:checked {{ background: {look.on}; color: {look.on_ink}; }}
QPushButton:checked:focus {{ border-color: {look.ink}; }}
QPushButton::menu-indicator {{ image: none; width: 0; }}
QScrollBar:vertical {{ background: transparent; width: 8px; margin: 0; }}
QScrollBar::handle:vertical {{ background: {look.line}; min-height: 24px; }}
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {{
    background: none; height: 0;
}}
QToolTip {{ background: {look.card}; color: {look.ink}; border: 1px solid {look.line}; padding: 3px; }}
"""


@lru_cache(maxsize=24)
def icon(name: str, size: int = 22) -> QPixmap:
    picture = QPixmap(str(ART / f"i_{name}.png"))
    return picture.scaled(
        size, size, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.FastTransformation
    )


@lru_cache(maxsize=12)
def _scene(name: str) -> QPixmap:
    return QPixmap(str(ART / f"{name}.png"))


def paint_scene(painter: QPainter, area: QRect, look: Look, hour: int | None = None) -> None:
    """Fill `area` with the scene. The ground stays at the bottom; the sky and the sides are cut off."""
    painter.fillRect(area, QColor(look.body))
    if not look.scene:
        return
    hour = time.localtime().tm_hour if hour is None else hour
    picture = _scene("meadow_night" if look.scene == "meadow" and not 6 <= hour < 18 else look.scene)
    pixel = math.ceil(max(area.width() / SCENE_W, area.height() / SCENE_H))
    w, h = SCENE_W * pixel, SCENE_H * pixel
    painter.save()
    painter.setClipRect(area)
    painter.drawPixmap(QRect(area.center().x() - w // 2, area.bottom() + 1 - h, w, h), picture)
    painter.restore()


class SceneBox(QWidget):
    """The strip on top in which Than stands."""

    def __init__(self, look: Look) -> None:
        super().__init__()
        self._look = look

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        paint_scene(painter, self.rect(), self._look)
        line = QRect(0, self.height() - theme.BORDER, self.width(), theme.BORDER)
        painter.fillRect(line, QColor(self._look.line))


class ThanView(QWidget):
    """Than, doing what it does on the desktop. A click asks for the next look."""

    clicked = Signal()

    def __init__(self, book: SpriteBook, look: Look, anim: str, stage: int, big: bool = False) -> None:
        super().__init__()
        self._book, self._look, self._big = book, look, big
        self._anim, self._stage, self._frame = anim, stage, 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._next)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Next look")
        self.setAccessibleName("Than. Click for the next look")
        self._resize()

    def show_anim(self, anim: str, stage: int) -> None:
        if (anim, stage) != (self._anim, self._stage):
            self._anim, self._stage, self._frame = anim, stage, 0
            self._resize()
            self.update()

    def _times(self) -> int:
        return 2 if self._big and self._stage == 1 else 1  # older Thans are big enough

    def _resize(self) -> None:
        """Always as big as the resting pose, so that nothing else moves when the mood changes."""
        info = self._book.info("idle", self._stage)
        self.setFixedSize(round(info.w * 0.84) * self._times(), info.h * self._times())

    def showEvent(self, event) -> None:
        self._timer.start(1000 // self._book.info(self._anim, self._stage).fps)

    def hideEvent(self, event) -> None:
        self._timer.stop()

    def _next(self) -> None:
        self._frame = (self._frame + 1) % self._book.info(self._anim, self._stage).frames
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() is Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.clicked.emit()

    def paintEvent(self, event: QPaintEvent) -> None:
        info = self._book.info(self._anim, self._stage)
        frame = self._book.sheet(self._anim, self._stage).copy(self._frame * info.w, 0, info.w, info.h)
        if self._look.title == "Handheld":
            frame.setColorTable([_lcd(color) for color in frame.colorTable()])
        w, h = info.w * self._times(), info.h * self._times()
        QPainter(self).drawImage(QRect((self.width() - w) // 2, self.height() - h, w, h), frame)


def _lcd(color: int) -> int:
    """The nearest of the handheld's greens. Anything see-through, such as the shadow, disappears."""
    if color >> 24 & 255 < 200:
        return 0
    light = ((color >> 16 & 255) * 3 + (color >> 8 & 255) * 6 + (color & 255)) / 10
    return 0xFF000000 | LCD[0 if light < 60 else 1 if light < 125 else 2]
