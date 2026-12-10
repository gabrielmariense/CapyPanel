import threading
import time
from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import shiboken6
from capywindow import CapyWindow
from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QMenu

from capypanel.core import settings
from capypanel.core.hosts import facts_store, history, listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.hosts.several import ThisPc
from capypanel.core.remote import access, identity, places, power, services, sessions, status, wake
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.identity import Seen, Verdict
from capypanel.core.remote.inventory import PcFacts
from capypanel.core.remote.sessions import Session
from capypanel.ui.hosts_tool import runner
from capypanel.ui.hosts_tool import several as several_ui
from capypanel.ui.hosts_tool import tool as hosts_tool
from capypanel.ui.hosts_tool.command_windows import OpenPathDialog
from capypanel.ui.hosts_tool.host_state import Facts
from capypanel.ui.hosts_tool.several import CHECK, HOST, RESULT, WAKE, SeveralDialog
from capypanel.ui.hosts_tool.tool import group_names

ANA = Session("ana", "", "console", "active", None, session_id=1, locked=False)
BRUNO = Session("bruno", "", "rdp", "disconnected", None, session_id=2)
NAMES = {"192.0.2.1": "DESK-01", "192.0.2.2": "DESK-77", "127.0.0.1": "DESK-ME"}
ME = ThisPc(frozenset({"localhost", "desk-me"}), frozenset({"192.0.2.250"}))
ADMIN = Account("admin", "test-only")
OTHER = Account("other", "test-only")


@pytest.fixture(autouse=True)
def no_real_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("a test reached a real Windows call")

    for module, name in ((identity, "check"), (sessions, "read_sessions"), (sessions, "log_off"),
                         (power, "restart"), (power, "shut_down"), (power, "cancel"),
                         (services, "restart_service"), (access, "check_reachable"),
                         (places, "open_folder"), (places, "open_console"),
                         (wake, "local_subnets")):  # fmt: skip
        monkeypatch.setattr(module, name, refuse)
    monkeypatch.setattr(ThisPc, "read", classmethod(refuse))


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


def _ran(dialog: SeveralDialog) -> None:
    _wait(lambda: dialog._running is None and bool(dialog.results))  # noqa: SLF001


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


def _boxes(dialog: SeveralDialog) -> list[bool]:
    role = Qt.ItemDataRole.CheckStateRole
    items = [dialog.table.topLevelItem(i) for i in range(dialog.table.topLevelItemCount())]
    return [item is not None and item.data(HOST, role) is not None for item in items]


def _results(dialog: SeveralDialog) -> dict[str, str]:
    return {r[1]: r[4] for r in _rows(dialog)}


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
    assert _boxes(dialog) == [True, False, False, True]
    assert dialog.table.isColumnHidden(RESULT) and dialog.table.columnCount() == 4
    assert ("sessions", "192.0.2.2", None) not in calls
    assert dialog.where.text() == "4 hosts in 1 group: Lab A"
    lines = dialog.lines.text()
    assert "1 host answers under another name and is left out. If it's the same PC" in lines
    assert "This PC: it goes last." in lines
    assert not dialog.same.isHidden() and dialog.stop.isHidden() and dialog.copy.isHidden()
    assert dialog.action.text() == "&Restart 2 hosts now" and dialog.delay() == 0
    kept = window.hosts.kept_names()
    assert {window.hosts.document.hosts.host(k).name: f.name  # type: ignore[union-attr]
            for k, f in kept.items()} == {"Desk 1": "DESK-01", "Mine": "DESK-ME"}  # fmt: skip
    dialog.reject()


def test_restart_reaches_only_the_ticked_pcs_and_this_pc_last(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    said: list[str] = []
    monkeypatch.setattr(window.hosts, "keep_saying", said.append)
    dialog = _open(window, monkeypatch, "restart")
    dialog.when.setCurrentIndex(2)
    dialog.go()
    _ran(dialog)
    restarts = [c for c in calls if c[0] == "restart"]
    assert [c[1] for c in restarts] == ["192.0.2.1", "127.0.0.1"]
    assert restarts[0][2] == 300 and "restarts in 5 minutes" in restarts[0][3]
    results = _results(dialog)
    assert results["Desk 1"].startswith("Desk 1 restarts at ")
    assert results["Desk 2"] == "Left out"
    where = dialog.where.text()
    assert where.startswith("2 of 4 restart at ")
    assert "1 didn't answer; 1 answered as another PC." in where
    assert 'Restart in 5 minutes sent to 2 hosts · <a href="cancel">Cancel</a>' in where
    assert not dialog.table.isColumnHidden(RESULT) and not any(_boxes(dialog))
    assert dialog.action.isHidden() and dialog.cancel.text() == "Close"
    assert not dialog.when.isEnabled() and not dialog.box.isEnabled()
    assert dialog.same.isHidden() and not dialog.copy.isHidden() and dialog.again.isHidden()
    dialog.reject()
    assert len(said) == 1 and said[0].startswith("2 of 4 restart at ")


def test_the_delayed_run_can_be_cancelled_from_its_line(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "restart")
    dialog.when.setCurrentIndex(2)
    dialog.go()
    _ran(dialog)
    dialog.where.linkActivated.emit("cancel")
    _wait(lambda: dialog._running is None)  # noqa: SLF001
    assert [c[1] for c in calls if c[0] == "cancel"] == ["192.0.2.1", "127.0.0.1"]
    results = _results(dialog)
    assert results["Desk 1"] == "Cancelled" and results["Mine"] == "Cancelled"
    assert dialog.where.text().startswith("Cancelled on 2 of 2.<br>")
    assert "sent to" not in dialog.where.text()
    dialog.reject()
    kept = history.read(window.hosts._history_places())  # noqa: SLF001
    assert [(line.host, line.command, line.delay) for line in kept] == [
        ("Desk 1", "restart", 5), ("Mine", "restart", 5),
        ("Desk 1", "cancel-restart", 0), ("Mine", "cancel-restart", 0),
    ]  # fmt: skip
    assert kept[0].run == kept[1].run != kept[2].run == kept[3].run


def test_shut_down_says_which_hosts_wake_can_bring_back(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(wake, "local_subnets", lambda: ["192.0.2.0/24"])
    tool, now = window.hosts, datetime.now(UTC)
    assert tool.document is not None
    ids = {h.name: h.id for h in tool.document.hosts.hosts}
    for name, address, net in (("Desk 1", "192.0.2.1", "192.0.2.0/24"),
                               ("Desk 3", "192.0.2.3", "198.51.100.0/24")):  # fmt: skip
        pc = PcFacts("Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", "SAMPLE1", "1.0",
                     1, mac="00:1A:2B:3C:4D:01", net=net)  # fmt: skip
        tool._facts[ids[name]] = Facts(now, address, False, False, pc=pc, pc_at=now)  # noqa: SLF001
    dialog = _open(window, monkeypatch, "shut-down")
    table = dialog.table
    items = {item.text(HOST): item for i in range(table.topLevelItemCount())
             if (item := table.topLevelItem(i)) is not None}  # fmt: skip
    assert {name: item.text(WAKE) for name, item in items.items()} == {
        "Desk 1": "Yes",
        "Desk 2": "No: MAC not read",
        "Desk 3": "No: another subnet",
        "Mine": "No: MAC not read",
    }
    assert table.header().visualIndex(WAKE) == RESULT
    assert table.headerItem().text(WAKE) == "Wake later"
    assert dialog.delay() == 0
    widest = max(table.fontMetrics().horizontalAdvance(item.text(CHECK)) for item in items.values())
    assert min(widest, several_ui.CHECK_MOST) <= table.columnWidth(CHECK) <= several_ui.CHECK_MOST
    assert dialog.wake_line.text() == "2 hosts turn off now. 1 of them can be woken later."
    dialog.when.setCurrentIndex(2)
    assert dialog.wake_line.isHidden()
    dialog.when.setCurrentIndex(0)
    assert not dialog.wake_line.isHidden()
    items["Mine"].setCheckState(HOST, Qt.CheckState.Unchecked)
    assert dialog.wake_line.text() == "1 host turns off now. It can be woken later."
    items["Mine"].setCheckState(HOST, Qt.CheckState.Checked)
    items["Desk 1"].setCheckState(HOST, Qt.CheckState.Unchecked)
    assert dialog.wake_line.text() == "1 host turns off now. It can't be woken later."
    items["Mine"].setCheckState(HOST, Qt.CheckState.Unchecked)
    assert dialog.wake_line.isHidden()
    dialog.reject()


def test_the_window_and_details_name_no_group_the_same_way(qapp: QApplication) -> None:
    hl, lab = HostList().add_group("Lab A")
    hl, one = hl.add_host("Desk 1", lab.id, address="192.0.2.1")
    hl, loose = hl.add_host("Desk 9", "", address="192.0.2.9")
    assert group_names([one, loose], hl) == ["Lab A", "No group"]
    assert group_names([loose], hl) == [] and group_names([one, one], hl) == ["Lab A"]


def test_ten_pcs_or_more_with_nothing_to_take_it_back_need_the_number_typed(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(several_ui.several, "TYPED_FROM", 2)
    dialog = _open(window, monkeypatch, "restart")
    assert dialog.action.text() == "&Restart 2 hosts now"
    assert not dialog.typed.isHidden() and not dialog.note.isHidden()
    assert dialog.note.text().startswith("Now restarts them at once, with no warning on their")
    assert dialog.typed_label.text() == "&Type 2 to confirm. Once sent, it can't be stopped."
    assert not dialog.action.isEnabled()
    dialog.typed.setText("3")
    assert not dialog.action.isEnabled()
    dialog.typed.setText("2")
    assert dialog.action.isEnabled()
    closed: list[int] = []
    dialog.finished.connect(closed.append)
    QTest.keyClick(dialog.typed, Qt.Key.Key_Return)
    QTest.keyClick(dialog.typed, Qt.Key.Key_Enter)
    QApplication.processEvents()
    assert not closed and not dialog.results and not [c for c in calls if c[0] == "restart"]
    dialog.when.setCurrentIndex(2)
    assert dialog.typed.isHidden() and dialog.action.isEnabled()
    dialog.reject()


def test_space_ticks_and_unticks_the_row_in_focus(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "spooler")
    first = dialog.table.topLevelItem(0)
    assert first is not None
    dialog.table.setCurrentItem(first)
    QTest.keyClick(dialog.table, Qt.Key.Key_Space)
    assert dialog.action.text() == "&Restart Print Spooler on 1 host"
    QTest.keyClick(dialog.table, Qt.Key.Key_Space)
    assert dialog.action.text() == "&Restart Print Spooler on 2 hosts"
    dialog.reject()


def test_log_off_has_a_row_per_person_and_spares_anyone_unticked(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = _open(window, monkeypatch, "log-off")
    rows = _rows(dialog)
    assert [(r[0], r[1], r[2].split(" ")[0]) for r in rows[:2]] == [
        ("x", "Desk 1", "ana"), ("x", "Desk 1", "bruno")
    ]  # fmt: skip
    assert dialog.where.text().endswith("<br>2 people on 1 host: 1 active, 1 disconnected.")
    assert dialog.note.text() == "No delay and no message: work they haven't saved is lost."
    assert dialog.action.text() == "&Log off 2 people"
    bruno = dialog.table.topLevelItem(1)
    assert bruno is not None
    bruno.setCheckState(HOST, Qt.CheckState.Unchecked)
    assert dialog.action.text() == "&Log off 1 person"
    dialog.go()
    _ran(dialog)
    assert [c for c in calls if c[0] == "log-off"] == [("log-off", "192.0.2.1", 1, None)]
    first = dialog.table.topLevelItem(0)
    assert first is not None and first.text(RESULT) == "Logged off ana on Desk 1."
    assert dialog.where.text().startswith("1 of 1 person logged off.<br>")
    dialog.reject()


def test_after_a_log_off_the_pc_s_users_are_read_again_even_during_a_refresh(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    gone: set[int] = set()

    def people(address: str, _account: object = None) -> list[Session]:
        if address == "192.0.2.3":
            raise RemoteError(Reason.UNREACHABLE, 53)
        signed = [ANA, BRUNO] if address == "192.0.2.1" else []
        return [s for s in signed if s.session_id not in gone]

    monkeypatch.setattr(sessions, "read_sessions", people)
    monkeypatch.setattr(sessions, "log_off", lambda _address, number, _account: gone.add(number))
    release = threading.Event()

    def probe(address: str, _ports: object) -> tuple[status.Status, None]:
        if address == "192.0.2.2":
            release.wait(10)
        return status.Status.ONLINE, None

    monkeypatch.setattr(status, "probe", probe)
    tool = window.hosts
    assert tool.document is not None
    hosts = {h.name: h for h in tool.document.hosts.hosts}
    dialog = _open(window, monkeypatch, "log-off")
    tool.check_hosts([hosts["Desk 2"]], status=True, users=False)
    assert tool.checking()
    dialog.go()
    _ran(dialog)
    read = lambda: tool._users_found.get(hosts["Desk 1"].id)  # noqa: E731, SLF001
    _wait(lambda: (read() or (None,))[0] == ())
    assert tool.checking()
    release.set()
    _wait(lambda: not tool.checking())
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
    assert dialog.same.isHidden()
    assert window.hosts.document is not None
    where = facts_store.places(window.hosts.document.path, window.hosts._user_dir)  # noqa: SLF001
    assert any(f.also == {"DESK-77"} for f in facts_store.load(where).values())
    dialog.reject()


def test_a_netbios_name_never_replaces_the_longer_name_kept_and_a_stopped_spooler_says_so(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    long = "RECEPTION-DESK-0001"
    monkeypatch.setitem(NAMES, "192.0.2.1", long[:15])
    assert window.hosts.document is not None
    desk = next(h for h in window.hosts.document.hosts.hosts if h.name == "Desk 1")
    window.hosts.keep_names({desk.id: ("192.0.2.1", long)})
    dialog = _open(window, monkeypatch, "spooler")
    where = facts_store.places(window.hosts.document.path, window.hosts._user_dir)  # noqa: SLF001
    assert facts_store.load(where)[desk.id].name == long
    row = dialog._rows_by_key[desk.id]  # noqa: SLF001
    gone = services.NotStartedAgain((), RemoteError(Reason.NOT_ADMIN, 5))
    assert dialog._failed_text(row, gone) == "Stopped: didn't start again"  # noqa: SLF001
    assert dialog._failed_tip(row, gone) == (  # noqa: SLF001
        "The Print Spooler stopped on Desk 1 and didn't start again: access denied. It needs an "
        "admin account on that PC."
    )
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
    assert dialog.note.text() == "A PC with nothing waiting is left as it is."
    dialog.go()
    release.set()
    _wait(lambda: dialog._running is None and len(dialog.results) == 2)  # noqa: SLF001
    _wait(lambda: dialog._reading is None)  # noqa: SLF001
    results = _results(dialog)
    assert results["Mine"] == "Skipped: not read in time"
    assert results["Desk 1"] == "Cancelled"
    assert [c[1] for c in calls if c[0] == "cancel"] == ["192.0.2.1"]
    assert dialog.where.text().startswith(
        "Cancelled on 1 of 4. 1 didn't answer; 1 answered as another PC; "
        "1 skipped: not read in time.<br>"
    )  # fmt: skip
    assert not dialog.again.isHidden()
    dialog.reject()


def test_a_late_read_that_answers_as_another_pc_is_never_tried_again_nor_counted_twice(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    slow, release = threading.Event(), threading.Event()
    check = identity.check

    def held(address: str, known: str = "", also: frozenset[str] = frozenset()) -> Seen:
        if address == "127.0.0.1":
            slow.set()
            release.wait(10)
            return Seen(Verdict.OTHER, "SOMEONE-ELSE")
        return check(address, known, also)

    monkeypatch.setattr(identity, "check", held)
    opened: list[QDialog] = []
    monkeypatch.setattr(hosts_tool, "run_modal", lambda d: opened.append(d) or 0)
    assert window.hosts.document is not None
    window.hosts.open_several("restart", window.hosts.document.hosts.hosts)
    dialog = opened[0]
    assert isinstance(dialog, SeveralDialog)
    _wait(lambda: slow.is_set() and len(dialog.reads) == 3)
    dialog.go()
    release.set()
    _wait(lambda: dialog._running is None and dialog._reading is None)  # noqa: SLF001
    assert _results(dialog)["Mine"] == "Skipped: not read in time"
    assert dialog.again.isHidden()
    dialog._try_again()  # noqa: SLF001
    assert [c[1] for c in calls if c[0] == "restart"] == ["192.0.2.1"]
    head = dialog.where.text().split("<br>")[0]
    assert head.startswith("1 of 4 is restarting. ")
    assert head.endswith(
        "1 didn't answer; 1 answered as another PC; 1 skipped: not read in time."
    )  # fmt: skip
    dialog.reject()


def test_closing_the_window_mid_run_still_records_what_was_already_sent(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    started, gate = threading.Event(), threading.Event()

    def slow(address: str, *_args: Any) -> None:
        calls.append(("restart", address))
        started.set()
        gate.wait(10)

    monkeypatch.setattr(power, "restart", slow)
    said: list[str] = []
    monkeypatch.setattr(window.hosts, "keep_saying", said.append)
    dialog = _open(window, monkeypatch, "restart")
    dialog.when.setCurrentIndex(2)
    dialog.go()
    _wait(started.is_set)
    dialog.reject()
    dialog.deleteLater()
    QApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert not shiboken6.isValid(dialog)
    gate.set()
    kept = lambda: history.read(window.hosts._history_places())  # noqa: E731, SLF001
    _wait(lambda: bool(kept()) and len(said) == 2)
    assert [(line.host, line.command) for line in kept()] == [("Desk 1", "restart")]
    assert said[-1].startswith("1 of 4 restarts at ") and said[-1].endswith("1 not run.")


def test_cancel_the_rest_starts_no_new_host(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    started, gate = threading.Event(), threading.Event()

    def slow(address: str, *_args: Any) -> None:
        calls.append(("restart", address))
        started.set()
        gate.wait(10)

    monkeypatch.setattr(power, "restart", slow)
    dialog = _open(window, monkeypatch, "restart")
    dialog.when.setCurrentIndex(2)
    dialog.go()
    _wait(started.is_set)
    assert not dialog.stop.isHidden() and dialog.copy.isHidden()
    assert dialog.where.text().startswith("Running: 0 of 2 done…<br>")
    rows = {r[1]: r for r in _rows(dialog)}
    assert rows["Desk 1"][4] == "Waiting…" and rows["Mine"][4] == "Waiting…"
    brushes = {}
    for index in range(dialog.table.topLevelItemCount()):
        item = dialog.table.topLevelItem(index)
        assert item is not None
        brushes[item.text(HOST)] = item.foreground(HOST).style()
    assert brushes["Mine"] == Qt.BrushStyle.NoBrush
    assert brushes["Desk 2"] != Qt.BrushStyle.NoBrush
    dialog.stop.click()
    gate.set()
    _wait(lambda: dialog._running is None)  # noqa: SLF001
    assert [c[1] for c in calls if c[0] == "restart"] == ["192.0.2.1"]
    assert _results(dialog)["Mine"] == "Not run."
    assert "1 not run.<br>" in dialog.where.text() and dialog.stop.isHidden()
    dialog.reject()


def test_a_refused_typed_account_stops_and_another_reruns_only_the_refused(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    def refused_by_admin(address: str, delay: int, message: str, account: Any) -> None:
        calls.append(("restart", address, account))
        if account is ADMIN:
            raise RemoteError(Reason.REJECTED, 5)

    monkeypatch.setattr(power, "restart", refused_by_admin)
    monkeypatch.setattr(window.hosts, "_accounts_of", lambda found: {k: ADMIN for k, _a in found})
    dialog = _open(window, monkeypatch, "restart")
    dialog.when.setCurrentIndex(2)
    dialog.go()
    _ran(dialog)
    assert [c[1:] for c in calls if c[0] == "restart"] == [("192.0.2.1", ADMIN)]
    results = _results(dialog)
    assert results["Desk 1"].startswith("Failed: ")
    assert results["Mine"] == ("Not run: another host refused the account, so it wasn't tried "
                               "here.")  # fmt: skip
    assert not dialog.another.isHidden() and not dialog.again.isHidden()

    used: list[tuple[Any, ...]] = []
    accounts = window.hosts.accounts
    monkeypatch.setattr(accounts, "uses_for", lambda targets: [])
    monkeypatch.setattr(accounts, "use", lambda *args, **kwargs: used.append(args))
    monkeypatch.setattr(accounts, "account_for", lambda target, parent: (True, OTHER))
    monkeypatch.setattr(several_ui, "run_modal", lambda d: QDialog.DialogCode.Accepted)

    class Picked:
        def __init__(self, *_args: Any, **_kwargs: Any) -> None:
            self.remember = SimpleNamespace(isChecked=lambda: False)

        def link(self) -> str:
            return "picked"

        def account(self) -> Account:
            return OTHER

    monkeypatch.setattr(several_ui, "AccountDialog", Picked)
    calls.clear()
    dialog.another.click()
    _wait(lambda: dialog._running is None)  # noqa: SLF001
    assert used == [("picked", OTHER)]
    assert [c[1:] for c in calls if c[0] == "restart"] == [("192.0.2.1", OTHER)]
    results = _results(dialog)
    assert results["Desk 1"].startswith("Desk 1 restarts at ")
    assert results["Mine"].startswith("Not run: another host refused")
    dialog.reject()


def test_a_host_hidden_by_the_search_is_counted_and_left_out(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    monkeypatch.setattr(window.hosts, "visible_items", lambda: hosts[:3])
    dialog = _open(window, monkeypatch, "spooler")
    assert [r[1] for r in _rows(dialog)] == ["Desk 1", "Desk 2", "Desk 3"]
    assert dialog.where.text() == "3 hosts in 1 group: Lab A"
    assert ("1 selected host is hidden by the search or a closed group, and is left out."
            in dialog.lines.text())  # fmt: skip
    dialog.reject()


def test_the_tools_open_on_the_first_ten_and_a_path_is_asked_once(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(places, "require_folder", lambda path: None)
    monkeypatch.setattr(places, "open_folder", opened.append)
    monkeypatch.setattr(runner, "AT_ONCE", 2)
    monkeypatch.setattr(hosts_tool, "AT_ONCE", 2)
    asked: list[QDialog] = []

    def answer(dialog: QDialog) -> int:
        asked.append(dialog)
        assert isinstance(dialog, OpenPathDialog)
        dialog.path.setEditText('"\\\\DESK-09\\D$\\Logs"')
        assert not dialog.open_button.isEnabled()
        assert dialog.opens.text().startswith("A \\\\name\\… path opens one PC.")
        dialog.path.setEditText("//DESK-09/D$/Logs")
        assert not dialog.open_button.isEnabled()
        dialog.path.setEditText("D:/Logs")
        assert dialog.open_button.isEnabled() and dialog.opens.text() == ""
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(runner, "run_modal", answer)
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    window.hosts.open_tools("c-share", hosts)
    _wait(lambda: len(opened) == 2)
    assert window.statusBar().currentMessage().endswith(" · Only the first 2 open at once.")
    window.hosts.open_tools("path", hosts)
    _wait(lambda: len(opened) == 4)
    assert window.statusBar().currentMessage().endswith(" · Only the first 2 open at once.")
    assert len(asked) == 1 and asked[0].windowTitle() == "Open a folder on 2 hosts"
    intro = asked[0].findChildren(QLabel)[0].text()
    assert intro.startswith("Opens the same folder on the first 2 hosts")
    first_two = ("192.0.2.1", "192.0.2.2")
    shares = [places.share(a) for a in first_two]
    logs = [places.typed_path(a, "D:/Logs") for a in first_two]
    assert sorted(opened) == sorted(shares + logs)
    assert all(path.endswith("Logs") for path in logs)


def test_the_menu_for_several_hosts_has_the_tools_in_their_groups(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    menu = QMenu()
    window.hosts.fill_item_menu(menu, hosts)
    groups = {a.text(): a.menu() for a in menu.actions() if a.menu() is not None}
    folders, admin = groups["Folders"], groups["Admin tools"]
    assert isinstance(folders, QMenu) and isinstance(admin, QMenu)
    assert [a.text() for a in folders.actions()] == [
        "Open C$ on 4 hosts", "Open the Startup folder on 4 hosts", "Open a path on 4 hosts…",
    ]  # fmt: skip
    assert [a.text() for a in admin.actions()] == [
        "Open Computer Management on 4 hosts", "Open Event Viewer on 4 hosts",
        "Open Services on 4 hosts",
    ]  # fmt: skip
    consoles: list[str] = []
    monkeypatch.setattr(places, "open_console", lambda address, console: consoles.append(address))
    monkeypatch.setattr(window.hosts, "selected_items", lambda: hosts)
    admin.actions()[2].trigger()
    _wait(lambda: len(consoles) == 4)
    assert sorted(consoles) == sorted(h.connect_address for h in hosts)


def test_the_commands_for_several_hosts_sit_in_their_groups_and_open_the_window(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    menu = QMenu()
    window.hosts.fill_item_menu(menu, hosts)
    groups = {a.text(): a.menu() for a in menu.actions() if a.menu() is not None}
    assert list(groups)[:6] == ["Check", "Folders", "Admin tools", "Users", "Printers", "Power"]
    texts = {name: [a.text() for a in m.actions()] for name, m in groups.items()
             if isinstance(m, QMenu)}  # fmt: skip
    assert texts["Check"] == ["Don't ask for another account for 4 hosts"]
    assert texts["Users"] == ["Send a message to 4 hosts…", "Log off everyone on 4 hosts…"]
    assert texts["Printers"] == ["Restart Print Spooler on 4 hosts…"]
    assert texts["Power"] == [
        "Wake 4 hosts", "Restart 4 hosts…", "Shut down 4 hosts…", "",
        "Cancel the pending restart on 4 hosts",
    ]  # fmt: skip
    opened: list[QDialog] = []
    monkeypatch.setattr(hosts_tool, "run_modal", lambda d: opened.append(d) or 0)
    monkeypatch.setattr(window.hosts, "selected_items", lambda: hosts)
    power = groups["Power"]
    assert isinstance(power, QMenu)
    power.actions()[1].trigger()
    dialog = opened[0]
    assert isinstance(dialog, SeveralDialog) and dialog.windowTitle() == "Restart hosts"
    _wait(lambda: dialog._reading is None)  # noqa: SLF001
    dialog.reject()


def test_one_message_reaches_everyone_at_their_screen_with_each_pcs_result(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[tuple[Any, ...]] = []
    monkeypatch.setattr(sessions, "send_message", lambda *a: sent.append(a))
    monkeypatch.setattr(runner.getpass, "getuser", lambda: "zed")
    dialog = _open(window, monkeypatch, "message")
    assert dialog.windowTitle() == "Send a message"
    assert dialog.where.text().endswith("<br>2 people on 1 host: 1 active, 1 disconnected.")
    assert dialog.note.text().startswith("Everyone logged on and connected gets it, even with")
    assert dialog.action.text() == "&Send to 2 hosts" and not dialog.action.isEnabled()
    dialog.box.setPlainText("  This PC restarts at 22:00.  ")
    assert dialog.action.isEnabled()
    dialog.go()
    _ran(dialog)
    assert sent == [("192.0.2.1", 1, "Message from zed", "This PC restarts at 22:00.", None)]
    assert _results(dialog) == {
        "Desk 1": "Sent to ana", "Desk 2": "Left out", "Desk 3": "Left out",
        "Mine": "No one at their screen",
    }  # fmt: skip
    assert dialog.where.text().startswith(
        "Message sent to 1 of 4. 1 had no one at their screen; 1 didn't answer; 1 answered as "
        "another PC.<br>"
    )
    lines = [line for line in window.hosts._history if line.command == "message"]  # noqa: SLF001
    assert [(line.host, line.people) for line in lines] == [("Desk 1", ("ana",))]
    raw = b"".join(
        p.read_bytes()
        for p in window.hosts.document.path.with_suffix(  # type: ignore[union-attr]
            ".history"
        ).glob("*.history")
    )
    assert b"22:00" not in raw
    dialog.reject()


def test_message_sits_first_in_users_for_several_hosts(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    assert window.hosts.document is not None
    menu = QMenu()
    window.hosts.fill_item_menu(menu, window.hosts.document.hosts.hosts)
    users = next(a.menu() for a in menu.actions() if a.text() == "Users")
    assert isinstance(users, QMenu)
    assert [a.text() for a in users.actions()] == [
        "Send a message to 4 hosts…", "Log off everyone on 4 hosts…",
    ]  # fmt: skip


def test_a_pinned_service_restarts_with_its_dependents_on_every_ticked_pc(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    restarted: list[tuple[str, str, bool]] = []

    def restart(address: str, name: str, account: object = None, **more: Any) -> tuple[()]:
        restarted.append((address, name, bool(more.get("dependents"))))
        if address != "192.0.2.1":
            late = (services.Dependent("DoSvc", "Delivery Optimization"),)
            raise services.NotStartedAgain(late, RemoteError(Reason.OTHER, 1053), restarted=True)
        return ()

    monkeypatch.setattr(services, "restart_service", restart)
    window.hosts.pin_service("wuauserv", "Windows Update", "Update")
    pin_id = "service:wuauserv"
    assert window.hosts.document is not None
    hosts = window.hosts.document.hosts.hosts
    menu = QMenu()
    window.hosts.fill_item_menu(menu, hosts)
    admin = next(a.menu() for a in menu.actions() if a.text() == "Admin tools")
    assert isinstance(admin, QMenu)
    assert [a.text() for a in admin.actions()][-1] == "Restart Windows Update on 4 hosts…"
    window.hosts.table.select_ids([h.id for h in hosts[:2]])
    button = window.hosts.details.buttons[f"quick:{pin_id}"]
    assert button.isEnabled()
    dialog = _open(window, monkeypatch, pin_id)
    assert dialog.windowTitle() == "Restart Windows Update"
    assert dialog.note.text() == (
        "It stops for a few seconds on each PC, then starts again. The services that depend on "
        "it restart with it."
    )
    assert dialog.action.text() == "&Restart Windows Update on 2 hosts"
    dialog.go()
    _ran(dialog)
    assert restarted and all(name == "wuauserv" and deps for _a, name, deps in restarted)
    results = _results(dialog)
    assert results["Desk 1"] == "Restarted"
    assert "Not started again: Delivery Optimization" in results.values()
    late = next(
        item
        for item in (dialog.table.topLevelItem(i) for i in range(dialog.table.topLevelItemCount()))
        if item is not None and item.text(RESULT).startswith("Not started again")
    )
    assert late.toolTip(RESULT).startswith(f"Windows Update restarted on {late.text(HOST)}, but ")
    assert dialog.where.text().startswith("Windows Update restarted on 1 of ")
    row = dialog._rows_by_key[next(iter(dialog._rows_by_key))]  # noqa: SLF001
    slow = services.NotStopped("stopping")
    assert dialog._failed_text(row, slow) == "Not started: still stopping"  # noqa: SLF001
    assert dialog._failed_tip(row, slow).endswith(  # noqa: SLF001
        "is still stopping after 30 seconds, so it wasn't started again. Try again in a minute."
    )
    left = (services.Dependent("DoSvc", "Delivery"),)
    gone = services.NotStartedAgain(left, RemoteError(Reason.NOT_ADMIN, 5))
    assert dialog._failed_text(row, gone) == "Stopped: didn't start again"  # noqa: SLF001
    assert dialog._failed_tip(row, gone) == (  # noqa: SLF001
        f"Windows Update stopped on {row.target.name} and didn't start again, so Delivery stays "
        "stopped too: access denied. It needs an admin account on that PC."
    )
    off = RemoteError(Reason.OTHER, services.DISABLED)
    assert dialog._failed_text(row, off) == "Not restarted: disabled"  # noqa: SLF001
    assert dialog._failed_tip(row, off).endswith(  # noqa: SLF001
        "is disabled, so it was left as it is: Windows wouldn't start it again."
    )
    lines = [line for line in window.hosts.history_lines() if line.run]
    assert {(line.command, line.service) for line in lines} == {
        ("service-restart", "Windows Update")
    }
    dialog.reject()


def test_a_pinned_vnc_service_warns_that_connections_drop(
    window: CapyWindow, calls: list[tuple[Any, ...]], monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.pin_service("uvnc_service", "UltraVNC Server", "VNC")
    dialog = _open(window, monkeypatch, "service:uvnc_service")
    assert dialog.note.text().endswith(
        "Anyone connected to these PCs through it loses the connection and has to connect again."
    )
    dialog.reject()
