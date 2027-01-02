import pytest
from PySide6.QtCore import QRect, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QLabel, QWidget

from than.core.claude import ClaudeUsage, UsageWindow
from than.core.config import LIMITS, Config
from than.core.types import ProcInfo, Snapshot
from than.ui.looks import ART, LAYOUTS, LOOKS, PLAIN
from than.ui.panel import GPU_RESTING, UNREADABLE, BlockMeter, Level, StatsPanel

FULL = Snapshot(
    ts=1,
    cpu_percent=12,
    gpu_percent=30,
    gpu_temp=60,
    ram_percent=50,
    ram_used_gb=8,
    ram_total_gb=15.9,
    battery_percent=64,
    plugged=True,
    disk_free_percent=42,
    net_ok=True,
)
NOW = 1_000_000.0
PROCS = [ProcInfo(f"app{i}.exe", i, ram_mb=3000 - i * 500, cpu_percent=i + 0.5) for i in range(9)]


@pytest.fixture
def panel(qtbot):
    widget = StatsPanel(Config())
    qtbot.addWidget(widget)
    return widget


def rows(panel):
    return [panel.gpu_temp, panel.gpu_load, panel.cpu_load, panel.ram, panel.disk, panel.network]


def test_full_snapshot(panel):
    panel.update_stats(FULL, "Feeling great")
    assert panel.mood.text() == "Feeling great"
    assert [r.value.text() for r in rows(panel)] == [
        "60 °C",
        "30%",
        "12%",
        "8.0/15.9 GB",
        "42%",
        "Connected",
    ]
    assert all(r.state.text() for r in rows(panel))
    assert (panel.battery.value.text(), panel.battery.state.text()) == ("64%", "Charging")
    assert not panel.battery.isHidden()


def test_missing_values_say_so_and_battery_disappears(panel):
    panel.update_stats(FULL, "")
    panel.update_stats(Snapshot(ts=2), "")
    assert {r.value.text() for r in rows(panel)} == {UNREADABLE}
    assert {r.meter.filled for r in rows(panel)} == {0}
    assert panel.battery.isHidden()


def test_gpu_rests_on_battery(panel):
    panel.update_stats(Snapshot(ts=1, plugged=False, battery_percent=50), "")
    assert panel.gpu_temp.value.text() == panel.gpu_load.value.text() == GPU_RESTING
    assert panel.cpu_load.value.text() == UNREADABLE


def test_zero_is_a_value_not_missing(panel):
    panel.update_stats(Snapshot(ts=1, cpu_percent=0, gpu_percent=0, battery_percent=0, plugged=False), "")
    assert panel.cpu_load.value.text() == "0%"
    assert panel.gpu_load.value.text() == "0%"
    assert panel.battery.value.text() == "0%"


@pytest.mark.parametrize(
    "snap, row, state",
    [
        (Snapshot(ts=1, gpu_temp=71.9), "gpu_temp", "Cool"),
        (Snapshot(ts=1, gpu_temp=72), "gpu_temp", "Warm"),
        (Snapshot(ts=1, gpu_temp=83), "gpu_temp", "Too hot"),
        (Snapshot(ts=1, cpu_percent=70), "cpu_load", "Busy"),
        (Snapshot(ts=1, ram_percent=88), "ram", "Nearly full"),
        (Snapshot(ts=1, disk_free_percent=9.9), "disk", "Nearly full"),
        (Snapshot(ts=1, disk_free_percent=10), "disk", "OK"),
        (Snapshot(ts=1, battery_percent=15, plugged=False), "battery", "Low"),
        (Snapshot(ts=1, battery_percent=15, plugged=True), "battery", "Charging"),
        (Snapshot(ts=1, battery_percent=100, plugged=True), "battery", "Full"),
        (Snapshot(ts=1, net_ok=False), "network", "Error"),
    ],
)
def test_state_is_written_in_words(panel, snap, row, state):
    panel.update_stats(snap, "")
    assert getattr(panel, row).state.text() == state


def test_state_follows_config(panel):
    panel.set_config(Config(gpu_warm=50, gpu_hot=55))
    panel.update_stats(FULL, "")
    assert panel.gpu_temp.state.text() == "Too hot"


@pytest.mark.parametrize(
    "percent, filled", [(None, 0), (0, 0), (1, 1), (50, 10), (100, 20), (250, 20), (-5, 0)]
)
def test_meter_blocks(qtbot, percent, filled):
    meter = BlockMeter()
    qtbot.addWidget(meter)
    meter.set_value(percent, Level.GOOD)
    assert meter.filled == filled


def test_processes_keep_order_and_stop_at_seven(panel):
    panel.update_processes(PROCS)
    texts = [(n.text(), v.text()) for n, v in panel._proc_labels]
    assert texts[0] == ("app0.exe", "2.9 GB")
    assert texts[4] == ("app4.exe", "1000 MB")
    assert len(texts) == 7
    panel.update_processes(PROCS[:1])
    assert panel._proc_labels[1][0].text() == ""


def test_long_process_name_is_elided_with_tooltip(panel):
    name = "Microsoft.Windows.ShellExperienceHost." * 4 + "exe"
    panel.update_processes([ProcInfo(name, 1, 10, 0)])
    label = panel._proc_labels[0][0]
    assert "…" in label.text() and label.toolTip() == name
    panel.show_near(QRect(400, 600, 100, 100))
    assert panel.width() == 340


def test_names_are_never_html(panel):
    panel.update_processes([ProcInfo("<b>x</b>", 1, 10, 0)])
    assert panel._proc_labels[0][0].text() == "<b>x</b>"
    assert all(label.textFormat() == Qt.TextFormat.PlainText for label in panel.findChildren(QLabel))


def test_sort_toggle(panel, qtbot):
    panel.update_processes(PROCS)
    assert panel.sort_by == "ram"
    with qtbot.waitSignal(panel.sort_changed) as signal:
        QTest.mouseClick(panel.sort_buttons["cpu"], Qt.MouseButton.LeftButton)
    assert (signal.args, panel.sort_by) == (["cpu"], "cpu")
    assert panel._proc_labels[0][1].text() == "0.5%"
    with qtbot.assertNotEmitted(panel.sort_changed):
        QTest.mouseClick(panel.sort_buttons["cpu"], Qt.MouseButton.LeftButton)
    assert panel.sort_buttons["cpu"].isChecked()


@pytest.mark.parametrize("anchor", [(0, 0), (-300, 400), (5000, 5000), (650, 690), (0, 690), (700, 300)])
def test_stays_on_screen(panel, qapp, anchor):
    panel.update_stats(FULL, "Feeling great")
    panel.show_near(QRect(*anchor, 120, 112))
    assert qapp.primaryScreen().availableGeometry().contains(panel.geometry())


def test_moves_beside_when_there_is_no_room_above(panel):
    anchor = QRect(500, 200, 120, 112)
    panel.show_near(anchor)
    assert not panel.geometry().intersects(anchor)


def test_growing_while_open_stays_above_the_anchor(panel):
    anchor = QRect(400, 680, 120, 112)
    panel.show_near(anchor)
    height = panel.height()
    panel.update_stats(
        FULL, "A sentence long enough that it has to wrap at the top of the stats panel, twice if needed"
    )
    assert panel.height() > height
    assert panel.geometry().bottom() < anchor.top()
    assert panel.mood.height() >= panel.mood.heightForWidth(panel.mood.width())


def test_escape_and_close_button(panel):
    panel.show_near(QRect(400, 600, 100, 100))
    QTest.keyClick(panel, Qt.Key.Key_Escape)
    assert not panel.isVisible()
    panel.show_near(QRect(400, 600, 100, 100))
    QTest.mouseClick(panel.close_button, Qt.MouseButton.LeftButton)
    assert not panel.isVisible()


def test_closes_when_it_loses_focus(panel, qtbot):
    panel.show_near(QRect(400, 600, 100, 100))
    other = QWidget()
    qtbot.addWidget(other)
    other.show()
    other.activateWindow()
    qtbot.waitUntil(lambda: not panel.isVisible())


def test_tabs_keep_the_panel_in_place(panel, qtbot):
    panel.update_stats(FULL, "")
    panel.update_processes(PROCS)
    panel.show_near(QRect(400, 700, 100, 100))
    before = panel.geometry()
    assert panel.ram.isVisible() and not panel._proc_labels[0][0].isVisible()
    with qtbot.waitSignal(panel.tab_changed) as sent:
        QTest.mouseClick(panel.tab_buttons["apps"], Qt.MouseButton.LeftButton)
    assert sent.args == ["apps"]
    assert panel._proc_labels[6][0].isVisible() and not panel.ram.isVisible()
    QTest.mouseClick(panel.tab_buttons["claude"], Qt.MouseButton.LeftButton)
    assert panel.claude_week.isVisible()
    assert panel.geometry() == before
    panel.close()
    panel.show_near(QRect(400, 700, 100, 100))
    assert panel.claude_week.isVisible()  # the last tab is remembered


def test_claude_tab_says_how_to_get_numbers(panel):
    assert panel.claude_week.value.text() == "Not linked"
    assert "Link with Claude" in panel.claude_note.text() and "Count tokens" in panel.token_note.text()
    panel.set_config(Config(claude=True, tokens=True))
    assert panel.claude_week.value.text() == "Not available yet"
    assert "Asking" in panel.claude_note.text()
    panel.set_usage_problem("Something to do")
    assert panel.claude_note.text() == "Something to do"
    panel.update_claude(ClaudeUsage(NOW, UsageWindow(61, NOW + 90_000), UsageWindow(34, NOW + 60)), NOW)
    assert (panel.claude_five_hour.value.text(), panel.claude_week.value.text()) == ("34%", "61%")
    assert panel.claude_note.isHidden()


def test_a_closed_panel_is_left_alone(panel):
    """On a Mac, moving a closed window could leave an empty box on the screen."""
    panel.show_near(QRect(400, 600, 100, 100))
    panel.close()
    before = panel.geometry()
    panel.update_stats(FULL, "A sentence long enough that it has to wrap at the top of the stats panel")
    assert panel.geometry() == before


def test_settings_button(panel, qtbot):
    panel.show_near(QRect(400, 600, 100, 100))
    with qtbot.waitSignal(panel.settings_requested):
        QTest.mouseClick(panel.settings_button, Qt.MouseButton.LeftButton)
    assert not panel.isVisible()


# --- looks and layouts ---

EVERY_LOOK = [(look, layout) for look in range(len(LOOKS)) for layout in range(len(LAYOUTS) if look else 1)]


def test_settings_allow_exactly_the_looks_there_are():
    assert LIMITS["panel_look"] == (0, len(LOOKS) - 1) and LIMITS["panel_layout"] == (0, len(LAYOUTS) - 1)
    assert LOOKS[0] is PLAIN
    assert all((ART / f"{look.scene}.png").exists() for look in LOOKS if look.scene)


@pytest.mark.parametrize("look, layout", EVERY_LOOK)
@pytest.mark.parametrize("stage", [1, 3])
def test_nothing_is_cut_off_in_any_look(qtbot, qapp, look, layout, stage):
    panel = StatsPanel(Config(panel_look=look, panel_layout=layout, claude=True))
    qtbot.addWidget(panel)
    panel.show_than("hot", stage)
    for snap in (FULL, Snapshot(ts=2, plugged=False, battery_percent=9)):
        panel.update_stats(snap, "The PC cut out around 23:59 on 31 Dec")
        panel.update_claude(ClaudeUsage(NOW, UsageWindow(39), UsageWindow(35)), NOW)
        for tab in ("overview", "claude", "apps"):
            panel.show_tab(tab)
            panel.show_near(QRect(400, 560, 100, 40))
            qapp.processEvents()
            for label in panel.findChildren(QLabel):
                if not label.isVisible() or not label.text():
                    continue
                inside = label.contentsRect()
                wide = label.fontMetrics().horizontalAdvance(label.text())
                assert label.wordWrap() or wide <= inside.width() + 1, label.text()
                if label.wordWrap():
                    assert label.heightForWidth(label.width()) <= label.height(), label.text()
            for button in (panel.settings_button, panel.incidents_button, panel.look_button):
                wide = button.fontMetrics().horizontalAdvance(button.text())
                assert wide <= button.width() - 4, button.text()


def test_a_click_on_than_asks_for_the_next_look(panel, qtbot):
    with qtbot.waitSignal(panel.look_changed) as signal:
        QTest.mouseClick(panel.than, Qt.MouseButton.LeftButton)
    assert signal.args == [2, 1]
    panel.set_config(Config(panel_look=len(LOOKS) - 1))
    with qtbot.waitSignal(panel.look_changed) as signal:
        QTest.mouseClick(panel.than, Qt.MouseButton.LeftButton)
    assert signal.args == [0, 1]


def test_a_new_look_keeps_everything_in_place(panel, qtbot):
    panel.update_stats(FULL, "Feeling great")
    panel.update_processes(PROCS)
    panel.show_tab("apps")
    panel.show_near(QRect(400, 560, 100, 40))
    for look, layout in ((4, 0), (0, 0), (6, 2)):
        panel.set_config(Config(panel_look=look, panel_layout=layout))
        assert panel.isVisible() and panel.tab == "apps" and panel.pages.currentIndex() == 2
        assert panel.mood.text() == "Feeling great" and panel.ram.value.text() == "8.0/15.9 GB"
        assert panel._proc_labels[0][0].text() == "app0.exe"
        assert panel.tab_buttons["apps"].isChecked()


def test_the_menu_offers_every_look_and_layout(panel, qtbot):
    actions = [a for a in panel._look_menu().actions() if not a.isSeparator()]
    assert [a.text() for a in actions] == [*(look.title for look in LOOKS), *LAYOUTS]
    assert [a.text() for a in actions if a.isChecked()] == ["Meadow", "Full scene"]
    with qtbot.waitSignal(panel.look_changed) as signal:
        actions[-1].trigger()
    assert signal.args == [1, 2]


def test_choosing_a_layout_leaves_the_plain_look(panel, qtbot):
    panel.set_config(Config(panel_look=0))
    with qtbot.waitSignal(panel.look_changed) as signal:
        panel._choose(0, 2)
    assert signal.args == [1, 2]


def test_tiles_leave_no_hole_without_a_battery(panel):
    panel.update_stats(FULL, "")
    assert panel._grid.getItemPosition(panel._grid.indexOf(panel.disk)) == (2, 1, 1, 1)
    panel.update_stats(Snapshot(ts=2), "")
    assert panel._grid.getItemPosition(panel._grid.indexOf(panel.disk)) == (2, 0, 1, 2)


def test_than_rests_while_the_panel_is_closed(panel):
    panel.show_near(QRect(400, 560, 100, 40))
    assert panel.than._timer.isActive()
    panel.close()
    assert not panel.than._timer.isActive()
