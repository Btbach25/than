"""Error catching, run in child processes because install() replaces global hooks."""

import subprocess
import sys

from than.diagnostics import take_last_crash


def run(code: str, folder) -> subprocess.CompletedProcess:
    script = (
        "import sys\nfrom pathlib import Path\nfrom than import diagnostics as d\n"
        f"folder = Path({str(folder)!r})\nd.setup_logging(folder)\nd.install(folder)\n{code}"
    )
    return subprocess.run([sys.executable, "-c", script], capture_output=True, text=True, timeout=60)


def test_python_error_is_saved_for_the_next_run(tmp_path):
    run("raise ValueError('it broke')", tmp_path)
    assert "ValueError: it broke" in take_last_crash(tmp_path)
    assert "ValueError: it broke" in (tmp_path / "than.log").read_text(encoding="utf-8")


def test_error_in_a_thread_is_saved(tmp_path):
    run("import threading\nt = threading.Thread(target=lambda: 1 / 0)\nt.start()\nt.join()", tmp_path)
    assert "ZeroDivisionError" in take_last_crash(tmp_path)


def test_native_crash_is_saved(tmp_path):
    done = run("import faulthandler\nfaulthandler._sigsegv()", tmp_path)
    assert done.returncode != 0
    assert take_last_crash(tmp_path)


def test_repeated_error_does_not_flood_the_log(tmp_path):
    run("e = ValueError('again')\nfor _ in range(500):\n    sys.excepthook(ValueError, e, None)", tmp_path)
    assert (tmp_path / "than.log").read_text(encoding="utf-8").count("ValueError: again") == 5


def test_qt_warnings_reach_the_log(tmp_path):
    run("from PySide6.QtCore import qWarning\nqWarning('qt says hi')", tmp_path)
    assert "qt says hi" in (tmp_path / "than.log").read_text(encoding="utf-8")


def test_no_crash_means_none(tmp_path):
    assert take_last_crash(tmp_path) is None
    run("pass", tmp_path)
    assert take_last_crash(tmp_path) is None


def test_unwritable_folder_still_starts(tmp_path):
    blocker = tmp_path / "file"
    blocker.write_text("")
    assert run("print('alive')", blocker / "x").stdout.strip() == "alive"
