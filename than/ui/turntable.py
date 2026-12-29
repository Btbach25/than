"""Draws Than from any angle out of voxel data, for when the user turns it.

The default angle has ready-made sprites and costs nothing. The projection and light constants are
in manifest.json, written by tools/dragon.js, so both pictures match.
"""

from __future__ import annotations

import math
import zlib
from collections import OrderedDict

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPen, QPolygonF

from than.ui import theme
from than.ui.sprites import SpriteBook, SpriteError

ROW = 5  # bytes per voxel: x, y, z, colour, open faces
CENTER = 64
MAX_ANIMS = 2
DIRECTIONS = ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))
SHADOW = (QColor(12, 18, 44, 50), QColor(12, 18, 44, 45))

STAMP = 12  # pixels, room for one cube at any angle

Voxel = tuple[int, int, int, int, int]
Face = tuple[int, float, QPolygonF]  # direction bit, brightness, outline around the cube's centre


class Turntable:
    def __init__(self, book: SpriteBook) -> None:
        self._book = book
        self._cache: OrderedDict[tuple[str, int], list[bytes]] = OrderedDict()
        self._colors: dict[tuple[str, float], tuple[QColor, QPen]] = {}

    def image(self, anim: str, stage: int, frame: int, turn: float) -> QImage:
        """Frame `frame` turned by a further `turn` radians, the same size as the sprite."""
        voxels = _read(self._voxels(anim, stage)[frame])
        info, view = self._book.info(anim, stage), self._book.view
        palette, yaw = self._book.look(anim, stage, frame)
        unit = view["unit"]
        origin = QPointF(info.w / 2, info.h - info.ground)

        body = QImage(info.w, info.h, QImage.Format.Format_ARGB32_Premultiplied)
        body.fill(Qt.GlobalColor.transparent)
        painter = QPainter(body)
        self._draw_blocks(painter, voxels, palette, yaw + turn, unit, origin)
        painter.end()
        return self._finish(body, voxels, unit, origin)

    def _draw_blocks(
        self,
        painter: QPainter,
        voxels: list[Voxel],
        palette: list[str],
        yaw: float,
        unit: float,
        origin: QPointF,
    ) -> None:
        view = self._book.view
        cy, sy = math.cos(yaw), math.sin(yaw)
        cp, sp = math.cos(view["pitch"]), math.sin(view["pitch"])

        def project(x: float, y: float, z: float) -> tuple[float, float, float]:
            across, toward = x * cy + z * sy, z * cy - x * sy
            return across, y * cp - toward * sp, toward * cp + y * sp

        faces = []
        for bit, (dx, dy, dz) in enumerate(DIRECTIONS):
            normal = project(dx, dy, dz)
            if normal[2] <= 0.01:
                continue  # facing away from the viewer
            light = max(0.0, sum(n * v for n, v in zip(normal, view["light"], strict=True)))
            corners = [
                project(dx / 2 + a * (dx == 0), dy / 2 + (a if dx else b) * (dy == 0), dz / 2 + b * (dz == 0))
                for a, b in ((-0.5, -0.5), (0.5, -0.5), (0.5, 0.5), (-0.5, 0.5))
            ]
            shape = QPolygonF([QPointF(c[0] * unit, -c[1] * unit) for c in corners])
            light = round(light * view["steps"]) / view["steps"]  # few light steps give the 8-bit feel
            faces.append((1 << bit, view["base"] + light * view["gain"], shape))

        # The screen position is linear in x, y and z, so work out one step per axis and just add up.
        (ax, bx, _), (_, by, _), (az, bz, _) = project(1, 0, 0), project(0, 1, 0), project(0, 0, 1)
        left = origin.x() - unit * CENTER * (ax + az) - STAMP / 2 + 0.5
        top = origin.y() + unit * CENTER * (bx + bz) - STAMP / 2 + 0.5
        ax, az, bx, by, bz = ax * unit, az * unit, bx * unit, by * unit, bz * unit
        visible = sum(bit for bit, _, _ in faces)
        stamps: dict[tuple[int, int], QImage] = {}

        # Equal cubes on a grid: walking each axis far to near is enough for near ones to cover far ones.
        sx, sz = (1 if sy < 0 else -1), (1 if cy > 0 else -1)
        for x, y, z, color, opened in sorted(voxels, key=lambda v: (v[0] * sx, v[1], v[2] * sz)):
            shown = opened & visible
            if not shown:
                continue
            stamp = stamps.get((color, shown))
            if stamp is None:
                stamp = stamps[color, shown] = self._stamp(palette[color], shown, faces)
            painter.drawImage(int(left + x * ax + z * az), int(top - x * bx - y * by - z * bz), stamp)

    def _stamp(self, color: str, shown: int, faces: list[Face]) -> QImage:
        """One cube with only the faces in `shown`. The same few cubes repeat thousands of times per frame."""
        image = QImage(STAMP, STAMP, QImage.Format.Format_ARGB32_Premultiplied)
        image.fill(Qt.GlobalColor.transparent)
        painter = QPainter(image)
        center = QPointF(STAMP / 2, STAMP / 2)
        for bit, light, shape in faces:
            if shown & bit:
                fill, pen = self._paint(color, light)
                painter.setBrush(fill)
                painter.setPen(pen)  # same colour, so no gaps show between cubes
                painter.drawConvexPolygon(shape.translated(center))
        painter.end()
        return image

    def _paint(self, color: str, light: float) -> tuple[QColor, QPen]:
        key = (color, light)
        if key not in self._colors:
            base = QColor(color)
            fill = QColor(*(min(255, round(v * light)) for v in (base.red(), base.green(), base.blue())))
            pen = QPen(fill)
            pen.setCosmetic(True)
            self._colors[key] = (fill, pen)
        return self._colors[key]

    def _finish(self, body: QImage, voxels: list[Voxel], unit: float, origin: QPointF) -> QImage:
        """Add the shadow under the feet and the dark outline, as in the sprites."""
        outline = body.copy()
        painter = QPainter(outline)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(outline.rect(), theme.INK)
        painter.end()

        result = QImage(body.size(), body.format())
        result.fill(Qt.GlobalColor.transparent)
        painter = QPainter(result)
        self._draw_shadow(painter, voxels, unit, origin)
        for x, y in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            painter.drawImage(x, y, outline)
        painter.drawImage(0, 0, body)
        painter.end()
        return result

    def _draw_shadow(self, painter: QPainter, voxels: list[Voxel], unit: float, origin: QPointF) -> None:
        reach = max((min(11, abs(v[0] - CENTER)) for v in voxels if v[1] < 12), default=0)
        flying = min(v[1] for v in voxels) > 2
        rx = (reach + 1.5) * unit * (0.7 if flying else 1)
        ry = max(3.0, rx * math.sin(self._book.view["pitch"]))
        painter.setPen(Qt.PenStyle.NoPen)
        for color, size in zip(SHADOW, (1.0, math.sqrt(0.6)), strict=True):
            painter.setBrush(color)
            w, h = rx * size, ry * size
            painter.drawEllipse(QRectF(origin.x() - w, origin.y() - unit * 0.2 - h, 2 * w, 2 * h))

    def _voxels(self, anim: str, stage: int) -> list[bytes]:
        key = (anim, stage)
        if key not in self._cache:
            self._cache[key] = _unpack(self._book.voxel_data(anim, stage))
            while len(self._cache) > MAX_ANIMS:
                self._cache.popitem(last=False)
        self._cache.move_to_end(key)
        return self._cache[key]


def _unpack(data: bytes) -> list[bytes]:
    """Split into frames. Their voxels are only read when a frame is drawn."""
    try:
        raw = zlib.decompress(data)
    except zlib.error as exc:
        raise SpriteError(f"Voxel data is corrupt: {exc}") from exc
    frames, at = [], 0
    while at < len(raw):
        end = at + 2 + ROW * int.from_bytes(raw[at : at + 2], "little")
        frames.append(raw[at + 2 : end])
        at = end
    return frames


def _read(frame: bytes) -> list[Voxel]:
    """Within a frame the data is stored by column."""
    count = len(frame) // ROW
    return list(zip(*(frame[c * count : (c + 1) * count] for c in range(ROW)), strict=True))
