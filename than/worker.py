"""Background thread: samples the PC, keeps the log and the session beat. All of it lives in one QThread."""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, Signal, Slot

from than.core.types import CrashInfo, Snapshot
from than.core.week import sum_up, week_start
from than.monitor.incidents import KEEP, LOOKBACK_S, IncidentKind, IncidentLog, build_incident
from than.monitor.sampler import Sampler
from than.monitor.session import SessionGuard
from than.monitor.store import Store
from than.monitor.tokens import TokenCounter

log = logging.getLogger(__name__)

PRUNE_EVERY_S = 24 * 3600
BEAT_EVERY_S = 10
APPS_EVERY_S = 300  # listing processes costs more than a sample
TOKENS_EVERY_MS = 15_000
TOKENS_CATCH_UP_MS = 500  # while old logs are still being read


class MonitorWorker(QObject):
    """Talks to the UI thread only through signals and slots."""

    sampled = Signal(object)  # Snapshot
    crashed = Signal(object)  # CrashInfo
    processes = Signal(object)  # list[ProcInfo]
    tokens = Signal(object)  # TokenReport
    week = Signal(object)  # Week
    finished = Signal()

    def __init__(self, folder: Path, sample_s: int, keep_days: int, last_error: str | None = None) -> None:
        """`last_error` is the last run's traceback, stored if that run crashed."""
        super().__init__()
        self._last_error = last_error
        self._folder = folder
        self._sample_s = sample_s
        self._keep_days = keep_days
        self._last_prune = 0.0
        self._last_beat = 0.0
        self._last_apps = time.time()  # not right at startup, when everything is busy
        self._sampler: Sampler | None = None
        self._store: Store | None = None
        self._session: SessionGuard | None = None
        self._timer: QTimer | None = None
        self._counting = False
        self._counter: TokenCounter | None = None
        self._token_timer: QTimer | None = None

    @Slot()
    def start(self) -> None:
        """Runs in the background thread: SQLite and QTimer must be created where they're used."""
        self._session = SessionGuard(self._folder)
        self._store = Store(self._folder / "history.db")
        if crash := self._session.start(time.time()):
            self._record(crash)
            self.crashed.emit(crash)
        self._sampler = Sampler()
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(self._sample_s * 1000)
        self._token_timer = QTimer(self, singleShot=True)
        self._token_timer.timeout.connect(self._count)
        self._tick()
        self.count_tokens(self._counting)

    @Slot(int, int)
    def configure(self, sample_s: int, keep_days: int) -> None:
        self._keep_days = keep_days
        if sample_s != self._sample_s:
            self._sample_s = sample_s
            if self._timer:
                self._timer.start(sample_s * 1000)

    @Slot(str)
    def fetch_processes(self, by: str) -> None:
        if self._sampler:
            self.processes.emit(self._sampler.top_processes(by=by))

    @Slot(float)
    def fetch_week(self, hot_from: float) -> None:
        if not self._store:
            return
        now = time.time()
        since = week_start(now)
        incidents = IncidentLog(self._folder / "incidents.jsonl").recent(KEEP)
        crashes = [item.ended_at for item in incidents if item.kind is IncidentKind.MACHINE]
        apps = self._store.heaviest_apps(since)
        self.week.emit(sum_up(self._store.week_rows(since), crashes, apps, hot_from, now))

    @Slot(bool)
    def count_tokens(self, on: bool) -> None:
        self._counting = on
        if self._token_timer is None:
            return  # start() calls this again
        if not on:
            self._token_timer.stop()
            self._counter = None
        elif self._counter is None:
            self._counter = TokenCounter()
            self._token_timer.start(0)

    @Slot()
    def stop(self) -> None:
        """Exit cleanly, so the next run doesn't take it for a crash."""
        if self._timer:
            self._timer.stop()
        if self._token_timer:
            self._token_timer.stop()
        for part in (self._sampler, self._store, self._session):
            if part:
                part.close()
        self._sampler = self._store = self._session = None
        self.finished.emit()

    def leave_cleanly(self) -> None:
        """Called from the UI thread at exit, as this thread may be stuck in a slow measurement."""
        if session := self._session:
            session.close()

    def mark_clean(self) -> None:
        """Called from the UI thread before Windows shuts down. If cancelled, the next beat fixes it."""
        if session := self._session:
            session.mark_clean()

    def _record(self, crash: CrashInfo) -> None:
        # The last beat can be half a minute older than the last sample, so look one minute further.
        history = self._store.recent(LOOKBACK_S + 60, crash.last_seen + 60) if self._store else []
        incident = build_incident(crash, time.time(), history, self._last_error)
        IncidentLog(self._folder / "incidents.jsonl").add(incident)

    def _count(self) -> None:
        if self._counter and self._token_timer:
            report = self._counter.scan(time.time())
            self.tokens.emit(report)
            self._token_timer.start(TOKENS_EVERY_MS if report.complete else TOKENS_CATCH_UP_MS)

    def _tick(self) -> None:
        if not (self._sampler and self._store and self._session):
            return
        snap = self._sampler.sample()
        self._store.add(snap)
        if abs(snap.ts - self._last_beat) >= BEAT_EVERY_S:
            self._session.beat(snap.ts)
            self._last_beat = snap.ts
        if abs(snap.ts - self._last_prune) >= PRUNE_EVERY_S:
            self._store.prune(self._keep_days, snap.ts)
            self._last_prune = snap.ts
        self._note_heaviest(snap)
        self.sampled.emit(snap)

    def _note_heaviest(self, snap: Snapshot) -> None:
        """For the weekly report. Not during a game, and not while the computer is left alone."""
        if snap.fullscreen or snap.idle_seconds > APPS_EVERY_S or snap.ts - self._last_apps < APPS_EVERY_S:
            return
        self._last_apps = snap.ts
        if self._sampler and self._store and (top := self._sampler.top_processes(by="ram", n=1)):
            self._store.add_heaviest(top[0].name, APPS_EVERY_S / 60, snap.ts)
