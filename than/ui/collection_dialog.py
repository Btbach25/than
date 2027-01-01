"""The collection: everything Than has been seen doing."""

from __future__ import annotations

from PySide6.QtCore import QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import QDialog, QFrame, QGridLayout, QScrollArea, QToolButton, QVBoxLayout, QWidget

from than.core.care import COLLECTION, name_of
from than.ui import theme
from than.ui.panel import plain_label
from than.ui.sprites import SpriteBook

COLUMNS = 5
TILE = QSize(116, 118)
PICTURE = QSize(96, 84)
UNKNOWN = "Not seen yet"


class CollectionDialog(QDialog):
    play_requested = Signal(str)  # animation name

    def __init__(self, seen: set[str], book: SpriteBook, stage: int, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Than's collection")
        self.setStyleSheet(theme.STYLESHEET)
        self.setFont(theme.font())
        self.tiles: dict[str, QToolButton] = {}
        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 16, 16, 16)
        layout.setSpacing(10)
        found = sum(anim in seen for anim in COLLECTION)
        layout.addWidget(plain_label(f"{found} of {len(COLLECTION)} found", size=18, bold=True))
        help_text = plain_label("Click one you've seen and Than does it again.")
        layout.addWidget(help_text)
        body = QWidget()
        grid = QGridLayout(body)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(8)
        for i, anim in enumerate(COLLECTION):
            tile = self._tile(anim, anim in seen, book, stage)
            self.tiles[anim] = tile
            grid.addWidget(tile, i // COLUMNS, i % COLUMNS)
        area = QScrollArea()
        area.setFrameShape(QFrame.Shape.NoFrame)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        area.setWidget(body)
        area.setMinimumWidth(body.sizeHint().width() + 20)
        layout.addWidget(area, 1)
        self.resize(self.sizeHint().width(), 560)

    def _tile(self, anim: str, seen: bool, book: SpriteBook, stage: int) -> QToolButton:
        tile = QToolButton(objectName="tile")
        tile.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextUnderIcon)
        tile.setFixedSize(TILE)
        tile.setIconSize(PICTURE)
        tile.setFont(theme.font(11))
        tile.setText(name_of(anim) if seen else "?")
        tile.setToolTip(name_of(anim) if seen else UNKNOWN)
        tile.setIcon(QIcon(picture(book, anim, stage, silhouette=not seen)))
        if seen:
            tile.clicked.connect(lambda: self.play_requested.emit(anim))
        else:
            tile.setEnabled(False)
        return tile


def picture(book: SpriteBook, anim: str, stage: int, *, silhouette: bool) -> QPixmap:
    """A frame from the middle of the animation, or only its shape."""
    frames = book.frames(anim, stage)
    still = frames[len(frames) // 2]
    if silhouette:
        still = still.copy()
        painter = QPainter(still)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(QRect(0, 0, still.width(), still.height()), QColor("#B9C0D6"))
        painter.end()
    fitted = still.scaled(
        PICTURE, Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
    )
    icon = QPixmap(fitted)
    return icon
