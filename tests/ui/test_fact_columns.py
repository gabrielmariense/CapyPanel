from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QMenu, QTreeWidgetItem

from capypanel.core import i18n, settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import Host, HostList
from capypanel.core.remote.inventory import DiskSpace, PcFacts
from capypanel.ui import language
from capypanel.ui.hosts_tool.runner import HostTarget
from capypanel.ui.hosts_tool.table import FACTS

GB = 1024**3
NAMES = ("PC-1", "PC-2", "PC-3")


def _pc(serial: str, memory: int) -> PcFacts:
    return PcFacts(
        "Windows 11 Pro", "25H2", "26200.1", "SAMPLE", "Desk 3000", serial, "1.2.3", memory
    )


@pytest.fixture
def folder(tmp_path: Path) -> Path:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for number, name in enumerate(NAMES, start=1):
        hl, _host = hl.add_host(name, office.id, address=f"192.0.2.{number}")
    listfile.save(tmp_path / "office.json", hl, expected=None)
    return tmp_path


def _open(folder: Path, prefs: dict[str, object] | None = None) -> CapyWindow:
    win = CapyWindow(settings.resolve_paths(folder), prefs or {"schema": 1})
    win.hosts.open_list(folder / "office.json")
    return win


@pytest.fixture
def window(qapp: QApplication, folder: Path) -> Iterator[CapyWindow]:
    win = _open(folder)
    yield win
    win.close()


def _host(win: CapyWindow, name: str) -> Host:
    assert win.hosts.document is not None
    return next(h for h in win.hosts.document.hosts.hosts if h.name == name)


def _know(win: CapyWindow, name: str, serial: str, memory: int, free: int) -> None:
    host = _host(win, name)
    target = HostTarget(host.id, host.name, host.connect_address)
    win.hosts.facts_reading(target)
    restarted = datetime.now(UTC) - timedelta(days=memory)
    win.hosts.keep_facts(target, quick=(DiskSpace(free, 256 * GB), restarted))
    win.hosts.keep_facts(target, slow=_pc(serial, memory * GB))
    win.hosts.runner.facts_changed.emit(host.id)


def _column(win: CapyWindow, key: str) -> int:
    return win.hosts.table.COLUMNS.index(key)


def _rows(win: CapyWindow) -> list[QTreeWidgetItem]:
    table = win.hosts.table
    return [table.itemFromIndex(table.model().index(i, 0)) for i in range(table.model().rowCount())]


def _shown_names(win: CapyWindow) -> list[str]:
    return [row.text(0) for row in _rows(win)]


def _row(win: CapyWindow, name: str) -> QTreeWidgetItem:
    return next(row for row in _rows(win) if row.text(0) == name)


def _cell(win: CapyWindow, name: str, key: str) -> str:
    return _row(win, name).text(_column(win, key))


def test_the_fact_columns_are_off_until_ticked_and_a_saved_choice_stays(
    qapp: QApplication, folder: Path
) -> None:
    win = _open(folder, {"schema": 1, "tools": {"hosts": {"hidden_columns": ["user"]}}})
    table = win.hosts.table
    assert all(table.isColumnHidden(_column(win, key)) for key in FACTS)
    assert table.isColumnHidden(table.USER) and not table.isColumnHidden(table.TAGS)
    menu = QMenu()
    table.fill_columns_menu(menu)
    titles = [a.text() for a in menu.actions() if a.isCheckable()]
    assert titles[4:12] == [
        "Serial", "Model", "Windows", "Memory", "BIOS", "Free on C:", "Last restart", "Facts read",
    ]  # fmt: skip
    assert titles[-1] == "Tags"
    table._show_column(_column(win, "serial"), True)
    assert win.hosts.prefs["shown_columns"] == ["serial"]
    assert win.hosts.prefs["hidden_columns"] == ["user"]
    again = CapyWindow(win.paths, dict(win.prefs))
    assert not again.hosts.table.isColumnHidden(_column(again, "serial"))
    assert again.hosts.table.isColumnHidden(_column(again, "model"))
    assert again.hosts.table.isColumnHidden(again.hosts.table.USER)
    again.close()
    win.close()


def test_name_and_status_stay_greyed_and_ticked_and_a_saved_hide_skips_them(
    qapp: QApplication, folder: Path
) -> None:
    win = _open(
        folder, {"schema": 1, "tools": {"hosts": {"hidden_columns": ["status", "address"]}}}
    )
    table = win.hosts.table
    assert not table.isColumnHidden(table.STATUS) and table.isColumnHidden(table.ADDRESS)
    menu = QMenu()
    table.fill_columns_menu(menu)
    picks = {a.text(): a for a in menu.actions() if a.isCheckable()}
    assert list(picks)[:3] == ["Name", "Address", "Status"]
    for title in ("Name", "Status"):
        assert picks[title].isChecked() and not picks[title].isEnabled()
    assert picks["Address"].isEnabled() and not picks["Address"].isChecked()
    picks["Status"].toggle()
    assert not table.isColumnHidden(table.STATUS)
    assert "status" not in table.hidden_columns()
    win.close()


def test_a_dragged_column_order_is_kept_and_restore_puts_it_back(
    qapp: QApplication, folder: Path
) -> None:
    win = _open(folder)
    table = win.hosts.table
    header = table.header()
    header.moveSection(header.visualIndex(table.STATUS), 1)
    assert table.order()[:3] == ["computer", "status", "address"]
    assert win.hosts.prefs["column_order"][:3] == ["computer", "status", "address"]
    menu = QMenu()
    table.fill_columns_menu(menu)
    titles = [a.text() for a in menu.actions() if a.isCheckable()]
    assert titles[:3] == ["Name", "Status", "Address"]
    restore = next(a for a in menu.actions() if a.text() == "&Restore column order")
    assert restore.isEnabled()
    again = CapyWindow(win.paths, dict(win.prefs))
    assert again.hosts.table.order()[:3] == ["computer", "status", "address"]
    again.close()
    restore.trigger()
    assert table.order() == list(table.COLUMNS)
    assert win.hosts.prefs["column_order"] == list(table.COLUMNS)
    table.set_order(["status", "computer"])
    assert table.order()[:2] == ["computer", "status"]
    win.close()


def test_a_column_ticked_outside_the_view_is_scrolled_into_it(
    window: CapyWindow, qapp: QApplication
) -> None:
    window.resize(1100, 700)
    window.show_tool("hosts")
    window.show()
    qapp.processEvents()
    table = window.hosts.table
    bar, header = table.horizontalScrollBar(), table.header()
    assert bar.value() == 0
    for key in FACTS:
        table._show_column(_column(window, key), True)
        qapp.processEvents()
        column = _column(window, key)
        left, wide = header.sectionPosition(column), header.sectionSize(column)
        view = table.viewport().width()
        assert left >= bar.value(), key
        assert left + min(wide, view) <= bar.value() + view, key
    assert bar.value() > 0
    table._show_column(_column(window, "serial"), False)
    table._show_column(_column(window, "serial"), True)
    qapp.processEvents()
    assert header.sectionPosition(_column(window, "serial")) >= bar.value()
    window.hide()


def test_a_pc_that_was_read_fills_its_cells_and_one_never_read_stays_empty(
    window: CapyWindow,
) -> None:
    _know(window, "PC-1", "SAMPLE7Q2X", 16, 40 * GB)
    assert _cell(window, "PC-1", "serial") == "SAMPLE7Q2X"
    assert _cell(window, "PC-1", "model") == "SAMPLE Desk 3000"
    assert _cell(window, "PC-1", "windows") == "Windows 11 Pro 25H2 · 26200.1"
    assert _cell(window, "PC-1", "memory") == "16 GB"
    assert _cell(window, "PC-1", "bios") == "1.2.3"
    assert _cell(window, "PC-1", "space") == "40.0 GB of 256 GB"
    assert _cell(window, "PC-1", "restarted") and _cell(window, "PC-1", "facts_read")
    assert _row(window, "PC-1").toolTip(_column(window, "serial")).startswith("Read ")
    assert all(_cell(window, "PC-2", key) == "" for key in FACTS)


def test_memory_and_free_space_sort_by_size_with_unread_pcs_last(window: CapyWindow) -> None:
    _know(window, "PC-1", "SAMPLE-B", 16, 9 * GB)
    _know(window, "PC-3", "SAMPLE-A", 8, 120 * GB)
    table = window.hosts.table
    for key, rising in (("memory", ["PC-3", "PC-1"]), ("space", ["PC-1", "PC-3"]),
                        ("restarted", ["PC-1", "PC-3"]), ("serial", ["PC-3", "PC-1"])):  # fmt: skip
        table.sortByColumn(_column(window, key), Qt.SortOrder.AscendingOrder)
        assert _shown_names(window) == [*rising, "PC-2"], key
        table.sortByColumn(_column(window, key), Qt.SortOrder.DescendingOrder)
        assert _shown_names(window) == [*reversed(rising), "PC-2"], key


def test_search_finds_a_fact_only_while_its_column_is_shown(
    window: CapyWindow, qapp: QApplication
) -> None:
    _know(window, "PC-2", "SAMPLE7Q2X", 16, 40 * GB)
    hosts = window.hosts
    assert "PC facts" not in hosts.search.placeholderText()
    assert not hosts.matches(_host(window, "PC-2"), "sample7q2x")
    hosts.table._show_column(_column(window, "serial"), True)
    assert "PC facts" in hosts.search.placeholderText()
    assert hosts.matches(_host(window, "PC-2"), "sample7q2x")
    assert not hosts.matches(_host(window, "PC-1"), "sample7q2x")
    assert not hosts.matches(_host(window, "PC-2"), "desk 3000")
    hosts.search.setText("7q2x")
    hosts._show_items()
    assert _shown_names(window) == ["PC-2"]


def test_the_fact_columns_have_portuguese_titles(window: CapyWindow, qapp: QApplication) -> None:
    window.set_language("pt_BR")
    try:
        qapp.processEvents()
        header = window.hosts.table.headerItem()
        titles = [header.text(_column(window, key)) for key in FACTS]
        assert titles == [
            "Número de série", "Modelo", "Windows", "Memória", "BIOS", "Livre em C:",
            "Última reinicialização", "Dados lidos em",
        ]  # fmt: skip
    finally:
        language.apply(i18n.DEFAULT_LANGUAGE)
        qapp.processEvents()
