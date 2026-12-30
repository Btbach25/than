import os

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _isolated_claude_settings(tmp_path_factory, monkeypatch):
    """No test may read or change the real Claude settings of whoever runs the tests."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path_factory.mktemp("claude")))
    # where the Claude app keeps its config
    monkeypatch.setenv("APPDATA", str(tmp_path_factory.mktemp("roaming")))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("local")))
