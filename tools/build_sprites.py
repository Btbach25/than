"""Rebuilds every sprite sheet from tools/dragon.js. Needs Node.js and Pillow."""

import json
import shutil
import subprocess
import tempfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "than" / "assets" / "sprites"
AIR = ROOT / "android" / "app" / "src" / "main" / "assets" / "air"  # only the phone lets Than fly
FOLDERS = {"ground": OUT, "air": AIR}
STAGES = (1, 2, 3)
HEAD = (36, 30, 84, 78)  # Than's head in the first frame of stage 1 'idle'


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        jobs = [(kind, stage) for kind in FOLDERS for stage in STAGES]
        with ThreadPoolExecutor() as pool:
            list(pool.map(lambda job: draw(tmp, *job), jobs))
        for kind, folder in FOLDERS.items():
            save(Path(tmp), kind, folder)
    build_icon()


def draw(tmp: str, kind: str, stage: int) -> None:
    subprocess.run(["node", str(ROOT / "tools" / "dragon.js"), f"{tmp}/{kind}", kind, str(stage)], check=True)


def save(tmp: Path, kind: str, out: Path) -> None:
    shutil.rmtree(out, ignore_errors=True)
    manifest: dict = {}
    for stage in STAGES:
        part = json.loads((tmp / kind / f"{kind}_{stage}.json").read_text())
        anims = part.pop("anims")
        manifest = manifest or {**part, "stages": {}}
        manifest["stages"][str(stage)] = anims
        folder = out / str(stage)
        folder.mkdir(parents=True)
        for name, a in anims.items():
            raw = (tmp / kind / f"{stage}_{name}.rgba").read_bytes()
            w, h, count = a["w"], a["h"], a["frames"] + a.get("lead", 0)
            tall = Image.frombytes("RGBA", (w, h * count), raw)
            sheet = Image.new("RGBA", (w * count, h))
            for i in range(count):
                sheet.paste(tall.crop((0, i * h, w, (i + 1) * h)), (i * w, 0))
            # 256 colours are plenty for voxel art, and about three times smaller
            sheet.quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(
                folder / f"{name}.png", optimize=True
            )
            voxels = tmp / kind / f"{stage}_{name}.vox"
            if voxels.exists():
                (folder / f"{name}.vox").write_bytes(zlib.compress(voxels.read_bytes(), 9))
    (out / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")


def build_icon() -> None:
    """The icon for Windows shortcuts and the Mac app."""
    head = Image.open(OUT / "1" / "idle.png").crop(HEAD).resize((240, 240), Image.Resampling.NEAREST)
    icon = Image.new("RGBA", (256, 256))
    icon.paste(head, (8, 8))
    icon.resize((512, 512), Image.Resampling.NEAREST).save(OUT.parent / "than.png")
    icon.save(OUT.parent / "than.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
