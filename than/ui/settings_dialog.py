"""The settings window."""

from __future__ import annotations

import math
import sys
from dataclasses import dataclass, replace

from PySide6.QtCore import Qt, QTime, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QCheckBox,
    QDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QPushButton,
    QSpinBox,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from than import macos
from than.core.config import LIMITS, Config
from than.core.growth import HOURS_TO_REACH, Growth
from than.ui import theme
from than.ui.hotkey import LABEL as HOTKEY_LABEL
from than.ui.panel import plain_label


@dataclass(frozen=True, slots=True)
class NumberField:
    key: str  # field name in Config
    label: str
    unit: str
    step: int = 1


THRESHOLDS = (
    NumberField("gpu_warm", "GPU is warm from", " °C"),
    NumberField("warm_hold_s", "Warn after being warm for", " s", 5),
    NumberField("gpu_hot", "GPU is too hot from", " °C"),
    NumberField("hot_hold_s", "Warn after being hot for", " s", 5),
    NumberField("cpu_busy", "CPU is busy from", " %", 5),
    NumberField("ram_full", "RAM is nearly full from", " %"),
    NumberField("disk_low", "Disk is nearly full below", " %"),
    NumberField("battery_low", "Battery is low from", " %"),
)
UNUSED = {"gpu_warm", "gpu_hot"} if macos.ON_MAC else set()  # Macs report heat in levels, not °C
BEHAVIOUR = (
    NumberField("idle_sleep_s", "Than naps when you're away for", " s", 30),
    NumberField("say_cooldown_s", "Repeat the same warning after", " s", 60),
    NumberField("sample_s", "Check the PC every", " s"),
)
REMINDERS = (NumberField("water_min", "After working for", " min", 5),)
SWITCHES = (
    ("walk", "Let Than walk and hunt"),
    ("autostart", "Start at login" if macos.ON_MAC else "Start with Windows"),
)
LOOKS = ("Newest", "Baby", "Teen", "Adult")  # index = Config.look
CLAUDE_HELP = (
    "Than tells you when Claude finishes or needs you, and shows your weekly limit. "
    "This adds a few lines to the settings of Claude Code and the Claude app. "
    "Quit the Claude app before you save. Untick to remove them."
)


TOKENS_HELP = (
    "Shows tokens for today and the last 7 days, wherever you run Claude Code or Codex. "
    "Than reads the logs they keep on this computer. It takes only the numbers, never your chats or login."
)


class SettingsDialog(QDialog):
    """Edits a copy of the Config. `config_changed` fires only on Save."""

    config_changed = Signal(object)

    def __init__(self, config: Config, growth: Growth, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._original = config.sanitized()
        self._numbers: dict[str, QSpinBox] = {}
        self._switches: dict[str, QCheckBox] = {}
        self._growth = growth
        self._sizes = QButtonGroup(self)
        self._looks = QButtonGroup(self)

        self.setWindowTitle("Than settings")
        self.setFont(theme.font())
        self.setStyleSheet(theme.STYLESHEET)

        right = QVBoxLayout()
        right.addWidget(self._behaviour_group())
        right.addWidget(self._display_group())
        right.addWidget(self._care_group())
        right.addStretch()
        left = QVBoxLayout()
        left.addWidget(self._number_group("Warnings", THRESHOLDS))
        left.addWidget(self._claude_group())
        left.addStretch()
        columns = QHBoxLayout()
        columns.setSpacing(14)
        columns.addLayout(left)
        columns.addLayout(right)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(16, 8, 16, 16)
        layout.setSpacing(14)
        layout.addLayout(columns)
        layout.addLayout(self._buttons())

        self._numbers["gpu_warm"].valueChanged.connect(self._keep_hot_above_warm)
        self._fill(self._original)

    def config(self) -> Config:
        """The Config as shown; fields without a control stay as they were."""
        values: dict[str, object] = {key: box.value() for key, box in self._numbers.items()}
        values |= {key: box.isChecked() for key, box in self._switches.items()}
        at = self._bed_at.time()
        values["bed_at"] = at.hour() * 60 + at.minute()
        values["scale"] = self._sizes.checkedId()
        values["look"] = self._looks.checkedId()
        return replace(self._original, **values).sanitized()

    def show_walk(self, walk: bool) -> None:
        self._switches["walk"].setChecked(walk)

    def accept(self) -> None:
        for box in self._numbers.values():
            box.interpretText()  # a number just typed, with the cursor still in the box
        self.config_changed.emit(self.config())
        super().accept()

    def _fill(self, config: Config) -> None:
        # Open up "hot" first: its lower limit still follows the old "warm" value.
        self._numbers["gpu_hot"].setMinimum(int(LIMITS["gpu_hot"][0]))
        for key, box in self._numbers.items():
            box.setValue(getattr(config, key))
        for key, box in self._switches.items():
            box.setChecked(getattr(config, key))
        self._bed_at.setTime(QTime(config.bed_at // 60, config.bed_at % 60))
        self._sizes.button(config.scale).setChecked(True)
        look = config.look if config.look <= self._growth.level else 0
        self._looks.button(look).setChecked(True)

    def _keep_hot_above_warm(self, warm: int) -> None:
        """Raising "warm" pushes "hot" up with it, and "hot" can't go below "warm"."""
        self._numbers["gpu_hot"].setMinimum(max(int(LIMITS["gpu_hot"][0]), warm + 1))

    def _number_group(self, title: str, specs: tuple[NumberField, ...]) -> QGroupBox:
        group = QGroupBox(title)
        form = QFormLayout(group)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.setFormAlignment(Qt.AlignmentFlag.AlignTop)
        form.setHorizontalSpacing(16)
        form.setVerticalSpacing(8)
        for spec in specs:
            box = QSpinBox()
            low, high = LIMITS[spec.key]
            box.setRange(int(low), int(high))
            box.setSingleStep(spec.step)
            box.setSuffix(spec.unit)
            box.setFixedSize(92, 28)
            box.setAlignment(Qt.AlignmentFlag.AlignCenter)
            box.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
            box.setAccessibleName(spec.label)
            self._numbers[spec.key] = box
            form.addRow(spec.label, self._with_step_buttons(box))
            form.setRowVisible(form.rowCount() - 1, spec.key not in UNUSED)
        return group

    def _with_step_buttons(self, box: QSpinBox) -> QHBoxLayout:
        """A number between minus and plus buttons, easier to hit than QSpinBox's tiny arrows."""
        row = QHBoxLayout()
        row.setSpacing(4)
        for text, move in (("−", box.stepDown), ("+", box.stepUp)):
            button = QPushButton(text)
            button.setObjectName("step")
            button.setFixedSize(28, 28)
            button.setAutoRepeat(True)
            button.setAutoDefault(False)
            button.setFocusPolicy(Qt.FocusPolicy.NoFocus)  # keyboards have the arrow keys
            button.clicked.connect(move)
            row.addWidget(button)
        row.insertWidget(1, box)
        return row

    def _behaviour_group(self) -> QGroupBox:
        group = self._number_group("Behaviour", BEHAVIOUR)
        form = group.layout()
        assert isinstance(form, QFormLayout)
        for key, label in SWITCHES:
            box = QCheckBox(label)
            self._switches[key] = box
            form.addRow(box)
        return group

    def _display_group(self) -> QGroupBox:
        low, high = LIMITS["scale"]
        sizes = {size: f"{size}x" for size in range(int(low), int(high) + 1)}
        size_row = self._choice_row(self._sizes, sizes, "Size")
        look_row = self._choice_row(self._looks, dict(enumerate(LOOKS)), "Look")
        for level, hours in HOURS_TO_REACH.items():
            if level > self._growth.level:
                button = self._looks.button(level)
                button.setEnabled(False)
                button.setToolTip(f"Unlocks after {hours} hours together")
        group = QGroupBox("Display")
        form = QFormLayout(group)
        form.setLabelAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        form.addRow("Size", size_row)
        form.addRow("Look", look_row)
        form.addRow(plain_label(self._growth_text(), size=12))
        return group

    @staticmethod
    def _choice_row(group: QButtonGroup, choices: dict[int, str], name: str) -> QHBoxLayout:
        """A row of joined buttons where exactly one is on."""
        row = QHBoxLayout()
        row.setSpacing(0)
        for i, (value, text) in enumerate(choices.items()):
            button = QPushButton(text)
            button.setCheckable(True)
            button.setAutoDefault(False)
            button.setAccessibleName(f"{name} {text}")
            button.setProperty("joined", i > 0)
            group.addButton(button, value)
            row.addWidget(button)
        return row

    def _growth_text(self) -> str:
        level, hours = self._growth.level, math.floor(self._growth.hours)
        goal = self._growth.hours_to_next
        if goal is None:
            return f"Level {level}, fully grown. {hours} hours together."
        return f"Level {level}. Grows at {goal} hours together, {min(hours, goal)} so far."

    def _care_group(self) -> QGroupBox:
        group = self._number_group("Reminders", REMINDERS)
        form = group.layout()
        assert isinstance(form, QFormLayout)
        for row, (key, label) in enumerate(
            (("water", "Remind me to drink water"), ("bedtime", "Tell me when to sleep"))
        ):
            box = QCheckBox(label)
            self._switches[key] = box
            form.insertRow(row * 2, box)
        self._bed_at = QTimeEdit()
        self._bed_at.setDisplayFormat("HH:mm")
        self._bed_at.setFixedSize(92, 28)
        self._bed_at.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._bed_at.setButtonSymbols(QTimeEdit.ButtonSymbols.NoButtons)
        self._bed_at.setAccessibleName("Bedtime")
        form.addRow("Bedtime", self._bed_at)
        self._switches["hotkey"] = QCheckBox(f"Add an expense anywhere with {HOTKEY_LABEL}")
        form.addRow(self._switches["hotkey"])
        form.setRowVisible(form.rowCount() - 1, sys.platform == "win32")
        return group

    def _claude_group(self) -> QGroupBox:
        group = QGroupBox("Claude and Codex")
        layout = QVBoxLayout(group)
        for key, label, text in (
            ("claude", "Link with Claude", CLAUDE_HELP),
            ("tokens", "Count tokens", TOKENS_HELP),
        ):
            box = QCheckBox(label)
            self._switches[key] = box
            help_text = plain_label(text, size=12)
            help_text.setWordWrap(True)
            layout.addWidget(box)
            layout.addWidget(help_text)
        return group

    def _buttons(self) -> QHBoxLayout:
        reset = QPushButton("Reset to defaults")
        reset.setAutoDefault(False)
        reset.clicked.connect(lambda: self._fill(Config()))
        cancel = QPushButton("Cancel")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        save = QPushButton("Save")
        save.setObjectName("primary")
        save.setDefault(True)
        save.clicked.connect(self.accept)
        row = QHBoxLayout()
        row.addWidget(reset)
        row.addStretch()
        row.addWidget(cancel)
        row.addWidget(save)
        return row
