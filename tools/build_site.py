"""Builds the landing page into dist/site: site/ plus the few sprites it uses, listed in site/sprites.json."""

import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, SPRITES, OUT = ROOT / "site", ROOT / "than/assets/sprites", ROOT / "dist/site"


def main() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(SITE, OUT, ignore=shutil.ignore_patterns("sprites.json"))
    used = json.loads((SITE / "sprites.json").read_text(encoding="utf-8"))
    turning = used.pop("turning")  # these also need their voxels
    manifest = json.loads((SPRITES / "manifest.json").read_text(encoding="utf-8"))
    for stage, names in used.items():
        manifest["stages"][stage] = {name: manifest["stages"][stage][name] for name in names}
        (OUT / "sprites" / stage).mkdir(parents=True)
        files = [f"{name}.png" for name in names]
        if stage == "1":
            files += [f"{name}.vox" for name in turning]
        for file in files:
            # .bin, because some web hosts don't know .vox
            shutil.copy(SPRITES / stage / file, OUT / "sprites" / stage / file.replace(".vox", ".bin"))
    (OUT / "sprites/manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    shutil.copy(ROOT / "than/assets/than.png", OUT / "than.png")


if __name__ == "__main__":
    main()
