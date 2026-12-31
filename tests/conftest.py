import os
import sys

import pytest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


@pytest.fixture(autouse=True)
def _isolated_claude_settings(tmp_path_factory, monkeypatch):
    """No test may read or change the real Claude or Codex files of whoever runs the tests."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path_factory.mktemp("claude")))
    monkeypatch.setenv("CODEX_HOME", str(tmp_path_factory.mktemp("codex")))
    # where the Claude app keeps its config
    monkeypatch.setenv("APPDATA", str(tmp_path_factory.mktemp("roaming")))
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("local")))
    monkeypatch.setattr("than.claude.usage.find_claude", lambda: None)  # never start the real Claude Code


@pytest.fixture(autouse=True)
def _same_wording_on_a_mac(request, monkeypatch):
    """These modules test the Windows and shared behaviour. tests/test_macos.py covers what a Mac changes."""
    shared = {"test_autostart", "test_brain", "test_config", "test_lines", "test_session"}
    if sys.platform == "darwin" and request.module.__name__.rpartition(".")[2] in shared:
        monkeypatch.setattr(sys, "platform", "linux")
