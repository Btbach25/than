"""Counting tokens from the logs of Claude Code and Codex. Every log here is made up."""

import json
import os
import time
from datetime import datetime

import pytest

from than.core.config import Config
from than.core.tokens import TokenReport, Tokens, ToolTokens, short_count
from than.monitor.tokens import TokenCounter
from than.ui.panel import StatsPanel
from than.worker import MonitorWorker

NOON = datetime(2026, 12, 30, 12).timestamp()
DAY = 24 * 3600
LONG = 60.0  # enough time to read everything


def stamp(ts):
    return datetime.fromtimestamp(ts).astimezone().isoformat()


def reply(ts=NOON - 60, key="m1", fresh=10, cached=100, output=5, **extra):
    usage = {"input_tokens": fresh, "cache_read_input_tokens": cached, "output_tokens": output}
    message = {"id": key, "model": "claude", "usage": usage, "content": [{"type": "text", "text": "SECRET"}]}
    return {"type": "assistant", "timestamp": stamp(ts), "requestId": "r", "message": message, **extra}


def summary(ts=NOON - 60, given=100, cached=80, output=5, total=105, limits=None):
    usage = {"input_tokens": given, "cached_input_tokens": cached, "output_tokens": output}
    info = {"last_token_usage": usage, "total_token_usage": {"total_tokens": total}}
    return other("event_msg", ts, type="token_count", info=info, rate_limits=limits)


def request(ts=NOON - 60, key="resp1", given=100, cached=80, output=5):
    usage = {"input_tokens": given, "cached_input_tokens": cached, "output_tokens": output}
    return other("token_usage_record", ts, response_id=key, session_id="s", usage=usage)


def other(kind, ts=NOON - 60, **payload):
    return {"type": kind, "timestamp": stamp(ts), "payload": payload}


@pytest.fixture
def homes(tmp_path):
    (tmp_path / "claude" / "projects").mkdir(parents=True)
    (tmp_path / "codex" / "sessions").mkdir(parents=True)
    return tmp_path


def write(path, *entries, mode="w"):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open(mode) as file:
        file.writelines(json.dumps(entry) + "\n" for entry in entries)
    os.utime(path, (NOON, NOON))
    return path


def claude_log(homes, *entries, name="a.jsonl", mode="w"):
    return write(homes / "claude" / "projects" / "p" / name, *entries, mode=mode)


def codex_log(homes, *entries, name="rollout-a.jsonl", folder="sessions/2026", mode="w"):
    return write(homes / "codex" / folder / name, *entries, mode=mode)


def counter(homes):
    return TokenCounter(homes / "claude", homes / "codex")


def test_claude_replies_are_counted_once(homes):
    claude_log(homes, reply(output=1), reply(output=5), reply(key="m2"))
    claude_log(homes, reply(output=5), name="resumed.jsonl")
    claude_log(homes, reply(key="sub"), name="session/subagents/agent.jsonl")
    assert counter(homes).scan(NOON, LONG).claude.today == Tokens(30, 300, 15)


def test_today_and_seven_days(homes):
    claude_log(homes, *(reply(NOON - n * DAY, key=f"d{n}", fresh=1, cached=0, output=0) for n in range(10)))
    claude = counter(homes).scan(NOON, LONG).claude
    assert (claude.today.total, claude.week.total) == (1, 7)


def test_a_new_day_starts_at_zero(homes):
    claude_log(homes, reply())
    count = counter(homes)
    assert count.scan(NOON, LONG).claude.today.total == 115
    claude = count.scan(NOON + DAY, LONG).claude
    assert (claude.today.total, claude.week.total) == (0, 115)
    assert count.scan(NOON + 7 * DAY, LONG).claude.week.total == 0


def test_only_new_lines_are_read(homes, monkeypatch):
    path = claude_log(homes, reply())
    count = counter(homes)
    count.scan(NOON, LONG)
    seen = []
    monkeypatch.setattr("than.monitor.tokens._load", lambda line: seen.append(line) or json.loads(line))
    count.scan(NOON, LONG)
    assert not seen
    claude_log(homes, reply(key="m2"), mode="a")
    assert count.scan(NOON, LONG).claude.today.total == 230
    assert len(seen) == 1
    with path.open("a") as file:
        file.write(json.dumps(reply(key="m3"))[:80])  # Claude is still writing this line
    assert count.scan(NOON, LONG).claude.today.total == 230


def test_a_slow_read_continues_next_time(homes):
    claude_log(homes, *(reply(key=str(n)) for n in range(5)))
    count = counter(homes)
    first = count.scan(NOON, -1.0)
    assert not first.complete and first.claude.today.total < 5 * 115
    for _ in range(6):
        last = count.scan(NOON, -1.0)
    assert last.complete and last.claude.today.total == 5 * 115


def test_broken_logs_do_no_harm(homes):
    empty = {"type": "assistant", "message": None}
    path = claude_log(homes, reply(), empty, reply(key="x", fresh="many", output=-4))
    with path.open("ab") as file:
        file.write(b'\xff\xfe "usage" "assistant"\n["usage","assistant"]\n{"usage":"assistant"\n')
        file.write(json.dumps(reply(key="y") | {"timestamp": 5}).encode() + b"\n")
    os.utime(path, (NOON, NOON))
    codex_log(
        homes, other("event_msg", type="token_count", info=None, rate_limits=[1]), other("turn_context")
    )
    report = counter(homes).scan(NOON, LONG)
    assert report.claude.today == Tokens(10, 200, 5)
    assert report.codex.today.total == 0


def test_no_logs_at_all(tmp_path):
    assert TokenCounter(tmp_path / "no", tmp_path / "nope").scan(NOON, LONG) == TokenReport()


def test_codex_summaries_are_counted_once(homes):
    codex_log(homes, summary(), summary(), summary(total=210), other("response_item"))
    assert counter(homes).scan(NOON, LONG).codex.today == Tokens(40, 160, 10)


def test_codex_requests_replace_summaries(homes):
    turn = other("turn_context", turn_id="t1")
    codex_log(homes, turn, request(), summary(), request(key="resp2"), summary(total=210))
    codex_log(homes, other("turn_context", turn_id="t2"), summary(total=315), mode="a")
    assert counter(homes).scan(NOON, LONG).codex.today == Tokens(60, 240, 15)


def test_codex_forks_skip_the_copied_start(homes):
    start = NOON - 100
    meta = other("session_meta", start, id="child", forked_from_id="parent")
    copied = summary(start + 0.1), summary(start + 0.2, total=210)
    codex_log(homes, meta, *copied, summary(start + 30, total=315))
    assert counter(homes).scan(NOON, LONG).codex.today.total == 105


def test_codex_archived_sessions_are_not_counted_twice(homes):
    path = codex_log(homes, summary())
    count = counter(homes)
    count.scan(NOON, LONG)
    path.unlink()
    codex_log(homes, summary(), folder="archived_sessions")
    assert count.scan(NOON, LONG).codex.today.total == 105


def test_codex_limits_come_from_the_newest_log(homes):
    def limits(week):
        return {
            "primary": {"used_percent": 12.0, "window_minutes": 300, "resets_at": NOON + 60},
            "secondary": {"used_percent": week, "window_minutes": 10080, "resets_at": NOON + DAY},
        }

    codex_log(homes, summary(limits=limits(40.0)))
    codex_log(homes, summary(NOON - 3600, limits=limits(30.0)), name="rollout-b.jsonl")
    codex_log(homes, summary(limits=limits(99.0) | {"limit_id": "codex_other"}), name="rollout-c.jsonl")
    report = counter(homes).scan(NOON, LONG)
    assert (report.codex_week.used, report.codex_five_hour.used) == (40.0, 12.0)
    assert report.codex_week.resets_at == NOON + DAY


def test_only_numbers_are_kept(homes):
    claude_log(homes, reply(cwd="/SECRET"), {"type": "user", "message": {"content": "SECRET"}})
    codex_log(homes, other("session_meta", id="s", cwd="/SECRET", instructions="SECRET"), summary())
    count = counter(homes)
    report = count.scan(NOON, LONG)
    assert "SECRET" not in repr((report, count._claude, count._codex, count._limits))
    assert sorted(p.name for p in homes.rglob("*") if p.is_file()) == ["a.jsonl", "rollout-a.jsonl"]


@pytest.mark.parametrize(
    ("count", "text"),
    [(0, "0"), (999, "999"), (1000, "1.0K"), (12_345, "12.3K"), (999_960, "1.0M"), (3_210_000_000, "3.2B")],
)
def test_short_counts(count, text):
    assert short_count(count) == text


def test_panel_shows_tokens_only_when_on(qtbot):
    panel = StatsPanel(Config(claude=True))
    qtbot.addWidget(panel)
    used = ToolTokens(Tokens(900), Tokens(1000, 200_000, 500), Tokens(0, 5_000_000, 0))
    report = TokenReport(claude=used, codex=ToolTokens())
    panel.update_tokens(report)
    assert panel.tokens.isHidden()
    panel.set_config(Config(claude=True, tokens=True))
    assert panel.token_note.text() == "Counting"
    panel.update_tokens(report)
    _, session, today, week = panel._token_labels["claude"]
    assert (session.text(), today.text(), week.text()) == ("900", "201.5K", "5.0M")
    assert "Cached input: 200,000" in today.toolTip()
    assert all(label.isHidden() for label in panel._token_labels["codex"])  # installed but not in use
    assert panel.token_note.isHidden()
    panel.update_tokens(TokenReport())
    assert "No Claude Code or Codex logs" in panel.token_note.text()


def test_session_is_the_running_five_hours(homes):
    hour = 3600
    times = {"old": -11, "start": -4, "later": -1}  # hours before noon
    claude_log(homes, *(reply(NOON + h * hour, key=k, cached=0, output=0) for k, h in times.items()))
    count = counter(homes)
    assert count.scan(NOON, LONG).claude.session.total == 20
    assert count.scan(NOON + 2 * hour, LONG).claude.session.total == 0  # that window is over


def test_worker_counts_only_when_asked(qtbot, tmp_path, monkeypatch):
    log = tmp_path / "claude" / "projects" / "p" / "a.jsonl"
    log.parent.mkdir(parents=True)
    log.write_text(json.dumps(reply(time.time() - 1)) + "\n")
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))
    (tmp_path / "than").mkdir()
    worker = MonitorWorker(tmp_path / "than", 30, 30)
    reports = []
    worker.tokens.connect(reports.append)
    worker.start()
    try:
        qtbot.wait(50)
        assert not reports
        with qtbot.waitSignal(worker.tokens, timeout=5000):
            worker.count_tokens(True)
        assert reports[0].claude.week.total == 115
        worker.count_tokens(False)
        assert not worker._token_timer.isActive()
    finally:
        worker.stop()
