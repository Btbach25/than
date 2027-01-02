"""User settings, stored as JSON."""

from __future__ import annotations

import json
import logging
import os
import sys
from dataclasses import asdict, dataclass, fields
from pathlib import Path

from than.core.growth import write_json

log = logging.getLogger(__name__)

# key -> (lowest, highest)
LIMITS: dict[str, tuple[float, float]] = {
    "gpu_warm": (50, 95),
    "gpu_hot": (55, 100),
    "hot_hold_s": (0, 300),
    "warm_hold_s": (0, 300),
    "ram_full": (50, 100),
    "battery_low": (1, 60),
    "disk_low": (1, 50),
    "cpu_busy": (20, 100),
    "idle_sleep_s": (30, 7200),
    "say_cooldown_s": (30, 7200),
    "sample_s": (1, 30),
    "keep_days": (1, 365),
    "scale": (1, 3),
    "look": (0, 3),
    "panel_look": (0, 10),
    "panel_layout": (0, 2),
    "week_told": (0, 999_999),
    "water_min": (15, 240),
    "bed_at": (0, 1439),
}

MAX_POS = 100_000  # wider than any set of monitors; larger numbers overflow in Qt


@dataclass(slots=True)
class Config:
    # warning thresholds; 72/83 because RTX laptop GPUs start to throttle around 87 degrees
    gpu_warm: int = 72
    gpu_hot: int = 83
    hot_hold_s: int = 30
    warm_hold_s: int = 10
    ram_full: int = 88
    battery_low: int = 15
    disk_low: int = 10
    cpu_busy: int = 70
    # behaviour
    idle_sleep_s: int = 300
    say_cooldown_s: int = 600
    sample_s: int = 3
    keep_days: int = 30
    walk: bool = True
    muted: bool = False
    autostart: bool = False
    claude: bool = False  # linked with Claude Code
    tokens: bool = False  # count tokens from the logs of Claude Code and Codex
    # care
    water: bool = False  # remind the user to drink
    water_min: int = 60
    bedtime: bool = False
    bed_at: int = 23 * 60 + 30  # minutes after midnight
    phone: bool = False  # share numbers with the phone app on this network
    hotkey: bool = False  # a shortcut for typing an expense, Windows only
    # display
    scale: int = 2
    look: int = 0  # the form to show; 0 is always the newest one unlocked
    panel_look: int = 1  # an index of than.ui.looks.LOOKS; 0 is the plain one
    panel_layout: int = 1  # an index of than.ui.looks.LAYOUTS
    pos_x: int | None = None  # x of the feet; None means the right corner
    # memory
    week_told: int = 0  # the last week whose report was announced, such as 202701

    def sanitized(self) -> Config:
        """A copy where every value has the right type and is within limits."""
        default = Config()
        values: dict[str, object] = {}
        for f in fields(Config):
            value, base = getattr(self, f.name), getattr(default, f.name)
            if f.name == "pos_x":
                values[f.name] = value if type(value) is int and abs(value) <= MAX_POS else None
            elif type(base) is bool:
                values[f.name] = value if type(value) is bool else base
            elif type(value) not in (int, float) or value != value:
                values[f.name] = base
            else:
                low, high = LIMITS[f.name]
                values[f.name] = int(min(high, max(low, value)))
        out = Config(**values)  # type: ignore[arg-type]
        if out.gpu_hot <= out.gpu_warm:
            out.gpu_warm = max(50, out.gpu_hot - 5)
        return out


def data_dir() -> Path:
    """The data folder: %LOCALAPPDATA%\\Than, or Application Support on a Mac. Set THAN_HOME to move it."""
    if home := os.environ.get("THAN_HOME"):
        return Path(home)
    if local := os.environ.get("LOCALAPPDATA"):
        return Path(local) / "Than"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Than"
    return Path.home() / ".local" / "share" / "than"


def load_config(path: Path) -> Config:
    """Read the settings. A missing or corrupt file gives the defaults, never an error."""
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        known = {f.name for f in fields(Config)}
        return Config(**{k: v for k, v in raw.items() if k in known}).sanitized()
    except FileNotFoundError:
        return Config()
    except (OSError, ValueError, AttributeError, TypeError) as exc:
        log.warning("Could not read settings, using defaults: %s", exc)
        return Config()


def save_config(path: Path, config: Config) -> None:
    write_json(path, asdict(config.sanitized()))
