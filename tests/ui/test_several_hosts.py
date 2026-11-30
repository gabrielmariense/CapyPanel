import threading
import time
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog

from capypanel.core import settings
from capypanel.core.hosts import facts_store, listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.hosts.several import ThisPc
from capypanel.core.remote import access, identity, places, power, services, sessions
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.identity import Seen, Verdict
from capypanel.core.remote.sessions import Session
from capypanel.ui.hosts_tool import runner
from capypanel.ui.hosts_tool import several as several_ui
from capypanel.ui.hosts_tool import tool as hosts_tool
from capypanel.ui.hosts_tool.command_windows import OpenPathDialog
from capypanel.ui.hosts_tool.several import HOST, RESULT, SeveralDialog

ANA = Session("ana", "", "console", "active", None, session_id=1, locked=False)
BRUNO = Session("bruno", "", "rdp", "disconnected", None, session_id=2)
NAMES = {"192.0.2.1": "DESK-01", "192.0.2.2": "DESK-77", "127.0.0.1": "DESK-ME"}
ME = ThisPc(frozenset({"localhost", "desk-me"}), frozenset({"192.0.2.250"}))


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, lab = HostList().add_group("Lab A")
    for name, address in [("Desk 1", "192.0.2.1"), ("Desk 2", "192.0.2.2"),
                          ("Desk 3", "192.0.2.3"), ("Mine", "127.0.0.1")]:  # fmt: skip
        hl, _host = hl.add_host(name, lab.id, address=address)
    path = tmp_path / "lab.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


@pytest.fixture
def calls(monkeypatch: pytest.MonkeyPatch) -> list[tuple[Any, ...]]:
    seen: list[tuple[Any, ...]] = []
    lock = threading.Lock()

    def record(name: str, value: Any = None) -> Callable[..., Any]:
        def call(*args: Any, **_kwargs: Any) -> Any:
            with lock:
                seen.append((name, *args))
            return value

        return call

    def check(address: str, known: str = "", also: frozenset[str] = frozenset()) -> Seen:
        name = NAMES.get(address, "")
        if not name:
            return Seen(Verdict.UNKNOWN)
        same = address != "192.0.2.2" or "desk-77" in {a.casefold() for a in also}
        return Seen(Verdict.SAME if same else Verdict.OTHER, name)

    def people(address: str, account: object = None) -> list[Session]:
        record("sessions")(address, account)
        if address == "192.0.2.3":
            raise RemoteError(Reason.UNREACHABLE, 53)
        return [ANA, BRUNO] if address == "192.0.2.1" else []

    monkeypatch.setattr(identity, "check", check)
    monkeypatch.setattr(access, "check_reachable", lambda host: None)
    monkeypatch.setattr(sessions, "read_sessions", people)
    monkeypatch.setattr(sessions, "log_off", record("log-off"))
    monkeypatch.setattr(power, "restart", record("restart"))
    monkeypatch.setattr(power, "shut_down", record("shut-down"))
    monkeypatch.setattr(power, "cancel", record("cancel", True))
    monkeypatch.setattr(services, "restart_service", record("spooler"))
    monkeypatch.setattr(ThisPc, "read", classmethod(lambda cls: ME))
    return seen


def _open(win: CapyWindow, monkeypatch: pytest.MonkeyPatch, command_id: str) -> SeveralDialog:
    opened: list[QDialog] = []
    monkeypatch.setattr(hosts_tool, "run_modal", lambda d: opened.append(d) or 0)
    assert win.hosts.document is not None
    win.hosts.open_several(command_id, win.hosts.document.hosts.hosts)
    dialog = opened[0]
    assert isinstance(dialog, SeveralDialog)
    _wait(lambda: dialog._reading is None)  # noqa: SLF001
    return dialog


def _wait(done: Callable[[], bool]) -> None:
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if done():
            return
    pytest.fail("the window never finished")


def _rows(dialog: SeveralDialog) -> list[tuple[str, ...]]:
    table = dialog.table
    found = []
    for index in range(table.topLevelItemCount()):
        item = table.topLevelItem(index)
        assert item is not None
        tick = "x" if item.checkState(HOST) == Qt.CheckState.Checked else " "
        tickable = bool(item.flags() & Qt.ItemFlag.ItemIsUserCheckable)
        found.append((tick if tickable else "-", *(item.text(c) for c in range(4))))
    return found


def test_each_pc_shows_who_is_signed_in_and_whether_it_s_the_one_named(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "restart")
    rows = _rows(dialog)
    assert [r[1] for r in rows] == ["Desk 1", "Desk 2", "Desk 3", "Mine"]
    assert rows[0][0] == "x" and rows[0][2].startswith("ana (at the PC, active)")
    assert rows[0][3] == "Answers as DESK-01"
    assert rows[1][0] == "-" and rows[1][3] == "Desk 2's address answers as DESK-77"
    assert rows[2][0] == "-" and rows[2][2] == "Unreachable"
    assert rows[2][3].startswith("Couldn't confirm it's Desk 3")
    assert rows[3][0] == "x"
    assert ("sessions", "192.0.2.2", None) not in calls
    lines = dialog.lines.text()
    assert lines.startswith("4 hosts in 1 group: Lab A")
    assert "1 host answers under another name and is left out." in lines
    assert "This PC: it goes last." in lines
    assert dialog.action.text() == "&Restart 2 hosts" and dialog.delay() == 300
    kept = window.hosts.kept_names()
    assert {window.hosts.document.hosts.host(k).name: f.name  # type: ignore[union-attr]
            for k, f in kept.items()} == {"Desk 1": "DESK-01", "Mine": "DESK-ME"}  # fmt: skip
    dialog.reject()


def test_restart_reaches_only_the_ticked_pcs_and_this_pc_last(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "restart")
    dialog.go()
    _wait(lambda: dialog._running is None and bool(dialog.results))  # noqa: SLF001
    restarts = [c for c in calls if c[0] == "restart"]
    assert [c[1] for c in restarts] == ["192.0.2.1", "127.0.0.1"]
    assert restarts[0][2] == 300 and "restarts in 5 minutes" in restarts[0][3]
    results = {r[1]: r[4] for r in _rows(dialog)}
    assert results["Desk 1"].startswith("Desk 1 restarts at ")
    assert results["Desk 2"] == ""
    assert "2 done." in dialog.lines.text()
    assert not dialog.action.isVisible() and dialog.cancel.text() == "Close"
    dialog.reject()


def test_ten_pcs_or_more_with_nothing_to_take_it_back_need_the_number_typed(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "restart")
    monkeypatch.setattr(several_ui.several, "TYPED_FROM", 2)
    dialog.when.setCurrentIndex(0)
    assert dialog.action.text() == "&Restart 2 hosts now"
    assert not dialog.typed.isHidden() and dialog.note.isHidden()
    assert dialog.typed_label.text() == "&Type 2 to confirm. Nothing can take this back."
    assert not dialog.action.isEnabled()
    dialog.typed.setText("3")
    assert not dialog.action.isEnabled()
    dialog.typed.setText("2")
    assert dialog.action.isEnabled()
    dialog.when.setCurrentIndex(2)
    assert dialog.typed.isHidden() and dialog.action.isEnabled()
    dialog.reject()


def test_log_off_has_a_row_per_person_and_spares_anyone_unticked(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "log-off")
    rows = _rows(dialog)
    assert [(r[0], r[1], r[2].split(" ")[0]) for r in rows[:2]] == [
        ("x", "Desk 1", "ana"), ("x", "Desk 1", "bruno")
    ]  # fmt: skip
    assert dialog.action.text() == "&Log off 2 people"
    bruno = dialog.table.topLevelItem(1)
    assert bruno is not None
    bruno.setCheckState(HOST, Qt.CheckState.Unchecked)
    assert dialog.action.text() == "&Log off 1 person"
    dialog.go()
    _wait(lambda: dialog._running is None and bool(dialog.results))  # noqa: SLF001
    assert [c for c in calls if c[0] == "log-off"] == [("log-off", "192.0.2.1", 1, None)]
    first = dialog.table.topLevelItem(0)
    assert first is not None and first.text(RESULT) == "Logged off ana on Desk 1."
    dialog.reject()


def test_the_same_pc_under_a_second_name_is_remembered_and_then_counts(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "spooler")
    second = dialog.table.topLevelItem(1)
    assert second is not None and second.text(HOST) == "Desk 2"
    dialog.table.setCurrentItem(second)
    assert dialog.same.isEnabled()
    dialog.same.click()
    _wait(lambda: dialog._reading is None)  # noqa: SLF001
    assert ("sessions", "192.0.2.2", None) in calls
    assert dialog.action.text() == "&Restart Print Spooler on 3 hosts"
    assert window.hosts.document is not None
    where = facts_store.places(window.hosts.document.path, window.hosts._user_dir)  # noqa: SLF001
    assert any(f.also == {"DESK-77"} for f in facts_store.load(where).values())
    dialog.reject()


def test_a_pc_still_reading_when_the_button_is_pressed_is_skipped(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    slow, release = threading.Event(), threading.Event()
    check = identity.check

    def held(address: str, known: str = "", also: frozenset[str] = frozenset()) -> Seen:
        if address == "127.0.0.1":
            slow.set()
            release.wait(10)
        return check(address, known, also)

    monkeypatch.setattr(identity, "check", held)
    opened: list[QDialog] = []
    monkeypatch.setattr(hosts_tool, "run_modal", lambda d: opened.append(d) or 0)
    assert window.hosts.document is not None
    window.hosts.open_several("cancel-restart", window.hosts.document.hosts.hosts)
    dialog = opened[0]
    assert isinstance(dialog, SeveralDialog)
    _wait(lambda: slow.is_set() and len(dialog.reads) == 3)
    assert "Still reading 1 host…" in dialog.lines.text()
    dialog.go()
    release.set()
    _wait(lambda: dialog._running is None and len(dialog.results) == 2)  # noqa: SLF001
    results = {r[1]: r[4] for r in _rows(dialog)}
    assert results["Mine"] == "Skipped: not read in time"
    assert results["Desk 1"] == "The restart or shutdown of Desk 1 is cancelled."
    assert [c[1] for c in calls if c[0] == "cancel"] == ["192.0.2.1"]
    dialog.reject()


def test_the_tools_open_on_the_first_ten_and_a_path_is_asked_once(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(places, "require_folder", lambda path: None)
    monkeypatch.setattr(places, "open_folder", opened.append)
    monkeypatch.setattr(several_ui.several, "FIRST_TOOLS", 2)
    asked: list[QDialog] = []

    def answer(dialog: QDialog) -> int:
        asked.append(dialog)
        assert isinstance(dialog, OpenPathDialog)
        dialog.path.setEditText("D:/Logs")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(runner, "run_modal", answer)
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    window.hosts.open_tools("c-share", hosts)
    _wait(lambda: len(opened) == 2)
    window.hosts.open_tools("path", hosts)
    _wait(lambda: len(opened) == 4)
    assert len(asked) == 1 and asked[0].windowTitle() == "Open a folder on 2 hosts"
    first_two = ("192.0.2.1", "192.0.2.2")
    shares = [places.share(a) for a in first_two]
    logs = [places.typed_path(a, "D:/Logs") for a in first_two]
    assert sorted(opened) == sorted(shares + logs)
    assert all(path.endswith("Logs") for path in logs)
