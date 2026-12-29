"""The crash log and the window that shows it."""

import json

import pytest

from than.core.types import CrashInfo, Snapshot
from than.monitor.incidents import Incident, IncidentKind, IncidentLog, build_incident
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
