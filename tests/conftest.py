import ctypes
from typing import cast

import pytest
from fake_credman import FakeCredentialManager

from capypanel.core import credstore
from capypanel.core.hosts import commands as host_commands
from capypanel.ui import rows

# Set here, not with monkeypatch: a test undoing its patches can't bring back the real prefix.
credstore.PREFIX = "CapyPanelTest/"
credstore._advapi32 = cast(ctypes.WinDLL, FakeCredentialManager())


@pytest.fixture(autouse=True)
def own_app_data(monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory) -> None:
    """Every test gets its own %LOCALAPPDATA%, never the real one of whoever runs it."""
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path_factory.mktemp("localappdata")))


@pytest.fixture(autouse=True)
def own_program_data(
    monkeypatch: pytest.MonkeyPatch, tmp_path_factory: pytest.TempPathFactory
) -> None:
    """Every test gets its own %PROGRAMDATA%: a window opened on a folder without the portable
    marker saves its settings there, over the real ones of whoever runs the suite."""
    monkeypatch.setenv("PROGRAMDATA", str(tmp_path_factory.mktemp("programdata")))


@pytest.fixture(autouse=True)
def own_credentials() -> None:
    """An in-memory Credential Manager per test: the suite never touches anyone's real passwords."""
    credstore._advapi32 = cast(ctypes.WinDLL, FakeCredentialManager())


@pytest.fixture(autouse=True)
def no_pins_left(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pinned services live in the module, as one admin's: none carry over to the next test."""
    monkeypatch.setattr(host_commands, "_pins", ())


@pytest.fixture(autouse=True)
def normal_rows(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(rows, "_compact", False)
