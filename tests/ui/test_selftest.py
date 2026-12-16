import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication

import capypanel
from capypanel import __main__ as entry
from capypanel.core import i18n
from capypanel.ui import language, selftest
from capypanel.ui.themes import engine as themes


@pytest.fixture
def as_before(qapp: QApplication) -> Iterator[None]:
    yield
    themes.apply(themes.DEFAULT_THEME)
    language.apply(i18n.DEFAULT_LANGUAGE)


def test_it_passes_from_source_and_says_what_it_checked(
    as_before: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    report, own = tmp_path / "report.txt", tmp_path / "own"
    own.mkdir()
    monkeypatch.setattr(selftest.tempfile, "mkdtemp", lambda prefix: str(own))
    monkeypatch.setattr("sys.argv", ["capypanel", "--self-test", str(report)])
    assert entry.main() == 0
    lines = report.read_text(encoding="utf-8").splitlines()
    assert lines[0].startswith("CapyPanel ") and lines[-1] == "SELF-TEST PASSED"
    passed = [line for line in lines if line.startswith("ok ")]
    assert len(passed) == 7 and passed[0] == "ok    its version: from the source checkout"
    window = next(line for line in passed if line.startswith("ok    the window: "))
    assert "themes 7" in window and "languages 2" in window
    assert passed[-2].startswith("ok    the SSH terminal: pseudo console, screen, drawing")
    assert passed[-1] == "ok    Windows 10's console engine: cmd.exe, its notices"
    assert not own.exists()


def test_a_missing_part_fails_it_and_the_report_says_which(
    as_before: None, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(themes, "THEMES_DIR", tmp_path)
    monkeypatch.setattr(selftest, "_whole_window", lambda root: ["skipped here"])
    report = tmp_path / "report.txt"
    assert selftest.run(report) == 1
    text = report.read_text(encoding="utf-8")
    assert "FAILED bundled files" in text and "themes: 0 of at least 2" in text
    assert text.splitlines()[-1] == "SELF-TEST FAILED"


def test_an_exe_with_no_version_built_in_fails_it(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    monkeypatch.setattr(capypanel, "_STAMPED", None)
    with pytest.raises(RuntimeError, match="none built into the exe"):
        selftest._own_version()
    monkeypatch.setattr(capypanel, "_STAMPED", ["0.32.1", "921", "abc1234"])
    assert selftest._own_version() == ["built into the exe"]


def test_a_build_without_pyte_s_notices_fails_the_terminal_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(selftest, "_whole_window", lambda root: ["skipped here"])
    monkeypatch.setattr(selftest, "PYTE_NOTICES", ("LICENSE", "NOTICE-LEFT-OUT"))
    report = tmp_path / "report.txt"
    assert selftest.run(report) == 1
    text = report.read_text(encoding="utf-8")
    assert "FAILED the SSH terminal" in text and "pyte's NOTICE-LEFT-OUT missing" in text


def test_a_build_without_the_console_engine_s_notices_fails_its_check(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(selftest, "_whole_window", lambda root: ["skipped here"])
    monkeypatch.setattr(selftest, "CONPTY_FILES", ("conpty.dll", "NOTICE-LEFT-OUT"))
    report = tmp_path / "report.txt"
    assert selftest.run(report) == 1
    text = report.read_text(encoding="utf-8")
    assert "FAILED Windows 10's console engine" in text and "NOTICE-LEFT-OUT missing" in text


def test_an_error_in_the_exe_s_own_jobs_never_reaches_the_screen(
    monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    # CapyPanel.exe has no console: an error left uncaught opens a Windows box that waits.
    def broken(_report: Path) -> int:
        raise RuntimeError("boom")

    monkeypatch.setattr(entry, "_self_test", broken)
    monkeypatch.setattr("sys.argv", ["CapyPanel.exe", "--self-test", "report.txt"])
    assert entry.main() == 1
    assert "--self-test failed" in caplog.text and "boom" in caplog.text
