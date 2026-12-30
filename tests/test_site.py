"""The landing page: everything it asks for is there, and it loads nothing from elsewhere."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def site():
    subprocess.run([sys.executable, str(ROOT / "tools/build_site.py")], check=True)
    return ROOT / "dist/site"


def test_every_animation_on_the_page_is_included(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    included = json.loads((site / "sprites/manifest.json").read_text(encoding="utf-8"))["stages"]["1"]
    used = set(re.findall(r'data-(?:anim|mood)="(\w+)"', page)) | set(re.findall(r"\['(\w+)','", page))
    assert used <= set(included)
    for name in included:
        assert (site / "sprites/1" / f"{name}.png").is_file()


def test_the_page_loads_nothing_from_other_sites(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    loaded = re.findall(r'(?:src=|url\(|<link[^>]+href=)["\']?([^"\')>]+)', page)
    assert loaded and not [target for target in loaded if "//" in target]
    for target in loaded:
        assert "$" in target or (site / target).is_file(), target


def test_both_downloads_are_there(site):
    page = (site / "index.html").read_text(encoding="utf-8")
    for file in ("than.zip", "than-mac.zip"):
        assert page.count(f"/releases/latest/download/{file}") == 2
