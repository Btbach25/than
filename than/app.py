"""Entry point: wires the monitor thread, the brain and the UI together."""

from __future__ import annotations

import logging
import os
import platform
import random
import sqlite3
import sys
import tempfile
import time
from dataclasses import replace
from pathlib import Path
from typing import Any

from PySide6.QtCore import QFileSystemWatcher, QLockFile, QObject, QPoint, Qt, QThread, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QApplication, QDialog, QMessageBox

from than import diagnostics, macos
from than.claude.connect import Outcome, connect, disconnect, is_connected, needs_repair
from than.claude.inbox import ClaudeInbox
from than.claude.usage import UsageCheck
from than.core.brain import IDLE_WEIGHTS, Brain
from than.core.care import COLLECTION, GROWTH_PER_POINT_S, Care, Food, WaterClock, bedtime_evening
from than.core.claude import ClaudeTracker, Notice
from than.core.config import Config, data_dir, load_config, save_config
from than.core.growth import Growth
from than.core.lines import (
    BED_LINES,
    COLLECTION_DONE,
    FED_LINES,
    FIXED_LINES,
    WATER_LINES,
    _for_this_computer,
    mood_text,
)
from than.core.money import Expense
from than.core.tokens import TokenReport
from than.core.types import CrashInfo, Decision, Mood, Snapshot
from than.core.week import Week, week_number
from than.ledger import Ledger
from than.monitor.autostart import is_autostart, set_autostart
from than.monitor.incidents import IncidentLog
from than.phone.server import PhoneServer
from than.phone.status import build_status
from than.ui.collection_dialog import CollectionDialog
from than.ui.expenses import ExpenseBox, ExpensesDialog, receipt_line
from than.ui.hotkey import LABEL as HOTKEY_LABEL
from than.ui.hotkey import Hotkey
from than.ui.incidents_dialog import IncidentsDialog
from than.ui.panel import StatsPanel
from than.ui.pet_window import PetWindow
from than.ui.phone_dialog import PhoneDialog
from than.ui.settings_dialog import SettingsDialog
from than.ui.sprites import SpriteBook
from than.ui.tray import Tray
from than.ui.week_dialog import WeekDialog
from than.worker import MonitorWorker

log = logging.getLogger(__name__)

IDLE_GAP_MS = (18_000, 40_000)  # from the start of one trick to the start of the next
IDLE_MIN_MS = 8_000  # every trick runs at least this long
STROLL_CHANCE = 0.2
HUNT_CHANCE = 0.2
HOTKEY_TAKEN = f"Another app already uses {HOTKEY_LABEL}. You can still add expenses from Than's menu."
WEEK_LINE = "A new week! Right-click me to see how the last one went."
HUNT_SCENES = ("sneak_", "chase_", "catch_", "miss_")
CALM_MOODS = {Mood.IDLE, Mood.CHARGING, Mood.BUSY, Mood.SLEEPING}  # these give way to Claude's news
PLAYFUL_MOODS = {Mood.IDLE, Mood.CHARGING}  # plugged in all day should still mean playtime
PROCESS_REFRESH_MS = 3_000
GROWTH_SAVE_S = 300.0  # at most this much time together is lost in a power cut
STOP_TIMEOUT_MS = 3_000
CLAUDE_POLL_MS = 1_000
USAGE_EVERY_MS = 10 * 60_000
USAGE_FRESH_S = 60.0  # when the user looks, numbers up to this old are fine
CLAUDE_USAGE_URL = "https://claude.ai/settings/usage"
CLAUDE_REPEAT_SAY_S = 5.0  # several sessions ending together get one line
HERE_LINE = "Here I am!"
CALLS = "calls"  # a second Than leaves a file in this folder to call the first one back
OWN_ACTIVATION_S = 1.0
LAUNCH_ACTIVATION_S = 4.0
GROWN_UP_LINE = "Look, I grew up! You can pick my older looks in Settings."
CLAUDE_PROBLEMS = {
    Outcome.NO_CLAUDE: "Claude was not found. Install Claude Code or the Claude app and open it once.",
    Outcome.BAD_SETTINGS: "Claude Code's settings.json could not be read, so Than left it alone.",
    Outcome.HOOK_BROKEN: "The hook command did not run. Reinstall Than, then try again.",
    Outcome.WRITE_FAILED: "Claude's settings could not be saved.",
    Outcome.OK_WITHOUT_USAGE: "Linked. Your own status line stays as it is.",
}


class ThanApp(QObject):
    """Owns the parts of the app and passes signals between them."""

    _configure_worker = Signal(int, int)
    _fetch_processes = Signal(str)
    _count_tokens = Signal(bool)
    _fetch_week = Signal(float)
    _stop_worker = Signal()

    def __init__(self, folder: Path, rng: random.Random | None = None, last_error: str | None = None) -> None:
        super().__init__()
        self._folder = folder
        self._config_path = folder / "config.json"
        self.config = load_config(self._config_path)
        self._growth_path = folder / "growth.json"
        self.growth = Growth.load(self._growth_path)
        self._growth_saved = self.growth.seconds
        self._rng = rng or random.Random()
        self._mood = Mood.IDLE
        self._mood_label = mood_text(Mood.IDLE)
        self._calm: str | None = Mood.IDLE.value  # base animation while the PC has nothing to report
        self._snap: Snapshot | None = None
        self._crash: CrashInfo | None = None
        self._crash_note: str | None = None  # when the PC cut out; stays on the panel until it closes
        self._dialog: SettingsDialog | None = None
        self._incidents: QDialog | None = None
        self._week: QDialog | None = None
        self._collection: QDialog | None = None
        self._expenses: ExpensesDialog | None = None
        self._phone: PhoneDialog | None = None
        self._tokens: TokenReport | None = None
        self.phone = PhoneServer(folder, self._phone_status, platform.node() or "PC")
        self._care_path = folder / "care.json"
        self.care = Care.load(self._care_path)
        self._water = WaterClock()
        self._ledger = Ledger(folder / "expenses.db")
        self._stopped = False

        self.brain = Brain(self.config, self._rng)
        self.claude = ClaudeTracker(self._rng)
        self._inbox = ClaudeInbox(folder)
        self._usage_check = UsageCheck(self._inbox, folder)
        self._claude_said_at = float("-inf")
        book = self._book = SpriteBook()
        self.pet = PetWindow(book, self.config, self.growth.level)
        self.panel = StatsPanel(self.config)
        self.panel.look_changed.connect(self.set_panel_look)
        self.tray = Tray(book, self)
        self.tray.set_points(self.care.points)
        self.expense_box = ExpenseBox()
        self.hotkey = Hotkey(self)
        self.tray.set_muted(self.config.muted)
        self.tray.set_stay(not self.config.walk)

        self._thread = QThread()
        self.worker = MonitorWorker(folder, self.config.sample_s, self.config.keep_days, last_error)
        self.worker.moveToThread(self._thread)

        self._idle_timer = QTimer(self, singleShot=True)
        self._process_timer = QTimer(self, interval=PROCESS_REFRESH_MS)
        self._claude_timer = QTimer(self, interval=CLAUDE_POLL_MS)
        self._usage_timer = QTimer(self, interval=USAGE_EVERY_MS)
        self._activated_at = time.monotonic() + LAUNCH_ACTIVATION_S  # launching activates it too
        self._calls = QFileSystemWatcher(self)
        self._watch_calls()
        self._calls.directoryChanged.connect(self._on_call)
        self._connect()

    def _connect(self) -> None:
        self._thread.started.connect(self.worker.start)
        self.worker.sampled.connect(self.on_snapshot)
        self.worker.crashed.connect(self.on_crash)
        self.worker.processes.connect(self.panel.update_processes)
        self.worker.tokens.connect(self.panel.update_tokens)
        self.worker.tokens.connect(self._remember_tokens)
        # Direct: stop() blocks the UI thread, so a queued signal would never arrive.
        self.worker.finished.connect(self._thread.quit, Qt.ConnectionType.DirectConnection)
        self._configure_worker.connect(self.worker.configure)
        self._fetch_processes.connect(self.worker.fetch_processes)
        self._count_tokens.connect(self.worker.count_tokens)
        self._fetch_week.connect(self.worker.fetch_week)
        self.worker.week.connect(self._show_week)
        self._stop_worker.connect(self.worker.stop)

        self.pet.petted.connect(self._on_petted)
        self.pet.clicked.connect(self.open_panel)
        self.pet.moved.connect(self._remember_position)
        self.pet.menu_requested.connect(self._show_menu)
        self.panel.settings_requested.connect(self.open_settings)
        self.panel.incidents_requested.connect(self.open_incidents)
        self.panel.claude_page_requested.connect(self._open_claude_page)
        self.panel.sort_changed.connect(self._fetch_processes)
        self.panel.tab_changed.connect(self._refresh_processes)
        self.panel.tab_changed.connect(self._look_at_usage)

        self.tray.toggle_visible.connect(self.toggle_pet)
        self.tray.open_panel.connect(self.open_panel)
        self.tray.open_settings.connect(self.open_settings)
        self.tray.open_incidents.connect(self.open_incidents)
        self.tray.open_week.connect(self.open_week)
        self.tray.open_phone.connect(self.open_phone)
        self.tray.open_collection.connect(self.open_collection)
        self.tray.open_expenses.connect(self.open_expenses)
        self.tray.add_expense.connect(self.ask_expense)
        self.tray.feed.connect(self.feed)
        self.hotkey.pressed.connect(self.ask_expense)
        self.expense_box.entered.connect(self._add_expense)
        self.tray.stay_changed.connect(self.set_stay)
        self.tray.mute_changed.connect(self.set_muted)
        self.tray.quit_requested.connect(QApplication.quit)

        self._idle_timer.timeout.connect(self._play_idle)
        self._process_timer.timeout.connect(self._refresh_processes)
        self._claude_timer.timeout.connect(self.poll_claude)
        self._usage_timer.timeout.connect(self._ask_usage)

    def start(self) -> None:
        self.tray.show()
        self.pet.show()
        self.pet.play_once("hello")
        self._thread.start()
        self._count_tokens.emit(self.config.tokens)
        self._schedule_idle()
        self._use_hotkey()
        if self.config.phone:
            self.phone.start()
        self._inbox.take(time.time())  # ignore anything that happened before Than opened
        if self.config.claude:
            if needs_repair():
                connect()
            self._claude_timer.start()
            self._usage_timer.start()
            self._ask_usage()

    def stop(self) -> bool:
        """Stop the background thread and mark a clean exit. False if the monitor is still stuck."""
        if self._stopped:
            return not self._thread.isRunning()
        self._stopped = True
        self._save_growth()
        self._save_care()
        self._claude_timer.stop()
        self._usage_timer.stop()
        self._idle_timer.stop()
        self._process_timer.stop()
        self.hotkey.set_active(False)
        self.phone.stop()
        self.expense_box.close()
        self.tray.hide()
        if not self._thread.isRunning():
            return True
        self.worker.leave_cleanly()
        self._stop_worker.emit()
        stopped = self._thread.wait(STOP_TIMEOUT_MS)
        if not stopped:
            log.warning("The monitor thread did not stop in time")
        return stopped

    def prepare_for_shutdown(self) -> None:
        """Windows is asking before shutdown. It may still be cancelled, so mark it but stop nothing."""
        self._save()
        self._save_growth()
        self.worker.mark_clean()

    # --- data from the background thread ---

    def on_snapshot(self, snap: Snapshot) -> None:
        self._snap = snap
        self._apply(snap, self.brain.update(snap))
        self._grow(snap)
        self._mention_week(snap.ts)
        self._look_after(snap)
        if self.panel.isVisible():
            self._show_than()
            self.panel.update_stats(snap, self._panel_title())
        else:
            self._crash_note = None

    def _look_after(self, snap: Snapshot) -> None:
        earned, fixed = self.care.update(snap, self.config)
        if earned:
            self.tray.set_points(self.care.points)
            self._save_care()
        water = self._water.due(snap, self.config.water_min) and self.config.water
        evening = bedtime_evening(snap.ts, self.config.bed_at) if self.config.bedtime else None
        if self.pet.isVisible():
            self._see(self.pet.anim)
        if not self._can_chat() or self._mood not in PLAYFUL_MOODS or not self.pet.isVisible():
            return  # reminders wait until the game is over
        if fixed:
            self.pet.play_once("celebrate")
            self.pet.say(FIXED_LINES[fixed])
        elif evening and evening != self.care.bed_told:
            self.care.bed_told = evening
            self._save_care()
            self._remind("bedtime", BED_LINES)
        elif water:
            self._water.reset()
            self._remind("water", WATER_LINES)

    def _remind(self, anim: str, lines: tuple[str, ...]) -> None:
        self.pet.play_once(anim, IDLE_MIN_MS)
        self.pet.say(_for_this_computer(self._rng.choice(lines)))
        self._see(anim)

    def _see(self, anim: str) -> None:
        if self.care.see(anim):
            self._save_care()
            if len(self.care.seen) == len(COLLECTION):
                self.pet.say(COLLECTION_DONE)

    def _mention_week(self, now: float) -> None:
        """Once in a new week, and only when Than has nothing else to say."""
        this_week = week_number(now)
        if this_week == self.config.week_told or self._mood is not Mood.IDLE or not self.pet.isVisible():
            return
        if self.config.week_told and self._can_chat():
            self.pet.say(WEEK_LINE)
        self.config = replace(self.config, week_told=this_week)
        self._save()

    def _grow(self, snap: Snapshot) -> None:
        away = snap.idle_seconds >= self.config.idle_sleep_s
        self.growth.spend(snap.ts, together=not away and self._mood is not Mood.HOT)
        if self.growth.ready and self._mood is Mood.IDLE and self.pet.evolve(self.growth.level):
            self.growth.level_up()
            self.pet.say(GROWN_UP_LINE)
            self._save_growth()
        elif self.growth.seconds - self._growth_saved >= GROWTH_SAVE_S:
            self._save_growth()

    def on_crash(self, info: CrashInfo) -> None:
        if not info.unexpected_shutdown:
            log.info("The app was cut off last time, but the PC was not")
            return
        self._crash = info
        self.brain.report_crash(info)

    def acknowledge_crash(self) -> None:
        if self._crash:
            self._crash = None
            self.brain.ack_crash()

    def _on_petted(self) -> None:
        self.acknowledge_crash()
        self.claude.seen()

    def _apply(self, snap: Snapshot, decision: Decision) -> None:
        self._mood = decision.mood
        self._mood_label = self._label_for(decision.mood)
        # Go by the screen, not the mood: overheating mid-game must still not block the mouse.
        self.pet.set_quiet(snap.fullscreen)
        self._calm = decision.anim if decision.mood in CALM_MOODS else None
        self.pet.set_base(self._with_claude(decision.anim, snap.ts))
        if decision.say:
            self._speak(decision)
            if decision.urgent:
                self.phone.tell(decision.mood.value, decision.say)

    def _speak(self, decision: Decision) -> None:
        """Speak in a bubble. While Than is hidden, urgent news still goes through the tray."""
        if self.pet.isVisible():
            self.pet.say(decision.say)
        elif decision.urgent:
            self.tray.showMessage("Than", decision.say, self.tray.icon())

    def _label_for(self, mood: Mood) -> str:
        if mood is Mood.CRASHED and self._crash:
            when = time.strftime("%H:%M on %d %b", time.localtime(self._crash.last_seen))
            return f"The PC cut out around {when}"
        return mood_text(mood)

    def _panel_title(self) -> str:
        return self._crash_note or self._mood_label

    # --- Claude Code ---

    def _ask_usage(self, max_age_s: float = 0.0) -> None:
        """Ask Claude Code for the limits, but don't start programs during a game or while nobody is there."""
        resting = self._mood in (Mood.GAMING, Mood.SLEEPING) or bool(self._snap and self._snap.fullscreen)
        if self.config.claude and not self._stopped and not resting:
            self._usage_check.ask(max_age_s)

    def _look_at_usage(self) -> None:
        if self.panel.isVisible() and self.panel.tab == "claude":
            self._ask_usage(USAGE_FRESH_S)

    def poll_claude(self) -> None:
        now = time.time()
        if not self._usage_check.busy:
            self.panel.set_usage_problem(self._usage_check.problem)
        if usage := self._inbox.new_usage():
            self.panel.update_claude(usage, now)
            if warning := self.claude.update_usage(usage, now, self._can_chat()):
                self._tell(warning, Notice.LIMIT)
                self.phone.tell(Notice.LIMIT.value, warning)
        for message in self._inbox.take(now):
            if notice := self.claude.handle(message):
                self._tell_phone(notice)
                self._announce(notice, now)
        self.phone.refresh()
        if self._calm:
            self.pet.set_base(self._with_claude(self._calm, now))
            if self.claude.base_anim(now) and self._is_playing():
                self.pet.stop_act()

    def _is_playing(self) -> bool:
        """Whether Than is busy with a trick or a hunt of its own, not with news or being petted."""
        return self.pet.anim in IDLE_WEIGHTS or self.pet.anim.startswith(HUNT_SCENES)

    def _with_claude(self, anim: str, now: float) -> str:
        if self._calm is None or not self.config.claude:
            return anim
        return self.claude.base_anim(now) or anim

    def _can_chat(self) -> bool:
        return not self.config.muted and not (self._snap and self._snap.fullscreen)

    def _announce(self, notice: Notice, now: float) -> None:
        if not self._can_chat() or now - self._claude_said_at < CLAUDE_REPEAT_SAY_S:
            return
        self._claude_said_at = now
        self._tell(self.claude.line_for(notice), notice)

    def _tell(self, text: str, notice: Notice) -> None:
        if self.pet.isVisible():
            if self._calm:
                self.pet.play_once(notice.value)
            self.pet.say(text)
        else:
            self.tray.showMessage("Than", text, self.tray.icon())

    def _open_claude_page(self) -> None:
        QDesktopServices.openUrl(QUrl(CLAUDE_USAGE_URL))

    def _toggle_claude(self, enabled: bool) -> bool:
        """Link or unlink, and return the real state afterwards."""
        outcome = connect() if enabled else disconnect()
        succeeded = outcome in (Outcome.OK, Outcome.OK_WITHOUT_USAGE)
        linked = enabled if succeeded else not enabled
        if linked:
            self._claude_timer.start()
            self._usage_timer.start()
            QTimer.singleShot(0, lambda: self._ask_usage(USAGE_FRESH_S))  # once the new settings apply
        else:
            self._claude_timer.stop()
            self._usage_timer.stop()
            self.claude.reset()
            self.panel.update_claude(None)
        if problem := CLAUDE_PROBLEMS.get(outcome):
            QMessageBox.information(self._dialog, "Than", problem)
        return linked

    # --- idle tricks ---

    def _schedule_idle(self) -> None:
        self._idle_timer.start(self._rng.randint(*IDLE_GAP_MS))

    def _play_idle(self) -> None:
        # No playing while Claude works, waits or has just reported.
        claude = self.config.claude and self.claude.base_anim(time.time()) is not None
        claude = claude or self.pet.anim.startswith("claude")
        if self._mood in PLAYFUL_MOODS and not claude and self.pet.isVisible():
            chance = self._rng.random()
            if self.config.walk and chance < STROLL_CHANCE:
                self.pet.stroll()
            elif chance >= STROLL_CHANCE + HUNT_CHANCE or not self.pet.hunt():
                self.pet.play_once(self.brain.next_idle(), IDLE_MIN_MS)
        self._schedule_idle()

    # --- windows and menu ---

    def open_panel(self) -> None:
        self._crash_note = self._label_for(Mood.CRASHED) if self._crash else None
        self.panel.update_claude(self.claude.usage)
        self.panel.update_stats(self._snap or Snapshot(ts=time.time()), self._panel_title())
        self._show_than()
        self._activated_at = time.monotonic()
        self.panel.show_near(self.pet.frameGeometry())
        self._look_at_usage()
        self._refresh_processes()
        self._process_timer.start()
        self.acknowledge_crash()

    def _show_than(self) -> None:
        self.panel.show_than(self.pet.base, self.config.look or self.growth.level)

    def set_panel_look(self, look: int, layout: int) -> None:
        self.apply_config(replace(self.config, panel_look=look, panel_layout=layout))

    def _refresh_processes(self) -> None:
        if not self.panel.isVisible():
            self._process_timer.stop()
        elif self.panel.tab == "apps":
            self._fetch_processes.emit(self.panel.sort_by)

    def open_settings(self) -> None:
        if self._dialog:
            self._dialog.raise_()
            self._dialog.activateWindow()
            return
        # The Run key and Claude's settings.json are the truth: config.json may be lost or stale.
        actual = replace(self.config, autostart=is_autostart(), claude=is_connected())
        self._dialog = SettingsDialog(actual, self.growth)
        self._dialog.config_changed.connect(self._apply_dialog)
        self._dialog.finished.connect(self._forget_dialog)
        self._dialog.show()
        self._activate()

    def _forget_dialog(self) -> None:
        if self._dialog:
            self._dialog.deleteLater()
            self._dialog = None

    def open_incidents(self) -> None:
        if self._incidents:
            self._incidents.close()
        dialog = IncidentsDialog(IncidentLog(self._folder / "incidents.jsonl").recent(), self._folder)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result: self._forget_incidents(dialog))
        self._incidents = dialog
        dialog.show()
        self._activate()

    def _forget_incidents(self, closed: QDialog) -> None:
        if self._incidents is closed:  # another window may already have replaced it
            self._incidents = None

    def feed(self, food: Food) -> None:
        if not self.care.buy(food):
            return
        self.growth.seconds += food.price * GROWTH_PER_POINT_S
        self.tray.set_points(self.care.points)
        self._save_growth()
        self._save_care()
        self._show_pet(True)
        self.pet.play_once(food.anim, IDLE_MIN_MS)
        self.pet.say(self._rng.choice(FED_LINES))
        self._see(food.anim)

    def open_collection(self) -> None:
        if self._collection:
            self._collection.close()
        dialog = CollectionDialog(self.care.seen, self._book, self.config.look or self.growth.level)
        dialog.play_requested.connect(lambda anim: self.pet.play_once(anim, IDLE_MIN_MS))
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result: self._forget_collection(dialog))
        self._collection = dialog
        dialog.show()
        self._activate()

    def _forget_collection(self, closed: QDialog) -> None:
        if self._collection is closed:
            self._collection = None

    # --- the phone ---

    def _remember_tokens(self, report: TokenReport) -> None:
        self._tokens = report if self.config.tokens else None

    def _phone_status(self) -> dict[str, Any]:
        now = time.time()
        state = {"claudeworking": "working", "claudewaiting": "waiting"}
        scene = self.claude.base_anim(now) if self.config.claude else None
        return build_status(
            now,
            self._snap,
            self._mood.value,
            self._mood_label,
            self.growth.level,
            state.get(scene or "", "idle") if self.config.claude else None,
            self.claude.usage if self.config.claude else None,
            self._tokens if self.config.tokens else None,
        )

    def _tell_phone(self, notice: Notice) -> None:
        """Also during a game, when Than keeps quiet on the PC. Not with Do not disturb."""
        if not self.config.muted:
            self.phone.tell(notice.value, self.claude.line_for(notice))

    def open_phone(self) -> None:
        if self._phone:
            self._phone.close()
        dialog = PhoneDialog(self.phone)
        dialog.sharing_changed.connect(self._share_with_phone)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result: self._forget_phone(dialog))
        self._phone = dialog
        dialog.show()
        self._activate()

    def _forget_phone(self, closed: QDialog) -> None:
        if self._phone is closed:
            self._phone = None

    def _share_with_phone(self, on: bool) -> None:
        if on:
            on = self.phone.start()
        else:
            self.phone.stop()
        self.config = replace(self.config, phone=on)
        self._save()

    def ask_expense(self) -> None:
        self._activated_at = time.monotonic()
        self.expense_box.show_near(self.pet.frameGeometry())
        self._activate()

    def _add_expense(self, expense: Expense) -> None:
        try:
            self._ledger.add(expense, time.time())
        except (sqlite3.Error, OSError) as exc:
            log.warning("Could not save an expense: %s", exc)
            QMessageBox.warning(None, "Than", "Could not save that expense. Is the disk full?")
            return
        if self._expenses:
            self._expenses.refresh()
        if self.pet.isVisible():
            self.pet.play_once("treat")
            self.pet.say(receipt_line(expense))

    def open_expenses(self) -> None:
        if self._expenses:
            self._expenses.raise_()
            self._expenses.activateWindow()
            return
        self._expenses = ExpensesDialog(self._ledger)
        self._expenses.add_requested.connect(self.ask_expense)
        self._expenses.finished.connect(self._forget_expenses)
        self._expenses.show()
        self._activate()

    def _forget_expenses(self) -> None:
        if self._expenses:
            self._expenses.deleteLater()
            self._expenses = None

    def _use_hotkey(self) -> None:
        if not self.hotkey.set_active(self.config.hotkey):
            log.info("Another app already uses the expense shortcut")
            self.config = replace(self.config, hotkey=False)
            self.tray.showMessage("Than", HOTKEY_TAKEN, self.tray.icon())

    def open_week(self) -> None:
        self._fetch_week.emit(float(self.config.gpu_hot))  # _show_week() gets the answer

    def _show_week(self, week: Week) -> None:
        if self._stopped:
            return
        if self._week:
            self._week.close()
        dialog = WeekDialog(week)
        dialog.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        dialog.finished.connect(lambda _result: self._forget_week(dialog))
        self._week = dialog
        dialog.show()
        self._activate()

    def _forget_week(self, closed: QDialog) -> None:
        if self._week is closed:
            self._week = None

    def _show_menu(self, pos: QPoint) -> None:
        self.tray.menu.popup(pos)

    def _watch_calls(self) -> None:
        try:
            (self._folder / CALLS).mkdir(exist_ok=True)
            self._calls.addPath(str(self._folder / CALLS))
        except OSError as exc:
            log.warning("Could not watch for calls: %s", exc)

    def _on_call(self) -> None:
        if any((self._folder / CALLS).glob("*")):
            self.come_back()

    def toggle_pet(self) -> None:
        self._show_pet(not self.pet.isVisible())

    def come_back(self) -> None:
        """The user opened Than again, so show it and wave, even if the tray icon can't be found."""
        for request in (self._folder / CALLS).glob("*"):
            request.unlink(missing_ok=True)
        log.info("Called back")
        self._show_pet(True)
        self.pet.play_once("hello")
        self.pet.say(HERE_LINE)

    def on_activation(self, state: Qt.ApplicationState) -> None:
        """macOS doesn't start an open app twice. It activates it, which also happens for our own windows."""
        ours = time.monotonic() - self._activated_at < OWN_ACTIVATION_S
        if state is Qt.ApplicationState.ApplicationActive and not ours and not self.pet.isVisible():
            self.come_back()

    def _activate(self) -> None:
        self._activated_at = time.monotonic()
        macos.activate()

    def _show_pet(self, visible: bool) -> None:
        self.pet.setVisible(visible)
        self.tray.set_pet_visible(visible)

    # --- settings ---

    def _apply_dialog(self, config: Config) -> None:
        """Keep what has no control in the dialog and may have changed while it was open."""
        if config.claude != is_connected() or config.claude != self.config.claude:
            config = replace(config, claude=self._toggle_claude(config.claude))
        now = self.config
        names = ("pos_x", "muted", "week_told", "phone", "panel_look", "panel_layout")
        kept = {name: getattr(now, name) for name in names}
        self.apply_config(replace(config, **kept))

    def set_stay(self, stay: bool) -> None:
        self.apply_config(replace(self.config, walk=not stay))
        if self._dialog:
            self._dialog.show_walk(not stay)  # or Save would bring the old choice back

    def set_muted(self, muted: bool) -> None:
        self.apply_config(replace(self.config, muted=muted))

    def apply_config(self, config: Config) -> None:
        config = config.sanitized()
        if config.autostart != is_autostart() and not set_autostart(config.autostart):
            log.warning("Could not change the startup setting")
            config = replace(config, autostart=is_autostart())
        self.config = config
        self.brain.set_config(config)
        self.pet.set_config(config)
        self.panel.set_config(config)
        self.tray.set_muted(config.muted)
        self.tray.set_stay(not config.walk)
        self._use_hotkey()
        self._configure_worker.emit(config.sample_s, config.keep_days)
        self._count_tokens.emit(config.tokens)
        self._save()

    def _remember_position(self, x: int) -> None:
        self.config = replace(self.config, pos_x=x)
        self._save()

    def _save_care(self) -> None:
        try:
            self.care.save(self._care_path)
        except OSError as exc:
            log.warning("Could not save care points: %s", exc)

    def _save_growth(self) -> None:
        self._growth_saved = self.growth.seconds
        try:
            self.growth.save(self._growth_path)
        except OSError as exc:
            log.warning("Could not save growth: %s", exc)

    def _save(self) -> None:
        try:
            save_config(self._config_path, self.config)
        except OSError as exc:
            log.warning("Could not save settings: %s", exc)


def usable_folder(folder: Path) -> Path:
    """The data folder, or a temp one if the disk is full or read-only: Than must still open."""
    try:
        folder.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryFile(dir=folder):
            return folder
    except OSError:
        return Path(tempfile.mkdtemp(prefix="than-"))


def is_already_running(lock: QLockFile) -> bool:
    """True only if another Than holds the lock. If the lock can't be made, open anyway: two beats none."""
    if lock.tryLock(100) or lock.error() != QLockFile.LockError.LockFailedError:
        return False
    has_owner, *_ = lock.getLockInfo()
    return has_owner


def call_back(folder: Path) -> None:
    """Ask the Than that is already running to show itself."""
    try:
        (folder / CALLS).mkdir(exist_ok=True)
        (folder / CALLS / str(os.getpid())).touch()
    except OSError as exc:
        log.warning("Could not call the running Than: %s", exc)


def main() -> int:
    folder = usable_folder(data_dir())
    diagnostics.setup_logging(folder)

    qt = QApplication(sys.argv)
    qt.setApplicationName("Than")
    qt.setQuitOnLastWindowClosed(False)
    qt.styleHints().setColorScheme(Qt.ColorScheme.Light)  # the windows are light, whatever the system uses
    macos.hide_from_dock()

    lock = QLockFile(str(folder / "than.lock"))
    if is_already_running(lock):
        log.info("Than is already running")
        call_back(folder)
        return 0

    last_error = diagnostics.take_last_crash(folder)
    diagnostics.install(folder)
    than = ThanApp(folder, last_error=last_error)
    if macos.ON_MAC:
        qt.applicationStateChanged.connect(than.on_activation)
    qt.commitDataRequest.connect(lambda _manager: than.prepare_for_shutdown())
    than.start()
    if "--hidden" in sys.argv:
        than.toggle_pet()
    code = qt.exec()
    if not than.stop():
        # Destroying a running QThread aborts the process. The session is already marked clean, so just leave.
        logging.shutdown()
        lock.unlock()
        os._exit(code)
    return code


if __name__ == "__main__":
    sys.exit(main())
