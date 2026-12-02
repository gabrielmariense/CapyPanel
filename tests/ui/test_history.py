import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication, QDialog, QLabel

from capypanel.core import settings
from capypanel.core.hosts import history, listfile
from capypanel.core.hosts.history import Result
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import access, power, services, sessions, wake
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.sessions import Session
from capypanel.ui.hosts_tool import command_windows, runner
from capypanel.ui.hosts_tool import tool as tool_ui
from capypanel.ui.hosts_tool.command_windows import MessageDialog, PowerDialog
from capypanel.ui.hosts_tool.history_part import what_text, who_text
from capypanel.ui.hosts_tool.history_window import HistoryWindow, result_text
from capypanel.ui.hosts_tool.runner import HostTarget
from capypanel.ui.hosts_tool.settings import HostsSettings

ANA = Session("ana", "EXAMPLE", "console", "active", None, session_id=1)
BIA = Session("bia", "EXAMPLE", "rdp", "active", None, session_id=2)
ACCEPT = QDialog.DialogCode.Accepted
WORDS = "The cleaning crew needs this room at noon"
SECRET = "Sample-Passw0rd!"


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for name, address in [("PC-1", "192.0.2.1"), ("PC-2", "192.0.2.2")]:
        hl, _host = hl.add_host(name, office.id, address=address)
    path = tmp_path / "office.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


@pytest.fixture
def pc(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    seen: list[str] = []
    monkeypatch.setattr(access, "check_reachable", lambda *_a: None)
    monkeypatch.setattr(sessions, "read_sessions", lambda *_a: [ANA, BIA])
    monkeypatch.setattr(sessions, "log_off", lambda *_a: seen.append("log-off"))
    monkeypatch.setattr(sessions, "send_message", lambda *_a: seen.append("message"))
    monkeypatch.setattr(power, "restart", lambda *_a: seen.append("restart"))
    monkeypatch.setattr(power, "cancel", lambda *_a: False)
    monkeypatch.setattr(runner.getpass, "getuser", lambda: "zed")
    monkeypatch.setattr(tool_ui, "windows_account", lambda: "EXAMPLE\\zed")
    return seen


def _select(win: CapyWindow, name: str) -> HostTarget:
    assert win.hosts.document is not None
    host = next(h for h in win.hosts.document.hosts.hosts if h.name == name)
    win.hosts.table.select_ids([host.id])
    target = win.hosts.selected_target()
    assert target is not None
    return target


def _settle(win: CapyWindow) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if not win.hosts.runner.busy():
            QApplication.processEvents()
            return
    pytest.fail("a host command never finished")


def _answer(monkeypatch: pytest.MonkeyPatch, answer: Callable[[QDialog], int]) -> None:
    monkeypatch.setattr(runner, "run_modal", answer)
    monkeypatch.setattr(command_windows, "run_modal", answer)


def _shown(win: CapyWindow) -> list[tuple[str, str, str]]:
    target = win.hosts.selected_target()
    assert target is not None
    win.hosts.open_history()
    shown = win.hosts._history_window  # noqa: SLF001
    assert isinstance(shown, HistoryWindow)
    shown.pc.setCurrentIndex(shown.pc.findData(target.key))
    lines = shown.lines_shown()
    shown.close()
    failed = Result.FAILED
    return [
        (what_text(line), who_text(line), result_text(line) if line.result is failed else "")
        for line in lines
    ]


def _files(win: CapyWindow) -> bytes:
    folder = win.hosts.document.path.with_suffix(".history")  # type: ignore[union-attr]
    return b"".join(path.read_bytes() for path in folder.glob("*.history"))


def test_commands_that_change_a_pc_leave_a_line_the_history_window_shows(
    window: CapyWindow, pc: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def answer(dialog: QDialog) -> int:
        if isinstance(dialog, PowerDialog):
            dialog.when.setCurrentIndex(dialog.when.findData(5 * 60))
        if isinstance(dialog, MessageDialog):
            dialog.message.setPlainText(WORDS)
        return ACCEPT

    _answer(monkeypatch, answer)
    target = _select(window, "PC-1")
    assert "History" not in [w.text() for w in window.hosts.details.findChildren(QLabel)]
    window.hosts.host_actions["restart"].trigger()
    _settle(window)
    window.hosts.host_actions["message"].trigger()
    _settle(window)
    window.hosts.runner.run("log-off", target, window.hosts.show_outcome, session=BIA)
    _settle(window)
    window.hosts.runner.run("cancel-restart", target, window.hosts.show_outcome)
    _settle(window)
    assert pc == ["restart", "message", "message", "log-off"]
    by = "EXAMPLE\\zed"
    assert _shown(window) == [
        ("Logged off bia", by, ""),
        ("Message sent to ana, bia", by, ""),
        ("Restart in 5 minutes", by, ""),
    ]
    raw = _files(window)
    assert WORDS.encode() not in raw and b"PC-1" in raw
    window.hosts.open_list(window.hosts.document.path)  # type: ignore[union-attr]
    _select(window, "PC-1")
    assert [what for what, _who, _why in _shown(window)][0] == "Logged off bia"


def test_a_failed_command_says_why_and_a_typed_password_is_never_kept(
    window: CapyWindow, pc: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused(_host: str, _name: str, account: Any = None) -> None:
        if account is None:
            raise RemoteError(Reason.NOT_ADMIN, 5)

    monkeypatch.setattr(services, "restart_service", refused)

    def answer(dialog: QDialog) -> int:
        if hasattr(dialog, "user"):
            dialog.user.setText("EXAMPLE\\admin")  # type: ignore[attr-defined]
            dialog.password.setText(SECRET)  # type: ignore[attr-defined]
        return ACCEPT

    _answer(monkeypatch, answer)
    target = _select(window, "PC-1")
    window.hosts.runner.restart_spooler(target, window.hosts.show_outcome)
    _settle(window)
    window.hosts.result_strip.retry_button.click()
    _settle(window)
    shown = _shown(window)
    assert [what for what, _who, _why in shown] == [
        "Print Spooler restarted", "Couldn't restart the Print Spooler",
    ]  # fmt: skip
    assert shown[0][1].endswith(" as EXAMPLE\\admin")
    assert shown[1][2] == "Access denied. It needs an admin account on that PC."
    assert SECRET.encode() not in _files(window)


def test_a_spooler_that_stayed_stopped_keeps_windows_reason(
    window: CapyWindow, pc: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    def wont_start(_host: str, _name: str, _account: Any = None) -> None:
        raise services.NotStartedAgain((), RemoteError(Reason.OTHER, 1058))

    monkeypatch.setattr(services, "restart_service", wont_start)
    window.hosts.runner.restart_spooler(_select(window, "PC-1"), window.hosts.show_outcome)
    _settle(window)
    assert _shown(window) == [
        ("Couldn't restart the Print Spooler", _shown(window)[0][1], "Windows error 1058.")
    ]


def test_a_list_folder_that_cant_be_written_keeps_the_history_here_and_says_so(
    window: CapyWindow, pc: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    real = history._append
    folder = window.hosts.document.path.with_suffix(".history")  # type: ignore[union-attr]

    def refused(path: Path, lines: Any, oldest: Any) -> None:
        if path.parent == folder:
            raise PermissionError(13, "Access is denied")
        real(path, lines, oldest)

    monkeypatch.setattr(history, "_append", refused)
    monkeypatch.setattr(wake, "send", lambda *_a: [])
    target = _select(window, "PC-1")
    monkeypatch.setattr(window.hosts, "wake_card", lambda _key: ("00:1A:2B:3C:4D:5E", ""))
    window.hosts.runner.run("wake", target, window.hosts.show_outcome)
    assert window.statusBar().currentMessage() == (
        "The history is kept on this PC only: CapyPanel can't write to the list's folder."
    )
    assert _shown(window)[0][0] == "Wake sent"
    assert not folder.exists()


def test_wake_on_several_hosts_shares_one_run_and_skips_a_pc_with_no_mac(
    window: CapyWindow, pc: list[str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wake, "send", lambda *_a: [])
    doc = window.hosts.document
    assert doc is not None
    one, two = doc.hosts.hosts
    monkeypatch.setattr(
        window.hosts, "wake_card", lambda key: ("00:1A:2B:3C:4D:5E", "") if key == one.id else None
    )
    window.hosts.wake_hosts([one, two])
    kept = history.read(window.hosts._history_places())
    assert [(line.host, line.command, line.result) for line in kept] == [
        ("PC-1", "wake", Result.DONE)
    ]
    assert kept[0].run


def test_details_has_no_history_part_and_a_kept_hidden_one_counts_for_nothing(
    window: CapyWindow,
) -> None:
    assert "history" not in [part.key for part in window.hosts.details_parts()]
    window.hosts.prefs["details_hidden"] = ["history"]
    assert window.hosts.hidden_parts() == frozenset()


def test_the_setting_sets_how_long_each_persons_history_keeps_its_lines(
    window: CapyWindow,
) -> None:
    assert window.hosts.history_days() == 90
    page = window.settings_dialog().group(HostsSettings).general
    page.history_days.setValue(30)
    assert window.hosts.prefs["history_days"] == 30 and window.hosts.history_days() == 30
    assert page.history_days.suffix() == " days"
    page.history_days.setValue(1)
    assert page.history_days.suffix() == " day"
    window.hosts.prefs["history_days"] = "lots"
    assert window.hosts.history_days() == 90


def test_a_reason_on_its_own_row_starts_with_a_capital_unless_it_starts_with_the_host(
    qapp: QApplication,
) -> None:
    when = datetime(2026, 11, 28, 12, 0, tzinfo=UTC)
    fields = {"at": when, "by": "EXAMPLE\ana", "host_id": "h1", "host": "PC-1",
              "address": "192.0.2.1", "command": "restart", "result": Result.FAILED}  # fmt: skip
    timed_out = history.Line(**fields, reason="timeout")  # type: ignore[arg-type]
    named = history.Line(**fields, reason="error", text="PC-1 said no")  # type: ignore[arg-type]
    assert result_text(timed_out) == "It took too long to answer."
    assert result_text(named) == "PC-1 said no."
