"""Crash log: one JSON line each time the PC cuts out or the app crashes.

Separate from history.db so it survives a corrupt database and isn't pruned with old samples.
"""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Iterable
from dataclasses import asdict, dataclass, fields
from enum import StrEnum
from pathlib import Path

from than.core.types import CrashInfo, Snapshot

log = logging.getLogger(__name__)

KEEP = 200  # how many recent incidents are kept
LOOKBACK_S = 600.0  # look at the 10 minutes before it
DETAIL_LIMIT = 4000
TRAIL_STEP_S = 10.0  # one point per 10 seconds is plenty for a small chart


class IncidentKind(StrEnum):
    MACHINE = "machine"  # the whole PC cut out
    APP = "app"  # only Than crashed or was killed


@dataclass(frozen=True, slots=True)
class TrailPoint:
    """The highest readings within one short step before the end."""

    before_s: float  # seconds before the end
    gpu_temp: float | None = None
    cpu_percent: float | None = None
    ram_percent: float | None = None
    heat: int | None = None  # Macs only
    screens: int | None = None


@dataclass(frozen=True, slots=True)
class Incident:
    kind: IncidentKind
    ended_at: float  # last beat before it, Unix seconds
    noticed_at: float  # when Than reopened and noticed
    gpu_temp: float | None = None  # last sample
    gpu_temp_max: float | None = None  # highest in the last 10 minutes
    gpu_percent: float | None = None
    cpu_percent: float | None = None
    ram_percent: float | None = None
    battery_percent: float | None = None
    plugged: bool | None = None
    detail: str | None = None  # traceback, only for app crashes
    screens: int | None = None
    trail: tuple[TrailPoint, ...] = ()  # the last 10 minutes, oldest first


def build_incident(crash: CrashInfo, now: float, history: Iterable[Snapshot], detail: str | None) -> Incident:
    """Join an incident with the samples just before it."""
    samples = sorted(history, key=lambda s: s.ts)
    last = samples[-1] if samples else Snapshot(ts=crash.last_seen)
    temps = [s.gpu_temp for s in samples if s.gpu_temp is not None]
    kind = IncidentKind.MACHINE if crash.unexpected_shutdown else IncidentKind.APP
    ended_at = max(crash.last_seen, last.ts)
    return Incident(
        kind=kind,
        ended_at=ended_at,
        noticed_at=now,
        gpu_temp=last.gpu_temp,
        gpu_temp_max=max(temps, default=None),
        gpu_percent=last.gpu_percent,
        cpu_percent=last.cpu_percent,
        ram_percent=last.ram_percent,
        battery_percent=last.battery_percent,
        plugged=last.plugged,
        detail=detail[-DETAIL_LIMIT:] if detail and kind is IncidentKind.APP else None,
        screens=last.screens,
        trail=build_trail(samples, ended_at),
    )


def build_trail(samples: Iterable[Snapshot], ended_at: float) -> tuple[TrailPoint, ...]:
    steps: dict[int, list[Snapshot]] = {}
    for snap in samples:
        before = ended_at - snap.ts
        if 0 <= before <= LOOKBACK_S:
            steps.setdefault(int(before // TRAIL_STEP_S), []).append(snap)
    points = []
    for step in sorted(steps, reverse=True):
        snaps = steps[step]
        highest = {
            name: max((v for s in snaps if (v := getattr(s, name)) is not None), default=None)
            for name in ("gpu_temp", "cpu_percent", "ram_percent", "heat")
        }
        points.append(TrailPoint(step * TRAIL_STEP_S, screens=snaps[-1].screens, **highest))
    return tuple(points)


class IncidentLog:
    """Reads and writes incidents.jsonl. Nothing here raises: a broken log must not break the app."""

    def __init__(self, path: Path, keep: int = KEEP) -> None:
        self._path = path
        self._keep = keep

    def add(self, incident: Incident) -> None:
        items = [*self._load(), incident][-self._keep :]
        tmp = self._path.with_suffix(".tmp")
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with tmp.open("w", encoding="utf-8") as file:
                file.writelines(json.dumps(asdict(item), ensure_ascii=False) + "\n" for item in items)
                file.flush()
                os.fsync(file.fileno())
            os.replace(tmp, self._path)
        except OSError as exc:
            log.warning("Could not write the crash log: %s", exc)

    def recent(self, limit: int = 50) -> list[Incident]:
        """Newest first."""
        return self._load()[::-1][:limit]

    def _load(self) -> list[Incident]:
        try:
            lines = self._path.read_text(encoding="utf-8", errors="replace").splitlines()
        except FileNotFoundError:
            return []
        except OSError as exc:
            log.warning("Could not read the crash log: %s", exc)
            return []
        return [item for line in lines if line.strip() and (item := _parse(line))]


def _parse(line: str) -> Incident | None:
    known = {f.name for f in fields(Incident)}
    try:
        raw = {k: v for k, v in json.loads(line).items() if k in known}
        raw["kind"] = IncidentKind(raw["kind"])
        raw["trail"] = tuple(TrailPoint(**point) for point in raw.get("trail") or ())
        raw["ended_at"], raw["noticed_at"] = float(raw["ended_at"]), float(raw["noticed_at"])
        return Incident(**raw)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        log.warning("Skipping a corrupt crash entry: %s", exc)
        return None
