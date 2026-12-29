"""Loads sprite sheets and cuts them into frames."""

from __future__ import annotations

import json
import logging
from collections import OrderedDict
from dataclasses import dataclass
from pathlib import Path

from PySide6.QtGui import QImage, QPixmap

log = logging.getLogger(__name__)

SPRITE_DIR = Path(__file__).resolve().parent.parent / "assets" / "sprites"
FALLBACK_ANIM = "idle"


class SpriteError(RuntimeError):
    """The sprites are missing or corrupt, so Than can't be drawn."""


@dataclass(frozen=True, slots=True)
class AnimInfo:
    """Sizes in the sprite's own pixels, before scaling."""

    frames: int
    w: int
    h: int
    fps: int
    ground: int  # from the bottom of the frame up to the ground line
    speed: float | tuple[float, ...] = 0  # voxels per second; may differ per frame

    def speed_at(self, frame: int) -> float:
        return self.speed[frame] if isinstance(self.speed, tuple) else self.speed


class SpriteBook:
    """Loads animations on demand and keeps only the `max_anims` most recent in RAM."""

    def __init__(self, folder: Path = SPRITE_DIR, max_anims: int = 6) -> None:
        self._folder = folder
        self._max_anims = max(1, max_anims)
        self._cache: OrderedDict[tuple[str, int], list[QPixmap]] = OrderedDict()
        self._warned: set[tuple[str, int]] = set()
        self._infos = self._read_manifest()

    def frames(self, anim: str, stage: int) -> list[QPixmap]:
        """The frames exactly as in the file. An unknown name gives 'idle'."""
        key = (self._resolve(anim, stage), stage)
        if key not in self._cache:
            self._cache[key] = self._load(*key)
            while len(self._cache) > self._max_anims:
                self._cache.popitem(last=False)
        self._cache.move_to_end(key)
        return self._cache[key]

    def info(self, anim: str, stage: int) -> AnimInfo:
        return self._infos[self._resolve(anim, stage), stage]

    def look(self, anim: str, stage: int, frame: int) -> tuple[list[str], float]:
        """The voxel palette and the default viewing angle of one frame."""
        palette, yaw = self._looks[self._resolve(anim, stage), stage]
        return palette, yaw[frame] if isinstance(yaw, list) else yaw

    def voxel_data(self, anim: str, stage: int) -> bytes:
        path = self._sheet_path(self._resolve(anim, stage), stage).with_suffix(".vox")
        try:
            return path.read_bytes()
        except OSError as exc:
            raise SpriteError(f"Could not read {path}: {exc}") from exc

    def _read_manifest(self) -> dict[tuple[str, int], AnimInfo]:
        path = self._folder / "manifest.json"
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            self.view: dict = raw["view"]
            self._looks = {
                (anim, int(stage)): (a["palette"], a["yaw"])
                for stage, anims in raw["stages"].items()
                for anim, a in anims.items()
            }
            return {
                (anim, int(stage)): AnimInfo(
                    a["frames"], a["w"], a["h"], raw["fps"], raw["ground"], _speed(a["speed"])
                )
                for stage, anims in raw["stages"].items()
                for anim, a in anims.items()
            }
        except FileNotFoundError as exc:
            raise SpriteError(f"{path} is missing. Run tools/build_sprites.py to rebuild it.") from exc
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise SpriteError(f"{path} is corrupt: {exc!r}") from exc

    def _resolve(self, anim: str, stage: int) -> str:
        key = (anim, stage)
        if key in self._infos and self._sheet_path(*key).is_file():
            return anim
        if (FALLBACK_ANIM, stage) not in self._infos:
            raise SpriteError(f"No '{FALLBACK_ANIM}' animation for stage {stage}")
        if key not in self._warned:
            self._warned.add(key)
            log.warning("No animation '%s' at stage %d, using '%s'", anim, stage, FALLBACK_ANIM)
        return FALLBACK_ANIM

    def _load(self, anim: str, stage: int) -> list[QPixmap]:
        info = self._infos[anim, stage]
        # Go through QImage, because QPixmap(path) keeps another copy in QPixmapCache.
        sheet = QImage(str(self._sheet_path(anim, stage)))
        w, h = info.w, info.h
        if sheet.width() < w * info.frames or sheet.height() < h:
            raise SpriteError(f"{self._sheet_path(anim, stage)} is corrupt or does not match manifest.json")
        return [QPixmap.fromImage(sheet.copy(i * w, 0, w, h)) for i in range(info.frames)]

    def _sheet_path(self, anim: str, stage: int) -> Path:
        return self._folder / str(stage) / f"{anim}.png"


def _speed(raw: float | list[float]) -> float | tuple[float, ...]:
    return tuple(raw) if isinstance(raw, list) else raw
