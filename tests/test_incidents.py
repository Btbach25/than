"""The crash log and the window that shows it."""

import json

import pytest

from than.core.types import CrashInfo, Snapshot
from than.monitor.incidents import Incident, IncidentKind, IncidentLog, build_incident
from than.ui.charts import TrailChart
from than.ui.incidents_dialog import EMPTY_TEXT, IncidentsDialog, describe

MACHINE = CrashInfo(last_seen=1000.0, unexpected_shutdown=True)
APP = CrashInfo(last_seen=1000.0, unexpected_shutdown=False)


def make(n: float = 1.0, kind: IncidentKind = IncidentKind.MACHINE, **extra) -> Incident:
    return Incident(kind=kind, ended_at=n, noticed_at=n + 5, **extra)


@pytest.fixture
def journal(tmp_path):
    return IncidentLog(tmp_path / "incidents.jsonl", keep=5)


def test_incident_takes_the_last_sample_and_the_peak_temperature():
    history = [Snapshot(ts=990, gpu_temp=91), Snapshot(ts=999, gpu_temp=80, ram_percent=70, plugged=True)]
    incident = build_incident(MACHINE, 2000.0, reversed(history), detail="unrelated")
    assert (incident.kind, incident.gpu_temp, incident.gpu_temp_max) == (IncidentKind.MACHINE, 80, 91)
    assert (incident.ram_percent, incident.ended_at, incident.noticed_at) == (70, 1000.0, 2000.0)
    assert incident.detail is None  # an app traceback says nothing about why the PC died


def test_last_sample_newer_than_the_last_beat_gives_a_better_time():
    assert build_incident(MACHINE, 2000.0, [Snapshot(ts=1021)], None).ended_at == 1021


def test_incident_without_any_history():
    incident = build_incident(APP, 2000.0, [], detail="x" * 9000)
    assert incident.kind is IncidentKind.APP and incident.gpu_temp_max is None
    assert len(incident.detail) == 4000


def test_round_trip_newest_first_and_capped(journal):
    for n in range(8):
        journal.add(make(n, detail="lỗi có dấu"))
    assert [i.ended_at for i in journal.recent()] == [7, 6, 5, 4, 3]
    assert [i.ended_at for i in journal.recent(2)] == [7, 6]
    assert journal.recent()[0].kind is IncidentKind.MACHINE


def test_missing_file_is_empty(journal):
    assert journal.recent() == []


@pytest.mark.parametrize(
    "bad", ["{broken", "[]", "null", '{"kind": "ufo", "ended_at": 1, "noticed_at": 1}', "{}"]
)
def test_bad_lines_are_skipped(journal, tmp_path, bad):
    journal.add(make(1))
    path = tmp_path / "incidents.jsonl"
    path.write_text(path.read_text(encoding="utf-8") + bad + "\n", encoding="utf-8")
    journal.add(make(2))
    assert [i.ended_at for i in journal.recent()] == [2, 1]


def test_fields_from_a_newer_version_are_ignored(journal, tmp_path):
    line = {"kind": "app", "ended_at": 3, "noticed_at": 4, "mau_sac": "đỏ"}
    (tmp_path / "incidents.jsonl").write_text(json.dumps(line), encoding="utf-8")
    assert journal.recent()[0].kind is IncidentKind.APP


def test_unwritable_folder_does_not_raise(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("")
    log = IncidentLog(blocker / "incidents.jsonl")
    log.add(make())
    assert log.recent() == []


def test_describe_skips_missing_values():
    assert describe(make()) == "No readings from just before it."
    text = describe(make(gpu_temp=80, gpu_temp_max=91, battery_percent=50, plugged=False))
    assert text == "GPU 80 °C, peaked at 91 °C in the last 10 minutes; battery 50%, on battery"


def test_dialog_shows_rows_or_an_empty_message(qtbot, tmp_path):
    from PySide6.QtWidgets import QFrame, QLabel

    empty = IncidentsDialog([], tmp_path)
    qtbot.addWidget(empty)
    assert EMPTY_TEXT in [label.text() for label in empty.findChildren(QLabel)]

    dialog = IncidentsDialog([make(1), make(-1e30, IncidentKind.APP, detail="A\nValueError: x")], tmp_path)
    qtbot.addWidget(dialog)
    assert len(dialog.findChildren(QFrame, "incident")) == 2
    texts = [label.text() for label in dialog.findChildren(QLabel)]
    assert "ValueError: x" in texts and "Unknown time" in texts


def machine_dying():
    """Ten minutes of samples, with a screen unplugged three minutes before the end."""
    return [
        Snapshot(ts=400 + i * 3, gpu_temp=60 + i / 10, ram_percent=50, screens=2 if i < 140 else 1)
        for i in range(201)
    ]


def test_the_last_ten_minutes_are_kept_with_the_crash(journal):
    journal.add(build_incident(MACHINE, 2000.0, machine_dying(), None))
    trail = journal.recent()[0].trail
    assert 55 <= len(trail) <= 61
    assert trail[0].before_s > trail[-1].before_s == 0
    assert trail[-1].gpu_temp == 80 and trail[-1].cpu_percent is None


def test_a_screen_unplugged_just_before_is_mentioned():
    text = describe(build_incident(MACHINE, 2000.0, machine_dying(), None))
    assert "1 screen, changed from 2 about 3 min before" in text


def test_the_chart_describes_itself_and_draws_gaps(qtbot):
    points = [
        p for p in build_incident(MACHINE, 2000.0, machine_dying(), None).trail if not 100 < p.before_s < 200
    ]
    chart = TrailChart(points)
    qtbot.addWidget(chart)
    chart.resize(400, 140)
    assert [line.label for line in chart.lines] == ["GPU", "RAM"]  # nothing is known about the CPU
    assert "GPU: 80 °C at the end, 80 at most" in chart.toolTip()
    assert not chart.grab().isNull()


def test_old_entries_without_a_trail_still_open(journal, tmp_path):
    (tmp_path / "incidents.jsonl").write_text('{"kind": "machine", "ended_at": 1, "noticed_at": 2}\n')
    assert journal.recent()[0].trail == ()
