"""Builds the landing page into dist/site: site/ plus the few sprites it uses, listed in site/sprites.json.

With --apk the page offers the Android app. pages.yml passes it once the newest release has than.apk, so the
button never leads nowhere.
"""

import json
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE, SPRITES, OUT = ROOT / "site", ROOT / "than/assets/sprites", ROOT / "dist/site"


AIR = ROOT / "android/app/src/main/assets/air"  # the flying Than, as the phone has it
APK_BUTTON = re.compile(r'<a class="([^"]*)" href="[^"]*/than\.apk">[^<]*</a>')


def main(apk: bool = False) -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    shutil.copytree(SITE, OUT, ignore=shutil.ignore_patterns("sprites.json"))
    used = json.loads((SITE / "sprites.json").read_text(encoding="utf-8"))
    turning = used.pop("turning")  # these also need their voxels
    manifest = json.loads((SPRITES / "manifest.json").read_text(encoding="utf-8"))
    flying = used.pop("air")
    sky = json.loads((AIR / "manifest.json").read_text(encoding="utf-8"))["stages"]["1"]
    manifest["stages"]["air"] = {name: sky[name] for name in flying}
    (OUT / "sprites/air").mkdir(parents=True)
    for name in flying:
        shutil.copy(AIR / "1" / f"{name}.png", OUT / "sprites/air")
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
    shutil.copy(ROOT / "docs/images/widgets.png", OUT / "widgets.png")
    if not apk:
        page = OUT / "index.html"
        text, found = APK_BUTTON.subn(
            r'<b class="\1 soon">Android: with the next version</b>', page.read_text("utf-8")
        )
        assert found == 1
        page.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main("--apk" in sys.argv)
