from collections.abc import Callable, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QAction, QIcon, QKeyEvent, QMouseEvent, QShortcut, QShowEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QMenu,
    QStyle,
    QStyleOptionViewItem,
    QToolButton,
    QTreeWidget,
    QTreeWidgetItem,
    QWidget,
)

from capypanel.core import settings
from capypanel.core.hosts import facts_store, history, listfile
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.remote import user_profiles
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.status import Status
from capypanel.core.remote.user_profiles import (
    Deleted,
    Kind,
    Outcome,
    Profile,
    Scan,
    State,
    Why,
)
from capypanel.ui.hosts_tool.history_window import HistoryWindow
from capypanel.ui.main_window import window as window_module
from capypanel.ui.menus import label
from capypanel.ui.profiles_tool import first_use, host_page, hosts_page, panels, rows, side, work
from capypanel.ui.profiles_tool import tool as tool_ui
from capypanel.ui.profiles_tool.host_page import HostPage, Stage
from capypanel.ui.profiles_tool.panels import DeleteDialog
from capypanel.ui.profiles_tool.rows import Filters
from capypanel.ui.profiles_tool.tool import ProfilesTool
from capypanel.ui.tab_strip import PINNED as HOSTS

SID = "S-1-5-21-1004336348-1177238915-682003330-"
GB = 1024**3


def _day(year: int, month: int, day: int) -> datetime:
    return datetime(year, month, day, 12, tzinfo=UTC)


def _row(name: str, number: int, used: datetime | None, **more: Any) -> Profile:
    sid = f"{SID}{number}"
    fields: dict[str, Any] = {
        "sid": sid, "key": sid, "user": f"EXAMPLE\\{name}", "known": True,
        "path": f"C:\\Users\\{name}", "kind": Kind.PROFILE, "state": State.READY,
        "last_used": used, "modified": used,
    }  # fmt: skip
    return Profile(**{**fields, **more})


ANA = _row("ana", 1104, _day(2026, 11, 10), state=State.IN_USE)
RUI = _row("rui", 1107, _day(2026, 11, 3))
BIA = _row("bia", 1112, _day(2026, 8, 14))
MARTA = _row("marta.old", 1147, _day(2025, 3, 11), user="marta.old", known=False)
OLD = Profile(
    "", "", "temp.joao", False, "C:\\Users\\temp.joao", Kind.FOLDER, State.READY,
    modified=_day(2025, 1, 7),
)  # fmt: skip
GONE = _row("pedro", 1098, None, user="pedro", known=False, kind=Kind.ENTRY, modified=None)
PUBLIC = Profile("", "", "Public", False, "C:\\Users\\Public", Kind.FOLDER, State.PROTECTED)
ROWS = (ANA, RUI, BIA, MARTA, OLD, GONE, PUBLIC)
SIZES = {RUI.ident: 3 * GB, BIA.ident: 6 * GB, MARTA.ident: GB // 2, OLD.ident: 40 * 1024**2}


class Pc:
    def __init__(self) -> None:
        self.answers: dict[str, Scan | BaseException] = {}
        self.scanned: list[tuple[str, Account | None]] = []
        self.sized: list[str] = []

    def scan(self, host: str, account: Account | None = None, **_more: object) -> Scan:
        self.scanned.append((host, account))
        answer = self.answers.get(host, Scan(host, "C:\\Users", ROWS))
        if isinstance(answer, BaseException):
            raise answer
        return answer

    def size(self, scanned: Scan, profile: Profile, account: Account | None = None,
             **_more: object) -> int | None:  # fmt: skip
        self.sized.append(profile.user)
        return SIZES.get(profile.ident, 0)


class Worker:
    def __init__(self) -> None:
        self.holding = False
        self.held: list[Callable[[], None]] = []

    def start(self, job: Callable[[], Any], done: Callable[[Any], None],
              failed: Callable[[BaseException], None], jobs: Any) -> None:  # fmt: skip
        def run() -> None:
            try:
                value = job()
            except Exception as e:  # noqa: BLE001 - as the tool's own worker does
                failed(e)
            else:
                done(value)

        if self.holding:
            self.held.append(run)
        else:
            run()

    def end(self, n: int = 1) -> None:
        for _turn in range(n):
            self.held.pop(0)()


@pytest.fixture
def pc(monkeypatch: pytest.MonkeyPatch) -> Pc:
    pc = Pc()
    monkeypatch.setattr(user_profiles, "scan", pc.scan)
    monkeypatch.setattr(user_profiles, "profile_size", pc.size)
    monkeypatch.setattr(tool_ui, "windows_account", lambda: "EXAMPLE\\support")
    return pc


@pytest.fixture
def worker(monkeypatch: pytest.MonkeyPatch) -> Worker:
    worker = Worker()
    monkeypatch.setattr(work, "start", worker.start)
    return worker


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path, pc: Pc, worker: Worker) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, clinic = HostList().add_group("Clinic")
    for name, address in (("DESK-10", "192.0.2.20"), ("DESK-03", "192.0.2.13"), ("LAB-02", "")):
        hl, _host = hl.add_host(name, clinic.id, address=address)
    hl, _host = hl.add_host("Front desk printer room", clinic.id)
    path = tmp_path / "clinic.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    win.show_tool("profiles")
    yield win
    win.close()


def _tool(win: CapyWindow) -> ProfilesTool:
    tool = win.tools["profiles"]
    assert isinstance(tool, ProfilesTool)
    return tool


def _id(win: CapyWindow, name: str) -> str:
    doc = win.hosts.document
    assert doc is not None
    return next(h.id for h in doc.hosts.hosts if h.name == name)


def _hosts(tool: ProfilesTool) -> list[str]:
    return [row[hosts_page.NAME] for row in tool.hosts_page.table.texts()]


def _host_row(tool: ProfilesTool, name: str) -> list[str]:
    return next(r for r in tool.hosts_page.table.texts() if r[hosts_page.NAME] == name)


def _open(win: CapyWindow, name: str = "DESK-03", focus: bool = True) -> HostPage:
    tool = _tool(win)
    tool.open_hosts([_id(win, name)], focus)
    page = tool.page(_id(win, name))
    assert page is not None
    return page


def _pick_row(page: HostPage, user: str) -> None:
    tree = page.table.tree
    for index in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(index)
        if item is not None and item.text(panels.USER) == user:
            tree.setCurrentItem(item)
            return
    raise AssertionError(user)


def _users(page: HostPage) -> list[str]:
    return [row[panels.USER] for row in page.table.texts()]


def _states(page: HostPage) -> dict[str, str]:
    return {row[panels.USER]: row[panels.STATE] for row in page.table.texts()}


def _tab_tip(tool: ProfilesTool, page: HostPage) -> str:
    return tool.tabs.bar.tabToolTip(tool.tabs.index_of(page.target.key))


def test_it_is_the_third_tool_and_its_hosts_tab_lists_hosts_open_list(
    window: CapyWindow, tmp_path: Path
) -> None:
    tool = _tool(window)
    assert list(window.tools) == ["hosts", "printers", "profiles", "ssh"]
    assert (tool.tool_name(), tool.ICON) == ("Profile cleanup", "profile-card")
    assert tool.list_picker.text() == "clinic"
    assert _hosts(tool) == ["DESK-03", "DESK-10", "LAB-02"]
    assert tool.tabs.current() == HOSTS and tool.tabs.pinned.tabText(0) == "Hosts (3)"
    assert tool.hosts_page.box.name.text() == "All hosts"
    assert tool.hosts_page.box.about.text() == "3 hosts"
    assert tool.status_label.text() == "3 hosts"
    assert _host_row(tool, "DESK-03") == ["DESK-03", "192.0.2.13", "Not checked", "", "", "", ""]
    bar = tool.bar
    assert (bar.scan_button.text().strip(), bar.scan_button.isEnabled()) == ("Scan", False)
    assert not bar.sizes_button.isEnabled() and not bar.delete_button.isEnabled()
    assert tool.nav.add_group_button.isHidden()

    hl, group = HostList().add_group("Lab")
    hl, _host = hl.add_host("LAB-07", group.id, address="198.51.100.7")
    other = tmp_path / "lab.json"
    listfile.save(other, hl, expected=None)
    window.hosts.open_list(other)
    assert tool.list_picker.text() == "lab" and _hosts(tool) == ["LAB-07"]
    tool._pick_list(tmp_path / "clinic.json")
    assert window.hosts.document is not None and window.hosts.document.path.name == "clinic.json"
    assert _hosts(tool) == ["DESK-03", "DESK-10", "LAB-02"]


def test_its_hosts_wait_behind_another_tool_and_fill_when_it_comes_to_the_front(
    window: CapyWindow, tmp_path: Path
) -> None:
    tool = _tool(window)
    assert window.show_tool("hosts")
    hl, group = HostList().add_group("Lab")
    hl, _host = hl.add_host("LAB-07", group.id, address="198.51.100.7")
    other = tmp_path / "lab.json"
    listfile.save(other, hl, expected=None)
    window.hosts.open_list(other)
    assert tool.list_picker.text() == "lab"
    assert _hosts(tool) == ["DESK-03", "DESK-10", "LAB-02"]
    assert window.show_tool("profiles") and _hosts(tool) == ["LAB-07"]


def test_the_status_column_is_hosts_own_last_check(window: CapyWindow) -> None:
    tool = _tool(window)
    key = _id(window, "DESK-03")
    window.hosts._status_found[key] = (Status.OFFLINE, datetime.now(UTC), None)
    window.hosts.host_changed.emit(key)
    assert _host_row(tool, "DESK-03")[hosts_page.STATUS] == "Offline"
    tool.hosts_page.table.select(key)
    card = tool.hosts_page.host_card
    assert tool.cards.currentWidget() is card and card.name.text() == "DESK-03"
    assert card.status.text().startswith("Offline · checked by Hosts at ")
    assert card.values()["Address"] == "192.0.2.13"
    QTest.mouseClick(card.name, Qt.MouseButton.LeftButton)
    assert QApplication.clipboard().text() == "DESK-03"
    assert window.statusBar().currentMessage() == "Copied: DESK-03"


def test_a_closed_group_stays_closed_after_a_restart(window: CapyWindow, tmp_path: Path) -> None:
    hl, clinic = HostList().add_group("Clinic")
    hl, lab = hl.add_group("Lab", parent=clinic.id)
    hl, _host = hl.add_host("LAB-01", lab.id, address="192.0.2.31")
    path = tmp_path / "wards.json"
    listfile.save(path, hl, expected=None)
    window.hosts.open_list(path)
    tool = _tool(window)
    item = tool.nav.groups.invisibleRootItem().child(0)
    assert item is not None and item.isExpanded()
    item.setExpanded(False)
    assert tool.prefs[tool_ui.CLOSED_KEY][str(path)] == [clinic.id]
    window.close()
    again = CapyWindow(settings.resolve_paths(tmp_path), window.prefs)
    again.show_tool("profiles")
    shut = _tool(again).nav.groups.invisibleRootItem().child(0)
    assert shut is not None and shut.childCount() and not shut.isExpanded()
    again.close()


def test_the_search_looks_through_every_host_and_a_group_narrows_them(
    window: CapyWindow, tmp_path: Path
) -> None:
    tool = _tool(window)
    hl, clinic = HostList().add_group("Clinic")
    hl, lab = hl.add_group("Lab", parent=clinic.id)
    hl, er = hl.add_group("ER")
    for name, group, address, tags in (
        ("DESK-01", clinic.id, "192.0.2.11", ()), ("LAB-01", lab.id, "192.0.2.31", ("lab",)),
        ("ER-01", er.id, "192.0.2.41", ()), ("SPARE", NO_GROUP, "192.0.2.90", ()),
    ):  # fmt: skip
        hl, _host = hl.add_host(name, group, address=address, tags=tags)
    path = tmp_path / "wards.json"
    listfile.save(path, hl, expected=None)
    window.hosts.open_list(path)
    assert _hosts(tool) == ["DESK-01", "ER-01", "LAB-01", "SPARE"]
    tool.nav.select_group(clinic.id)
    tool.nav.filter_changed.emit()
    assert _hosts(tool) == ["DESK-01", "LAB-01"]
    assert tool.hosts_page.box.name.text() == "Clinic"
    tool.hosts_page.search.setText("0.2.4")
    assert _hosts(tool) == ["ER-01"] and tool.hosts_page.box.about.text() == "1 of 4 shown"
    tool.hosts_page.search.clear()
    tool.nav.select_group(NO_GROUP)
    tool.nav.filter_changed.emit()
    assert _hosts(tool) == ["SPARE"]

    tool.nav.select_group(er.id)
    tool.nav.filter_changed.emit()
    assert tool.prefs[tool_ui.VIEWS_KEY][str(path)] == ["group", er.id]
    window.hosts.open_list(tmp_path / "clinic.json")
    assert _hosts(tool) == ["DESK-03", "DESK-10", "LAB-02"]
    window.hosts.open_list(path)
    assert _hosts(tool) == ["ER-01"]


def _record_checks(window: CapyWindow, monkeypatch: pytest.MonkeyPatch) -> list[list[str]]:
    calls: list[list[str]] = []

    def check(hosts: Any, *, status: bool, users: bool) -> None:
        assert status and not users
        calls.append([h.name for h in hosts])

    monkeypatch.setattr(window.hosts, "check_hosts", check)
    return calls


def test_refresh_checks_the_hosts_shown_or_the_tabs_host_as_hosts_does(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    calls = _record_checks(window, monkeypatch)
    bar = tool.bar
    assert bar.refresh_button.text().strip() == "Refresh all" and bar.refresh_button.isEnabled()
    bar.refresh_button.click()
    assert calls == [["DESK-03", "DESK-10", "LAB-02"]]
    _open(window)
    assert bar.refresh_button.text().strip() == "Refresh host"
    bar.refresh_button.click()
    assert calls[-1] == ["DESK-03"]
    monkeypatch.setattr(window.hosts, "checking", lambda: True)
    window.hosts.checks_changed.emit()
    assert not bar.refresh_button.isEnabled()


def test_picking_a_group_checks_the_hosts_not_checked_lately(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    calls = _record_checks(window, monkeypatch)
    now = datetime.now(UTC)
    window.hosts._status_found[_id(window, "DESK-03")] = (Status.ONLINE, now, None)
    window.hosts._status_found[_id(window, "DESK-10")] = (
        Status.OFFLINE, now - timedelta(minutes=30), None,
    )  # fmt: skip
    tool.nav.filter_changed.emit()
    assert calls == []
    doc = window.hosts.document
    assert doc is not None
    tool.nav.select_group(doc.hosts.groups[0].id)
    assert calls == [["DESK-10", "LAB-02"]]
    tool.hosts_page.search.setText("desk")
    assert len(calls) == 1
    tool.hosts_page.search.clear()
    tool.showEvent(QShowEvent())
    assert len(calls) == 2


def test_a_refresh_result_updates_one_row_without_refilling_the_table(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    refills: list[int] = []
    monkeypatch.setattr(tool, "_fill_hosts", lambda: refills.append(1))
    key = _id(window, "DESK-10")
    window.hosts._status_found[key] = (Status.ONLINE, datetime.now(UTC), None)
    window.hosts.host_changed.emit(key)
    window.hosts.checks_changed.emit()
    assert refills == [] and _host_row(tool, "DESK-10")[hosts_page.STATUS] == "Online"


def test_the_panels_open_wide_enough_for_long_names(window: CapyWindow) -> None:
    tool = _tool(window)
    assert tool.prefs.get(tool_ui.PANES_KEY) is None
    assert tool.side.minimumWidth() >= panels.RIGHT
    assert tool.inner.sizes()[1] >= panels.DETAILS or tool.inner.sizes()[1] == 0
    long_name = "Ward A - Corridor · 000000 - a very long host name indeed"
    lines = side.Lines(side.TAB_LINES)
    lines.show_entries([side.Entry("@x", long_name, "12:57")])
    lines.resize(220, lines.height())
    lines.show()
    QApplication.processEvents()
    delegate = lines.itemDelegate()
    assert isinstance(delegate, side.EntryDelegate)
    rect = lines.visualRect(lines.model().index(0, 0))
    metrics = lines.viewport().fontMetrics()
    entry = lines.entries.entries[0]
    _icon, name, words = delegate.boxes(rect, metrics, entry)
    assert words.width() >= metrics.horizontalAdvance("12:57") and words.right() <= rect.right()
    assert metrics.elidedText(long_name, Qt.TextElideMode.ElideRight, name.width()).endswith("…")
    assert delegate.tip(rect, metrics, entry) == long_name
    scanning = side.Entry("@x", long_name, "12:57", tip="Scanning the profiles…")
    assert delegate.tip(rect, metrics, scanning) == f"{long_name}\nScanning the profiles…"
    short = side.Entry("@y", "PC-1", "12:57", tip="Scanning the profiles…")
    assert delegate.tip(rect, metrics, short) == "Scanning the profiles…"
    lines.close()


def test_a_card_lists_every_line_and_scrolls_past_its_rows(qapp: QApplication) -> None:
    entries = [side.Entry(str(n), f"PC-{n}") for n in range(7)]
    lines = side.Lines(4)
    lines.show_entries(entries[:2])
    assert lines.height() == lines.height_for(2) < lines.full_height()
    lines.show_entries(entries)
    assert lines.texts() == [(f"PC-{n}", "") for n in range(7)]
    assert lines.height() == lines.full_height()
    lines.resize(220, lines.height())
    lines.show()
    QApplication.processEvents()
    bar = lines.verticalScrollBar()
    assert bar.maximum() > 0 and lines.focusPolicy() == Qt.FocusPolicy.TabFocus
    bar.setValue(bar.maximum())
    lines.show_entries([side.Entry(e.key, e.name, "done") for e in entries])
    assert bar.value() == bar.maximum()
    lines.show_entries(entries[:4])
    assert bar.maximum() == 0 and lines.focusPolicy() == Qt.FocusPolicy.NoFocus
    lines.close()


def test_a_click_or_enter_on_any_line_picks_it(qapp: QApplication) -> None:
    entries = [side.Entry(str(n), f"PC-{n}", "queued" if n % 2 else "") for n in range(7)]
    lines = side.Lines(4)
    lines.show_entries(entries)
    lines.resize(220, lines.height())
    lines.show()
    QApplication.processEvents()
    went: list[str] = []
    lines.picked.connect(went.append)
    last = lines.model().index(6, 0)
    lines.scrollTo(last)
    QApplication.processEvents()
    QTest.mouseClick(lines.viewport(), Qt.MouseButton.LeftButton,
                     pos=lines.visualRect(last).center())  # fmt: skip
    lines.setCurrentIndex(lines.model().index(5, 0))
    QTest.keyClick(lines, Qt.Key.Key_Return)
    assert went == ["6", "5"]
    lines.close()


def test_a_ticked_list_takes_its_cards_free_height_and_scrolls_only_past_it(
    qapp: QApplication,
) -> None:
    lines = side.Lines(6, grows=True)
    row = lines.height_for(1)
    lines.show_entries([side.Entry(str(n), f"PC-{n}") for n in range(9)])
    assert (lines.minimumHeight(), lines.maximumHeight()) == (6 * row, 9 * row)
    assert lines.sizeHint().height() == 9 * row
    lines.show_entries([side.Entry("1", "PC-1")])
    assert lines.minimumHeight() == lines.maximumHeight() == row
    card = side.TickedCard()
    card.resize(331, 520)
    card.show()
    many = [_row(f"user{n}", 2000 + n, None) for n in range(30)]
    card.show_ticked(many[:9], {}, scanned=True)
    QApplication.processEvents()
    bar = card.lines.verticalScrollBar()
    assert card.lines.height() == 9 * row and bar.maximum() == 0
    card.show_ticked(many, {}, scanned=True)
    QApplication.processEvents()
    assert 9 * row < card.lines.height() < 30 * row and bar.maximum() > 0
    assert card.lines.height() % row == 0
    card.close()


def test_a_ticked_list_shows_whole_rows_with_its_words_right_under_it(qapp: QApplication) -> None:
    entries = [side.Entry(str(n), f"PC-{n}") for n in range(30)]
    ticked, run, host = side.TickedCard(), side.RunCard(), side.HostCard()
    ticked.show_ticked([_row(f"user{n}", 2000 + n, None) for n in range(30)], {}, scanned=True)
    run.show_run(False, "Deleting", "", 1, 30, entries)
    host.show_ticked(entries)
    for card, gap in ((ticked, 7), (run, 11), (host, 7)):
        card.show()
        fit = card.fit
        step = fit.lines.line + side.GAP
        for tall in range(520, 520 + step):
            card.resize(331, tall)
            QApplication.processEvents()
            shown = fit.lines.height()
            assert shown % step == 0 and shown < fit.lines.all_height()
            assert fit.below.y() == shown + gap
            assert 0 <= fit.height() - fit.below.geometry().bottom() - 1 < step
        card.close()


def test_a_group_or_list_picked_while_a_hosts_tab_is_in_front_brings_the_hosts_tab_back(
    window: CapyWindow,
) -> None:
    tool = _tool(window)
    _open(window)
    assert tool.tabs.current() == _id(window, "DESK-03")
    tool.nav.filter_changed.emit()
    assert tool.tabs.current() == HOSTS
    tool.switch(_id(window, "DESK-03"))
    item = tool.nav.everything.topLevelItem(0)
    assert item is not None
    tool.nav.everything.itemClicked.emit(item, 0)
    assert tool.tabs.current() == HOSTS
    tool.hosts_page.search.setText("desk-10")
    tool.nav.everything.itemClicked.emit(item, 0)
    assert tool.hosts_page.search.text() == "" and len(_hosts(tool)) == 3
    tool.switch(_id(window, "DESK-03"))
    lists = tool.list_picker.menu()
    lists.aboutToShow.emit()
    next(a for a in lists.actions() if a.isChecked()).trigger()
    assert tool.tabs.current() == HOSTS


def test_a_double_click_or_enter_opens_a_hosts_tab_and_goes_to_it(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    table = tool.hosts_page.table
    key = _id(window, "DESK-03")
    table.select(key)
    assert tool.bar.scan_button.text().strip() == "Scan DESK-03"
    item = table.tree.currentItem()
    assert item is not None
    table.tree.itemDoubleClicked.emit(item, 0)
    assert pc.scanned == [("192.0.2.13", None)] and tool.tabs.current() == key
    assert tool.tabs.tab_keys() == [key]
    tool.switch(HOSTS)
    table.select(key)
    QApplication.sendEvent(table.tree, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return,
                                                 Qt.KeyboardModifier.NoModifier))  # fmt: skip
    assert tool.tabs.current() == key and len(pc.scanned) == 1


def _hosts_menu(win: CapyWindow, *names: str) -> QMenu:
    win.hosts.table.select_ids([_id(win, name) for name in names])
    menu = QMenu()
    win.hosts.fill_item_menu(menu, win.hosts.selected_items())
    return menu


def test_hosts_right_click_opens_them_here_each_in_its_own_tab_and_scanned(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    window.show_tool("hosts")
    menu = _hosts_menu(window, "DESK-03")
    texts = [a.text() for a in menu.actions()]
    at = texts.index("&Open in Profile cleanup")
    assert texts[at - 1] == "&All commands…" and texts[at + 1] == "Open in SS&H"
    assert not menu.actions()[at].icon().isNull()
    menu.actions()[at].trigger()
    key = _id(window, "DESK-03")
    assert window.shown_tool() is tool and tool.tabs.current() == key
    assert pc.scanned == [("192.0.2.13", None)]

    window.show_tool("hosts")
    menu = _hosts_menu(window, "DESK-03", "DESK-10")
    texts = [a.text() for a in menu.actions()]
    at = texts.index("&Open 2 hosts in Profile cleanup")
    assert texts[at - 10 : at] == [
        "Re&fresh 2 hosts", "Re&ad PC facts of 2 hosts", "",
        "Check", "Folders", "Admin tools", "Users", "Printers", "Power", "",
    ]  # fmt: skip
    assert texts[at + 1] == "Open 2 hosts in SS&H"
    menu.actions()[at].trigger()
    assert window.shown_tool() is tool and tool.tabs.tab_keys() == [key, _id(window, "DESK-10")]
    assert [a for a, _b in pc.scanned] == ["192.0.2.13", "192.0.2.20"]


def test_from_hosts_its_first_use_warning_comes_first_and_cancelled_opens_nothing(
    window: CapyWindow, pc: Pc, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    window.show_tool("hosts")
    monkeypatch.setattr(window_module, "on_screen", lambda _window: True)
    answers = iter([QDialog.DialogCode.Rejected, QDialog.DialogCode.Accepted])
    monkeypatch.setattr(first_use, "run_modal", lambda _dialog: next(answers))
    assert tool.first_use_pending()
    window.hosts.open_in("profiles", [_id(window, "DESK-03")])
    assert window.shown_tool() is window.hosts and tool.tabs.tab_keys() == [] and not pc.scanned
    window.hosts.open_in("profiles", [_id(window, "DESK-03")])
    assert window.shown_tool() is tool and tool.tabs.tab_keys() == [_id(window, "DESK-03")]


def test_a_middle_click_or_ctrl_enter_opens_it_behind(window: CapyWindow, pc: Pc) -> None:
    tool = _tool(window)
    table = tool.hosts_page.table
    table.select(_id(window, "DESK-10"))
    QApplication.sendEvent(table.tree, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return,
                                                 Qt.KeyboardModifier.ControlModifier))  # fmt: skip
    assert tool.tabs.current() == HOSTS and tool.tabs.tab_keys() == [_id(window, "DESK-10")]
    item = table.tree.topLevelItem(0)
    assert item is not None
    where = QPointF(table.tree.visualItemRect(item).center())
    release = QMouseEvent(QEvent.Type.MouseButtonRelease, where, where,
                          Qt.MouseButton.MiddleButton, Qt.MouseButton.NoButton,
                          Qt.KeyboardModifier.NoModifier)  # fmt: skip
    QApplication.sendEvent(table.tree.viewport(), release)
    assert tool.tabs.current() == HOSTS and len(tool.tabs.tab_keys()) == 2
    assert [a for a, _b in pc.scanned] == ["192.0.2.20", "192.0.2.13"]


def test_scan_with_several_hosts_picked_opens_each_behind(window: CapyWindow) -> None:
    tool = _tool(window)
    table = tool.hosts_page.table
    for index in range(table.tree.topLevelItemCount()):
        item = table.tree.topLevelItem(index)
        assert item is not None
        item.setSelected(True)
    assert tool.bar.scan_button.text().strip() == "Scan 3 hosts"
    tool.bar.scan_button.click()
    assert tool.tabs.current() == HOSTS and len(tool.tabs.tab_keys()) == 3
    assert _host_row(tool, "DESK-03")[3:6] == ["7", "5", ""]


def test_scan_with_one_host_picked_stays_on_the_hosts_tab(window: CapyWindow, pc: Pc) -> None:
    tool = _tool(window)
    progress = tool.progress
    assert progress.title.text() == "No host in tabs"
    assert progress.summary.text() == ("Double-click a host to open it, or pick hosts and click "
                                       "Scan to scan them here.")  # fmt: skip
    key = _id(window, "DESK-03")
    tool.hosts_page.table.select(key)
    assert tool.bar.scan_button.toolTip() == (
        "Reads DESK-03's profiles in a tab behind; you stay on this list"
    )
    tool.bar.scan_button.click()
    assert tool.tabs.current() == HOSTS and tool.tabs.tab_keys() == [key]
    assert (progress.title.text(), progress.summary.text()) == (
        "1 host in tabs", "0 working · 1 done",
    )  # fmt: skip
    tool.bar.scan_button.click()
    assert tool.tabs.current() == HOSTS and len(pc.scanned) == 2


def test_typing_never_scans_and_the_empty_table_offers_the_typed_host(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    page = tool.hosts_page
    page.search.setText("192.0.2.50")
    page.search.returnPressed.emit()
    assert pc.scanned == [] and _hosts(tool) == []
    table = page.table
    assert table.scan_button.text() == "Scan 192.0.2.50" and table._empty.isVisibleTo(table)
    table.scan_button.click()
    assert pc.scanned == [("192.0.2.50", None)] and tool.tabs.current() == "@192.0.2.50"
    typed = tool.page("@192.0.2.50")
    assert typed is not None and typed.box.name.text() == "User profiles on 192.0.2.50"


def test_the_typed_host_is_offered_under_the_rows_while_no_row_is_it(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    page, table = tool.hosts_page, tool.hosts_page.table
    page.search.setText("DESK-1")
    page.search.returnPressed.emit()
    assert _hosts(tool) == ["DESK-10"] and not table._empty.isVisibleTo(table)
    [under] = table.offer_buttons()
    assert under.text() == "Scan DESK-1" and pc.scanned == []
    under.click()
    assert pc.scanned == [("DESK-1", None)] and tool.tabs.current() == "@DESK-1"
    for typed in ("desk-10", "192.0.2.13"):
        page.search.setText(typed)
        page.search.returnPressed.emit()
        assert _hosts(tool) and not table.offer_buttons(), typed
    page.search.setText("front desk")
    page.search.returnPressed.emit()
    assert _hosts(tool) == [] and table._empty.isVisibleTo(table)
    assert table.scan_button.isHidden() and not table.offer_buttons()


def test_a_scan_shows_the_host_its_profiles_and_fills_the_hosts_tab(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    page = _open(window)
    assert page.box.name.text() == "User profiles on DESK-03"
    about = page.box.about.text()
    assert about.startswith("192.0.2.13 · scanned at ") and about.endswith(" · as EXAMPLE\\support")
    assert page.filters.shown.text() == "6 of 7 shown"  # Windows' own is hidden at first
    assert page.table.texts() == [
        ["", "EXAMPLE\\ana", "11/10/2026", "", "In use"],
        ["", "EXAMPLE\\rui", "11/03/2026", "", "Can be deleted"],
        ["", "EXAMPLE\\bia", "08/14/2026", "", "Can be deleted"],
        ["", "marta.old  (unknown)", "03/11/2025", "", "Can be deleted"],
        ["", "pedro  (unknown)", "—", "", "Can be deleted"],
        ["", "temp.joao  (unknown)", "—", "", "Can be deleted"],
    ]
    titles = page.table.tree.headerItem()
    assert [titles.text(c) for c in range(titles.columnCount())] == [
        "", "User", "Last used", "Size", "State"]  # fmt: skip
    assert tool.status_label.text() == "DESK-03 · 7 profiles · 5 can be deleted"
    bar = tool.bar
    assert bar.scan_button.text().strip() == "Scan again" and bar.scan_button.isEnabled()
    assert "DESK-03" in bar.scan_button.toolTip() and bar.sizes_button.isEnabled()
    assert bar.delete_button.text().strip() == "Delete profiles…"
    assert page.ticked_card.title.text() == "No profile ticked"
    row = _host_row(tool, "DESK-03")
    assert row[hosts_page.PROFILES : hosts_page.DELETABLE + 1] == ["7", "5"]
    assert row[hosts_page.SCAN] != "" and _tab_tip(tool, page).startswith("Scanned at ")


def test_the_filters_narrow_the_rows(window: CapyWindow) -> None:
    page = _open(window)
    page.filters.hide_own.setChecked(False)
    assert "Public" in "".join(_users(page)) and page.filters.shown.text() == "7 of 7 shown"
    page.filters.leftovers.setChecked(True)
    assert _users(page) == ["pedro  (unknown)", "Public  (unknown)", "temp.joao  (unknown)"]
    page.filters.hide_own.setChecked(True)
    assert page.filters.shown.text() == "2 of 7 shown"
    since = page.filters.since
    choices = [since.itemText(i) for i in range(since.count())]
    assert choices == ["Any time", "1 month", "3 months", "6 months", "1 year"]


def test_unused_for_goes_by_the_last_use_or_else_the_folders_date() -> None:
    now = _day(2026, 11, 10)
    shown = rows.visible(ROWS, Filters(hide_own=False, months=6), now)
    assert shown == [MARTA, OLD]
    assert rows.visible(ROWS, Filters(hide_own=False, months=1), now) == [BIA, MARTA, OLD]
    assert GONE not in rows.visible(ROWS, Filters(months=12), now)
    assert rows.visible(ROWS, Filters(hide_own=False)) == list(ROWS)
    assert rows.visible(ROWS, Filters(leftovers=True)) == [OLD, GONE]


def test_a_click_on_a_column_title_sorts_by_what_the_cells_mean(window: CapyWindow) -> None:
    page = _open(window)
    page.count_sizes()
    tree = page.table.tree
    tree.sortByColumn(panels.SIZE, Qt.SortOrder.DescendingOrder)
    assert _users(page)[:3] == ["EXAMPLE\\bia", "EXAMPLE\\rui", "marta.old  (unknown)"]
    tree.sortByColumn(panels.USED, Qt.SortOrder.AscendingOrder)
    assert _users(page)[2:4] == ["marta.old  (unknown)", "EXAMPLE\\bia"]
    tree.sortByColumn(panels.USER, Qt.SortOrder.AscendingOrder)
    assert _users(page)[:2] == ["EXAMPLE\\ana", "EXAMPLE\\bia"]


def _windows(monkeypatch: pytest.MonkeyPatch, during: Callable[[Any], None] | None = None,
             ) -> list[Any]:  # fmt: skip
    opened: list[Any] = []

    def run(dialog: Any) -> int:
        opened.append(dialog)
        if during is not None:
            during(dialog)
        return 0

    monkeypatch.setattr(host_page, "run_modal", run)
    return opened


def test_details_open_in_a_window_and_say_why_a_row_is_in_its_state(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    page = _open(window)
    opened = _windows(monkeypatch)
    _pick_row(page, "marta.old  (unknown)")
    tree = page.table.tree
    QApplication.sendEvent(tree, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Return,
                                           Qt.KeyboardModifier.NoModifier))  # fmt: skip
    shown = opened[-1]
    assert shown.windowTitle() == "Profile marta.old on DESK-03"
    details = shown.details
    assert details.shown_value("name") == "marta.old"
    assert details.shown_value("sid") == f"{SID}1147"
    assert details.shown_value("path") == "C:\\Users\\marta.old"
    assert details.shown_value("account") == ""
    assert details.shown_value("used") == "03/11/2025"
    assert shown.close_button.isDefault() and shown.tick.isEnabled() and not shown.tick.isChecked()
    tree.resize(1100, 446)
    QApplication.processEvents()
    item = tree.currentItem()
    assert item is not None
    cell = tree.visualItemRect(item)
    state = QRect(tree.columnViewportPosition(panels.STATE), cell.top(),
                  tree.columnWidth(panels.STATE), cell.height())  # fmt: skip
    where = panels.info_rect(state).center()
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=where)
    QApplication.processEvents()
    assert len(opened) == 2 and opened[-1].windowTitle() == "Profile marta.old on DESK-03"
    other = tree.itemBelow(item) or tree.itemAbove(item)
    assert other is not None
    above = QPoint(where.x(), tree.visualItemRect(other).center().y())
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=above)
    QApplication.processEvents()
    picked = page.table.selected()
    assert len(opened) == 2 and picked is not None and picked != MARTA
    monkeypatch.setattr(panels, "popup", lambda menu, _where: menu.actions()[0].trigger())
    page.table._menu(tree.visualItemRect(item).center())
    assert len(opened) == 3

    def tick(dialog: Any) -> None:
        dialog.tick.setChecked(True)
        assert dialog.tick.isChecked() and page.table.is_ticked(MARTA.ident)

    _windows(monkeypatch, tick)
    page.show_details(MARTA.ident)
    assert page.ticked() == [MARTA]
    opened = _windows(monkeypatch)
    page.show_details(ANA.ident)
    details = opened[-1].details
    assert details.shown_value("account") == "EXAMPLE\\ana" and not opened[-1].tick.isEnabled()
    assert rows.state_why(ANA, "C:\\Users").startswith("This person is signed in now.")
    outside = _row("svc", 1150, None, state=State.OUTSIDE, path="D:\\Perfis\\svc")
    assert rows.state_why(outside, "C:\\Users").endswith("profiles inside C:\\Users.")
    tree = page.table.tree
    item = tree.topLevelItem(0)
    assert item is not None and item.toolTip(panels.STATE).startswith("This person is signed")


def test_sizes_are_counted_on_demand_for_the_rows_shown_that_have_a_folder(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    page = _open(window)
    assert pc.sized == [] and tool.bar.sizes_button.text().strip() == "Calculate sizes"
    tool.bar.sizes_button.click()
    assert "pedro" not in pc.sized and "Public" not in pc.sized
    assert len(pc.sized) == 5
    sizes = {row[panels.USER]: row[panels.SIZE] for row in page.table.texts()}
    assert sizes["EXAMPLE\\rui"] == "3.0 GB" and sizes["marta.old  (unknown)"] == "0.5 GB"
    assert sizes["temp.joao  (unknown)"] == "40 MB" and sizes["pedro  (unknown)"] == ""
    assert not page.counting() and tool.bar.sizes_button.text().strip() == "Calculate sizes"
    page.count_sizes()
    assert len(pc.sized) == 5


def test_counting_can_be_stopped_and_what_was_counted_stays(
    window: CapyWindow, worker: Worker
) -> None:
    tool = _tool(window)
    page = _open(window)
    worker.holding = True
    page.count_sizes()
    assert len(worker.held) == work.AT_ONCE and page.counting()
    assert tool.bar.sizes_button.text().strip() == "Stop the count"
    assert _tab_tip(tool, page) == "Calculating sizes: 0 of 5"
    assert [row[panels.SIZE] for row in page.table.texts()].count("counting…") == 5
    worker.end()
    assert len(worker.held) == 4 and _tab_tip(tool, page) == "Calculating sizes: 1 of 5"
    tool.bar.sizes_button.click()
    assert not page.counting() and tool.bar.sizes_button.text().strip() == "Calculate sizes"
    assert "counting…" not in [row[panels.SIZE] for row in page.table.texts()]
    while worker.held:
        worker.end()
    assert sum(size is not None for size in page._sizes.values()) == 1


def test_reads_and_counts_share_one_limit_across_every_tab_and_reads_go_first(
    window: CapyWindow, worker: Worker, tmp_path: Path, pc: Pc
) -> None:
    tool = _tool(window)
    hl, ward = HostList().add_group("Ward")
    for n in range(6):
        hl, _host = hl.add_host(f"PC-{n}", ward.id, address=f"192.0.2.{50 + n}")
    path = tmp_path / "ward.json"
    listfile.save(path, hl, expected=None)
    window.hosts.open_list(path)
    first = _open(window, "PC-0")
    worker.holding = True
    first.count_sizes()
    assert len(worker.held) == 4
    tool.open_hosts([_id(window, f"PC-{n}") for n in range(1, 6)], False)
    pages = [tool.page(_id(window, f"PC-{n}")) for n in range(1, 6)]
    assert all(p is not None and p.stage is Stage.QUEUED for p in pages)
    assert _tab_tip(tool, pages[0]) == "Waiting to scan"  # type: ignore[arg-type]
    assert _host_row(tool, "PC-1")[hosts_page.SCAN] == "queued"
    worker.end()
    assert pages[0] is not None and pages[0].stage is Stage.SCANNING
    assert _host_row(tool, "PC-1")[hosts_page.SCAN] == "scanning…"
    assert pc.scanned[-1] == ("192.0.2.50", None) and len(worker.held) == 4
    while worker.held:
        worker.end()
    assert all(p is not None and p.stage is Stage.SCANNED for p in pages)
    assert len(pc.sized) == 5
    progress = tool.progress
    assert (progress.title.text(), progress.summary.text()) == (
        "6 hosts in tabs", "0 working · 6 done",
    )  # fmt: skip
    shown = progress.lines.texts()
    assert len(shown) == 6 and progress.lines.height() == progress.lines.full_height()
    progress.lines.clicked.emit(progress.lines.model().index(5, 0))
    assert tool.tabs.current() == _id(window, shown[5][0])


def test_scanning_the_same_host_again_keeps_the_sizes_of_rows_still_there(
    window: CapyWindow, pc: Pc
) -> None:
    tool = _tool(window)
    page = _open(window)
    page.count_sizes()
    pc.answers["192.0.2.13"] = Scan("192.0.2.13", "C:\\Users", (ANA, RUI, MARTA))
    tool.bar.scan_button.click()
    assert len(pc.scanned) == 2
    sizes = {row[panels.USER]: row[panels.SIZE] for row in page.table.texts()}
    assert sizes == {"EXAMPLE\\ana": "0 MB", "EXAMPLE\\rui": "3.0 GB",
                     "marta.old  (unknown)": "0.5 GB"}  # fmt: skip
    other = _open(window, "DESK-10")
    assert other.table.texts()[0][panels.SIZE] == ""


def test_a_host_that_doesnt_answer_says_so_and_offers_to_try_again(
    window: CapyWindow, pc: Pc, caplog: pytest.LogCaptureFixture
) -> None:
    tool = _tool(window)
    pc.answers["192.0.2.13"] = RemoteError(Reason.UNREACHABLE)
    page = _open(window)
    assert "User profiles scan on DESK-03 failed: RemoteError" in caplog.text
    card = page.card
    assert card is not None and card.heading.text() == "DESK-03 didn't answer"
    assert card.body.text().endswith("Nothing was read.")
    assert [b.text() for b in card.buttons] == ["Try again"]
    assert tool.status_label.text() == "DESK-03 · didn't answer"
    assert " · tried at " in page.box.about.text() and not page.filters.isEnabled()
    assert tool.bar.scan_button.isEnabled() and not tool.bar.sizes_button.isEnabled()
    assert _tab_tip(tool, page) == "DESK-03 didn't answer"
    assert _host_row(tool, "DESK-03")[hosts_page.SCAN] == "didn't answer"
    del pc.answers["192.0.2.13"]
    card.buttons[0].click()
    assert len(pc.scanned) == 2 and len(page.table.texts()) == 6


def test_a_host_that_refuses_the_account_offers_another_one(
    window: CapyWindow, pc: Pc, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    pc.answers["192.0.2.13"] = error = RemoteError(Reason.REJECTED, 5)
    asked: list[tuple[str, BaseException | None]] = []
    monkeypatch.setattr(
        window.hosts.runner, "another_account",
        lambda target, error, again: asked.append((target.name, error)),
    )  # fmt: skip
    page = _open(window)
    card = page.card
    assert card is not None
    assert card.heading.text() == "DESK-03 refused the account EXAMPLE\\support"
    assert [b.text() for b in card.buttons] == ["Try another account…", "Try again"]
    assert tool.status_label.text() == "DESK-03 · account refused"
    assert _tab_tip(tool, page).startswith("Refused the account EXAMPLE\\support: The PC")
    assert _host_row(tool, "DESK-03")[hosts_page.SCAN] == "account refused"
    card.buttons[0].click()
    assert asked == [("DESK-03", error)]


def test_any_other_failure_names_windows_error(window: CapyWindow, pc: Pc) -> None:
    pc.answers["192.0.2.13"] = RemoteError(Reason.OTHER, 1722)
    page = _open(window)
    card = page.card
    assert card is not None and card.heading.text() == "Couldn't read DESK-03's profiles"
    assert card.body.text().startswith("Windows error 1722.")
    said = rows.failure(TimeoutError("slow"), "DESK-03", "192.0.2.13", "EXAMPLE\\support")
    assert "took too long" in said.lines[0] and not said.another_account


def test_sizes_read_in_gigabytes_from_a_tenth_up_and_megabytes_under() -> None:
    assert rows.size_text(int(3.44 * GB)) == "3.4 GB"
    assert rows.size_text(250 * GB) == "250 GB"
    assert rows.size_text(GB // 10) == "0.1 GB"
    assert rows.size_text(40 * 1024**2) == "40 MB"
    assert rows.size_text(1) == "1 MB" and rows.size_text(0) == "0 MB"


def test_the_side_panel_gives_width_before_the_hosts_table_scrolls(window: CapyWindow) -> None:
    tool = _tool(window)
    table = tool.hosts_page.table
    window.show()

    def at(width: int) -> int:
        window.resize(width, 760)
        QApplication.processEvents()
        return tool.inner.sizes()[1]

    wanted = at(1800)
    assert wanted >= panels.DETAILS
    need = table.squeeze.least_room()
    viewport = table.tree.viewport()
    least = tool.side.minimumWidth()
    for width in range(1800, 900, -20):
        side = at(width)
        assert least <= side <= wanted
        assert side == least or viewport.width() >= need, width
    smallest = at(900)
    assert smallest == least or viewport.width() >= need
    tool.save_state()
    assert tool.prefs[tool_ui.PANES_KEY][1] == wanted
    assert at(1800) == wanted


def test_the_panels_widths_and_view_choices_are_kept(window: CapyWindow) -> None:
    tool = _tool(window)
    tool.save_state()
    left, right = tool.prefs[tool_ui.PANES_KEY]
    assert left > 0 and right > 0
    assert tool_ui._two_widths([230, 300]) == (230, 300)
    assert tool_ui._two_widths([0, 300]) is None and tool_ui._two_widths("wide") is None
    panes = [tool.show_groups, tool.show_tags, tool.show_details]
    assert tool.view_actions() == [panes, [tool.sort_menu.menuAction()]]
    tool.show_tags.setChecked(False)
    assert tool.nav.tags.isHidden() and tool.prefs[tool_ui.SHOWN_KEY]["tags"] is False
    tool.show_details.setChecked(False)
    assert tool.side.isHidden() and tool.prefs[tool_ui.SHOWN_KEY]["details"] is False
    tool.show_groups.setChecked(False)
    assert tool.nav.isHidden()


def _sort_picks(tool: ProfilesTool) -> dict[str, QAction]:
    tool.sort_menu.aboutToShow.emit()
    return {label(a): a for a in tool.sort_menu.actions() if not a.isSeparator()}


def test_view_s_sort_by_sorts_the_tab_shown(window: CapyWindow) -> None:
    tool = _tool(window)
    hosts = tool.hosts_page.table.tree
    picks = _sort_picks(tool)
    assert list(picks)[0] == hosts.headerItem().text(hosts_page.NAME)
    picks["&Descending"].trigger()
    assert _hosts(tool) == ["LAB-02", "DESK-10", "DESK-03"]
    tree = _open(window).table.tree
    picks = _sort_picks(tool)
    assert tree.headerItem().text(panels.USER) in picks
    picks[tree.headerItem().text(panels.SIZE)].trigger()
    assert tree.header().sortIndicatorSection() == panels.SIZE


def test_tabs_open_at_the_right_end_and_close_in_every_way(window: CapyWindow) -> None:
    tool = _tool(window)
    desk, other = _open(window), _open(window, "DESK-10", focus=False)
    keys = [desk.target.key, other.target.key]
    assert tool.tabs.tab_keys() == keys and tool.tabs.current() == keys[0]
    tool._step(1)
    assert tool.tabs.current() == keys[1]
    tool._step(1)
    assert tool.tabs.current() == HOSTS
    tool._step(-1)
    assert tool.tabs.current() == keys[1]
    assert tool.close_tab(keys[1]) and tool.tabs.current() == keys[0]
    assert not tool.close_tab(HOSTS)
    _open(window, "DESK-10", focus=False)
    tool.close_others(keys[0])
    assert tool.tabs.tab_keys() == [keys[0]]
    tool.close_finished()
    assert tool.tabs.tab_keys() == [] and tool.tabs.current() == HOSTS
    assert _host_row(tool, "DESK-03")[hosts_page.PROFILES : hosts_page.DELETABLE + 1] == ["7", "5"]


def test_ctrl_w_and_ctrl_shift_w_each_close_the_tab_in_front(window: CapyWindow) -> None:
    tool = _tool(window)
    keys = [_open(window).target.key, _open(window, "DESK-10").target.key]
    closers = {
        s.key().toString(): s
        for s in tool.findChildren(QShortcut)
        if s.key().toString() in ("Ctrl+W", "Ctrl+Shift+W")
    }
    assert len(closers) == 2
    for name, key in zip(("Ctrl+Shift+W", "Ctrl+W"), reversed(keys), strict=True):
        assert closers[name].context() == Qt.ShortcutContext.WidgetWithChildrenShortcut
        assert tool.tabs.current() == key
        closers[name].activated.emit()
        assert key not in tool.tabs.tab_keys()
    assert tool.tabs.current() == HOSTS


def test_a_middle_click_closes_a_tab_without_going_to_it(window: CapyWindow) -> None:
    tool = _tool(window)
    desk, other = _open(window), _open(window, "DESK-10", focus=False)
    bar = tool.tabs.bar
    where = bar.tabRect(tool.tabs.index_of(other.target.key)).center()
    went: list[str] = []
    tool.tabs.picked.connect(went.append)
    QTest.mouseClick(bar, Qt.MouseButton.MiddleButton, pos=where)
    assert tool.tabs.tab_keys() == [desk.target.key] and went == []
    assert tool.tabs.current() == desk.target.key


def test_the_arrows_that_scroll_the_tabs_can_be_seen(window: CapyWindow) -> None:
    tool = _tool(window)
    page = _open(window)
    assert page.filters.shown.text() == "6 of 7 shown" and page.filters.shown._short == "6 of 7"
    found = {b.objectName(): b for b in tool.tabs.bar.findChildren(QToolButton)
             if b.objectName().startswith("Scroll")}  # fmt: skip
    assert set(found) == {"ScrollLeftButton", "ScrollRightButton"}
    for button in found.values():
        assert not button.icon().isNull()
        size = QSize(18, 18)
        normal = button.icon().pixmap(size, QIcon.Mode.Normal).toImage()
        assert button.icon().pixmap(size, QIcon.Mode.Disabled).toImage() != normal


def test_the_list_and_the_right_panel_start_on_the_groups_panel_s_top(
    window: CapyWindow,
) -> None:
    tool = _tool(window)
    _open(window, focus=False)
    window.resize(1280, 760)
    window.show()
    QApplication.processEvents()

    def top(widget: QWidget) -> int:
        return widget.mapTo(window, QPoint(0, 0)).y()

    groups = top(tool.nav._card)
    assert tool.nav.card_top() == groups - top(tool.nav) > 0
    assert top(tool.middle) == groups and top(tool.side) == groups
    assert top(tool.tabs) == top(tool.list_picker)
    for bar in (tool.tabs.pinned, tool.tabs.bar):
        tab = bar.tabRect(0).translated(bar.mapTo(window, QPoint(0, 0)))
        assert (tab.top(), tab.height()) == (top(tool.list_picker), tool.tabs.height())
    for part in (tool.tabs.more, tool.tabs.line):
        middle = part.mapTo(tool.tabs, part.rect().center()).y()
        assert abs(middle - tool.tabs.rect().center().y()) <= 1

    tool.list_picker.setStyleSheet("QComboBox { min-height: 40px; }")
    tool.restyle()
    QApplication.processEvents()
    assert top(tool.nav._card) > groups
    assert top(tool.middle) == top(tool.side) == top(tool.nav._card)


def test_a_tab_closed_while_its_scan_runs_ignores_the_answer(
    window: CapyWindow, worker: Worker
) -> None:
    tool = _tool(window)
    worker.holding = True
    page = _open(window)
    assert page.stage is Stage.SCANNING and len(worker.held) == 1
    assert _host_row(tool, "DESK-03")[hosts_page.SCAN] == "scanning…"
    assert tool.close_tab(page.target.key)
    assert _host_row(tool, "DESK-03")[hosts_page.SCAN] == ""
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    worker.end()
    assert tool.tabs.tab_keys() == [] and tool.pool.waiting(page) == 0


def test_progress_lists_the_hosts_in_tabs_by_where_they_are(
    window: CapyWindow, worker: Worker, pc: Pc
) -> None:
    tool = _tool(window)
    progress = tool.progress
    assert not progress.bar.isVisibleTo(progress)
    height = progress.height()
    pc.answers["192.0.2.20"] = RemoteError(Reason.UNREACHABLE)
    _open(window, "DESK-10", focus=False)
    worker.holding = True
    page = _open(window, focus=False)
    assert (progress.caption.text(), progress.title.text()) == ("PROGRESS", "2 hosts in tabs")
    assert progress.summary.text() == "1 working · 1 done"
    assert progress.lines.texts() == [("DESK-03", "scanning…"), ("DESK-10", "didn't answer")]
    assert progress.height() == height
    tool.switch(page.target.key)
    assert progress.isVisibleTo(tool.side) and tool.cards.currentWidget() is page.side
    target = next(i for i, (name, _w) in enumerate(progress.lines.texts()) if name == "DESK-10")
    progress.lines.clicked.emit(progress.lines.model().index(target, 0))
    assert tool.tabs.current() == _id(window, "DESK-10")


def test_the_right_panel_lists_what_is_ticked_and_deletes_from_its_foot(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: "Deletes"
) -> None:
    tool = _tool(window)
    page = _open(window)
    card, foot = page.ticked_card, page.foot
    assert tool.cards.currentWidget() is page.side and page.cards.currentWidget() is card
    assert (card.caption.text(), card.title.text()) == ("TICKED TO DELETE", "No profile ticked")
    assert card.hint.text() == (
        "Tick in the table: the box, a double-click on the row, or Space on the selected rows."
    )
    assert foot.delete_button.text().strip() == "Delete profiles…"
    assert not foot.delete_button.isEnabled() and foot.delete_button.height() == side.FOOT
    assert foot.delete_button.toolTip() == "Tick profiles in the table to delete"
    page.count_sizes()
    page.table.tick(RUI.ident)
    page.table.tick(MARTA.ident)
    assert card.title.text() == "2 profiles · 3.5 GB"
    assert card.lines.texts() == [("EXAMPLE\\rui", "3.0 GB"), ("marta.old  (unknown)", "0.5 GB")]
    card.lines.clicked.emit(card.lines.model().index(1, 0))
    assert page.table.selected() == MARTA
    assert foot.delete_button.isEnabled()
    assert foot.delete_button.text().strip() == tool.bar.delete_button.text().strip()
    assert foot.delete_button.text().strip() == "Delete 2 profiles…"
    host_card = tool.hosts_page.host_card
    tool.switch(HOSTS)
    assert host_card.ticked.texts() == [("DESK-03", "2 profiles · 3.5 GB")]
    assert host_card.ticked.isVisibleTo(host_card)
    host_card.ticked.clicked.emit(host_card.ticked.model().index(0, 0))
    assert tool.tabs.current() == page.target.key
    opened = _answer(monkeypatch, _typed("delete"))
    foot.delete_button.click()
    assert isinstance(opened[0], DeleteDialog) and deletes.asked == [RUI.user, MARTA.user]
    assert not host_card.ticked.isVisibleTo(host_card)


def test_a_right_click_on_hosts_opens_scans_refreshes_and_copies(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, pc: Pc
) -> None:
    tool = _tool(window)
    menus: list[Any] = []
    monkeypatch.setattr(tool_ui, "popup", lambda menu, _where: menus.append(menu))
    key = _id(window, "DESK-03")
    tool.hosts_page.table.select(key)
    tool._hosts_menu(QPoint(0, 0))
    actions = menus[-1].actions()
    assert [a.text() for a in actions] == [
        "&Open", "&Scan", "Re&fresh host", "", "Copy &name", "Copy &address",
    ]  # fmt: skip
    actions[4].trigger()
    assert QApplication.clipboard().text() == "DESK-03"
    assert window.statusBar().currentMessage() == "Copied: DESK-03"
    actions[5].trigger()
    assert QApplication.clipboard().text() == "192.0.2.13"
    actions[1].trigger()
    assert tool.tabs.current() == HOSTS and tool.tabs.tab_keys() == [key]
    actions[0].trigger()
    assert tool.tabs.current() == key and len(pc.scanned) == 1
    tool.switch(HOSTS)
    for index in range(tool.hosts_page.table.tree.topLevelItemCount()):
        item = tool.hosts_page.table.tree.topLevelItem(index)
        assert item is not None
        item.setSelected(True)
    tool._hosts_menu(QPoint(0, 0))
    assert [a.text() for a in menus[-1].actions()][1:3] == ["&Scan 3 hosts", "Re&fresh 3 hosts"]
    menus[-1].actions()[4].trigger()
    assert QApplication.clipboard().text().split("\n") == ["DESK-03", "DESK-10", "LAB-02"]


class Deletes:
    def __init__(self) -> None:
        self.answers: dict[str, tuple[Outcome, Why | None, str]] = {}
        self.asked: list[str] = []
        self.log_files: set[Path | None] = set()

    def delete(self, scanned: Scan, profile: Profile, account: Account | None = None,
               **more: Any) -> Deleted:  # fmt: skip
        self.asked.append(profile.user)
        self.log_files.add(more.get("log_file"))
        outcome, why, detail = self.answers.get(profile.user, (Outcome.DELETED, None, ""))
        return Deleted(profile, outcome, why, detail)


@pytest.fixture
def deletes(monkeypatch: pytest.MonkeyPatch) -> Deletes:
    deletes = Deletes()
    monkeypatch.setattr(user_profiles, "delete", deletes.delete)
    return deletes


def _answer(monkeypatch: pytest.MonkeyPatch, fill: Callable[[Any], bool]) -> list[Any]:
    opened: list[Any] = []

    def run(dialog: Any) -> int:
        opened.append(dialog)
        if fill(dialog) and dialog.action.isEnabled():
            dialog.accept()
            return int(QDialog.DialogCode.Accepted)
        return int(QDialog.DialogCode.Rejected)

    monkeypatch.setattr(host_page, "run_modal", run)
    monkeypatch.setattr(tool_ui, "run_modal", run)
    return opened


def _typed(word: str) -> Callable[[Any], bool]:
    def fill(dialog: Any) -> bool:
        if isinstance(dialog, DeleteDialog):
            dialog.word.setText(word)
        return True

    return fill


def test_only_a_row_that_can_be_deleted_has_a_tick_box(window: CapyWindow) -> None:
    tool = _tool(window)
    page = _open(window)
    page.filters.hide_own.setChecked(False)
    tree = page.table.tree
    boxes = {}
    for index in range(tree.topLevelItemCount()):
        item = tree.topLevelItem(index)
        assert item is not None
        boxes[item.text(panels.USER)] = item.data(panels.TICK, Qt.ItemDataRole.CheckStateRole)
    assert boxes["EXAMPLE\\ana"] is None and boxes["Public  (unknown)"] is None
    assert all(boxes[user] is not None for user in ("EXAMPLE\\rui", "pedro  (unknown)"))
    assert not tool.bar.delete_button.isEnabled()
    page.table.tick(ANA.ident)
    assert page.ticked() == []
    page.table.tick(RUI.ident)
    page.table.tick(BIA.ident)
    assert page.ticked() == [RUI, BIA] and tool.bar.delete_button.isEnabled()
    assert tool.bar.delete_button.text().strip() == "Delete 2 profiles…"
    assert tool.status_label.text() == "DESK-03 · 7 profiles · 5 can be deleted · 2 ticked"
    page.count_sizes()
    assert tool.status_label.text().endswith(" · 2 ticked · 9.0 GB")
    page.filters.leftovers.setChecked(True)
    assert page.ticked() == [] and not tool.bar.delete_button.isEnabled()


def test_a_bak_row_says_it_failed_to_load_and_is_ticked_like_the_others(
    window: CapyWindow, pc: Pc
) -> None:
    caio = _row("caio", 1105, _day(2026, 9, 24), key=f"{SID}1105.bak", kind=Kind.BACKUP,
                state=State.FAILED)  # fmt: skip
    pc.answers["192.0.2.13"] = Scan("192.0.2.13", "C:\\Users", (*ROWS, caio))
    tool = _tool(window)
    page = _open(window)
    tree = page.table.tree
    items = (tree.topLevelItem(i) for i in range(tree.topLevelItemCount()))
    item = next(i for i in items if i is not None and i.text(panels.USER) == "EXAMPLE\\caio")
    assert item.text(panels.STATE) == "Failed to load"
    assert item.toolTip(panels.STATE) == (
        "A .bak entry: a profile that failed to load. It can be deleted like the others: its "
        "folder and this entry."
    )
    assert item.data(panels.TICK, Qt.ItemDataRole.CheckStateRole) is not None
    page.table.tick(caio.ident)
    assert page.ticked() == [caio]
    assert tool.status_label.text() == "DESK-03 · 8 profiles · 6 can be deleted · 1 ticked"


def test_a_ticked_row_looks_like_something_to_be_careful_with(window: CapyWindow) -> None:
    tool = _tool(window)
    page = _open(window)
    tree = page.table.tree
    assert page.box.name.text() == "User profiles on DESK-03"
    rui = next(tree.topLevelItem(i) for i in range(tree.topLevelItemCount())
               if tree.topLevelItem(i).text(panels.USER) == "EXAMPLE\\rui")  # type: ignore[union-attr]  # fmt: skip
    assert rui is not None
    assert rui.text(panels.STATE) == "Can be deleted" and rui.icon(panels.STATE).isNull()
    assert not rui.data(panels.USER, panels.CAREFUL_ROLE)
    header = tree.headerItem()
    assert (
        header.toolTip(panels.TICK).startswith("Tick to delete")
        and not header.icon(panels.TICK).isNull()
    )
    page.count_sizes()
    page.table.tick(RUI.ident)
    assert rui.text(panels.STATE) == "Will be deleted" and rui.data(
        panels.USER, panels.CAREFUL_ROLE
    )
    amber = panels.amber()
    assert rui.foreground(panels.STATE).color().name() == amber
    assert rui.foreground(panels.USER).color().name() == amber
    assert page.filters.shown.text() == "1 ticked · 3.0 GB" and page.filters.shown.has_bin()
    tree.sortByColumn(panels.TICK, Qt.SortOrder.AscendingOrder)
    assert tree.header().sortIndicatorSection() == panels.USED
    page.table.tick(RUI.ident, on=False)
    assert (
        rui.text(panels.STATE) == "Can be deleted" and page.filters.shown.text() == "6 of 7 shown"
    )
    assert not page.filters.shown.has_bin() and tool.tabs.current() != HOSTS


def test_the_count_of_ticks_ends_in_an_ellipsis_rather_than_lose_its_start(
    qapp: QApplication,
) -> None:
    row = panels.FilterRow()
    row.resize(3000, 40)
    row.show()
    row.show_count("12 of 15 shown", "3 ticked · 12.4 GB")
    for _turn in range(6):
        qapp.processEvents()
    assert row.shown.shown_text() == "3 ticked · 12.4 GB" and row.shown.toolTip() == ""
    filters = (row.hide_own, row.leftovers, row.since_label, row.since)
    row.resize(sum(w.sizeHint().width() for w in filters) + 160, 40)
    for _turn in range(6):
        qapp.processEvents()
    shown = row.shown.shown_text()
    assert shown.endswith("…") and "3 ticked · 12.4 GB".startswith(shown[:-1])
    assert row.shown.toolTip() == "3 ticked · 12.4 GB"
    row.close()


def test_the_delete_window_lists_the_ticked_rows_and_wants_the_word_typed(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes
) -> None:
    tool = _tool(window)
    page = _open(window)
    page.count_sizes()
    page.table.tick(RUI.ident)
    page.table.tick(MARTA.ident)
    seen: list[tuple[Any, ...]] = []

    def look(dialog: DeleteDialog) -> bool:
        table = dialog.table
        listed = [[table.topLevelItem(r).text(c) for c in range(3)]  # type: ignore[union-attr]
                  for r in range(table.topLevelItemCount())]  # fmt: skip
        seen.append((dialog.windowTitle(), dialog.heading.text(), listed, dialog.total.text(),
                     dialog.action.text(), dialog.action.isEnabled(),
                     dialog.cancel.isDefault()))  # fmt: skip
        states = []
        for word in ("delet", "DELETE ME", " delete ", "DELETE"):
            dialog.word.setText(word)
            states.append(dialog.action.isEnabled())
        seen.append(tuple(states))
        seen.append((dialog.action.isDefault(), dialog.cancel.isDefault(),
                     dialog.focusWidget() is dialog.action))  # fmt: skip
        dialog.word.clear()
        seen.append((dialog.action.isDefault(), dialog.cancel.isDefault()))
        dialog.accept()
        seen.append((dialog.result(),))
        return False

    _answer(monkeypatch, look)
    tool.bar.delete_button.click()
    assert seen[0] == (
        "Delete profiles from DESK-03",
        "<b>Delete 2 profiles from DESK-03?</b>",
        [
            ["EXAMPLE\\rui", "11/03/2026", "3.0 GB"],
            ["marta.old  (unknown)", "03/11/2025", "0.5 GB"],
        ],
        "2 profiles · 3.5 GB",
        "Delete 2 profiles",
        False,
        True,
    )
    assert seen[1] == (False, False, True, True)
    assert seen[2] == (True, False, True)
    assert seen[3] == (False, True)
    assert seen[4] == (0,)
    assert deletes.asked == [] and page.ticked() == [RUI, MARTA]
    assert rows.confirm_word() == "DELETE" and rows.confirms("Delete") and not rows.confirms("")


def test_ticked_rows_are_deleted_one_at_a_time_and_each_says_how_it_ended(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes
) -> None:
    tool = _tool(window)
    page = _open(window)
    page.count_sizes()
    for profile in (RUI, BIA, MARTA):
        page.table.tick(profile.ident)
    deletes.answers = {
        BIA.user: (Outcome.SKIPPED, Why.IN_USE, ""),
        MARTA.user: (Outcome.FAILED, Why.ERROR, "Access is denied."),
    }
    _answer(monkeypatch, _typed("delete"))
    tool.bar.delete_button.click()
    assert deletes.asked == [RUI.user, BIA.user, MARTA.user]
    assert deletes.log_files == {window.paths.user_profiles_log_file}
    kept = history.read(window.hosts._history_places())
    assert [(line.host, line.people, line.result) for line in kept] == [
        ("DESK-03", (RUI.user,), history.Result.DONE),
        ("DESK-03", (BIA.user,), history.Result.SKIPPED),
        ("DESK-03", (MARTA.user,), history.Result.FAILED),
    ]
    assert {line.run for line in kept} == {kept[0].run} and kept[2].text == "Access is denied."
    states = _states(page)
    assert (states["EXAMPLE\\rui"], states["EXAMPLE\\bia"], states["marta.old  (unknown)"]) == (
        "Deleted", "Skipped", "Failed",
    )  # fmt: skip
    assert states["temp.joao  (unknown)"] == "Can be deleted"
    assert page.ticked() == [] and not tool.bar.delete_button.isEnabled()
    card, foot = page.run_card, page.foot
    assert page.cards.currentWidget() is card and card.over()
    assert card.caption.text() == "DELETION FINISHED"
    assert card.title.text() == "1 deleted, 1 skipped, 1 failed"
    assert card.second.text().startswith("3.0 GB freed · ")
    assert card.bar.value() == card.bar.maximum() == 3
    assert card.lines.texts() == [
        ("EXAMPLE\\rui", "deleted · 3.0 GB"),
        ("EXAMPLE\\bia", "skipped"),
        ("marta.old  (unknown)", "failed"),
    ]
    tips = [entry.tip for entry in card.lines.entries.entries[:3]]
    assert tips[0] == "deleted, 3.0 GB"
    assert tips[1] == "skipped, signed in to the PC since the scan"
    assert tips[2] == "failed, Access is denied."
    assert tool.status_label.text() == ("DESK-03 · 1 deleted · 1 skipped · 1 failed · 3.0 GB freed")
    assert _tab_tip(tool, page) == "1 deleted, 1 skipped, 1 failed. See the history."
    assert foot.cancel_button.isHidden() and not foot.delete_button.isEnabled()
    assert card.log_button.isVisibleTo(card) and not card.note.isVisibleTo(card)
    assert tool.bar.scan_button.isEnabled()

    card.close_button.click()
    assert page.cards.currentWidget() is page.ticked_card
    opened = _windows(monkeypatch)
    page.show_details(MARTA.ident)
    assert opened[-1].details.shown_value("windows") == "Access is denied."
    assert _states(page)["EXAMPLE\\rui"] == "Deleted"
    tool.bar.scan_button.click()
    assert _states(page)["EXAMPLE\\rui"] == "Can be deleted"


def test_last_cleaned_fills_only_when_a_profile_was_deleted_and_comes_back_with_the_list(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes
) -> None:
    tool = _tool(window)
    assert hosts_page._day_text(_day(2026, 11, 3)) == "Nov 3, 2026"
    page = _open(window)
    page.table.tick(BIA.ident)
    deletes.answers = {BIA.user: (Outcome.SKIPPED, Why.IN_USE, "")}
    _answer(monkeypatch, _typed("delete"))
    tool.bar.delete_button.click()
    assert deletes.asked == [BIA.user]
    assert _host_row(tool, "DESK-03")[hosts_page.CLEANED] == ""

    page.table.tick(RUI.ident)
    _answer(monkeypatch, _typed("delete"))
    tool.bar.delete_button.click()
    assert deletes.asked == [BIA.user, RUI.user]
    assert _host_row(tool, "DESK-03")[hosts_page.CLEANED] != ""
    assert _host_row(tool, "DESK-10")[hosts_page.CLEANED] == ""
    where = window.hosts._facts_places()
    assert where is not None
    assert facts_store.load(where)[_id(window, "DESK-03")].cleaned_at is not None
    assert not window.statusBar().currentMessage().startswith("Last cleaned")

    merge = facts_store._merge_into

    def refused(path: Path, ours: Any) -> bool:
        if path == where.shared:
            raise PermissionError(13, "Access is denied")
        return merge(path, ours)

    monkeypatch.setattr(facts_store, "_merge_into", refused)
    page.table.tick(MARTA.ident)
    _answer(monkeypatch, _typed("delete"))
    tool.bar.delete_button.click()
    assert deletes.asked[-1] == MARTA.user
    assert window.statusBar().currentMessage() == (
        "Last cleaned is kept on this PC only: CapyPanel can't write to the list's folder."
    )
    assert where.own.is_file()

    doc = window.hosts.document
    assert doc is not None
    window.hosts.open_list(doc.path)
    assert _host_row(tool, "DESK-03")[hosts_page.CLEANED] != ""


def test_a_tab_kept_open_across_a_list_switch_writes_to_its_own_list(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes, tmp_path: Path
) -> None:
    tool = _tool(window)
    page = _open(window)
    first = window.hosts.list_path()
    assert first is not None
    lines_where = window.hosts._history_places()  # noqa: SLF001
    facts_where = window.hosts._facts_places()  # noqa: SLF001
    assert facts_where is not None
    key = _id(window, "DESK-03")
    other = tmp_path / "office.json"
    listfile.save(other, HostList(), expected=None)
    window.hosts.open_list(other)
    assert window.hosts.list_path() == other
    page.table.tick(RUI.ident)
    _answer(monkeypatch, _typed("delete"))
    tool.bar.delete_button.click()
    assert deletes.asked == [RUI.user]
    assert [line.host_id for line in history.read(lines_where)] == [key]
    assert history.read(window.hosts._history_places()) == []  # noqa: SLF001
    assert window.hosts.history_lines() == []
    assert facts_store.load(facts_where)[key].cleaned_at is not None


def test_while_a_host_deletes_its_tab_wont_close_and_its_rows_always_show(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes, worker: Worker
) -> None:
    tool = _tool(window)
    page = _open(window)
    for profile in (RUI, BIA, MARTA):
        page.table.tick(profile.ident)
    worker.holding = True
    _answer(monkeypatch, _typed("DELETE"))
    tool.bar.delete_button.click()
    card, foot = page.run_card, page.foot
    assert page.cards.currentWidget() is card and not card.over()
    assert card.caption.text() == "DELETING PROFILES"
    assert card.title.text() == "1 of 3 profiles" and card.second.text().startswith("since ")
    assert card.lines.texts() == [
        ("EXAMPLE\\rui", "deleting…"),
        ("EXAMPLE\\bia", "queued"),
        ("marta.old  (unknown)", "queued"),
    ]
    assert foot.delete_button.isHidden() and not foot.cancel_button.isHidden()
    assert foot.cancel_button.text().strip() == "Cancel the rest"
    assert tool.hosts_page.host_card.ticked.texts() == [("DESK-03", "deleting 1 of 3")]
    assert tool.status_label.text() == "DESK-03 · deleting profile 1 of 3"
    assert tool.tabs.bar.tabText(0) == "DESK-03 · 1/3"
    assert _host_row(tool, "DESK-03")[hosts_page.SCAN] == "deleting 1 of 3"
    states = _states(page)
    assert (states["EXAMPLE\\rui"], states["EXAMPLE\\bia"]) == ("Deleting…", "Queued")
    assert not tool.bar.scan_button.isEnabled() and not tool.bar.delete_button.isEnabled()
    assert not tool.bar.sizes_button.isEnabled()
    page.table.tick(BIA.ident, on=False)
    assert BIA in page.ticked()
    assert not tool.close_tab(page.target.key) and tool.tabs.tab_keys() == [page.target.key]
    assert window.statusBar().currentMessage().startswith("DESK-03 is deleting profiles")
    tool.close_finished()
    assert tool.tabs.tab_keys() == [page.target.key]
    page.filters.leftovers.setChecked(True)
    assert {"EXAMPLE\\rui", "EXAMPLE\\bia", "marta.old  (unknown)"} <= set(_users(page))

    foot.cancel_button.click()
    assert not foot.cancel_button.isEnabled() and not card.over()
    assert card.lines.texts() == [("EXAMPLE\\rui", "deleting…")]
    worker.end()
    assert deletes.asked == [RUI.user] and worker.held == []
    assert card.over() and card.title.text() == "1 deleted"
    assert foot.cancel_button.isHidden() and foot.delete_button.isEnabled()
    assert foot.delete_button.text().strip() == "Delete 2 profiles…"
    page.filters.leftovers.setChecked(False)
    states = _states(page)
    assert states["EXAMPLE\\bia"] == "Will be deleted" and page.ticked() == [BIA, MARTA]
    assert tool.bar.delete_button.isEnabled()
    assert tool.close_tab(page.target.key)


def test_quitting_while_a_host_deletes_asks_and_waits_for_the_profile_under_way(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, deletes: Deletes, worker: Worker
) -> None:
    tool = _tool(window)
    page = _open(window)
    page.table.tick(RUI.ident)
    page.table.tick(BIA.ident)
    worker.holding = True
    opened = _answer(monkeypatch, _typed("DELETE"))
    tool.bar.delete_button.click()
    assert tool.quit_question(window) is False
    question = opened[-1]
    assert question.heading.text() == "<b>1 host is still deleting profiles</b>"
    assert question.cancel.text() == "Continue"
    assert deletes.asked == [] and page.deleting
    quits: list[bool] = []
    monkeypatch.setattr(window, "quit_app", lambda: quits.append(True))
    worker.end()
    assert deletes.asked == [RUI.user] and quits == [True]


def test_how_a_delete_ended_reads_in_the_log_and_in_details() -> None:
    assert rows.ended_text(Deleted(RUI, Outcome.DELETED), None) == "deleted"
    gone = Deleted(RUI, Outcome.SKIPPED, Why.GONE)
    assert rows.ended_text(gone, None) == "skipped, it's no longer there"
    assert rows.result_why(gone) == "Skipped: it was no longer there."
    left = Deleted(OLD, Outcome.FAILED, Why.LEFT, "C:\\Users\\temp.joao\\a.txt: in use")
    assert rows.ended_text(left, 5).endswith("(C:\\Users\\temp.joao\\a.txt: in use)")
    assert rows.result_why(left) == "Failed: some files couldn't be removed."
    assert rows.result_why(Deleted(OLD, Outcome.DELETED)) == "Deleted: the folder."
    assert rows.result_why(Deleted(GONE, Outcome.DELETED)) == (
        "Deleted: the leftover in the registry."
    )
    assert rows.counts_text([]) == ""


def test_open_the_history_opens_the_history_window_on_profiles_deleted(
    window: CapyWindow,
) -> None:
    page = _open(window)
    page.run_card.log_requested.emit()
    shown = window.hosts._history_window
    assert isinstance(shown, HistoryWindow) and shown.isVisible()
    assert shown.what.currentData() == "delete-profile" and shown.pc.currentData() is None
    shown.close()


def test_at_a_narrow_width_the_tables_fit_their_box_and_the_last_column_stays(
    window: CapyWindow,
) -> None:
    tool = _tool(window)
    table = tool.hosts_page.table
    tree = table.tree
    table.squeeze.apply(1200)
    full = tree.columnWidth(hosts_page.NAME)
    assert tree.headerItem().text(hosts_page.DELETABLE) == "Can be deleted"
    assert tree.headerItem().text(hosts_page.CLEANED) == "Last cleaned"
    least = table._scan_least()
    room = least + sum(tree.columnWidth(c) for c in range(hosts_page.SCAN)) - 40
    table.squeeze.apply(room)
    assert tree.headerItem().text(hosts_page.DELETABLE) == "Deletable"
    assert tree.headerItem().text(hosts_page.CLEANED) == "Cleaned"
    assert tree.headerItem().toolTip(hosts_page.DELETABLE).endswith("can be deleted")
    assert tree.columnWidth(hosts_page.NAME) <= full
    assert tree.columnWidth(hosts_page.SCAN) >= least
    widths = sum(tree.columnWidth(c) for c in range(hosts_page.SCAN + 1))
    assert widths <= room
    item = tree.topLevelItem(0)
    assert item is not None and item.toolTip(hosts_page.NAME) == item.text(hosts_page.NAME)

    page = _open(window)
    page.table.squeeze.apply(1200)
    ptree = page.table.tree
    user = ptree.columnWidth(panels.USER)
    page.table.squeeze.apply(430)
    assert ptree.columnWidth(panels.USER) == 110
    assert ptree.columnWidth(panels.USER) < user
    assert ptree.columnWidth(panels.TICK) == 34
    assert ptree.columnWidth(panels.STATE) >= page.table._state_least()


def test_the_count_drops_the_size_before_it_ends_in_an_ellipsis(qapp: QApplication) -> None:
    count = panels.Count()
    count.show_count("3 ticked · 12.4 GB", True, "3 ticked", "3")
    count.show()
    for _turn in range(4):
        qapp.processEvents()
    metrics = count.fontMetrics()
    bin_room = count.BIN + count.GAP
    count.resize(metrics.horizontalAdvance("3 ticked · 12.4 GB") + bin_room + 4, 20)
    assert count.shown_text() == "3 ticked · 12.4 GB"
    count.resize(metrics.horizontalAdvance("3 ticked") + bin_room + 4, 20)
    assert count.shown_text() == "3 ticked" and count.toolTip() == "3 ticked · 12.4 GB"
    count.resize(bin_room + 20, 20)
    assert count.shown_text() == "3" and count.toolTip() == "3 ticked · 12.4 GB"
    count.show_count("12 of 15 shown", False, "12 of 15")
    count.resize(metrics.horizontalAdvance("12 of 15 shown") - 4, 20)
    assert count.shown_text() == "12 of 15" and count.toolTip() == "12 of 15 shown"
    count.show_count("12 of 15 shown", False)
    count.resize(40, 20)
    assert count.shown_text().endswith("…")
    count.close()


def test_with_no_single_host_picked_the_box_describes_the_hosts_on_show(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    card = tool.hosts_page.host_card
    assert card.heading.text() == "HOSTS SHOWN" and card.name.text() == "All hosts"
    assert card.status.text() == "Status not checked yet: use Refresh all"
    values = [v.text() for v in card._values]
    assert values == ["—", "3", "0 of 3", "—"]
    now = datetime.now(UTC)
    window.hosts._status_found[_id(window, "DESK-03")] = (Status.ONLINE, now, None)
    window.hosts._status_found[_id(window, "DESK-10")] = (Status.OFFLINE, now, None)
    monkeypatch.setattr(window.hosts, "check_progress", lambda: (2, 3))
    window.hosts.checks_changed.emit()
    assert card.status.text() == "Refreshing status: 2 of 3…"
    assert [v.text() for v in card._values][:2] == ["1 online · 1 offline", "1"]
    monkeypatch.setattr(window.hosts, "check_progress", lambda: None)
    window.hosts.checks_changed.emit()
    assert card.status.text().startswith("Status checked by Hosts at ")
    _open(window, focus=False)
    assert [v.text() for v in card._values][2:] == ["1 of 3", "5"]
    tool.hosts_page.table.select(_id(window, "DESK-03"))
    assert card.heading.text() == "SELECTED HOST"
    tool.hosts_page.search.setText("no such host")
    assert card.heading.text() == "HOSTS SHOWN" and card.status.text() == "No host shown"
    assert all(v.isHidden() for v in card._values)
    tool.hosts_page.search.clear()
    assert not any(v.isHidden() for v in card._values)


def test_a_size_being_counted_shows_its_bytes_so_far(
    window: CapyWindow, worker: Worker, monkeypatch: pytest.MonkeyPatch
) -> None:
    tool = _tool(window)
    page = _open(window)
    heard: dict[str, Callable[[int], None]] = {}

    def size(scanned: Scan, profile: Profile, account: Any = None, **more: Any) -> int:
        heard[profile.user] = more["progress"]
        return SIZES.get(profile.ident, 0)

    monkeypatch.setattr(user_profiles, "profile_size", size)
    worker.holding = True
    page.count_sizes()
    assert tool.status_label.text() == "DESK-03 · calculating sizes: 0 of 5"
    worker.held.pop(0)()
    worker.held[0]()
    name = next(user for user in heard if user != RUI.user)
    heard[name](2 * GB)
    page._show_so_far()
    sizes = [row[panels.SIZE] for row in page.table.texts()]
    assert "2.0 GB…" in sizes and "3.0 GB" in sizes
    assert tool.status_label.text().startswith("DESK-03 · calculating sizes: ")
    assert tool.status_label.text().endswith(" so far")
    page.stop_sizes()
    assert not page._ticker.isActive()


def test_space_and_a_double_click_tick_the_row_the_keyboard_is_on(window: CapyWindow) -> None:
    page = _open(window)
    tree = page.table.tree
    _pick_row(page, "EXAMPLE\\rui")
    space = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(tree, space)
    assert page.ticked() == [RUI]
    QApplication.sendEvent(tree, space)
    assert page.ticked() == []
    item = tree.currentItem()
    assert item is not None
    tree.itemDoubleClicked.emit(item, panels.USER)
    assert page.ticked() == [RUI]
    tree.itemDoubleClicked.emit(item, panels.TICK)
    assert page.ticked() == [RUI]
    _pick_row(page, "EXAMPLE\\ana")
    QApplication.sendEvent(tree, space)
    assert page.ticked() == [RUI]


def _row_item(page: HostPage, user: str) -> QTreeWidgetItem:
    tree = page.table.tree
    found = (tree.topLevelItem(i) for i in range(tree.topLevelItemCount()))
    return next(item for item in found if item is not None and item.text(panels.USER) == user)


def _box(tree: QTreeWidget, item: QTreeWidgetItem) -> QPoint:
    option = QStyleOptionViewItem()
    option.initFrom(tree)
    row = tree.visualItemRect(item)
    left, width = tree.columnViewportPosition(panels.TICK), tree.columnWidth(panels.TICK)
    option.rect = QRect(left, row.top(), width, row.height())
    option.features |= QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator
    style = tree.style()
    return style.subElementRect(
        QStyle.SubElement.SE_ItemViewItemCheckIndicator, option, tree
    ).center()


def test_a_click_on_a_tick_box_picks_its_row_so_the_arrows_go_on_from_it(
    window: CapyWindow,
) -> None:
    page = _open(window)
    tree = page.table.tree
    tree.resize(1100, 446)
    QApplication.processEvents()
    _pick_row(page, "EXAMPLE\\rui")
    bia = _row_item(page, "EXAMPLE\\bia")
    below = tree.itemBelow(bia)
    QTest.mouseClick(tree.viewport(), Qt.MouseButton.LeftButton, pos=_box(tree, bia))
    assert page.ticked() == [BIA]
    assert tree.currentItem() is bia and tree.selectedItems() == [bia]
    QTest.keyClick(tree, Qt.Key.Key_Down)
    assert below is not None and tree.currentItem() is below


def test_space_ticks_every_selected_row_or_unticks_them_when_all_are_ticked(
    window: CapyWindow,
) -> None:
    page = _open(window)
    tree = page.table.tree
    heard: list[bool] = []
    page.table.ticked_changed.connect(lambda: heard.append(True))
    _pick_row(page, "EXAMPLE\\rui")
    QTest.keyClick(tree, Qt.Key.Key_Down, Qt.KeyboardModifier.ShiftModifier)
    assert len(tree.selectedItems()) == 2
    for user in ("EXAMPLE\\ana", "marta.old  (unknown)"):
        _row_item(page, user).setSelected(True)
    space = QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(tree, space)
    assert page.ticked() == [RUI, BIA, MARTA] and heard == [True]
    page.table.tick(BIA.ident, False)
    QApplication.sendEvent(tree, space)
    assert page.ticked() == [RUI, BIA, MARTA]
    QApplication.sendEvent(tree, space)
    assert page.ticked() == []
    picked = {item.text(panels.USER) for item in tree.selectedItems()}
    current = page.table.selected()
    page.filters.hide_own.setChecked(not page.filters.hide_own.isChecked())
    assert {item.text(panels.USER) for item in tree.selectedItems()} == picked
    assert current is not None and page.table.selected() == current
    control = Qt.KeyboardModifier.ControlModifier
    QApplication.sendEvent(tree, QKeyEvent(QEvent.Type.KeyPress, Qt.Key.Key_Space, control, " "))
    assert page.ticked() == []
    assert len(tree.selectedItems()) == len(picked) - 1


def test_a_powershell_blocked_on_this_pc_is_named_as_such(window: CapyWindow, pc: Pc) -> None:
    from capypanel.core.remote.inventory import PowerShellBlocked
    from capypanel.ui.hosts_tool.details import facts_error_text
    from capypanel.ui.hosts_tool.runner import reason_text

    blocked = PowerShellBlocked(PermissionError(13, "Access is denied"))
    pc.answers["192.0.2.13"] = blocked
    page = _open(window)
    card = page.card
    assert card is not None and card.heading.text() == "PowerShell couldn't start on your PC"
    assert "An antivirus may block it." in card.body.text()
    assert _tool(window).status_label.text() == "DESK-03 · PowerShell blocked on your PC"
    assert [b.text() for b in card.buttons] == ["Try again"]
    assert "antivirus" in facts_error_text(blocked) and "antivirus" in reason_text(blocked)
    assert (
        "on DESK-03 to read" not in card.body.text()
        and "on your PC to read DESK-03" in card.body.text()
    )


def test_a_date_windows_cant_show_in_local_time_never_breaks_a_view() -> None:
    from capypanel.ui import checks

    ancient = datetime(1601, 1, 1, tzinfo=UTC)  # what a zeroed registry time reads as
    assert checks.local(ancient) == ancient
    assert rows.date_text(ancient) in ("01/01/1601",)
    assert rows.date_text(datetime(2025, 3, 11, 12, tzinfo=UTC)) == "03/11/2025"


def test_every_icon_the_code_names_has_its_file() -> None:
    import re

    from capypanel.ui.icons import TABLER_DIR

    source = Path(tool_ui.__file__).parents[1]
    named: set[str] = set()
    for file in source.rglob("*.py"):
        named.update(re.findall(r'tabler_icon\(\s*"([a-z0-9-]+)"', file.read_text("utf-8")))
    assert "info-circle" in named
    assert not {name for name in named if not (TABLER_DIR / f"{name}.svg").is_file()}
