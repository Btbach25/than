"""The tables in docs/TEST_CASES.md must match the tests that exist."""

import ast
import re
import tomllib
from pathlib import Path

import than

ROOT = Path(__file__).resolve().parent.parent
MANUAL = "Manual"
AREAS = 21


def rows() -> list[list[str]]:
    text = (ROOT / "docs" / "TEST_CASES.md").read_text(encoding="utf-8")
    cells = [[c.strip() for c in line.strip("|").split("|")] for line in text.splitlines() if line[:1] == "|"]
    return [row for row in cells if row[0] != "ID" and not row[0].startswith("---")]


def existing_tests() -> set[str]:
    kotlin = (ROOT / "android" / "app" / "src").glob("*/java/**/*Test.kt")
    on_phone = {
        n for path in kotlin for n in re.findall(r"@Test\s+fun (\w+)", path.read_text(encoding="utf-8"))
    }
    return on_phone | {
        node.name
        for path in (ROOT / "tests").glob("test_*.py")
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, ast.FunctionDef) and node.name.startswith("test_")
    }


def test_rows_are_complete_and_ids_unique():
    ids = [row[0] for row in rows()]
    assert all(len(row) == 5 and all(row) for row in rows())
    assert all(re.fullmatch(r"[A-Z]{2}-\d\d", i) for i in ids)
    assert len(ids) == len(set(ids))
    assert len({i[:2] for i in ids}) == AREAS


def test_every_automated_row_names_a_real_test():
    known = existing_tests()
    for row in rows():
        if row[4] != MANUAL:
            names = re.findall(r"`(\w+)`", row[4])
            assert names, f"{row[0]} has no check listed"
            assert not set(names) - known, f"{row[0]} names a test that does not exist"


def test_versions_agree_and_have_release_notes():
    version = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))["project"]["version"]
    assert than.__version__ == version
    assert re.search(rf"^## {re.escape(version)}$", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)


def test_links_between_documents_work():
    for path in [*ROOT.glob("*.md"), *(ROOT / "docs").glob("*.md")]:
        for target in re.findall(r"\]\(([^)#]+)[^)]*\)", path.read_text(encoding="utf-8")):
            if "://" not in target and "/releases/" not in target:
                assert (path.parent / target).exists(), f"{path.name} links to {target}"
