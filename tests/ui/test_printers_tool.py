from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

import pytest
from PySide6.QtCore import Qt, QUrl
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QGridLayout,
    QLabel,
    QMenu,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import NO_GROUP, Host, HostList
from capypanel.core.printers.printer import DOC360, PrinterInfo, info_of, with_info
from capypanel.ui import menus, rows
from capypanel.ui.checks import clock_text
from capypanel.ui.list_workspace.panels import ROLE_NOTHING
from capypanel.ui.printers_tool import tool as tool_module
from capypanel.ui.printers_tool.dialog import PrinterDialog
from capypanel.ui.printers_tool.import_printers import ImportPrintersDialog
from capypanel.ui.printers_tool.report import PrintersReport
from capypanel.ui.printers_tool.status import Checked
from capypanel.ui.printers_tool.table import PrinterTable
from capypanel.ui.printers_tool.tool import PrintersTool, web_page


class FakeShell:
    def __init__(self, paths: settings.Paths) -> None:
        self.paths = paths
        self.prefs: dict[str, Any] = {"schema": 1}
        self.messages: list[str] = []
        self.settings_pages: list[str | None] = []

    def tool_prefs(self, tool_id: str) -> dict[str, Any]:
        return settings.tool_prefs(self.prefs, tool_id)

    def save_prefs(self) -> None:
        pass

    def open_settings(self, page: str | None = None) -> None:
        self.settings_pages.append(page)

    def show_message(self, text: str, timeout: int = 5000) -> None:
        self.messages.append(text)

    def kept_logins(self) -> list[Any]:
        return []

    def open_saved_credentials(self, parent: Any = None) -> None:
        pass

    def tool(self, tool_id: str) -> None:
        return None

    def show_tool(self, tool_id: str) -> bool:
        return False

    def fills_now(self, tool_id: str) -> bool:
        return True

    def guide_changed(self) -> None:
        pass

    def quit_app(self) -> None:
        pass


@pytest.fixture
def shell(tmp_path: Path) -> FakeShell:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    return FakeShell(settings.resolve_paths(tmp_path))


def _printer(
    hl: HostList, name: str, group: str, address: str = "", tags: str = "", **info: str
) -> HostList:
    hl, host = hl.add_host(name, group, address=address, tags=[t for t in tags.split(",") if t])
    return hl.update_host(with_info(host, PrinterInfo(**info)))  # type: ignore[arg-type]


@pytest.fixture
def office(tmp_path: Path) -> Path:
    hl, floor = HostList().add_group("Second floor")
    hl = _printer(hl, "2F-LABELS", floor.id, "192.0.2.25", "labels", brand="ZEBRA",
                  model="ZD421", serial="SAMPLE0025")  # fmt: skip
    hl = _printer(hl, "2F-OFFICE-01", floor.id, "192.0.2.21", "mono", brand="BROTHER",
                  model="HL-L6402", serial="SAMPLE0021", asset_tag="INV-1021")  # fmt: skip
    hl = _printer(hl, "LOOSE", NO_GROUP, "198.51.100.31")
    path = tmp_path / "office printers.json"
    listfile.save(path, hl, expected=None, kind="printers")
    return path


@pytest.fixture
def printers(qapp: QApplication, shell: FakeShell, office: Path) -> Iterator[PrintersTool]:
    tool = PrintersTool(shell)
    assert tool.open_list(office)
    yield tool
    tool.close()
    tool.deleteLater()


def _names(tool: PrintersTool) -> list[str]:
    rows = (tool.table.topLevelItem(i) for i in range(tool.table.topLevelItemCount()))
    return [row.text(0) for row in rows if row is not None]


def _select(tool: PrintersTool, *names: str) -> None:
    tool.table.clearSelection()
    for i in range(tool.table.topLevelItemCount()):
        row = tool.table.topLevelItem(i)
        if row is not None and row.text(0) in names:
            row.setSelected(True)


def test_the_table_shows_name_address_status_toner_brand_model_and_tags(
    printers: PrintersTool,
) -> None:
    table = printers.table
    header = table.headerItem()
    shown = [header.text(i) for i in range(table.columnCount()) if not table.isColumnHidden(i)]
    assert shown == ["Name", "Address", "Status", "Toner", "Model", "Tags"]
    assert table.header().sectionsMovable() and not table.header().isFirstSectionMovable()
    assert _names(printers) == ["2F-LABELS", "2F-OFFICE-01", "LOOSE"]
    first = table.topLevelItem(0)
    assert first is not None
    texts = [first.text(i) for i in (0, 1, table.STATUS, table.BRAND, table.MODEL, table.TAGS)]
    assert texts == ["2F-LABELS", "192.0.2.25", "Not checked", "ZEBRA", "ZEBRA ZD421", "labels"]
    assert first.data(table.STATUS, ROLE_NOTHING)
    assert printers.nav.everything.topLevelItem(0).text(0).startswith("All printers")  # type: ignore[union-attr]


def test_columns_shown_by_the_user_are_kept(shell: FakeShell, printers: PrintersTool) -> None:
    printers.table._show_column(printers.table.SERIAL, True)
    assert printers.prefs["hidden_columns"] == ["brand", "asset_tag"]
    printers.table.set_hidden_columns(printers.prefs["hidden_columns"])
    assert not printers.table.isColumnHidden(printers.table.SERIAL)


def test_name_and_status_stay_greyed_and_ticked_and_a_saved_hide_skips_them(
    printers: PrintersTool,
) -> None:
    table = printers.table
    table.set_hidden_columns(["status", "address"])
    assert not table.isColumnHidden(table.STATUS) and table.isColumnHidden(table.ADDRESS)
    menu = QMenu()
    table.fill_columns_menu(menu)
    picks = {a.text(): a for a in menu.actions() if a.isCheckable()}
    assert list(picks)[:3] == ["Name", "Address", "Status"]
    for title in ("Name", "Status"):
        assert picks[title].isChecked() and not picks[title].isEnabled()
    assert picks["Address"].isEnabled() and not picks["Address"].isChecked()
    assert "status" not in table.hidden_columns()


def test_a_narrow_window_narrows_address_cut_in_the_middle_and_keeps_status_whole(
    qapp: QApplication,
) -> None:
    hl, floor = HostList().add_group("2F")
    hl, _ = hl.add_host("2F-OFFICE-01", floor.id, address="printer-01.floor2.example.com")
    table = PrinterTable()
    table.show_items(hl.hosts)
    status = max(150, table.minimum_width(table.STATUS))
    table.set_widths({"name": 120, "address": 260, "status": status})
    table.show()

    def fit(view: int) -> None:
        table.resize(view + table.width() - table.viewport().width(), 300)
        qapp.processEvents()

    fit(120 + 120 + status)
    assert table.columnWidth(table.STATUS) == status
    assert table.columnWidth(table.ADDRESS) == 120
    fit(120 + 20 + status)
    assert table.columnWidth(table.ADDRESS) == table.minimum_width(table.ADDRESS)
    fit(900)
    assert table.columnWidth(table.ADDRESS) == 260 and table.widths()["address"] == 260
    option, delegate = QStyleOptionViewItem(), table.itemDelegate()
    assert isinstance(delegate, QStyledItemDelegate)
    delegate.initStyleOption(option, table.model().index(0, table.ADDRESS))
    assert option.textElideMode == Qt.TextElideMode.ElideMiddle  # type: ignore[attr-defined]
    table.close()


def test_search_covers_the_columns_shown_and_the_notes(printers: PrintersTool) -> None:
    assert printers.search.placeholderText() == "Search name, address, status, model, tags, notes"
    printers.search.setText("zebra")
    printers._show_items()
    assert _names(printers) == ["2F-LABELS"]
    printers.search.setText("not checked")
    printers._show_items()
    assert _names(printers) == ["2F-LABELS", "2F-OFFICE-01", "LOOSE"]
    printers.search.setText("zebra")
    printers._show_items()
    assert _names(printers) == ["2F-LABELS"]
    printers.search.setText("SAMPLE0021")
    printers._show_items()
    assert _names(printers) == []
    printers.table._show_column(printers.table.SERIAL, True)
    assert "serial number" in printers.search.placeholderText()
    printers.search.setText("sample0021")
    printers._show_items()
    assert _names(printers) == ["2F-OFFICE-01"]


def test_the_status_bar_counts_printers_online_once_any_was_checked(
    printers: PrintersTool,
) -> None:
    assert "online" not in printers.status_label.text()
    doc = printers.document
    assert doc is not None
    first, second, _third = doc.hosts.hosts
    printers._checked[first.id] = Checked(datetime(2026, 11, 8, 10, 41), refused="usm")
    printers._checked[second.id] = Checked(datetime(2026, 11, 8, 10, 41), offline=True)
    printers._update_state()
    assert "3 printers · 1 online" in printers.status_label.text()


def test_an_empty_list_and_the_edit_window_say_printers_words(printers: PrintersTool) -> None:
    texts = printers.empty_texts()
    assert texts.empty_list == "This list has no printers yet.\nAdd one, or import several at once."
    assert printers.import_action() is printers.commands.import_printers
    doc = printers.document
    assert doc is not None
    dialog = PrinterDialog(None, doc.hosts, doc.hosts.hosts[0])
    assert dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).text() == "Save"
    assert dialog.address_hint.text().startswith("Start it with https://")
    assert not dialog.address.toolTip()
    dialog.deleteLater()


def test_tab_goes_from_the_search_through_the_attention_strip_to_the_table(
    printers: PrintersTool,
) -> None:
    chain: list[QWidget | None] = [printers.search]
    while len(chain) < 4 and chain[-1] is not None:
        chain.append(chain[-1].nextInFocusChain())
    assert chain[1:] == [*printers.attention_strip.tab_stops(), printers.table]


def test_details_buttons_refresh_the_printer_and_open_its_page(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked: list[list[str]] = []
    monkeypatch.setattr(printers, "check_printers", lambda ps: checked.append([p.name for p in ps]))
    opened: list[str] = []
    monkeypatch.setattr(printers, "open_web_pages", lambda: opened.append("page"))
    _select(printers, "LOOSE")
    buttons = printers.details.buttons
    assert [b.text() for b in buttons.values()] == ["Refresh", "Web page"]
    assert buttons["refresh"].toolTip() == "Refresh printer"
    buttons["refresh"].click()
    buttons["web"].click()
    assert checked == [["LOOSE"]] and opened == ["page"]


def test_details_parts_can_be_hidden_with_information_only(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    from capypanel.ui.list_workspace import customize, workspace

    _select(printers, "2F-OFFICE-01")
    printers.set_hidden_parts(["notes", "supplies", "nonsense"])
    assert printers.hidden_parts() == {"notes", "supplies"}
    labels = [w.text() for w in printers.details.findChildren(QLabel)]
    assert "Notes" not in labels and "Supplies" not in labels and "Printer" in labels
    assert any(text.startswith("2 parts hidden") for text in labels)
    opened: list[customize.CustomizeDialog] = []
    monkeypatch.setattr(workspace, "run_modal", lambda dialog: opened.append(dialog) or 0)
    printers.commands.customize_details.trigger()
    dialog = opened[0]
    assert [dialog.tabs.tabText(i) for i in range(dialog.tabs.count())] == ["Information"]
    table = dialog.parts.table
    rows = [table.topLevelItem(i) for i in range(table.topLevelItemCount())]
    assert [r.text(0) for r in rows if r is not None] == [
        "Connection", "Supplies", "Printer", "Page counters", "Tags", "Notes",
    ]  # fmt: skip
    dialog.parts.restore.click()
    assert printers.hidden_parts() == frozenset()
    assert printers.details.customizable


def test_details_show_the_printer_in_sections(printers: PrintersTool) -> None:
    _select(printers, "2F-OFFICE-01")
    details = printers.details
    assert details.shown_value("name") == "2F-OFFICE-01"
    assert details.shown_value("address") == "192.0.2.21"
    assert details.shown_value("group") == "Second floor"
    assert details.shown_value("brand") == "BROTHER"
    assert details.shown_value("serial") == "SAMPLE0021"
    assert details.shown_value("asset_tag") == "INV-1021"
    assert details.shown_value("counter_source") == "SNMP"
    assert details.shown_value("tags") == "mono"


def test_compact_rows_take_a_quarter_off_rows_with_the_toner_bar_and_tighten_details(
    qapp: QApplication, printers: PrintersTool
) -> None:
    table = printers.table
    assert not table.isColumnHidden(table.TONER)
    table.resize(1200, 300)
    table.show()
    qapp.processEvents()
    first = table.topLevelItem(0)
    assert first is not None
    normal = table.visualItemRect(first).height()
    rows.set_compact(True)
    qapp.processEvents()
    assert table.visualItemRect(first).height() == pytest.approx(normal * rows.SHARE, abs=1)
    _select(printers, "2F-OFFICE-01")
    grids = printers.details.findChildren(QGridLayout)
    assert grids and all(grid.verticalSpacing() == rows.gap(6) for grid in grids)
    rows.set_compact(False)
    table.close()


def test_with_none_picked_details_count_the_printers_shown(printers: PrintersTool) -> None:
    printers.table.clearSelection()
    assert printers.details._hint.text().startswith("3 printers shown")
    _select(printers, "2F-LABELS", "LOOSE")
    assert printers.details._hint.text() == "2 printers selected"


def test_adding_a_printer_saves_its_details(
    printers: PrintersTool, office: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def fill(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, PrinterDialog)
        assert dialog.buttons.button(QDialogButtonBox.StandardButton.Ok).text() == "Add"
        dialog.name.setText("RECEPTION-01")
        dialog.address.setText("192.0.2.11")
        dialog.brand.setCurrentText("samsung")
        dialog.model.setText("M4070")
        dialog.serial.setText("sample0011")
        dialog.source.setCurrentIndex(dialog.source.findData(DOC360))
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(tool_module, "run_modal", fill)
    printers.add_item()
    saved = {h.name: h for h in listfile.load(office, "printers").hosts.hosts}
    assert set(saved) == {"2F-LABELS", "2F-OFFICE-01", "LOOSE", "RECEPTION-01"}
    info = info_of(saved["RECEPTION-01"])
    assert (info.brand, info.model, info.serial, info.counter_source) == (
        "SAMSUNG", "M4070", "SAMPLE0011", DOC360,
    )  # fmt: skip
    assert printers.table.selected_ids() == [saved["RECEPTION-01"].id]


def test_adding_to_a_list_without_groups_keeps_its_printers(
    shell: FakeShell, tmp_path: Path, monkeypatch: pytest.MonkeyPatch, qapp: QApplication
) -> None:
    hl = _printer(HostList(), "LOOSE-01", NO_GROUP)
    path = tmp_path / "loose.json"
    listfile.save(path, hl, expected=None, kind="printers")
    tool = PrintersTool(shell)
    tool.open_list(path)

    def fill(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, PrinterDialog)
        dialog.name.setText("LOOSE-02")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(tool_module, "run_modal", fill)
    tool.add_item()
    assert {h.name for h in listfile.load(path, "printers").hosts.hosts} == {"LOOSE-01", "LOOSE-02"}
    tool.deleteLater()


def test_editing_keeps_values_this_version_cant_read(
    printers: PrintersTool, office: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = printers.document
    assert doc is not None
    loose = next(h for h in doc.hosts.hosts if h.name == "LOOSE")
    odd = replace(loose, extra={"printer": {"brand": 42, "toner": "low"}})
    printers._commit(doc.hosts.update_host(odd))

    def rename(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, PrinterDialog)
        dialog.model.setText("M4080")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(tool_module, "run_modal", rename)
    printers.edit_item(odd)
    saved = next(h for h in listfile.load(office, "printers").hosts.hosts if h.name == "LOOSE")
    assert saved.extra["printer"] == {"brand": 42, "toner": "low", "model": "M4080"}


def test_web_pages_open_on_the_address_at_most_ten(
    shell: FakeShell, printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []
    monkeypatch.setattr(
        tool_module.QDesktopServices, "openUrl", lambda url: opened.append(url.toString()) or True
    )
    _select(printers, "2F-LABELS", "LOOSE")
    printers.activate_selected()
    assert opened == ["http://192.0.2.25", "http://198.51.100.31"]
    assert shell.messages[-1] == "Opened 2 web pages."

    doc = printers.document
    assert doc is not None
    hl = doc.hosts
    for n in range(12):
        hl = _printer(hl, f"P{n:02}", NO_GROUP, address=f"192.0.2.{100 + n}")
    printers._commit(hl)
    printers.table.selectAll()
    opened.clear()
    printers.open_web_pages()
    assert len(opened) == 10
    assert shell.messages[-1] == "Opened 10 web pages. Only the first 10 open at once."


def test_a_web_page_is_built_from_the_address_or_the_name() -> None:
    def url(name: str, address: str = "") -> QUrl | None:
        return web_page(Host(id="h1", name=name, group=NO_GROUP, address=address))

    assert str(url("P1", "192.0.2.5").toString()) == "http://192.0.2.5"  # type: ignore[union-attr]
    assert str(url("PRN-01").toString()) == "http://prn-01"  # type: ignore[union-attr]
    assert url("P1", "2001:db8::5").toString() == "http://[2001:db8::5]"  # type: ignore[union-attr]
    assert url("Reception desk", "bad host") is None


def test_an_address_starting_with_https_opens_with_https() -> None:
    def url(address: str) -> str:
        page = web_page(Host(id="h1", name="P1", group=NO_GROUP, address=address))
        return page.toString() if page else ""

    assert url("https://192.0.2.5") == "https://192.0.2.5"
    assert url("HTTPS://prn-01.example.com:8443") == "https://prn-01.example.com:8443"
    assert url("https://2001:db8::5") == "https://[2001:db8::5]"
    assert url("http://192.0.2.5") == "http://192.0.2.5"
    assert url("https://") == ""


def test_the_printer_menu_opens_the_web_page_first(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    shown: list[QMenu] = []
    monkeypatch.setattr(menus, "popup", lambda menu, _where: shown.append(menu))
    monkeypatch.setattr("capypanel.ui.list_workspace.workspace.popup",
                        lambda menu, _where: shown.append(menu))  # fmt: skip
    _select(printers, "2F-LABELS")
    row = printers.table.topLevelItem(0)
    assert row is not None
    printers._item_menu(printers.table.visualItemRect(row).center())
    texts = [menus.label(a) for a in shown[-1].actions() if not a.isSeparator()]
    assert texts == ["Open &web page", "Re&fresh printer", "Co&py", "&Edit…", "&Move to",
                     "&Tags", "&Remove"]  # fmt: skip
    assert shown[-1].defaultAction() is printers.commands.open_web_page
    copy = shown[-1].actions()[4].menu()
    assert isinstance(copy, QMenu)
    assert [menus.label(a) for a in copy.actions()] == [
        "Name",
        "&Address",
        "Status",
        "Toner",
        "Model",
        "Tags",
    ]
    _select(printers, "2F-LABELS", "LOOSE")
    printers._item_menu(printers.table.visualItemRect(row).center())
    texts = [menus.label(a) for a in shown[-1].actions() if not a.isSeparator()]
    assert texts == ["Open &web page", "Re&fresh 2 printers", "Co&py", "&Move to", "&Tags",
                     "&Remove"]  # fmt: skip


def test_a_groups_menu_refreshes_its_printers_last(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    checked: list[list[str]] = []
    monkeypatch.setattr(printers, "check_printers", lambda ps: checked.append([p.name for p in ps]))
    doc = printers.document
    assert doc is not None
    menu = QMenu()
    printers.fill_group_menu(menu, doc.hosts.groups[0])
    texts = [a.text() for a in menu.actions() if not a.isSeparator()]
    assert texts == ["Re&fresh group"] and menu.actions()[0].isSeparator()
    menu.actions()[-1].trigger()
    assert checked == [["2F-LABELS", "2F-OFFICE-01"]]


def test_toolbar_mirrors_hosts_with_refresh_all(printers: PrintersTool) -> None:
    bar = printers.toolbar
    buttons = (bar.web_button, bar.refresh_button, bar.inventory_button, bar.report_button)
    assert [b.text().strip() for b in buttons] == ["Open web page", "Refresh all", "Inventory",
                                                   "Report"]  # fmt: skip
    assert bar.refresh_button.isEnabled() and bar.refresh_button.menu() is None
    assert printers.commands.refresh_shown.shortcut().toString() == "F5"
    _select(printers)
    assert not bar.web_button.isEnabled()
    _select(printers, "LOOSE")
    assert bar.web_button.isEnabled()
    assert [menus.label(a) for a in bar.inventory_menu.actions()] == [
        "Add &printer…", "Add &group…", "&Manage groups…", "&Sort groups A–Z", "",
        "&Import printers…",
    ]  # fmt: skip


def test_report_lists_the_printers_columns_and_last_check(
    shell: FakeShell, printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[PrintersReport] = []

    def look(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, PrintersReport)
        seen.append(dialog)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(tool_module, "run_modal", look)
    printers.commands.export_printers.trigger()
    [report] = seen
    titles = [n.text() for n in report.findChildren(QLabel, "rowName")]
    assert titles == ["Printer", "Details", "Last check"]
    assert report.source.currentText() == "All printers (3 printers)"
    assert report.preset.currentText() == "All details"
    assert all(report.boxes[key].isEnabled() for key in ("status", "toner", "pages"))
    assert report.header()[:6] == ["Name", "Address", "Group", "Brand", "Model", "Serial number"]
    office = next(r for r in report.rows() if r[0] == "2F-OFFICE-01")
    assert office[:10] == ["2F-OFFICE-01", "192.0.2.21", "Second floor", "BROTHER", "HL-L6402",
                           "SAMPLE0021", "INV-1021", "SNMP", "mono", ""]  # fmt: skip
    report.boxes["notes"].setChecked(False)
    assert printers.prefs["export_columns"][-1] == "tags"
    assert "export_columns" not in shell.prefs
    for key in report.CHECKED:
        report.boxes[key].setChecked(True)
    assert report.header()[-6:] == [
        "Status", "Toner", "Toner model", "Total pages", "MAC address", "Firmware",
    ]  # fmt: skip
    assert report.checks_box is not None
    assert report.checks_box.text() == "Last check" and not report.checks_time.text()


def test_the_report_shows_when_the_printers_were_last_read(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = printers.document
    assert doc is not None
    office_id = next(h.id for h in doc.hosts.hosts if h.name == "2F-OFFICE-01")
    when = datetime(2026, 11, 8, 10, 41)
    printers._checked[office_id] = Checked(when, offline=True)
    assert printers._checked_at(office_id) == (when,) * len(PrintersReport.CHECKED)
    seen: list[PrintersReport] = []

    def look(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, PrintersReport)
        dialog.boxes["status"].setChecked(True)
        seen.append(dialog)
        return QDialog.DialogCode.Rejected

    monkeypatch.setattr(tool_module, "run_modal", look)
    printers.commands.export_printers.trigger()
    [report] = seen
    assert report.checks_box is not None
    assert report.checks_time.text() == clock_text(when)


def test_counts_agree_with_printer_in_portuguese(printers: PrintersTool) -> None:
    from capypanel.core import i18n

    i18n.set_language("pt_BR")
    try:
        assert printers.selected_text(1) == "1 selecionada"
        assert printers.items_text(2) == "2 impressoras"
    finally:
        i18n.set_language(i18n.DEFAULT_LANGUAGE)


def _pick_tags(tool: PrintersTool, *tags: str) -> None:
    tool.nav.clear_tags()
    for i in range(tool.nav.tags.topLevelItemCount()):
        item = tool.nav.tags.topLevelItem(i)
        if item is not None and item.text(0).split(" (")[0] in tags:
            item.setSelected(True)


def test_several_tags_narrow_the_group_picked(
    printers: PrintersTool, office: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = printers.document
    assert doc is not None
    labels = next(h for h in doc.hosts.hosts if h.name == "2F-LABELS")
    printers._commit(doc.hosts.update_host(replace(labels, tags=("labels", "mono"))))
    _pick_tags(printers, "mono")
    assert _names(printers) == ["2F-LABELS", "2F-OFFICE-01"]
    _pick_tags(printers, "mono", "labels")
    assert _names(printers) == ["2F-LABELS"]
    assert printers.nav._tags_title.text() == "Tags (2)"
    assert printers.nav.clear_tags_button.isEnabled()
    assert not printers.tag_strip.isHidden()
    assert printers.tag_strip._text.text() == (
        "Only printers with all of: <b>labels, mono</b> · 1 of 3 shown"
    )
    assert "Tags: labels, mono" in printers.status_label.text()
    sources, start = printers.report_sources(doc.hosts)
    assert sources[start].label == "Picked tags: labels, mono (1 printer)"

    printers.nav.select_group(NO_GROUP)
    printers._show_items()
    assert _names(printers) == [] and printers.nav.picked_tags() == ["labels", "mono"]
    assert printers.table._empty_text.text() == (
        "No printers in this group have all the picked tags."
    )
    assert not printers.table._empty.isHidden()
    printers.table.clear_tags_button.click()
    assert printers.nav.picked_tags() == [] and _names(printers) == ["LOOSE"]
    assert printers.tag_strip.isHidden() and printers.table._empty.isHidden()
    assert printers.nav._tags_title.text() == "Tags"


def test_a_search_keeps_the_picked_tags(printers: PrintersTool) -> None:
    _pick_tags(printers, "mono")
    printers.search.setText("2F")
    printers._show_items()
    assert _names(printers) == ["2F-OFFICE-01"]
    assert printers.nav.picked_tags() == ["mono"]


def test_a_tag_view_saved_by_0_19_opens_with_that_tag_picked(printers: PrintersTool) -> None:
    printers.nav.show_view("tag", "labels")
    printers._show_items()
    assert printers.nav.current_filter().kind == "all"
    assert printers.nav.picked_tags() == ["labels"]
    assert _names(printers) == ["2F-LABELS"]


def test_columns_sort_naturally_and_ties_go_by_name(printers: PrintersTool) -> None:
    doc = printers.document
    assert doc is not None
    hl = doc.hosts
    for name, model in (("P10", "m2"), ("p9", "M10"), ("P2", "M2")):
        hl = _printer(hl, name, NO_GROUP, brand="HP", model=model)
    printers._commit(hl)
    printers.nav.select_group(NO_GROUP)
    printers._show_items()
    assert _names(printers) == ["LOOSE", "P2", "p9", "P10"]
    printers.table.sortByColumn(printers.table.MODEL, Qt.SortOrder.AscendingOrder)
    assert _names(printers) == ["P2", "P10", "p9", "LOOSE"]
    printers.table.sortByColumn(printers.table.MODEL, Qt.SortOrder.DescendingOrder)
    assert _names(printers) == ["p9", "P2", "P10", "LOOSE"]


def test_inventory_imports_printers_and_says_how_many(
    shell: FakeShell, printers: PrintersTool, office: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def paste(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, ImportPrintersDialog)
        dialog.set_text(
            "Name,Address,Brand,Serial number\n"
            "RECEPTION-02,192.0.2.12,samsung,sample0012\n"
            "2F-LABELS,192.0.2.25,ZEBRA,\n"
        )
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(tool_module, "run_modal", paste)
    printers.commands.import_printers.trigger()
    saved = {h.name: h for h in listfile.load(office, "printers").hosts.hosts}
    assert set(saved) == {"2F-LABELS", "2F-OFFICE-01", "LOOSE", "RECEPTION-02"}
    info = info_of(saved["RECEPTION-02"])
    assert (info.brand, info.serial) == ("SAMSUNG", "SAMPLE0012")
    assert shell.messages[-1] == "Added 1 printer."


def _offline(tool: PrintersTool, *names: str) -> None:
    doc = tool.document
    assert doc is not None
    when = datetime(2026, 12, 18, 9, 30)
    tool._checked = {h.id: Checked(when, offline=True) for h in doc.hosts.hosts if h.name in names}
    tool._count_attention()


def test_show_all_puts_back_the_group_tags_and_search(printers: PrintersTool) -> None:
    doc = printers.document
    assert doc is not None
    floor = doc.hosts.groups[0]
    printers.nav.select_group(floor.id)
    _pick_tags(printers, "mono")
    printers.search.setText("2F")
    printers._show_items()
    assert _names(printers) == ["2F-OFFICE-01"]
    _offline(printers, "2F-LABELS")
    printers.show_attention()
    assert _names(printers) == ["2F-LABELS"] and printers.search.text() == ""
    assert printers.nav.picked_tags() == []
    printers._toggle_attention()
    assert printers.nav.current_filter().value == floor.id
    assert printers.nav.picked_tags() == ["mono"] and printers.search.text() == "2F"
    assert _names(printers) == ["2F-OFFICE-01"]
    assert printers.attention_strip.button.text() == "Show"


def test_the_list_goes_back_when_nothing_needs_attention_any_more(printers: PrintersTool) -> None:
    _pick_tags(printers, "labels")
    printers._show_items()
    _offline(printers, "LOOSE")
    printers.show_attention()
    assert _names(printers) == ["LOOSE"]
    _offline(printers)
    assert printers.nav.picked_tags() == ["labels"] and _names(printers) == ["2F-LABELS"]


def test_picking_another_view_while_shown_leaves_the_list_where_it_was_picked(
    printers: PrintersTool,
) -> None:
    printers.search.setText("2F")
    printers._show_items()
    _offline(printers, "LOOSE")
    printers.show_attention()
    printers.nav.select_group(NO_GROUP)
    assert _names(printers) == ["LOOSE"] and printers.search.text() == ""
    assert printers.nav.current_filter().kind == "nogroup"
    assert printers.attention_strip.button.text() == "Show" and printers._before_show is None


def test_show_all_puts_back_the_place_in_the_list(
    qapp: QApplication, printers: PrintersTool
) -> None:
    doc = printers.document
    assert doc is not None
    hl = doc.hosts
    for n in range(60):
        hl = _printer(hl, f"BULK-{n:02}", NO_GROUP, f"192.0.2.{100 + n}")
    printers._commit(hl)
    printers.resize(1000, 400)
    printers.show()
    qapp.processEvents()
    bar = printers.table.verticalScrollBar()
    assert bar.maximum() > 20
    bar.setValue(20)
    _offline(printers, "LOOSE")
    printers.show_attention()
    assert bar.value() == 0
    printers._toggle_attention()
    assert bar.value() == 20
