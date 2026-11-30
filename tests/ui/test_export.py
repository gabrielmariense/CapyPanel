from collections.abc import Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox, QFileDialog, QLabel

from capypanel.core import i18n, settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.bulk import parse
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.remote.status import Status
from capypanel.core.ssh import bulk as ssh_bulk
from capypanel.core.ssh.host import SshInfo, with_info
from capypanel.ui import export_hosts
from capypanel.ui.checks import clock_text
from capypanel.ui.export_hosts import FOR_IMPORT, ExportDialog
from capypanel.ui.hosts_tool.tool import HostsTool
from capypanel.ui.import_hosts import read_text


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, hq = HostList().add_group("Headquarters")
    hl, _ = hl.add_group("Front desk", parent=hq.id)
    hl, _ = hl.add_host("HQ-01", hq.id, address="10.0.0.1", tags=["kiosk", "2nd floor"])
    hl, _ = hl.add_host("LOOSE-1", NO_GROUP, notes="spare")
    office = tmp_path / "office.json"
    listfile.save(office, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(office)
    yield win
    win.close()


def _run(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, use: Callable[[ExportDialog], None]
) -> None:
    # Qt only prints an exception raised in its call: raised here, or a failed check passes.
    failed: list[BaseException] = []
    opened: list[bool] = []

    def run(dialog: ExportDialog) -> int:
        opened.append(True)
        try:
            use(dialog)
        except BaseException as e:  # noqa: BLE001 - raised again below
            failed.append(e)
        return 0

    monkeypatch.setattr(ExportDialog, "exec", run)
    window.hosts.commands.export_hosts.trigger()
    assert opened, "Report didn't open"
    if failed:
        raise failed[0]


def test_it_opens_on_what_is_shown_with_every_row_in_the_preview(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.nav.select_group(NO_GROUP)
    seen: list[object] = []

    def look(d: ExportDialog) -> None:
        sources = [d.source.itemText(i).strip() for i in range(d.source.count())]
        assert sources == [
            "All hosts (2 hosts)", "No group (1 host)", "Headquarters (1 host)",
            "Front desk (0 hosts)", "Tag: 2nd floor (1 host)", "Tag: kiosk (1 host)",
        ]  # fmt: skip
        seen.append(d.source.currentText())
        assert d.columns() == list(FOR_IMPORT) and d.preset.currentText() == "For Import"
        d.source.setCurrentIndex(0)
        assert d.preview.topLevelItemCount() == 2
        assert d.rows()[0] == ["HQ-01", "10.0.0.1", "Headquarters", "", "", "kiosk;2nd floor", ""]

    _run(window, monkeypatch, look)
    assert seen == ["No group (1 host)"]


def test_columns_come_in_groups_and_a_custom_pick_can_be_a_preset(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        export_hosts.QInputDialog, "getText", lambda *_a, **_k: ("Walk-round", True)
    )

    def pick(d: ExportDialog) -> None:
        titles = [n.text() for n in d.findChildren(export_hosts.QLabel, "rowName")]
        assert titles == ["Host", "Tags and notes", "Last check"]
        for key, box in d.boxes.items():
            box.setChecked(key in ("name", "users"))
        assert d.preset.currentIndex() == -1 and d.preset.placeholderText() == "Custom"
        assert d.header() == ["Name", "Logged-on users"]
        assert d.unchecked.text() == "2 of these hosts weren't checked yet."
        assert d.refresh_button.isEnabled()
        d.save_preset.click()
        assert d.preset.currentText() == "Walk-round" and d.delete_preset.isEnabled()

    _run(window, monkeypatch, pick)
    assert window.hosts.prefs["export_presets"] == {"Walk-round": ["name", "users"]}

    def again(d: ExportDialog) -> None:
        assert d.columns() == ["name", "users"]
        assert d.preset.currentText() == "Walk-round"
        d.boxes["users"].setChecked(False)
        d.boxes["status"].setChecked(False)
        assert not d.refresh_button.isEnabled()
        assert d.refresh_button.toolTip() == "Tick Status or Logged-on users to refresh them"

    _run(window, monkeypatch, again)


def test_refresh_runs_on_the_hosts_being_exported_and_holds_export(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    asked: list[tuple[list[str], bool, bool]] = []
    monkeypatch.setattr(
        HostsTool,
        "check_hosts",
        lambda _self, hosts, *, status, users: asked.append(
            ([h.name for h in hosts], status, users)
        ),
    )
    window.hosts.nav.select_group(NO_GROUP)

    def refresh(d: ExportDialog) -> None:
        d.boxes["status"].setChecked(True)
        assert d.refresh_button.text().strip() == "Refresh host"
        assert d.refresh_button.toolTip() == "Reads what's ticked in this box again"
        assert d.refresh_tip(True) and d.refresh_text(31) == "Refresh 31 hosts"
        assert d.refresh_text(0) == "Refresh" and d.nothing_to_refresh() == "No hosts to refresh"
        assert d.left_out_text(2) == "2 with no address are left out"
        assert not d.stop_button.isVisibleTo(d)
        d.refresh_button.click()
        assert asked == [(["LOOSE-1"], True, False)]
        d._progress = lambda: (0, 1)
        d.checks_changed()
        assert not d.export_button.isEnabled() and not d.copy_button.isEnabled()
        assert d.stop_button.isVisibleTo(d) and d.checking.text() == "Refreshing 0 of 1…"
        assert d.stop_button.text().strip() == "Stop" and not d.refresh_button.isVisibleTo(d)

    _run(window, monkeypatch, refresh)


def test_last_check_shows_when_and_the_names_note_only_with_its_tick(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.nav.select_group(NO_GROUP)

    def look(d: ExportDialog) -> None:
        assert d.checks_box is not None
        d.boxes["status"].setChecked(True)
        d.boxes["users"].setChecked(False)
        assert d.checks_box.text() == "Last check" and not d.checks_time.text()
        assert not d.note.isVisibleTo(d)
        d.boxes["users"].setChecked(True)
        assert d.note.isVisibleTo(d) and d.note.text() == "People's names: keep the file private."
        loose = d.hosts()[0]
        when = datetime.now(UTC).replace(hour=10, minute=41)
        window.hosts._status_found[loose.id] = (Status.ONLINE, when, None)
        d.checks_changed()
        assert d.checks_box.text() == "Last check" and d.checks_time.text() == clock_text(when)
        d.boxes["status"].setChecked(False)
        assert not d.checks_time.text()

    _run(window, monkeypatch, look)


def test_checked_at_gives_each_row_its_check_time_and_starts_unticked(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.nav.select_group(NO_GROUP)
    when = datetime(2026, 11, 29, 20, 40, tzinfo=UTC)

    def look(d: ExportDialog) -> None:
        assert not d.boxes["checked_at"].isChecked()
        titles = [box.text() for box in d.boxes.values()]
        assert titles[-3:] == ["Status", "Checked at", "Logged-on users"]
        for key, box in d.boxes.items():
            box.setChecked(key in ("name", "checked_at"))
        assert d.header() == ["Name", "Checked at"]
        assert d.rows() == [["LOOSE-1", ""]]
        window.hosts._status_found[d.hosts()[0].id] = (Status.ONLINE, when, None)
        d.checks_changed()
        assert d.rows() == [["LOOSE-1", when.astimezone().strftime("%Y-%m-%d %H:%M")]]
        i18n.set_language("pt_BR")
        try:
            assert d.header() == ["Nome", "Verificado em"]
        finally:
            i18n.set_language("en")

    _run(window, monkeypatch, look)
    assert "checked_at" not in FOR_IMPORT


def test_a_greyed_refresh_says_why_under_it_where_the_keyboard_sees_it(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def look(d: ExportDialog) -> None:
        for key in d.CHECKED:
            d.boxes[key].setChecked(False)
        assert not d.refresh_button.isEnabled() and d.refresh_why.isVisibleTo(d)
        assert d.refresh_why.text() == "Tick Status or Logged-on users to refresh them"
        d.boxes["status"].setChecked(True)
        assert d.refresh_button.isEnabled() and not d.refresh_why.isVisibleTo(d)
        both = [w for w in d.findChildren(QLabel) if 'href="all"' in w.text()]
        keyboard = Qt.TextInteractionFlag.LinksAccessibleByKeyboard
        assert both and all(w.textInteractionFlags() & keyboard for w in both)

    _run(window, monkeypatch, look)


def test_each_box_has_all_and_none_and_last_check_moves_under_when_narrow(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def look(d: ExportDialog) -> None:
        links = [label for label in d.findChildren(export_hosts.QLabel)
                 if 'href="all"' in label.text()]  # fmt: skip
        assert len(links) == 3
        links[0].linkActivated.emit("none")
        assert not any(d.boxes[k].isChecked() for k in ("name", "address", "group"))
        links[2].linkActivated.emit("all")
        assert d.boxes["status"].isChecked() and d.boxes["users"].isChecked()
        grid = d._sections  # pyright: ignore[reportPrivateUsage]
        last = d._section_boxes[-1]  # pyright: ignore[reportPrivateUsage]
        d.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        d.show()

        def place() -> tuple[int, int]:
            row, column, _rows, _columns = grid.getItemPosition(grid.indexOf(last))  # type: ignore[misc]
            return row, column

        d.resize(2000, 600)
        assert place() == (0, 2)
        d.resize(200, 600)
        assert place() == (1, 0)

    _run(window, monkeypatch, look)


def test_saving_a_preset_under_a_name_in_use_asks_before_replacing_it(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    window.hosts.prefs["export_presets"] = {"Walk-round": ["name", "users"]}
    monkeypatch.setattr(
        export_hosts.QInputDialog, "getText", lambda *_a, **_k: ("walk-round", True)
    )
    asked: list[str] = []
    answer = {"replace": False}
    monkeypatch.setattr(
        export_hosts, "confirm", lambda _p, _t, text, _a: asked.append(text) or answer["replace"]
    )

    def save(d: ExportDialog) -> None:
        for key, box in d.boxes.items():
            box.setChecked(key in ("name", "address"))
        d.save_preset.click()
        assert asked == ["A preset named “Walk-round” already exists. Replace it?"]
        assert window.hosts.prefs["export_presets"] == {"Walk-round": ["name", "users"]}
        answer["replace"] = True
        d.save_preset.click()
        assert window.hosts.prefs["export_presets"] == {"walk-round": ["name", "address"]}
        assert d.preset.currentText() == "walk-round"

    _run(window, monkeypatch, save)


def test_export_saves_csv_that_imports_back_and_says_where(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    target = tmp_path / "out" / "office.csv"
    target.parent.mkdir()
    monkeypatch.setattr(QFileDialog, "getSaveFileName", lambda *_a, **_k: (str(target), ""))
    told: list[str] = []
    monkeypatch.setattr(export_hosts, "exported_message", lambda _p, text, _path: told.append(text))
    _run(window, monkeypatch, lambda d: d.export_button.click())
    assert target.read_bytes().startswith(b"\xef\xbb\xbf")
    rows = parse(read_text(target)).rows
    assert {r.name for r in rows} == {"HQ-01", "LOOSE-1"}
    hq = next(r for r in rows if r.name == "HQ-01")
    assert hq.group == "Headquarters" and hq.tags == ("kiosk", "2nd floor")
    assert told == ["Report saved: 2 hosts from All hosts."]
    assert window.statusBar().currentMessage() == "Report saved: 2 hosts from All hosts."


def test_for_import_brings_ssh_s_port_and_login_back_into_an_import(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    hl, host = HostList().add_host("nas-01", NO_GROUP, address="192.0.2.41")
    hl = hl.update_host(with_info(host, SshInfo(port=2222, login="root")))
    hl, _plain = hl.add_host("DESK-01", NO_GROUP, address="192.0.2.11")
    servers = tmp_path / "servers.json"
    listfile.save(servers, hl, expected=None)
    assert window.hosts.open_list(servers)

    def copy(d: ExportDialog) -> None:
        assert d.columns() == list(FOR_IMPORT)
        d.copy_button.click()

    _run(window, monkeypatch, copy)
    rows = {row.name: row for row in ssh_bulk.parse(QApplication.clipboard().text()).rows}
    assert ssh_bulk.info_of_row(rows["nas-01"]) == SshInfo(port=2222, login="root")
    assert ssh_bulk.info_of_row(rows["DESK-01"]) == SshInfo()


def test_copy_puts_every_row_on_the_clipboard_for_excel(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    _run(window, monkeypatch, lambda d: d.copy_button.click())
    lines = QApplication.clipboard().text().splitlines()
    assert lines[0] == "Name\tAddress\tGroup\tSSH port\tSSH login\tTags\tNotes"
    assert len(lines) == 3
    assert window.statusBar().currentMessage() == "Copied 2 hosts from All hosts."


def test_choices_are_kept_at_once_and_copy_keeps_the_window_open(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def pick(d: ExportDialog) -> None:
        close = d.buttons.button(QDialogButtonBox.StandardButton.Close)
        assert close is not None
        d.source.setCurrentIndex(d.source.findText("Headquarters (1 host)"))
        for key, box in d.boxes.items():
            box.setChecked(key == "name")
        d.copy_button.click()
        assert d.result() != QDialog.DialogCode.Accepted

    _run(window, monkeypatch, pick)
    seen: list[object] = []

    def reopen(d: ExportDialog) -> None:
        seen.extend([d.source.currentText(), d.columns()])

    _run(window, monkeypatch, reopen)
    assert seen == ["All hosts (2 hosts)", ["name"]]


@pytest.fixture
def rooms(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, ward = HostList().add_group("Ward")
    for n, address in ((1, "10.0.0.9"), (3, "10.0.0.2"), (10, "10.0.0.5"), (4, "10.0.0.1")):
        hl, _ = hl.add_host(f"Room {n}", ward.id, address=address)
    path = tmp_path / "rooms.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


def _names(d: ExportDialog) -> list[str]:
    return [row[0] for row in d.rows()]


def test_report_lists_every_source_in_the_tables_order_not_the_order_added(
    rooms: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[list[str]] = []

    def look(d: ExportDialog) -> None:
        for i in range(d.source.count()):
            d.source.setCurrentIndex(i)
            if d.hosts():
                seen.append(_names(d))

    _run(rooms, monkeypatch, look)
    assert seen == [["Room 1", "Room 3", "Room 4", "Room 10"]] * 2

    seen.clear()
    rooms.hosts.table.sortByColumn(1, Qt.SortOrder.DescendingOrder)
    _run(rooms, monkeypatch, lambda d: seen.append(_names(d)))
    assert seen == [["Room 1", "Room 10", "Room 3", "Room 4"]]


def test_a_click_on_a_preview_title_sorts_and_copy_follows(
    rooms: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[object] = []

    def sort(d: ExportDialog) -> None:
        header = d.preview.header()
        header.sectionClicked.emit(1)
        seen.append(_names(d))
        assert header.isSortIndicatorShown() and header.sortIndicatorSection() == 1
        header.sectionClicked.emit(1)
        seen.append(_names(d))
        assert header.sortIndicatorOrder() == Qt.SortOrder.DescendingOrder
        top = d.preview.topLevelItem(0)
        seen.append(top.text(0) if top is not None else "")
        d.copy_button.click()

    _run(rooms, monkeypatch, sort)
    assert seen == [
        ["Room 4", "Room 3", "Room 10", "Room 1"],
        ["Room 1", "Room 10", "Room 3", "Room 4"],
        "Room 1",
    ]
    lines = QApplication.clipboard().text().splitlines()
    assert [line.split("\t")[0] for line in lines[1:]] == seen[1]


def test_a_status_never_read_says_not_checked_in_the_preview_and_stays_empty_in_the_file(
    rooms: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    def look(d: ExportDialog) -> None:
        for key, box in d.boxes.items():
            box.setChecked(key in ("name", "status", "users"))
        top = d.preview.topLevelItem(0)
        assert top is not None
        assert [top.text(c) for c in range(3)] == ["Room 1", "Not checked", ""]
        assert d.rows()[0] == ["Room 1", "", ""]
        d.copy_button.click()

    _run(rooms, monkeypatch, look)
    assert QApplication.clipboard().text().splitlines()[1] == "Room 1\t\t"
