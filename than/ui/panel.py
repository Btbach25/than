"""The PC stats panel that pops up beside Than."""

from __future__ import annotations

import time
from enum import Enum

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, Signal, SignalInstance
from PySide6.QtGui import QActionGroup, QColor, QKeyEvent, QPainter, QPaintEvent, QPixmap
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from than import macos
from than.core.claude import ClaudeUsage, UsageWindow, current
from than.core.config import Config
from than.core.tokens import TokenReport, Tokens, ToolTokens, short_count
from than.core.types import ProcInfo, Snapshot
from than.ui import theme
from than.ui.bubble import place_above, screen_area
from than.ui.looks import (
    FULL_SCENE,
    LAYOUTS,
    LOOKS,
    PLAIN,
    SCENE_ON_TOP,
    WIDE,
    Look,
    SceneBox,
    ThanView,
    icon,
    lettering,
    paint_scene,
    style,
)
from than.ui.sprites import SpriteBook

WIDTH = 340
WIDE_WIDTH = 560
WIDE_LEFT = 190  # where Than stands
WIDE_PAGE = 302  # the part that scrolls
MARGIN = 14
HEADER_GAP = 8
GAP = 8  # distance from Than
PROC_COUNT = 7
PROC_VALUE_WIDTH = 64
CLOSE_SIZE = 28
PLAIN_INDEX = LOOKS.index(PLAIN)
GPU_BUSY = 70  # Config has no threshold of its own for GPU load
UNREADABLE = "Not available"
NO_USAGE = "Not available yet"
NOT_LINKED = "Not linked"
ASKING = "Asking Claude Code"
LINK_HELP = "Tick Link with Claude in Settings to see your limits."
TOKENS_HELP = "Tick Count tokens in Settings to count them here."
CLAUDE_WARN, CLAUDE_BAD = 80, 95  # percent of the limit
GPU_RESTING = "Paused on battery"
TOKEN_WIDTH = 62
SESSION_TIP = "The running 5-hour window, estimated from when replies came in."
TABS = {"overview": "Overview", "claude": "Claude", "apps": "Apps"}
NO_TOKENS = "No Claude Code or Codex logs found on this computer."


class Level(Enum):
    """How bad a reading is. The value is the bar's fill colour."""

    GOOD = theme.MINT
    WARN = theme.YELLOW
    BAD = theme.CORAL

    def color(self, look: Look) -> str:
        """Strong colours for the looks, which may be dark."""
        if look is PLAIN:
            return self.value
        return {Level.GOOD: look.on, Level.WARN: "#F2903C", Level.BAD: "#F0564A"}[self]


HEAT_TEXTS = (
    ("Normal", "Cool", Level.GOOD),
    ("Fair", "Warm", Level.WARN),
    ("Serious", "Too hot", Level.BAD),
    ("Critical", "Too hot", Level.BAD),
)


def number(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}"


def plain_label(text: str = "", size: int = 13, bold: bool = False, look: Look = PLAIN) -> QLabel:
    """A label that never treats its text as HTML: other software picks the process names."""
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setFont(lettering(look, size, bold))
    label.setIndent(0)  # a frame would add one, and lines would wrap too early
    return label


class BlockMeter(QWidget):
    """A bar made of square cells."""

    BLOCKS = 20

    def __init__(self, look: Look = PLAIN, cells: int = BLOCKS) -> None:
        super().__init__()
        self.setFixedHeight(12 if look is PLAIN else 8)
        self.filled = 0
        self._look, self._cells = look, cells
        self._level = Level.GOOD

    def set_value(self, percent: float | None, level: Level) -> None:
        """None empties the bar. Any value above 0 shows at least one cell."""
        ratio = 0.0 if percent is None else max(0.0, min(percent, 100.0)) / 100
        self.filled = max(round(ratio * self.BLOCKS), 1 if ratio > 0 else 0)
        self._level = level
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        if self._look is not PLAIN:
            self._paint_blocks(painter)
            return
        painter.fillRect(self.rect(), theme.INK)
        inner = self.rect().adjusted(2, 2, -2, -2)
        painter.fillRect(inner, theme.PAPER)
        for i in range(self.filled):
            left = inner.left() + i * inner.width() // self.BLOCKS
            right = inner.left() + (i + 1) * inner.width() // self.BLOCKS
            gap = 0 if i == self.BLOCKS - 1 else 1
            painter.fillRect(left, inner.top(), right - left - gap, inner.height(), self._level.value)
            painter.fillRect(right - gap, inner.top(), gap, inner.height(), theme.INK)

    def _paint_blocks(self, painter: QPainter) -> None:
        lit = -(-self.filled * self._cells // self.BLOCKS)  # rounded up: the first block counts
        for i in range(self._cells):
            left = i * (self.width() + 2) // self._cells
            right = (i + 1) * (self.width() + 2) // self._cells - 2
            color = self._level.color(self._look) if i < lit else self._look.off
            painter.fillRect(left, 0, right - left, self.height(), QColor(color))


class StatRow(QFrame):
    """One reading: name, value, state in words, and a bar. `tile` is its short name when half as wide."""

    def __init__(self, title: str, look: Look = PLAIN, picture: str = "", tile: str = "") -> None:
        super().__init__()
        self._look, self._is_tile = look, bool(tile) and look is not PLAIN
        self.title = plain_label(tile if self._is_tile else title, look=look)
        self.value = plain_label(bold=True, look=look)
        self.state = plain_label(size=12, look=look)
        self.state.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.meter = BlockMeter(look, 10 if self._is_tile else 20)
        layout = QVBoxLayout(self)
        if look is PLAIN:
            self.state.setFixedWidth(76)
            layout.setContentsMargins(0, 0, 0, 0)
            layout.setSpacing(2)
            layout.addLayout(_line(self.title, None, self.value, self.state))
            layout.addWidget(self.meter)
            return
        self.setObjectName("card")
        layout.setContentsMargins(8, 6, 8, 7)
        layout.setSpacing(3)
        sign = plain_label()
        sign.setPixmap(icon(picture) if picture else QPixmap())
        sign.setVisible(bool(picture))
        if self._is_tile:
            layout.addLayout(_line(sign, None, self.value))
            layout.addLayout(_line(self.title, None, self.state))
        else:
            layout.addLayout(_line(sign, self.title, None, self.state, self.value))
        layout.addWidget(self.meter)

    def show_value(self, text: str, percent: float, state: str, level: Level = Level.GOOD) -> None:
        self._set_value(text)
        self.state.setText(state)
        self.state.show()
        self.meter.set_value(percent, level)

    def show_missing(self, reason: str = UNREADABLE) -> None:
        self._set_value(reason)
        self.state.setText("")
        self.state.hide()
        self.meter.set_value(None, Level.GOOD)

    def _set_value(self, text: str) -> None:
        self.value.setText(text)
        if self._is_tile:  # words need smaller letters than numbers
            size = 15 if len(text) <= 8 else 13 if len(text) <= 14 else 11
            self.value.setFont(lettering(self._look, size, len(text) <= 8))


class StatsPanel(QWidget):
    settings_requested = Signal()
    incidents_requested = Signal()
    claude_page_requested = Signal()
    sort_changed = Signal(str)  # "ram" | "cpu"
    tab_changed = Signal(str)  # a key of TABS
    look_changed = Signal(int, int)  # an index of LOOKS, and one of LAYOUTS

    def __init__(
        self, config: Config | None = None, parent: QWidget | None = None, book: SpriteBook | None = None
    ) -> None:
        super().__init__(
            parent,
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.NoDropShadowWindowHint,
        )
        self.sort_by = "ram"
        self.tab = "overview"
        self._config = config or Config()
        self._procs: list[ProcInfo] = []
        self._anchor = QRect()
        self._book = book or SpriteBook(max_anims=1)
        self._than = ("idle", 1)
        self._snap, self._mood_text = Snapshot(ts=0), ""
        self._usage: ClaudeUsage | None = None
        self._usage_problem: str | None = None
        self._tokens: TokenReport | None = None
        self._body: QWidget | None = None
        self._choosing = False  # the menu of looks is open
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("PC stats")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(theme.BORDER, theme.BORDER, theme.BORDER, theme.BORDER)
        outer.setSpacing(0)
        self._build()

    def _build(self) -> None:
        """Everything inside the window, in the chosen look. Starts over when that changes."""
        self.look, self.arrangement = LOOKS[self._config.panel_look], self._config.panel_layout
        look = self.look
        wide = look is not PLAIN and self.arrangement == WIDE
        self._inner = (WIDE_WIDTH - WIDE_LEFT - 30) if wide else WIDTH - 2 * (MARGIN + theme.BORDER)
        if self._body:
            self._body.hide()
            self._body.setParent(None)
            self._body.deleteLater()
        self._body = QWidget()
        self._body.setObjectName("inside")
        self.setFont(lettering(look))
        self.setStyleSheet(style(look))
        self.setFixedWidth(WIDE_WIDTH if wide else WIDTH)

        self.gpu_temp = StatRow("GPU temperature", look, "temp", "GPU")
        self.gpu_load = StatRow("GPU load", look, "gpu", "GPU load")
        self.cpu_load = StatRow("CPU load", look, "cpu", "CPU")
        self.ram = StatRow("RAM", look, "ram", "RAM")
        self.battery = StatRow("Battery", look, "bat", "Battery")
        self.disk = StatRow("Free disk space", look, "disk", "Free disk")
        self.network = StatRow("Network", look)
        self.claude_week = StatRow("This week", look, "week")
        self.claude_five_hour = StatRow("Session, 5 hours", look, "hour")
        self.codex_week = StatRow("Codex this week", look, "week")
        self.codex_five_hour = StatRow("Codex 5 hours", look, "hour")
        self._numbers = (self.gpu_temp, self.gpu_load, self.cpu_load, self.ram, self.battery, self.disk)
        self._flowing: list[StatRow] = []
        self._mood_room = 0  # how wide the words about the mood may get

        self.mood = plain_label(size=14, bold=True, look=look)
        self.mood.setWordWrap(True)
        self.close_button = QPushButton("×")
        self.close_button.setFixedSize(CLOSE_SIZE, CLOSE_SIZE)
        self.close_button.setStyleSheet("padding: 0; font-size: 18px;")
        self.close_button.setAccessibleName("Close")
        self.close_button.setToolTip("Close")
        self.close_button.clicked.connect(self.close)

        self.pages = QStackedWidget()  # as tall as its tallest page, so the tabs stay put
        self.pages.setObjectName("stack")
        self.pages.addWidget(self._overview_page())
        self.pages.addWidget(self._claude_page())
        self.pages.addWidget(self._apps_page())
        self.pages.setCurrentIndex(list(TABS).index(self.tab))
        self.than: ThanView | None = None
        if look is not PLAIN:
            self.mood.setObjectName("mood")
            self.than = ThanView(self._book, look, *self._than, big=wide)
            self.than.clicked.connect(self._next_look)
        if look is PLAIN:
            self._arrange_plain()
        elif self.arrangement == SCENE_ON_TOP:
            self._arrange_scene_on_top()
        elif self.arrangement == FULL_SCENE:
            self._arrange_full_scene()
        else:
            self._arrange_wide()
        for button in self._body.findChildren(QPushButton):
            button.setFont(lettering(look))
        layout = self.layout()
        assert layout is not None
        layout.addWidget(self._body)

        self.update_claude(self._usage)
        self.update_tokens(self._tokens)
        self.update_stats(self._snap, self._mood_text)
        self.update_processes(self._procs)

    # --- the arrangements ---

    def _arrange_plain(self) -> None:
        body = QVBoxLayout()
        body.setContentsMargins(MARGIN, 10, MARGIN, MARGIN)
        body.setSpacing(10)
        body.addLayout(self._tab_row())
        body.addWidget(self.pages)
        body.addLayout(self._buttons())
        layout = self._column()
        layout.addWidget(self._header())
        layout.addLayout(body)

    def _arrange_scene_on_top(self) -> None:
        scene = SceneBox(self.look)
        row = QHBoxLayout(scene)
        assert self.than is not None
        row.addWidget(self.than, 0, Qt.AlignmentFlag.AlignBottom)
        self._mood_room = WIDTH - self.than.width() - CLOSE_SIZE - 40
        row.addWidget(self.mood, 0, Qt.AlignmentFlag.AlignVCenter)
        row.addStretch()
        row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        row.setContentsMargins(10, HEADER_GAP, HEADER_GAP, theme.BORDER)
        body = QVBoxLayout()
        body.setContentsMargins(MARGIN, 10, MARGIN, MARGIN)
        body.setSpacing(10)
        body.addLayout(self._tab_row())
        body.addWidget(self.pages)
        body.addLayout(self._buttons())
        layout = self._column()
        layout.addWidget(scene)
        layout.addLayout(body)

    def _arrange_full_scene(self) -> None:
        assert self.than is not None
        floor = QHBoxLayout()
        floor.setSpacing(0)
        floor.addWidget(self.than, 0, Qt.AlignmentFlag.AlignBottom)
        buttons = self._buttons()
        if self._than[1] > 1:
            buttons.setDirection(QHBoxLayout.Direction.TopToBottom)  # a grown-up Than needs the room
        buttons.setContentsMargins(4, 0, 0, MARGIN)
        buttons.setAlignment(Qt.AlignmentFlag.AlignBottom)
        floor.addLayout(buttons, 1)
        layout = self._column()
        layout.setContentsMargins(MARGIN, 10, MARGIN, 0)
        layout.setSpacing(10)
        layout.addLayout(self._mood_row())
        layout.addLayout(self._tab_row())
        layout.addWidget(self.pages)
        layout.addLayout(floor)

    def _arrange_wide(self) -> None:
        assert self.than is not None
        left = QVBoxLayout()
        self._mood_room = WIDE_LEFT - 20
        left.addWidget(self.mood, 0, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignTop)
        left.addStretch()
        left.addWidget(self.than, 0, Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignBottom)
        left.setContentsMargins(0, 0, 0, 0)
        top = QHBoxLayout()
        top.setSpacing(6)
        top.addLayout(self._tab_row(), 1)
        top.addWidget(self.close_button)
        scroll = QScrollArea()
        scroll.setObjectName("stack")
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setFixedHeight(WIDE_PAGE)
        scroll.setWidget(self.pages)
        scroll.viewport().setAutoFillBackground(False)
        right = QVBoxLayout()
        right.setSpacing(8)
        right.addLayout(top)
        right.addWidget(scroll)
        right.addLayout(self._buttons())
        side = QWidget()
        side.setFixedWidth(WIDE_LEFT)
        side.setLayout(left)
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(side)
        row.addLayout(right, 1)
        layout = self._column()
        layout.setContentsMargins(10, 10, 10, 10)
        layout.addLayout(row)

    def _column(self) -> QVBoxLayout:
        layout = QVBoxLayout(self._body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        return layout

    def _mood_row(self) -> QHBoxLayout:
        self._mood_room = self._inner - CLOSE_SIZE - HEADER_GAP
        row = QHBoxLayout()
        row.addWidget(self.mood, 0, Qt.AlignmentFlag.AlignLeft)
        row.addStretch()
        row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        return row

    # --- choosing a look ---

    def _next_look(self) -> None:
        self._choose((self._config.panel_look + 1) % len(LOOKS), self._config.panel_layout)

    def _choose(self, look: int, arrangement: int) -> None:
        if look == PLAIN_INDEX and arrangement != self._config.panel_layout:
            look = PLAIN_INDEX + 1  # the plain look has no scene to arrange
        self.look_changed.emit(look, arrangement)

    def _look_menu(self) -> QMenu:
        now = self._config
        menu = QMenu(self)
        menu.setFont(theme.font())
        menu.setStyleSheet(theme.STYLESHEET)
        for titles, chosen, choose in (
            ([look.title for look in LOOKS], now.panel_look, lambda i: self._choose(i, now.panel_layout)),
            (LAYOUTS, now.panel_layout, lambda i: self._choose(now.panel_look, i)),
        ):
            group = QActionGroup(menu)
            for i, title in enumerate(titles):
                action = menu.addAction(title)
                action.setCheckable(True)
                action.setChecked(i == chosen)
                action.triggered.connect(lambda _checked, i=i, choose=choose: choose(i))
                group.addAction(action)
            menu.addSeparator()
        return menu

    def _ask_look(self) -> None:
        """The menu takes the focus, which would otherwise close the panel."""
        menu = self._look_menu()
        self._choosing = True
        menu.exec(self.look_button.mapToGlobal(self.look_button.rect().bottomLeft()))
        menu.deleteLater()
        self.activateWindow()
        QTimer.singleShot(0, self, self._done_choosing)

    def _done_choosing(self) -> None:
        self._choosing = False

    def paintEvent(self, event: QPaintEvent) -> None:
        if self.look is PLAIN:
            return super().paintEvent(event)
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor(self.look.line))
        b = theme.BORDER
        inside = self.rect().adjusted(b, b, -b, -b)
        if self.arrangement == SCENE_ON_TOP and self.look.scene != "chest":
            painter.fillRect(inside, QColor(self.look.body))
        else:
            paint_scene(painter, inside, self.look)
        return None

    def show_than(self, anim: str, stage: int) -> None:
        """What Than is doing on the desktop."""
        if stage != self._than[1]:
            self._than = (anim, stage)
            self._build()
        self._than = (anim, stage)
        if self.than:
            self.than.show_anim(anim, stage)

    def set_config(self, config: Config) -> None:
        """The look, and thresholds for labels like "Too hot", which apply from the next update."""
        before, self._config = self._config, config
        if (config.panel_look, config.panel_layout) != (before.panel_look, before.panel_layout):
            self._build()
            if self.isVisible():
                self._fit()
        if not config.tokens:
            self._tokens = None
        self.update_tokens(self._tokens)
        self.update_claude(self._usage)

    def update_claude(self, usage: ClaudeUsage | None, now: float | None = None) -> None:
        """The latest Claude usage. Windows past their reset are dropped, as their numbers are outdated."""
        now = time.time() if now is None else now
        self._usage = usage
        missing = NO_USAGE if self._config.claude else NOT_LINKED
        _show_usage(self.claude_five_hour, usage.five_hour if usage else None, now, missing)
        _show_usage(self.claude_week, usage.week if usage else None, now, missing)
        tip = f"Updated {time.strftime('%H:%M on %d %b', time.localtime(usage.ts))}" if usage else ""
        self.claude_week.setToolTip(tip)
        self.claude_five_hour.setToolTip(tip)
        self._update_notes()

    def set_usage_problem(self, problem: str | None) -> None:
        """Why there are no limits to show, if Claude Code couldn't tell them."""
        if problem != self._usage_problem:
            self._usage_problem = problem
            self._update_notes()

    def _update_notes(self) -> None:
        help_text = "" if self._usage else self._usage_problem or ASKING if self._config.claude else LINK_HELP
        _set_note(self.claude_note, help_text, self._inner)
        report = self._tokens
        if not self._config.tokens:
            text = TOKENS_HELP
        elif report is None or not report.complete:
            text = "Counting"
        else:
            text = "" if report.claude or report.codex else NO_TOKENS
        _set_note(self.token_note, text, self._inner)
        if self.isVisible():
            self._fit()

    def update_tokens(self, report: TokenReport | None, now: float | None = None) -> None:
        now = time.time() if now is None else now
        report = report if self._config.tokens else None  # one last report can arrive after switching off
        self._tokens = report
        self.tokens.setVisible(report is not None and bool(report.claude or report.codex))
        for row, window in (
            (self.codex_five_hour, report and report.codex_five_hour),
            (self.codex_week, report and report.codex_week),
        ):
            window = current(window or None, now)
            row.setVisible(window is not None)
            _show_usage(row, window, now)
        for tool, labels in self._token_labels.items():
            used: ToolTokens | None = getattr(report, tool) if report else None
            if report and tool == "codex" and report.claude and used and not used.week.total:
                used = None  # installed but not in use
            for label in labels:
                label.setVisible(used is not None)
            if used:
                for label, tokens in zip(labels[1:], (used.session, used.today, used.week), strict=True):
                    label.setText(short_count(tokens.total))
                    label.setToolTip(token_details(tokens))
        self._update_notes()

    def show_near(self, anchor: QRect) -> None:
        """Show above `anchor`, or beside it if there's no room, always fully on screen."""
        self._anchor = anchor
        self._fit()
        self.show()
        self.raise_()
        macos.activate()
        self.activateWindow()

    def update_stats(self, snap: Snapshot, mood_text: str) -> None:
        self._snap, self._mood_text = snap, mood_text
        self.mood.setText(mood_text)
        self.mood.setVisible(bool(mood_text) or self.look is PLAIN)
        # The layout doesn't work out wrapped label heights itself when the window fits its content.
        self.mood.setFixedHeight(max(CLOSE_SIZE, self._mood_height()))
        self._update_gpu(snap)
        self._update_cpu_ram(snap)
        self._update_battery(snap)
        self._update_disk_network(snap)
        self._flow()
        if self.isVisible():  # never move a closed window: show_near() places it again
            self._fit()

    def _mood_height(self) -> int:
        if self.look is PLAIN:
            return self.mood.heightForWidth(self.mood.width())
        room = self._mood_room
        self.mood.ensurePolished()
        words = self.mood.fontMetrics().horizontalAdvance(self._mood_text) + 24
        self.mood.setFixedWidth(min(words, room))
        return self.mood.heightForWidth(min(words, room)) + 4

    def update_processes(self, procs: list[ProcInfo]) -> None:
        """Show the heaviest apps in the order given."""
        self._procs = procs[:PROC_COUNT]
        name_width = self._inner - PROC_VALUE_WIDTH - (8 if self.look is PLAIN else 32)
        for i, (name, value) in enumerate(self._proc_labels):
            if i >= len(self._procs):
                name.setText("Measuring" if i == 0 else "")
                name.setToolTip("")
                value.setText("")
                continue
            proc = self._procs[i]
            metrics = name.fontMetrics()
            name.setText(metrics.elidedText(proc.name, Qt.TextElideMode.ElideMiddle, name_width))
            name.setToolTip("" if name.text() == proc.name else proc.name)
            value.setText(self._proc_value(proc))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.close()
        else:
            super().keyPressEvent(event)

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.WindowDeactivate:
            QTimer.singleShot(0, self, self._close_if_left)  # not while the system is still switching windows
        return super().event(event)

    def setVisible(self, visible: bool) -> None:
        if macos.ON_MAC:
            self.setWindowOpacity(1.0 if visible else 0.0)
        super().setVisible(visible)
        if macos.ON_MAC and not visible:
            QTimer.singleShot(0, self, self._take_off_screen)

    def _close_if_left(self) -> None:
        if self.isVisible() and not self._choosing:  # isActiveWindow() can still be true here on a Mac
            self.close()

    def _take_off_screen(self) -> None:
        if not self.isVisible() and self.internalWinId():
            macos.take_off_screen(int(self.internalWinId()))

    def _fit(self) -> None:
        """Fit the window to its content and place it again, since the battery row can come and go."""
        if self.look is not PLAIN and self.arrangement == WIDE:
            page = self.pages.currentWidget()  # so that it scrolls no further than it has to
            self.pages.setFixedHeight(page.sizeHint().height())
        for layout in (self._body.layout() if self._body else None, self.layout()):
            if layout:
                layout.activate()
        self.adjustSize()
        if self._anchor.isNull():
            return
        anchor, area = QRect(self._anchor), screen_area(self._anchor.center())
        if anchor.top() - GAP - self.height() < area.top():
            left = anchor.left() - GAP - self.width()
            x = left if left >= area.left() else anchor.right() + 1 + GAP
            anchor = QRect(x, area.bottom() + 1, self.width(), 1)
        self.move(place_above(self.size(), anchor, area, GAP))

    # --- building the UI ---

    def _header(self) -> QFrame:
        self.mood.setFixedWidth(WIDTH - 2 * theme.BORDER - MARGIN - CLOSE_SIZE - 2 * HEADER_GAP)
        header = QFrame()
        header.setObjectName("header")
        row = QHBoxLayout(header)
        row.setContentsMargins(MARGIN, HEADER_GAP, HEADER_GAP, HEADER_GAP)
        row.setSpacing(HEADER_GAP)
        row.addWidget(self.mood)
        row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        return header

    def _buttons(self) -> QHBoxLayout:
        self.settings_button = QPushButton("Settings")
        self.incidents_button = QPushButton("Crashes")
        self.look_button = QPushButton("Look")
        self.look_button.setToolTip("Choose how this window looks")
        self.look_button.clicked.connect(self._ask_look)
        row = QHBoxLayout()
        row.setSpacing(6)
        for button, signal in (
            (self.settings_button, self.settings_requested),
            (self.incidents_button, self.incidents_requested),
        ):
            button.clicked.connect(lambda _checked, s=signal: self._leave_for(s))
            row.addWidget(button)
        row.addWidget(self.look_button)
        return row

    def _tab_row(self) -> QHBoxLayout:
        self.tab_buttons = {key: QPushButton(text) for key, text in TABS.items()}
        group = QButtonGroup(self)
        row = QHBoxLayout()
        row.setSpacing(0)
        for key, button in self.tab_buttons.items():
            button.setCheckable(True)
            button.setChecked(key == self.tab)
            button.setProperty("joined", key != "overview")
            button.clicked.connect(lambda _checked, k=key: self.show_tab(k))
            group.addButton(button)
            row.addWidget(button, 1)
        return row

    def show_tab(self, key: str) -> None:
        if key == self.tab:
            return
        self.tab = key
        self.tab_buttons[key].setChecked(True)
        self.pages.setCurrentIndex(list(TABS).index(key))
        if self.isVisible() and self.arrangement == WIDE:
            self._fit()
        self.tab_changed.emit(key)

    def _overview_page(self) -> QWidget:
        if self.look is PLAIN:
            return _page(*self._numbers, self.network)
        page = QWidget()
        self._grid = QGridLayout(page)
        self._grid.setContentsMargins(0, 0, 0, 0)
        self._grid.setSpacing(8)
        self.network.meter.hide()
        for row in (*self._numbers, self.network):
            row.setParent(page)
        return page

    def _flow(self) -> None:
        """Tiles two by two, without holes where a PC has no battery or a Mac no GPU load."""
        if self.look is PLAIN:
            return
        rows = [row for row in self._numbers if not row.isHidden()]
        if rows == self._flowing:
            return
        self._flowing = rows
        while self._grid.count():
            self._grid.takeAt(0)
        for i, row in enumerate(rows):
            last = i == len(rows) - 1 and i % 2 == 0
            self._grid.addWidget(row, i // 2, i % 2, 1, 2 if last else 1)
        self._grid.addWidget(self.network, (len(rows) + 1) // 2, 0, 1, 2)
        self._grid.setColumnStretch(0, 1)
        self._grid.setColumnStretch(1, 1)
        self._grid.setRowStretch((len(rows) + 1) // 2 + 1, 1)

    def _claude_page(self) -> QWidget:
        self.claude_note, self.token_note = (plain_label(size=12, look=self.look) for _ in range(2))
        self.claude_note.setObjectName("note")
        self.token_note.setObjectName("note")
        self.claude_button = QPushButton("Open Claude's usage page")
        self.claude_button.clicked.connect(lambda: self._leave_for(self.claude_page_requested))
        return _page(
            self.claude_five_hour,
            self.claude_week,
            self.claude_note,
            self.codex_five_hour,
            self.codex_week,
            self._token_table(),
            self.token_note,
            self.claude_button,
        )

    def _apps_page(self) -> QWidget:
        page = _page()
        layout = page.layout()
        assert isinstance(layout, QVBoxLayout)
        if self.look is PLAIN:
            layout.insertLayout(0, self._process_header())
            layout.insertLayout(1, self._process_grid())
            return page
        card = QFrame()
        card.setObjectName("card")
        inside = QVBoxLayout(card)
        inside.addLayout(self._process_header())
        inside.addLayout(self._process_grid())
        layout.insertWidget(0, card)
        return page

    def _token_table(self) -> QWidget:
        self.tokens = QFrame()
        grid = QGridLayout(self.tokens)
        grid.setContentsMargins(0, 2, 0, 0)
        if self.look is not PLAIN:
            self.tokens.setObjectName("card")
            grid.setContentsMargins(8, 6, 8, 6)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 1)
        rows = (("Tokens", "Session", "Today", "7 days"), ("Claude", "", "", ""), ("Codex", "", "", ""))
        plain, look = self.look is PLAIN, self.look
        labels = [
            [plain_label(text, bold=plain and i == 0, look=look) for text in texts]
            for i, texts in enumerate(rows)
        ]
        for i, line in enumerate(labels):
            for j, label in enumerate(line):
                if j:
                    label.setFixedWidth(TOKEN_WIDTH)
                    label.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
                grid.addWidget(label, i, j)
        labels[0][1].setToolTip(SESSION_TIP)
        self._token_labels = {"claude": labels[1], "codex": labels[2]}
        return self.tokens

    def _process_header(self) -> QHBoxLayout:
        self.sort_buttons = {"ram": QPushButton("RAM"), "cpu": QPushButton("CPU")}
        group = QButtonGroup(self)
        row = QHBoxLayout()
        row.setSpacing(0)
        row.addWidget(plain_label("Heaviest apps", bold=True, look=self.look), 1)
        for key, button in self.sort_buttons.items():
            button.setCheckable(True)
            button.setChecked(key == self.sort_by)
            button.setProperty("joined", key != "ram")
            button.setAccessibleName(f"Sort by {button.text()}")
            button.clicked.connect(lambda _checked, k=key: self._set_sort(k))
            group.addButton(button)
            row.addWidget(button)
        return row

    def _process_grid(self) -> QGridLayout:
        self._proc_labels: list[tuple[QLabel, QLabel]] = []
        grid = QGridLayout()
        grid.setColumnStretch(0, 1)
        grid.setVerticalSpacing(4)
        for i in range(PROC_COUNT):
            name, value = plain_label(look=self.look), plain_label(look=self.look)
            value.setFixedWidth(PROC_VALUE_WIDTH)
            value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(name, i, 0)
            grid.addWidget(value, i, 1)
            self._proc_labels.append((name, value))
        return grid

    # --- filling in the numbers ---

    def _update_gpu(self, snap: Snapshot) -> None:
        self.gpu_load.setVisible(snap.heat is None)
        if snap.heat is not None:
            text, state, level = HEAT_TEXTS[min(snap.heat, len(HEAT_TEXTS) - 1)]
            self.gpu_temp.title.setText("Heat")
            self.gpu_temp.show_value(text, 25 * (snap.heat + 1), state, level)
            return
        missing = GPU_RESTING if snap.plugged is False else UNREADABLE
        temp, load = snap.gpu_temp, snap.gpu_percent
        if temp is None:
            self.gpu_temp.show_missing(missing)
        elif temp >= self._config.gpu_hot:
            self.gpu_temp.show_value(f"{number(temp)} °C", temp, "Too hot", Level.BAD)
        elif temp >= self._config.gpu_warm:
            self.gpu_temp.show_value(f"{number(temp)} °C", temp, "Warm", Level.WARN)
        else:
            self.gpu_temp.show_value(f"{number(temp)} °C", temp, "Cool")
        if load is None:
            self.gpu_load.show_missing(missing)
        else:
            busy = load >= GPU_BUSY
            self.gpu_load.show_value(
                f"{number(load)}%", load, "Busy" if busy else "OK", Level.WARN if busy else Level.GOOD
            )

    def _update_cpu_ram(self, snap: Snapshot) -> None:
        cpu, ram = snap.cpu_percent, snap.ram_percent
        if cpu is None:
            self.cpu_load.show_missing()
        elif cpu >= self._config.cpu_busy:
            self.cpu_load.show_value(f"{number(cpu)}%", cpu, "Busy", Level.WARN)
        else:
            self.cpu_load.show_value(f"{number(cpu)}%", cpu, "OK")
        if ram is None:
            self.ram.show_missing()
            return
        text = f"{number(ram)}%"
        if snap.ram_used_gb is not None and snap.ram_total_gb is not None:
            text = f"{number(snap.ram_used_gb, 1)}/{number(snap.ram_total_gb, 1)} GB"
        full = ram >= self._config.ram_full
        self.ram.show_value(text, ram, "Nearly full" if full else "OK", Level.BAD if full else Level.GOOD)

    def _update_battery(self, snap: Snapshot) -> None:
        battery = snap.battery_percent
        self.battery.setVisible(battery is not None)
        if battery is None:
            return
        if snap.plugged:
            state, level = ("Charging" if battery < 100 else "Full"), Level.GOOD
        elif battery <= self._config.battery_low:
            state, level = "Low", Level.BAD
        else:
            state, level = "In use", Level.GOOD
        self.battery.show_value(f"{number(battery)}%", battery, state, level)

    def _update_disk_network(self, snap: Snapshot) -> None:
        free = snap.disk_free_percent
        if free is None:
            self.disk.show_missing()
        else:
            low = free < self._config.disk_low
            self.disk.show_value(
                f"{number(free)}%", free, "Nearly full" if low else "OK", Level.BAD if low else Level.GOOD
            )
        if snap.net_ok is None:
            self.network.show_missing()
        elif snap.net_ok:
            self.network.show_value("Connected", 100, "OK")
        else:
            self.network.show_value("Offline", 0, "Error", Level.BAD)

    def _proc_value(self, proc: ProcInfo) -> str:
        if self.sort_by == "cpu":
            return f"{number(proc.cpu_percent, 1)}%"
        if proc.ram_mb >= 1024:
            return f"{number(proc.ram_mb / 1024, 1)} GB"
        return f"{number(proc.ram_mb)} MB"

    def _set_sort(self, key: str) -> None:
        if key == self.sort_by:
            return
        self.sort_by = key
        self.update_processes(self._procs)  # switch the column now; the new list comes later
        self.sort_changed.emit(key)

    def _leave_for(self, signal: SignalInstance) -> None:
        self.close()
        signal.emit()


def _page(*widgets: QWidget) -> QWidget:
    page = QWidget()
    layout = QVBoxLayout(page)
    layout.setContentsMargins(0, 0, 0, 0)
    layout.setSpacing(8)
    for widget in widgets:
        layout.addWidget(widget)
    layout.addStretch()
    return page


def _line(*parts: QWidget | None) -> QHBoxLayout:
    """Side by side. None is the gap that takes up the rest."""
    line = QHBoxLayout()
    line.setSpacing(6)
    for part in parts:
        if part is None:
            line.addStretch()
        else:
            line.addWidget(part)
    return line


def _set_note(label: QLabel, text: str, width: int) -> None:
    """The layout doesn't work out wrapped heights itself when the window fits its content."""
    label.setWordWrap(True)
    label.setText(text)
    label.setFixedHeight(label.heightForWidth(width) if text else 0)
    label.setVisible(bool(text))


def _show_usage(row: StatRow, window: UsageWindow | None, now: float, missing: str = NO_USAGE) -> None:
    window = current(window, now)
    if window is None:
        row.show_missing(missing)
        return
    level = (
        Level.BAD if window.used >= CLAUDE_BAD else Level.WARN if window.used >= CLAUDE_WARN else Level.GOOD
    )
    left = "" if window.resets_at is None else time_left(window.resets_at - now)
    row.show_value(f"{number(window.used)}%", window.used, left, level)


def token_details(tokens: Tokens) -> str:
    parts = (("Input", tokens.fresh), ("Cached input", tokens.cached), ("Output", tokens.output))
    return "\n".join(f"{name}: {count:,}" for name, count in parts)


def time_left(seconds: float) -> str:
    """How long until the reset, kept very short."""
    minutes = max(1, round(seconds / 60))
    if minutes < 60:
        return f"{minutes} min left"
    if minutes < 48 * 60:
        return f"{round(minutes / 60)} h left"
    return f"{round(minutes / 1440)} days left"
