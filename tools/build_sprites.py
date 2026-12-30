"""Rebuilds every sprite sheet from tools/dragon.js. Needs Node.js and Pillow."""

import json
import shutil
import subprocess
import tempfile
import zlib
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "than" / "assets" / "sprites"
HEAD = (36, 30, 84, 78)  # Than's head in the first frame of stage 1 'idle'


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(["node", str(ROOT / "tools" / "dragon.js"), tmp], check=True)
        manifest = json.loads(Path(tmp, "manifest.json").read_text())
        shutil.rmtree(OUT, ignore_errors=True)
        for stage, anims in manifest["stages"].items():
            folder = OUT / stage
            folder.mkdir(parents=True, exist_ok=True)
            for name, a in anims.items():
                raw = Path(tmp, f"{stage}_{name}.rgba").read_bytes()
                w, h = a["w"], a["h"]
                tall = Image.frombytes("RGBA", (w, h * a["frames"]), raw)
                sheet = Image.new("RGBA", (w * a["frames"], h))
                for i in range(a["frames"]):
                    sheet.paste(tall.crop((0, i * h, w, (i + 1) * h)), (i * w, 0))
                # 256 colours are plenty for voxel art, and about three times smaller
                sheet.quantize(256, Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE).save(
                    folder / f"{name}.png", optimize=True
                )
                voxels = Path(tmp, f"{stage}_{name}.vox").read_bytes()
                (folder / f"{name}.vox").write_bytes(zlib.compress(voxels, 9))
        (OUT / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        build_icon()


def build_icon() -> None:
    """The icon for Windows shortcuts and the Mac app."""
    head = Image.open(OUT / "1" / "idle.png").crop(HEAD).resize((240, 240), Image.Resampling.NEAREST)
    icon = Image.new("RGBA", (256, 256))
    icon.paste(head, (8, 8))
    icon.resize((512, 512), Image.Resampling.NEAREST).save(OUT.parent / "than.png")
    icon.save(OUT.parent / "than.ico", sizes=[(n, n) for n in (16, 24, 32, 48, 64, 128, 256)])


if __name__ == "__main__":
    main()
