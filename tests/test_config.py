"""Settings: cleaning values, reading broken files, writing safely."""

from __future__ import annotations

import json
import os
from dataclasses import fields
from pathlib import Path

import pytest

from than.core.config import LIMITS, Config, data_dir, load_config, save_config


@pytest.fixture
def path(tmp_path: Path) -> Path:
    return tmp_path / "config.json"


def test_defaults_are_already_clean() -> None:
    assert Config().sanitized() == Config()


def test_every_numeric_field_has_limits() -> None:
    numeric = {f.name for f in fields(Config) if type(getattr(Config(), f.name)) is int}
    assert numeric == set(LIMITS)


@pytest.mark.parametrize("name", sorted(LIMITS))
def test_values_are_clamped_to_limits(name: str) -> None:
    low, high = LIMITS[name]
    # Keep the two temperature thresholds far apart so the warm < hot rule stays out of it.
    room = {"gpu_warm": {"gpu_hot": 100}, "gpu_hot": {"gpu_warm": 50}}.get(name, {})
    assert getattr(Config(**{**room, name: low - 1}).sanitized(), name) == low
    assert getattr(Config(**{**room, name: high + 1}).sanitized(), name) == high
    assert getattr(Config(**{**room, name: low}).sanitized(), name) == low
    assert getattr(Config(**{**room, name: high}).sanitized(), name) == high


@pytest.mark.parametrize("bad", ["88", None, True, [88], float("nan")])
def test_wrong_type_number_falls_back_to_default(bad: object) -> None:
    assert Config(ram_full=bad).sanitized().ram_full == Config().ram_full  # type: ignore[arg-type]


def test_float_is_truncated_and_infinity_is_clamped() -> None:
    clean = Config(ram_full=90.9, keep_days=float("inf")).sanitized()  # type: ignore[arg-type]
    assert (clean.ram_full, clean.keep_days) == (90, 365)
    assert type(clean.ram_full) is int


@pytest.mark.parametrize("bad", [1, 0, "false", None])
def test_wrong_type_bool_falls_back_to_default(bad: object) -> None:
    clean = Config(walk=bad, muted=bad).sanitized()  # type: ignore[arg-type]
    assert (clean.walk, clean.muted) == (True, False)


@pytest.mark.parametrize(
    ("value", "expected"), [(0, 0), (-1920, -1920), (None, None), ("5", None), (1.5, None), (True, None)]
)
def test_pos_x_accepts_only_int_or_none(value: object, expected: int | None) -> None:
    assert Config(pos_x=value).sanitized().pos_x == expected  # type: ignore[arg-type]


@pytest.mark.parametrize(
    ("warm", "hot", "expected"),
    [(80, 81, (80, 81)), (80, 80, (75, 80)), (90, 60, (55, 60)), (95, 55, (50, 55))],
)
def test_warm_always_stays_below_hot(warm: int, hot: int, expected: tuple[int, int]) -> None:
    clean = Config(gpu_warm=warm, gpu_hot=hot).sanitized()
    assert (clean.gpu_warm, clean.gpu_hot) == expected


def test_sanitized_returns_a_copy() -> None:
    dirty = Config(ram_full=999)
    assert dirty.sanitized() is not dirty
    assert dirty.ram_full == 999


def test_missing_file_gives_defaults(path: Path) -> None:
    assert load_config(path) == Config()


@pytest.mark.parametrize(
    "content",
    [b"", b"{", b"[1, 2]", b"null", b'"than"', b"\xff\xfe\x00"],
    ids=["empty", "truncated", "list", "null", "string", "not-utf8"],
)
def test_corrupt_file_gives_defaults(path: Path, content: bytes) -> None:
    path.write_bytes(content)
    assert load_config(path) == Config()


def test_unreadable_path_gives_defaults(tmp_path: Path) -> None:
    assert load_config(tmp_path) == Config()  # the path is a folder


def test_load_ignores_unknown_keys_and_cleans_values(path: Path) -> None:
    path.write_text(json.dumps({"ram_full": 500, "walk": "yes", "from_the_future": 1}), encoding="utf-8")
    assert load_config(path) == Config(ram_full=100)


def test_save_then_load_round_trip(tmp_path: Path) -> None:
    path = tmp_path / "new" / "folder" / "config.json"
    config = Config(gpu_hot=90, muted=True, scale=2, pos_x=-40)
    save_config(path, config)
    assert load_config(path) == config


def test_save_writes_clean_values_and_leaves_no_temp_file(path: Path) -> None:
    save_config(path, Config(ram_full=999))
    assert json.loads(path.read_text(encoding="utf-8"))["ram_full"] == 100
    assert list(path.parent.iterdir()) == [path]


def test_interrupted_save_keeps_the_old_file(path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save_config(path, Config(ram_full=70))

    def power_cut(*_: object) -> None:
        raise OSError("power cut")

    monkeypatch.setattr(os, "replace", power_cut)
    with pytest.raises(OSError, match="power cut"):
        save_config(path, Config(ram_full=95))
    assert load_config(path).ram_full == 70


def test_data_dir_prefers_than_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("THAN_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    assert data_dir() == tmp_path / "home"


def test_data_dir_uses_local_app_data(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("THAN_HOME", raising=False)
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path))
    assert data_dir() == tmp_path / "Than"


def test_data_dir_falls_back_to_user_home(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.delenv("THAN_HOME", raising=False)
    monkeypatch.delenv("LOCALAPPDATA", raising=False)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert data_dir() == tmp_path / ".local" / "share" / "than"
