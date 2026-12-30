"""Notices when the last run didn't end cleanly.

A normal Windows shutdown can also kill the app before close() runs. So if the PC has rebooted,
we only report an incident when the Windows event log confirms the shutdown was abnormal.
"""

from __future__ import annotations

import json
import logging
import os
import subprocess
import sys
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

import psutil

from than.core.types import CrashInfo

log = logging.getLogger(__name__)

BEAT_S = 30.0  # each beat is an fsync, so it can be sparser than sampling
BOOT_TOLERANCE_S = 60.0  # boot time is derived from the clock, so it shifts when the clock is adjusted
_QUERY_TIMEOUT_S = 5.0

# True/False if the event log could be read, None if not
ShutdownLookup = Callable[[float], bool | None]


@dataclass(slots=True)
class _Session:
    start: float
    last_beat: float
    boot_time: float
    clean: bool = False


def find_unexpected_shutdown(since: float) -> bool | None:
    """Whether the system log has an abnormal shutdown after `since`. None if it can't be read."""
    if sys.platform == "darwin":
        return _mac_shutdown_was_abnormal()
    if sys.platform != "win32":
        return None
    tool = Path(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "wevtutil.exe")  # noqa: SIM112
    try:
        command = [str(tool), "qe", "System", "/c:1", "/rd:true", "/f:xml", f"/q:{_event_query(since)}"]
        result = subprocess.run(
            command,
            capture_output=True,
            check=True,
            timeout=_QUERY_TIMEOUT_S,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, ValueError, OverflowError, subprocess.SubprocessError) as exc:
        log.warning("Could not query the Windows event log: %s", exc)
        return None
    return bool(result.stdout.strip())


def _mac_shutdown_was_abnormal() -> bool | None:
    """macOS logs a shutdown before the reboot that follows it. Two reboots in a row mean a power cut."""
    try:
        command = ["/usr/bin/last", "-n", "2", "reboot", "shutdown"]
        result = subprocess.run(command, capture_output=True, check=True, timeout=_QUERY_TIMEOUT_S, text=True)
    except (OSError, subprocess.SubprocessError) as exc:
        log.warning("Could not read the login history: %s", exc)
        return None
    events = [
        line.split()[0] for line in result.stdout.splitlines() if line.startswith(("reboot", "shutdown"))
    ]
    return events[1] == "reboot" if len(events) == 2 and events[0] == "reboot" else None


def _event_query(since: float) -> str:
    """XPath: Kernel-Power 41 (power loss, hard freeze) or EventLog 6008 (previous shutdown unexpected)."""
    stamp = datetime.fromtimestamp(since, UTC).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return (
        "*[System["
        "((Provider[@Name='Microsoft-Windows-Kernel-Power'] and EventID=41)"
        " or (Provider[@Name='EventLog'] and EventID=6008))"
        f" and TimeCreated[@SystemTime>='{stamp}']]]"
    )


class SessionGuard:
    """Keeps session.json.

    The monitor thread calls start, beat and close. Only mark_clean may come from another thread,
    because at exit the monitor may be stuck in a slow measurement.
    """

    def __init__(
        self,
        folder: Path,
        lookup: ShutdownLookup = find_unexpected_shutdown,
        boot_time: Callable[[], float] = psutil.boot_time,
    ) -> None:
        self._path = folder / "session.json"
        self._lookup = lookup
        self._boot_time = boot_time
        self._session: _Session | None = None
        self._last_write: float | None = None
        self._failing = False
        self._lock = threading.Lock()
        self._closed = False

    def start(self, now: float) -> CrashInfo | None:
        """Call once at startup. Returns what went wrong with the last run, if anything."""
        previous = self._load()
        boot = self._read_boot_time(default=previous.boot_time if previous else now)
        # The lookup can take seconds. If we exit midway, the old session is intact for next time.
        crash = None if previous is None or previous.clean else self._diagnose(previous, boot)
        with self._lock:
            if self._closed:
                return None
            self._session = _Session(start=now, last_beat=now, boot_time=boot)
            self._write(now)
        return crash

    def beat(self, now: float) -> None:
        """Report being alive. Call as often as you like; it hits the disk every BEAT_S seconds."""
        boot = self._read_boot_time(default=0.0)
        with self._lock:
            session = self._session
            if session is None:
                return
            recent = self._last_write is not None and 0 <= now - self._last_write < BEAT_S
            if recent and not session.clean:
                return
            session.last_beat = now
            session.boot_time = boot or session.boot_time
            session.clean = False  # still alive after mark_clean: that shutdown was cancelled
            self._write(now)

    def mark_clean(self) -> None:
        """Windows is about to shut down: count it as clean. If the app lives on, the next beat undoes it."""
        with self._lock:
            if self._session is not None:
                self._session.clean = True
                self._write(self._session.last_beat)

    def close(self) -> None:
        """A clean exit. Any later beat is ignored."""
        with self._lock:  # one step, or a beat could slip in between and undo it
            if self._session is not None:
                self._session.clean = True
                self._write(self._session.last_beat)
            self._closed = True
            self._session = None

    def _diagnose(self, previous: _Session, boot: float) -> CrashInfo | None:
        rebooted = abs(boot - previous.boot_time) > BOOT_TOLERANCE_S
        if not rebooted:
            return CrashInfo(last_seen=previous.last_beat, unexpected_shutdown=False)
        if self._lookup(previous.last_beat) is False:  # None: no log, so the reboot is all we know
            return None
        return CrashInfo(last_seen=previous.last_beat, unexpected_shutdown=True)

    def _read_boot_time(self, default: float) -> float:
        try:
            return self._boot_time()
        except (psutil.Error, OSError, RuntimeError) as exc:
            log.debug("Could not read boot time: %s", exc)
            return default

    def _load(self) -> _Session | None:
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            return _Session(
                start=float(raw["start"]),
                last_beat=float(raw["last_beat"]),
                boot_time=float(raw["boot_time"]),
                clean=raw["clean"] is True,
            )
        except FileNotFoundError:
            return None
        except (OSError, ValueError, KeyError, TypeError) as exc:
            log.warning("Ignoring corrupt session.json: %s", exc)
            return None

    def _write(self, now: float) -> None:
        """Temp file, fsync, rename: after a power cut the old version is still whole."""
        tmp = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with tmp.open("w", encoding="utf-8") as file:
                json.dump(asdict(self._session), file)
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp, self._path)
        except OSError as exc:
            if not self._failing:
                self._failing = True
                log.warning("Could not write session.json: %s", exc)
            return
        self._failing = False
        self._last_write = now
