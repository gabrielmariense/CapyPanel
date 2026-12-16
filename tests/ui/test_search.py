import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt, QTimeZone
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import QApplication

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import checks
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.inventory import DiskSpace
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.hosts_tool.host_state import Facts


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, er = HostList().add_group("Emergency")
    hl, triage = hl.add_group("Triage", parent=er.id)
    hl, labs = hl.add_group("Labs")
    for name, group, address in [
        ("TRIAGE-01", triage.id, "10.0.4.21"), ("TRIAGE-02", triage.id, "10.0.4.22"),
        ("LAB-01", labs.id, "10.0.9.1"), ("RECEP-04", er.id, "10.0.4.40"),
    ]:  # fmt: skip
        hl, _host = hl.add_host(name, group, address=address)
    path = tmp_path / "hospital.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    win.hosts.nav.select_group(labs.id)
    win.hosts._show_items()
    yield win
    win.close()


def _search(win: CapyWindow, text: str) -> None:
    win.hosts.search.setText(text)
    win.hosts._show_items()


def _rows(win: CapyWindow, column: int = 0) -> list[str]:
    items = (win.hosts.table.topLevelItem(i) for i in range(win.hosts.table.topLevelItemCount()))
    return sorted(item.text(column) for item in items if item is not None)


def _id(win: CapyWindow, name: str) -> str:
    assert win.hosts.document is not None
    return next(h.id for h in win.hosts.document.hosts.hosts if h.name == name)


def test_search_finds_hosts_in_every_group_by_name_or_address(window: CapyWindow) -> None:
    assert _rows(window) == ["LAB-01"]
    _search(window, "triage")
    assert _rows(window) == ["TRIAGE-01", "TRIAGE-02"]
    _search(window, " 10.0.4.4 ")
    assert _rows(window) == ["RECEP-04"]
    assert window.hosts.nav.current_filter().kind == "group"
    assert not window.hosts.nav.groups.selectedItems()


def test_search_finds_logged_on_users_from_the_last_check(window: CapyWindow) -> None:
    desk = Session("Tricia.N", "CORP", "console", "active", None)
    window.hosts._users_found[_id(window, "RECEP-04")] = ((desk,), None, datetime.now())
    _search(window, "tri")
    assert _rows(window) == ["RECEP-04", "TRIAGE-01", "TRIAGE-02"]


def test_a_result_s_group_shows_in_the_details_pane(window: CapyWindow) -> None:
    _search(window, "triage")
    table = window.hosts.table
    assert table.columnCount() == len(table.COLUMNS)
    window.hosts.table.select_ids([_id(window, "TRIAGE-01")])
    assert window.hosts.details.shown_value("group") == "Emergency › Triage"


def test_the_status_bar_counts_what_was_found(window: CapyWindow) -> None:
    _search(window, "triage")
    assert "2 found" in window.hosts.status_label.text()
    _search(window, "")
    assert "found" not in window.hosts.status_label.text()


def test_picking_a_group_ends_the_search(window: CapyWindow) -> None:
    _search(window, "triage")
    window.hosts.nav.everything.setCurrentItem(window.hosts.nav._everything_item)
    window.hosts.nav._everything_item.setSelected(True)
    assert window.hosts.search.text() == ""
    assert len(_rows(window)) == 4


def test_double_click_connects_during_a_search(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    connected: list[bool] = []
    monkeypatch.setattr(window.hosts, "connect_selected", lambda: connected.append(True))
    _search(window, "triage-02")
    item = window.hosts.table.topLevelItem(0)
    assert item is not None
    window.hosts.table.itemDoubleClicked.emit(item, 0)
    assert connected == [True]
    assert window.hosts.search.text() == "triage-02"


def test_clearing_the_search_goes_back_to_the_group_picked_before(window: CapyWindow) -> None:
    _search(window, "triage")
    window.hosts.table.select_ids([_id(window, "TRIAGE-01")])
    window.hosts.search.clear()
    window.hosts._show_items()
    assert _rows(window) == ["LAB-01"]


def test_down_in_the_search_box_moves_to_the_first_result(window: CapyWindow) -> None:
    _search(window, "triage")
    down = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Down, Qt.KeyboardModifier.NoModifier)
    window.hosts.search.keyPressEvent(down)
    assert window.hosts.table.selected_ids() == [_id(window, "TRIAGE-01")]


def test_notes_are_always_searched_and_tags_while_their_column_shows(
    window: CapyWindow,
) -> None:
    doc = window.hosts.document
    assert doc is not None
    lab = next(h for h in doc.hosts.hosts if h.name == "LAB-01")
    noted = replace(lab, notes="Badge printer on USB", tags=("kiosk",))
    window.hosts._commit(doc.hosts.update_host(noted))
    _search(window, "badge printer")
    assert _rows(window) == ["LAB-01"]
    _search(window, "kiosk")
    assert _rows(window) == ["LAB-01"]
    window.hosts.table._show_column(window.hosts.table.TAGS, False)
    _search(window, "kiosk")
    assert _rows(window) == []


def test_the_placeholder_names_what_is_searched(window: CapyWindow) -> None:
    table = window.hosts.table
    words = "Search name, address, status, user, tags, notes"
    assert window.hosts.search.placeholderText() == words
    table._show_column(table.USER, False)
    table._show_column(table.TAGS, False)
    table._show_column(table.STATUS, False)
    assert window.hosts.search.placeholderText() == "Search name, address, notes"
    table._show_column(table.STATUS, True)
    table._show_column(table.USER, True)
    table._show_column(table.TAGS, True)


def test_refresh_checks_only_the_search_results(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []

    def run(address: str, wanted: Checks) -> Found:
        seen.append(address)
        return Found(Status.ONLINE)

    monkeypatch.setattr(checks, "run", run)
    _search(window, "triage")
    window.hosts.toolbar.refresh_button.click()
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if window.hosts._run is None:
            break
    assert sorted(seen) == ["10.0.4.21", "10.0.4.22"]


def test_escape_clears_the_search_wherever_the_focus_is(window: CapyWindow) -> None:
    window.hosts.search.setText("triage")
    escape = QKeyEvent(QKeyEvent.Type.KeyPress, Qt.Key.Key_Escape, Qt.KeyboardModifier.NoModifier)
    window.hosts.search.keyPressEvent(escape)
    assert window.hosts.search.text() == ""
    _search(window, "triage")
    window.hosts.table.setFocus()
    window.hosts._end_search()
    assert window.hosts.search.text() == ""
    assert _rows(window) == ["LAB-01"]


def test_search_covers_only_the_columns_shown(window: CapyWindow) -> None:
    table = window.hosts.table
    _search(window, "10.0.4.4")
    assert _rows(window) == ["RECEP-04"]
    table._show_column(table.ADDRESS, False)
    assert _rows(window) == []
    _search(window, "recep")
    assert _rows(window) == ["RECEP-04"]


def test_hiding_domains_changes_the_users_shown_and_searched(window: CapyWindow) -> None:
    desk = Session("ana", "CORP", "console", "active", None)
    host = _id(window, "LAB-01")
    window.hosts._users_found[host] = ((desk,), None, datetime.now())
    window.hosts._show_items()
    assert _rows(window, window.hosts.table.USER) == ["CORP\\ana"]
    _search(window, "corp")
    assert _rows(window) == ["LAB-01"]
    window.hosts.commands.show_domains.setChecked(False)
    try:
        assert _rows(window) == []
        _search(window, "")
        assert _rows(window, window.hosts.table.USER) == ["ana"]
    finally:
        window.hosts.commands.show_domains.setChecked(True)


def test_tooltips_keep_the_domain_and_active_users_come_first(window: CapyWindow) -> None:
    away = Session("bob", "CORP", "rdp", "disconnected", None)
    here = Session("ana", "CORP", "console", "active", None)
    host = _id(window, "LAB-01")
    window.hosts._users_found[host] = ((away, here), None, datetime.now())
    window.hosts.commands.show_domains.setChecked(False)
    try:
        item = window.hosts.table.topLevelItem(0)
        assert item is not None
        assert item.text(window.hosts.table.USER) == "ana, bob (disconnected)"
        assert item.toolTip(window.hosts.table.USER).startswith("CORP\\ana, CORP\\bob")
    finally:
        window.hosts.commands.show_domains.setChecked(True)


def test_online_count_and_summary(window: CapyWindow) -> None:
    window.hosts._status_found[_id(window, "LAB-01")] = (Status.ONLINE, datetime.now(), None)
    window.hosts._show_items()
    assert "1 online" in window.hosts.status_label.text()
    window.hosts.table.clearSelection()
    hint = window.hosts.details._hint.text()
    assert hint.startswith("1 host shown\n1 online")


def test_search_reads_the_status_column_not_checked_too(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(checks, "run", lambda address, wanted: Found(Status.ONLINE))
    lab = [h for h in window.hosts.visible_items() if h.name == "LAB-01"]
    window.hosts.check_hosts(lab, status=True, users=False)
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        QApplication.processEvents()
        if window.hosts._run is None:
            break
    _search(window, "online")
    assert _rows(window) == ["LAB-01"]
    _search(window, "not checked")
    assert _rows(window) == ["RECEP-04", "TRIAGE-01", "TRIAGE-02"]
    window.hosts.table._show_column(window.hosts.table.STATUS, False)
    _search(window, "online")
    assert _rows(window) == []


def test_a_search_offers_to_connect_to_the_pc_typed_while_no_row_is_it(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosts, table = window.hosts, window.hosts.table
    opened: list[str] = []
    monkeypatch.setattr(hosts, "manual_connect_to", opened.append)
    _search(window, "DESK-09")
    assert table._empty_text.text() == "No host matches “DESK-09”."
    [button] = table.note_buttons
    assert button.text() == "Connect to DESK-09…" and not table.offer.buttons
    button.click()
    assert opened == ["DESK-09"]
    _search(window, "TRIAGE-0")
    assert _rows(window) == ["TRIAGE-01", "TRIAGE-02"] and table._empty.isHidden()
    [under] = table.offer.buttons
    assert under.text() == "Connect to TRIAGE-0…"
    under.click()
    assert opened == ["DESK-09", "TRIAGE-0"]
    for typed in ("triage-01", " 10.0.4.22 ", "Emergency room"):
        _search(window, typed)
        assert not table.offer.buttons and not table.note_buttons, typed


def test_the_offer_under_the_rows_is_the_list_s_last_line(window: CapyWindow) -> None:
    table = window.hosts.table
    window.resize(1280, 760)
    window.show()
    QApplication.processEvents()
    height = table.viewport().height()
    _search(window, "TRIAGE-0")
    QApplication.processEvents()
    last = table.topLevelItem(table.topLevelItemCount() - 1)
    assert last is not None
    row, box = table.visualItemRect(last), table.offer.box
    assert box.parent() is table.viewport() and box.isVisible()
    assert box.y() > row.bottom() and box.x() > row.left()
    assert table.viewport().rect().contains(box.geometry())
    assert table.viewport().height() == height and table.visualItemRect(last) == row
    table.setFixedHeight(table.height() - table.viewport().height() + row.bottom() + 4)
    QApplication.processEvents()
    assert not box.isVisible() and table.offer.buttons
    table.setMinimumHeight(0)
    table.setMaximumHeight(16777215)
    QApplication.processEvents()
    assert box.isVisible()


def test_a_search_asks_windows_for_its_time_zone_once_not_per_time_it_shows(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[None] = []
    real = check_texts.QTimeZone

    class Zone:
        @staticmethod
        def systemTimeZone() -> QTimeZone:
            asked.append(None)
            return real.systemTimeZone()

    monkeypatch.setattr(check_texts, "QTimeZone", Zone)
    monkeypatch.setattr(check_texts, "time", SimpleNamespace(monotonic=lambda: 600.0))
    check_texts._zone.cache_clear()
    tool, now = window.hosts, datetime.now(UTC)
    assert tool.document is not None
    for host in tool.document.hosts.hosts:
        tool._status_found[host.id] = (Status.ONLINE, now, None)
        tool._facts[host.id] = Facts(
            now, host.connect_address, quick_reading=False, pc_reading=False,
            space=DiskSpace(10 << 30, 100 << 30), restarted=now, quick_at=now,
        )  # fmt: skip
    for column in tool.table.FACT_COLUMNS:
        tool.table.setColumnHidden(column, False)
    _search(window, "1")
    assert _rows(window) == ["LAB-01", "RECEP-04", "TRIAGE-01", "TRIAGE-02"]
    assert _rows(window, tool.table.FACT_COLUMNS[-1])[0]
    assert len(asked) == 1
