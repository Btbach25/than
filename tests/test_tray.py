import pytest
from PySide6.QtWidgets import QSystemTrayIcon

from than.ui.sprites import SpriteBook
from than.ui.tray import Tray


@pytest.fixture
def tray(qapp):
    return Tray(SpriteBook())


def action(tray, text):
    return next(a for a in tray.menu.actions() if a.text() == text)


def test_icon_has_the_dragon_at_every_size(tray):
    for size in (16, 24, 32, 48):
        image = tray.icon().pixmap(size, size).toImage()
        assert image.width() == size
        assert image.pixelColor(size // 2, size // 2).alpha() == 255


@pytest.mark.parametrize(
    "text, signal",
    [
        ("Hide Than", "toggle_visible"),
        ("PC stats", "open_panel"),
        ("Settings", "open_settings"),
        ("Quit", "quit_requested"),
    ],
)
def test_menu_actions(tray, qtbot, text, signal):
    with qtbot.waitSignal(getattr(tray, signal)):
        action(tray, text).trigger()


def test_user_toggles_mute(tray):
    seen = []
    tray.mute_changed.connect(seen.append)
    action(tray, "Do not disturb").trigger()
    action(tray, "Do not disturb").trigger()
    assert seen == [True, False]


def test_set_muted_does_not_echo(tray, qtbot):
    with qtbot.assertNotEmitted(tray.mute_changed):
        tray.set_muted(True)
    assert action(tray, "Do not disturb").isChecked()


def test_app_can_echo_mute_back_without_looping(tray):
    seen = []
    tray.mute_changed.connect(seen.append)
    tray.mute_changed.connect(tray.set_muted)
    action(tray, "Do not disturb").trigger()
    assert seen == [True]


def test_visible_label(tray):
    tray.set_pet_visible(False)
    assert action(tray, "Show Than")
    tray.set_pet_visible(True)
    assert action(tray, "Hide Than")


def test_only_left_click_opens_panel(tray):
    opened = []
    tray.open_panel.connect(lambda: opened.append(1))
    tray.activated.emit(QSystemTrayIcon.ActivationReason.Context)
    tray.activated.emit(QSystemTrayIcon.ActivationReason.DoubleClick)
    assert not opened
    tray.activated.emit(QSystemTrayIcon.ActivationReason.Trigger)
    assert opened == [1]
