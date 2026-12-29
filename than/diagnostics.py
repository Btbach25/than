"""Catches anything that slips through and writes it to a file: under pythonw there is no console."""

from __future__ import annotations

import faulthandler
import logging
import sys
import threading
import traceback
from logging.handlers import RotatingFileHandler
from pathlib import Path
from types import TracebackType
from typing import IO

from PySide6.QtCore import QtMsgType, qInstallMessageHandler

log = logging.getLogger("than")

CRASH_FILE = "crash.log"
MAX_REPEATS = 5  # the same error on every tick is logged only this often

_QT_LEVELS = {
    QtMsgType.QtWarningMsg: logging.WARNING,
    QtMsgType.QtCriticalMsg: logging.ERROR,
    QtMsgType.QtFatalMsg: logging.CRITICAL,
}

_crash_stream: IO[str] | None = None  # faulthandler needs the file open for the whole process
_seen: dict[str, int] = {}


def setup_logging(folder: Path) -> None:
    """Log to than.log. If the folder isn't writable the app still runs, just without a log."""
    try:
        handler: logging.Handler = RotatingFileHandler(
            folder / "than.log", maxBytes=512_000, backupCount=2, encoding="utf-8"
        )
    except OSError:
        handler = logging.NullHandler()
    logging.basicConfig(
        level=logging.INFO, handlers=[handler], format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )


def take_last_crash(folder: Path) -> str | None:
    """The error of the last run, if any. Call before install(), which opens a fresh file."""
    try:
        text = (folder / CRASH_FILE).read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return None
    return text or None


def install(folder: Path) -> None:
    """Hook up handlers for Python, threads, Qt and low-level crashes (segfaults)."""
    global _crash_stream
    sys.excepthook = _on_exception
    threading.excepthook = lambda args: _on_exception(args.exc_type, args.exc_value, args.exc_traceback)
    qInstallMessageHandler(_on_qt_message)
    try:
        _crash_stream = (folder / CRASH_FILE).open("w", encoding="utf-8")
        faulthandler.enable(_crash_stream)
    except (OSError, RuntimeError) as exc:
        log.warning("Could not enable faulthandler: %s", exc)


def _on_exception(
    kind: type[BaseException], error: BaseException | None, trace: TracebackType | None
) -> None:
    """An error in a slot doesn't stop the app, so log it and carry on."""
    if issubclass(kind, KeyboardInterrupt):
        return
    text = "".join(traceback.format_exception(kind, error, trace))
    count = _seen[text] = _seen.get(text, 0) + 1
    if count > MAX_REPEATS:
        return
    log.critical("Unhandled error:\n%s", text)
    if _crash_stream:
        try:
            _crash_stream.write(text + "\n")
            _crash_stream.flush()
        except (OSError, ValueError):
            log.debug("Could not write %s", CRASH_FILE)


def _on_qt_message(level: QtMsgType, _context: object, message: str) -> None:
    logging.getLogger("qt").log(_QT_LEVELS.get(level, logging.DEBUG), message)
