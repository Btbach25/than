"""How Than grows up: hours spent together unlock new forms."""

from __future__ import annotations

import json
import logging
import math
import os
from pathlib import Path

log = logging.getLogger(__name__)

HOURS_TO_REACH = {2: 10, 3: 50}  # level -> hours together
MAX_LEVEL = max(HOURS_TO_REACH)
MAX_STEP_S = 60.0  # a longer gap between samples means the PC was asleep


def write_json(path: Path, data: dict[str, object]) -> None:
    """Write a temp file, fsync, then rename, so a power cut can't leave half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as file:
        json.dump(data, file, indent=2)
        file.flush()
        os.fsync(file.fileno())
    os.replace(tmp, path)


class Growth:
    """Time spent together, and the level Than has really reached.

    `level` only moves in `level_up`, once the user can actually watch it happen.
    """

    def __init__(self, seconds: float = 0.0, level: int = 1) -> None:
        self.seconds = seconds
        self.level = level
        self._last_ts: float | None = None

    @property
    def hours(self) -> float:
        return self.seconds / 3600

    @property
    def hours_to_next(self) -> int | None:
        """Total hours the next level needs, or None at the top."""
        return HOURS_TO_REACH.get(self.level + 1)

    @property
    def ready(self) -> bool:
        goal = self.hours_to_next
        return goal is not None and self.hours >= goal

    def spend(self, ts: float, together: bool) -> None:
        """Count the time since the last sample. Hours away or overheating don't count."""
        elapsed = 0.0 if self._last_ts is None else ts - self._last_ts
        self._last_ts = ts
        if together and 0 < elapsed <= MAX_STEP_S:
            self.seconds += elapsed

    def level_up(self) -> int:
        """Move up one level and return the level Than came from."""
        before = self.level
        self.level = min(MAX_LEVEL, before + 1)
        return before

    @classmethod
    def load(cls, path: Path) -> Growth:
        """A missing or corrupt file means starting over, never an error."""
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            seconds, level = float(raw["seconds"]), int(raw["level"])
            if not math.isfinite(seconds) or seconds < 0:
                raise ValueError(f"bad seconds: {seconds}")
            return cls(seconds, max(1, min(MAX_LEVEL, level)))
        except FileNotFoundError:
            return cls()
        except (OSError, ValueError, KeyError, TypeError, OverflowError) as exc:
            log.warning("Could not read growth, starting over: %s", exc)
            return cls()

    def save(self, path: Path) -> None:
        write_json(path, {"seconds": round(self.seconds), "level": self.level})
