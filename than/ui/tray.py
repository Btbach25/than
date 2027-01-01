"""The system tray icon and its menu."""

from __future__ import annotations

from PySide6.QtCore import QObject, QRect, Qt, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from than.core.care import FOODS
from than.ui import theme
from than.ui.sprites import SpriteBook

HEAD = QRect(36, 30, 48, 48)  # Than's head in the first frame of stage 1 'idle'
ICON_SIZES = (16, 20, 24, 32, 48, 96)


def head_icon(book: SpriteBook) -> QIcon:
    """An icon cut from the sprite, smoothed when scaled down."""
    head = book.frames("idle", 1)[0].copy(HEAD)
    icon = QIcon()
    for size in ICON_SIZES:
        icon.addPixmap(head.scaled(size, size, mode=Qt.TransformationMode.SmoothTransformation))
    return icon


class Tray(QSystemTrayIcon):
    toggle_visible = Signal()
    open_panel = Signal()
    open_settings = Signal()
    open_incidents = Signal()
    open_week = Signal()
    open_collection = Signal()
    open_expenses = Signal()
    open_phone = Signal()
    add_expense = Signal()
    feed = Signal(object)  # Food
    stay_changed = Signal(bool)
    mute_changed = Signal(bool)
    quit_requested = Signal()

    def __init__(self, book: SpriteBook, parent: QObject | None = None) -> None:
        super().__init__(head_icon(book), parent)
        self.setToolTip("Than")
        # A QMenu without a parent needs a reference or it gets collected.
        self.menu = QMenu()
        self.menu.setFont(theme.font())
        self.menu.setStyleSheet(theme.STYLESHEET)
        # The lambdas drop the `checked` argument that triggered sends.
        self._visible_action = self.menu.addAction("Hide Than", lambda: self.toggle_visible.emit())
        self.menu.addAction("PC stats", lambda: self.open_panel.emit())
        self.menu.addAction("Settings", lambda: self.open_settings.emit())
        self.menu.addAction("Phone", lambda: self.open_phone.emit())
        self.menu.addAction("Weekly report", lambda: self.open_week.emit())
        self.menu.addAction("Crash log", lambda: self.open_incidents.emit())
        self.menu.addSeparator()
        self._food_menu = QMenu("Feed Than", self.menu)
        self._food_menu.setFont(theme.font())
        self._food_menu.setStyleSheet(theme.STYLESHEET)
        self._foods = {}
        for food in FOODS:
            plural = "point" if food.price == 1 else "points"
            action = self._food_menu.addAction(f"{food.name}, {food.price} {plural}")
            action.triggered.connect(lambda _checked=False, f=food: self.feed.emit(f))
            self._foods[food] = action
        self.menu.addMenu(self._food_menu)
        self.menu.addAction("Collection", lambda: self.open_collection.emit())
        self.menu.addAction("Add an expense", lambda: self.add_expense.emit())
        self.menu.addAction("Expenses", lambda: self.open_expenses.emit())
        self.menu.addSeparator()
        self.set_points(0)
        # Unlike toggled, triggered only fires on user clicks, so set_stay and set_muted can't loop.
        self._stay_action = self.menu.addAction("Stay in place")
        self._stay_action.setCheckable(True)
        self._stay_action.triggered.connect(self.stay_changed)
        self._mute_action = self.menu.addAction("Do not disturb")
        self._mute_action.setCheckable(True)
        self._mute_action.triggered.connect(self.mute_changed)
        self.menu.addSeparator()
        self.menu.addAction("Quit", lambda: self.quit_requested.emit())
        self.setContextMenu(self.menu)
        self.activated.connect(self._on_activated)

    def set_points(self, points: int) -> None:
        plural = "point" if points == 1 else "points"
        self._food_menu.setTitle(f"Feed Than ({points} {plural})")
        for food, action in self._foods.items():
            action.setEnabled(points >= food.price)

    def set_stay(self, stay: bool) -> None:
        self._stay_action.setChecked(stay)

    def set_muted(self, muted: bool) -> None:
        self._mute_action.setChecked(muted)

    def set_pet_visible(self, visible: bool) -> None:
        self._visible_action.setText("Hide Than" if visible else "Show Than")

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.Trigger:
            self.open_panel.emit()
