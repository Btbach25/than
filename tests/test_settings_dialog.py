from pathlib import Path

import pytest
from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QPushButton

from than.core.config import LIMITS, Config
from than.core.growth import Growth
from than.ui import theme
from than.ui.settings_dialog import SettingsDialog

LEFT = Qt.MouseButton.LeftButton


@pytest.fixture
def make_dialog(qtbot):
    def make(config=None, level=3, hours=60.0):
        dialog = SettingsDialog(config or Config(), Growth(hours * 3600, level))
        qtbot.addWidget(dialog)
        dialog.show()
        return dialog

    return make


def click(dialog, text):
    button = next(b for b in dialog.findChildren(QPushButton) if b.text() == text)
    QTest.mouseClick(button, LEFT)


def type_number(box, text):
    box.selectAll()
    QTest.keyClicks(box, text)


def test_check_boxes_show_in_dark_mode(make_dialog, qapp):
    light = qapp.palette()
    qapp.setPalette(QPalette(QColor("#202020")))
    try:
        dialog = make_dialog(Config(tokens=True, claude=False))
        assert Path(theme.CHECK).is_file()
        shades = {}
        for key in ("tokens", "claude"):
            picture = dialog._switches[key].grab().toImage()
            shades[key] = {picture.pixelColor(x, picture.height() // 2).name() for x in range(18)}
        assert theme.INK.lower() in shades["claude"] and theme.WHITE.lower() in shades["claude"]
        assert theme.INDIGO.lower() in shades["tokens"]
    finally:
        qapp.setPalette(light)


def test_unchanged_save_round_trips(make_dialog, qtbot):
    config = Config(
        gpu_warm=60,
        gpu_hot=70,
        idle_sleep_s=45,
        walk=False,
        muted=True,
        scale=3,
        look=2,
        pos_x=-12,
        keep_days=7,
    )
    dialog = make_dialog(config)
    with qtbot.waitSignal(dialog.config_changed) as signal:
        click(dialog, "Save")
    assert signal.args == [config]
    assert signal.args[0] is not config
    assert not dialog.isVisible()


def test_edits_are_saved_and_original_untouched(make_dialog, qtbot):
    config = Config()
    dialog = make_dialog(config)
    type_number(dialog._numbers["ram_full"], "75")
    QTest.mouseClick(dialog._sizes.button(2), LEFT)
    dialog._switches["autostart"].click()
    with qtbot.waitSignal(dialog.config_changed) as signal:
        click(dialog, "Save")
    saved = signal.args[0]
    assert (saved.ram_full, saved.scale, saved.autostart) == (75, 2, True)
    assert config == Config()


def test_cancel_and_escape_discard(make_dialog, qtbot):
    for leave in (lambda d: click(d, "Cancel"), lambda d: QTest.keyClick(d, Qt.Key.Key_Escape)):
        dialog = make_dialog()
        dialog._numbers["ram_full"].setValue(60)
        with qtbot.assertNotEmitted(dialog.config_changed):
            leave(dialog)
        assert not dialog.isVisible()


@pytest.mark.parametrize("key", ["gpu_warm", "hot_hold_s", "battery_low", "idle_sleep_s", "sample_s"])
def test_ranges_come_from_limits(make_dialog, key):
    box = make_dialog()._numbers[key]
    assert (box.minimum(), box.maximum()) == LIMITS[key]


def test_every_number_has_label_and_unit(make_dialog):
    for key, box in make_dialog()._numbers.items():
        assert box.accessibleName() and box.suffix().strip(), key


def test_hot_is_always_above_warm(make_dialog):
    dialog = make_dialog()
    warm, hot = dialog._numbers["gpu_warm"], dialog._numbers["gpu_hot"]
    warm.setValue(90)
    assert hot.value() == 91
    hot.setValue(60)
    assert hot.value() == 91
    warm.setValue(95)
    assert (dialog.config().gpu_warm, dialog.config().gpu_hot) == (95, 96)


def test_low_warm_keeps_hot_inside_its_limit(make_dialog):
    dialog = make_dialog(Config(gpu_warm=50, gpu_hot=55))
    assert dialog._numbers["gpu_hot"].minimum() == LIMITS["gpu_hot"][0]


def test_reset_fills_defaults_but_waits_for_save(make_dialog, qtbot):
    config = Config(gpu_warm=94, gpu_hot=99, scale=3, walk=False, pos_x=77, look=3, keep_days=9)
    dialog = make_dialog(config)
    with qtbot.assertNotEmitted(dialog.config_changed):
        click(dialog, "Reset to defaults")
    assert dialog.config() == Config(pos_x=77, keep_days=9)


def test_step_buttons(make_dialog):
    dialog = make_dialog()
    box = dialog._numbers["cpu_busy"]
    row = box.parentWidget().findChildren(QPushButton)
    plus = [b for b in row if b.text() == "+" and b.geometry().center().y() == box.geometry().center().y()]
    QTest.mouseClick(plus[0], LEFT)
    assert box.value() == 75


def test_enter_in_a_field_commits_the_typed_number(make_dialog, qtbot):
    dialog = make_dialog()
    box = dialog._numbers["battery_low"]
    type_number(box, "33")
    with qtbot.waitSignal(dialog.config_changed) as signal:
        QTest.keyClick(box, Qt.Key.Key_Return)
    assert signal.args[0].battery_low == 33


def test_broken_config_is_sanitised(make_dialog):
    dialog = make_dialog(Config(scale=9, gpu_warm=90, gpu_hot=60))
    result = dialog.config()
    assert result.scale == 3
    assert result.gpu_warm < result.gpu_hot


def test_only_unlocked_looks_can_be_picked(make_dialog, qtbot):
    dialog = make_dialog(level=2, hours=12.7)
    assert [dialog._looks.button(i).isEnabled() for i in range(4)] == [True, True, True, False]
    assert "50 hours" in dialog._looks.button(3).toolTip()
    assert dialog._growth_text() == "Level 2. Grows at 50 hours together, 12 so far."
    QTest.mouseClick(dialog._looks.button(1), LEFT)
    with qtbot.waitSignal(dialog.config_changed) as signal:
        click(dialog, "Save")
    assert signal.args[0].look == 1


def test_a_look_not_reached_yet_falls_back_to_newest(make_dialog):
    assert make_dialog(Config(look=3), level=1, hours=0).config().look == 0


def test_fully_grown_text(make_dialog):
    assert make_dialog(level=3, hours=61)._growth_text() == "Level 3, fully grown. 61 hours together."
