"""Types shared between layers. No Qt or psutil imports here."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class Snapshot:
    """One measurement. None means missing or unreadable, never zero."""

    ts: float  # Unix seconds
    cpu_percent: float | None = None
    cpu_temp: float | None = None  # always None for now: it needs a kernel driver, see docs/ARCHITECTURE.md
    gpu_percent: float | None = None
    gpu_temp: float | None = None
    ram_percent: float | None = None
    ram_used_gb: float | None = None
    ram_total_gb: float | None = None
    battery_percent: float | None = None
    plugged: bool | None = None
    disk_free_percent: float | None = None  # system drive
    net_ok: bool | None = None
    idle_seconds: float = 0.0  # time without keyboard or mouse input
    fullscreen: bool = False
    heat: int | None = None  # Macs only: 0 normal, 1 fair, 2 serious, 3 critical
    screens: int | None = None  # how many displays are in use


class Mood(StrEnum):
    """How Than feels. Values match animation names in assets/sprites."""

    CRASHED = "crashed"
    HOT = "hot"
    LOW_BATTERY = "lowbattery"
    RAM_FULL = "ram"
    DISK_FULL = "disk"
    NO_NETWORK = "offline"
    WARM = "warm"
    COOLED = "cooled"
    GAMING = "gaming"
    MUTED = "muted"
    CHARGING = "charging"
    BUSY = "busy"
    SLEEPING = "sleep"
    IDLE = "idle"


@dataclass(frozen=True, slots=True)
class Decision:
    """What Brain decides after each sample."""

    mood: Mood
    anim: str  # looping animation to play
    say: str | None = None  # the line to say RIGHT NOW; None if nothing is new
    urgent: bool = False  # True: shown even while muted or in a game


@dataclass(frozen=True, slots=True)
class ProcInfo:
    name: str
    pid: int
    ram_mb: float
    cpu_percent: float  # already divided by core count, 0-100


@dataclass(frozen=True, slots=True)
class CrashInfo:
    """The last run did not end cleanly."""

    last_seen: float  # Unix seconds of the last beat
    unexpected_shutdown: bool  # True: the PC itself cut out; False: maybe only the app was killed
