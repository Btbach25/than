"""The PC stats panel that pops up beside Than."""

from __future__ import annotations

import time
from enum import Enum

from PySide6.QtCore import QEvent, QRect, Qt, QTimer, Signal, SignalInstance
from PySide6.QtGui import QKeyEvent, QPainter, QPaintEvent
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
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

WIDTH = 340
MARGIN = 14
HEADER_GAP = 8
GAP = 8  # distance from Than
PROC_COUNT = 7
PROC_VALUE_WIDTH = 64
CLOSE_SIZE = 28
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


HEAT_TEXTS = (
    ("Normal", "Cool", Level.GOOD),
    ("Fair", "Warm", Level.WARN),
    ("Serious", "Too hot", Level.BAD),
    ("Critical", "Too hot", Level.BAD),
)


def number(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}"


def plain_label(text: str = "", size: int = 13, bold: bool = False) -> QLabel:
    """A label that never treats its text as HTML: other software picks the process names."""
    label = QLabel(text)
    label.setTextFormat(Qt.TextFormat.PlainText)
    label.setFont(theme.font(size, bold))
    return label


class BlockMeter(QWidget):
    """A bar made of square cells."""

    BLOCKS = 20

    def __init__(self) -> None:
        super().__init__()
        self.setFixedHeight(12)
        self.filled = 0
        self._level = Level.GOOD

    def set_value(self, percent: float | None, level: Level) -> None:
        """None empties the bar. Any value above 0 shows at least one cell."""
        ratio = 0.0 if percent is None else max(0.0, min(percent, 100.0)) / 100
        self.filled = max(round(ratio * self.BLOCKS), 1 if ratio > 0 else 0)
        self._level = level
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.fillRect(self.rect(), theme.INK)
        inner = self.rect().adjusted(2, 2, -2, -2)
        painter.fillRect(inner, theme.PAPER)
        for i in range(self.filled):
            left = inner.left() + i * inner.width() // self.BLOCKS
            right = inner.left() + (i + 1) * inner.width() // self.BLOCKS
            gap = 0 if i == self.BLOCKS - 1 else 1
            painter.fillRect(left, inner.top(), right - left - gap, inner.height(), self._level.value)
            painter.fillRect(right - gap, inner.top(), gap, inner.height(), theme.INK)


class StatRow(QWidget):
    """One reading: name, value, state in words, and a bar."""

    def __init__(self, title: str) -> None:
        super().__init__()
        self.title = plain_label(title)
        self.value = plain_label(bold=True)
        self.state = plain_label(size=12)
        self.state.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.state.setFixedWidth(76)
        self.meter = BlockMeter()

        line = QHBoxLayout()
        line.setSpacing(6)
        line.addWidget(self.title)
        line.addStretch()
        line.addWidget(self.value)
        line.addWidget(self.state)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)
        layout.addLayout(line)
        layout.addWidget(self.meter)

    def show_value(self, text: str, percent: float, state: str, level: Level = Level.GOOD) -> None:
        self.value.setText(text)
        self.state.setText(state)
        self.state.show()
        self.meter.set_value(percent, level)

    def show_missing(self, reason: str = UNREADABLE) -> None:
        self.value.setText(reason)
        self.state.setText("")
        self.state.hide()
        self.meter.set_value(None, Level.GOOD)


class StatsPanel(QWidget):
    settings_requested = Signal()
    incidents_requested = Signal()
    claude_page_requested = Signal()
    sort_changed = Signal(str)  # "ram" | "cpu"
    tab_changed = Signal(str)  # a key of TABS

    def __init__(self, config: Config | None = None, parent: QWidget | None = None) -> None:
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
        self.setObjectName("panel")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
        self.setWindowTitle("PC stats")
        self.setFont(theme.font())
        self.setStyleSheet(theme.STYLESHEET)
        self.setFixedWidth(WIDTH)

        self.gpu_temp = StatRow("GPU temperature")
        self.gpu_load = StatRow("GPU load")
        self.cpu_load = StatRow("CPU load")
        self.ram = StatRow("RAM")
        self.battery = StatRow("Battery")
        self.disk = StatRow("Free disk space")
        self.network = StatRow("Network")
        self.claude_week = StatRow("This week")
        self.claude_five_hour = StatRow("Session, 5 hours")
        self.codex_week = StatRow("Codex this week")
        self.codex_five_hour = StatRow("Codex 5 hours")
        self._usage: ClaudeUsage | None = None
        self._usage_problem: str | None = None
        self._tokens: TokenReport | None = None

        self.pages = QStackedWidget()  # as tall as its tallest page, so the tabs stay put
        self.pages.addWidget(
            _page(
                self.gpu_temp,
                self.gpu_load,
                self.cpu_load,
                self.ram,
                self.battery,
                self.disk,
                self.network,
            )
        )
        self.pages.addWidget(self._claude_page())
        self.pages.addWidget(self._apps_page())

        body = QVBoxLayout()
        body.setContentsMargins(MARGIN, 10, MARGIN, MARGIN)
        body.setSpacing(10)
        body.addLayout(self._tab_row())
        body.addWidget(self.pages)
        body.addLayout(self._buttons())

        layout = QVBoxLayout(self)
        layout.setContentsMargins(theme.BORDER, theme.BORDER, theme.BORDER, theme.BORDER)
        layout.setSpacing(0)
        layout.addWidget(self._header())
        layout.addLayout(body)

        self.update_claude(None)
        self.update_tokens(None)
        self.update_stats(Snapshot(ts=0), "")
        self.update_processes([])

    def set_config(self, config: Config) -> None:
        """Thresholds for labels like "Too hot" and "Nearly full". Applies from the next update."""
        self._config = config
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
        _set_note(self.claude_note, help_text)
        report = self._tokens
        if not self._config.tokens:
            text = TOKENS_HELP
        elif report is None or not report.complete:
            text = "Counting"
        else:
            text = "" if report.claude or report.codex else NO_TOKENS
        _set_note(self.token_note, text)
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
        self.mood.setText(mood_text)
        # The layout doesn't work out wrapped label heights itself when the window fits its content.
        self.mood.setFixedHeight(max(CLOSE_SIZE, self.mood.heightForWidth(self.mood.width())))
        self._update_gpu(snap)
        self._update_cpu_ram(snap)
        self._update_battery(snap)
        self._update_disk_network(snap)
        if self.isVisible():  # never move a closed window: show_near() places it again
            self._fit()

    def update_processes(self, procs: list[ProcInfo]) -> None:
        """Show the heaviest apps in the order given."""
        self._procs = procs[:PROC_COUNT]
        name_width = WIDTH - 2 * MARGIN - PROC_VALUE_WIDTH - 12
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
            QTimer.singleShot(0, self._close_if_left)  # not while the system is still switching windows
        return super().event(event)

    def setVisible(self, visible: bool) -> None:
        if macos.ON_MAC:
            self.setWindowOpacity(1.0 if visible else 0.0)
        super().setVisible(visible)
        if macos.ON_MAC and not visible:
            QTimer.singleShot(0, self._take_off_screen)

    def _close_if_left(self) -> None:
        if self.isVisible():  # isActiveWindow() can still be true here on a Mac
            self.close()

    def _take_off_screen(self) -> None:
        if not self.isVisible() and self.internalWinId():
            macos.take_off_screen(int(self.internalWinId()))

    def _fit(self) -> None:
        """Fit the window to its content and place it again, since the battery row can come and go."""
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
        self.mood = plain_label(size=14, bold=True)
        self.mood.setWordWrap(True)
        self.mood.setFixedWidth(WIDTH - 2 * theme.BORDER - MARGIN - CLOSE_SIZE - 2 * HEADER_GAP)
        self.close_button = QPushButton("×")
        self.close_button.setFixedSize(CLOSE_SIZE, CLOSE_SIZE)
        self.close_button.setStyleSheet("padding: 0; font-size: 18px;")
        self.close_button.setAccessibleName("Close")
        self.close_button.setToolTip("Close")
        self.close_button.clicked.connect(self.close)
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
        row = QHBoxLayout()
        row.setSpacing(6)
        for button, signal in (
            (self.settings_button, self.settings_requested),
            (self.incidents_button, self.incidents_requested),
        ):
            button.clicked.connect(lambda _checked, s=signal: self._leave_for(s))
            row.addWidget(button)
        return row

    def _tab_row(self) -> QHBoxLayout:
        self.tab_buttons = {key: QPushButton(text) for key, text in TABS.items()}
        group = QButtonGroup(self)
        row = QHBoxLayout()
        row.setSpacing(0)
        for key, button in self.tab_buttons.items():
            button.setCheckable(True)
            button.setChecked(key == self.tab)
            button.setProperty("joined", key != self.tab)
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
        self.tab_changed.emit(key)

    def _claude_page(self) -> QWidget:
        self.claude_note, self.token_note = plain_label(size=12), plain_label(size=12)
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
        layout.insertLayout(0, self._process_header())
        layout.insertLayout(1, self._process_grid())
        return page

    def _token_table(self) -> QWidget:
        self.tokens = QWidget()
        grid = QGridLayout(self.tokens)
        grid.setContentsMargins(0, 2, 0, 0)
        grid.setHorizontalSpacing(4)
        grid.setVerticalSpacing(4)
        grid.setColumnStretch(0, 1)
        rows = (("Tokens", "Session", "Today", "7 days"), ("Claude", "", "", ""), ("Codex", "", "", ""))
        labels = [[plain_label(text, bold=i == 0) for text in texts] for i, texts in enumerate(rows)]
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
        row.addWidget(plain_label("Heaviest apps", bold=True), 1)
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
            name, value = plain_label(), plain_label()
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


def _set_note(label: QLabel, text: str) -> None:
    """The layout doesn't work out wrapped heights itself when the window fits its content."""
    label.setWordWrap(True)
    label.setText(text)
    label.setFixedHeight(label.heightForWidth(WIDTH - 2 * (MARGIN + theme.BORDER)) if text else 0)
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
