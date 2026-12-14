import time
from collections.abc import Iterator
from dataclasses import replace
from datetime import datetime
from functools import partial
from pathlib import Path

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialog, QLabel, QTreeWidgetItem
from snmp_agent import Objects, running

from capypanel.core import credstore
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import NO_GROUP, HostList
from capypanel.core.printers import reading, snmp, usm
from capypanel.core.printers.printer import PrinterInfo, info_of, with_info
from capypanel.core.printers.reading import Device, Problem, Reading, State, Supply, SupplyKind
from capypanel.ui.groups import ROLE_ID
from capypanel.ui.printers_tool import refresh, status
from capypanel.ui.printers_tool import settings as settings_module
from capypanel.ui.printers_tool.attention import notice_text
from capypanel.ui.printers_tool.dialog import PrinterDialog
from capypanel.ui.printers_tool.settings import (
    AUTO_REFRESH,
    BARS,
    NOTIFY,
    NOTIFY_LOW,
    NOTIFY_OFF,
    SNMP_VERSION,
    TONER_VIEW,
)
from capypanel.ui.printers_tool.status import (
    DEFAULT_REASONS,
    Checked,
    Reason,
    amber,
    green,
    grey,
    red,
)
from capypanel.ui.printers_tool.table import BAR_WIDTH, ROLE_SUPPLY
from capypanel.ui.printers_tool.tool import PrintersTool
from capypanel.ui.themes import engine as themes

NOW = datetime(2026, 10, 28, 14, 32)
S = reading.SUPPLIES


def _supply(
    name: str, percent: int | None, kind: SupplyKind = SupplyKind.TONER, **more: bool
) -> Supply:
    return Supply(name, kind, percent, **more)


def _checked(**reading_args: object) -> Checked:
    return Checked(NOW, Reading(**reading_args))  # type: ignore[arg-type]


def test_status_says_what_is_wrong_most_first() -> None:
    never = status.status(None, 10)
    assert (never.text, never.quiet, never.nothing) == ("Not checked", True, True)
    offline = status.status(Checked(NOW, offline=True), 10)
    assert (offline.text, offline.color, offline.quiet) == ("Offline", grey(), True)
    assert status.status(Checked(NOW, error="bad"), 10).text == "Unreadable"
    idle = status.status(_checked(state=State.IDLE, device=Device.RUNNING), 10)
    assert (idle.text, idle.color) == ("Idle", green())
    assert status.status(_checked(state=State.OTHER, device=Device.RUNNING), 10).text == "Ready"
    jam = status.status(_checked(problems=frozenset({Problem.JAMMED})), 10)
    assert (jam.text, jam.color) == ("Paper jam", red())
    said = _checked(problems=frozenset({Problem.JAMMED}), messages=("Jam in tray 2",))
    assert status.status(said, 10).text == "Paper jam"
    assert "Jam in tray 2" in status.status(said, 10).tip
    assert status.status(_checked(device=Device.DOWN), 10).text == "Stopped"
    message = _checked(state=State.IDLE, messages=("Bypass tray paper empty(warning)",))
    assert (status.status(message, 10).text, status.status(message, 10).color) == (
        "Needs attention",
        amber(),
    )
    low = status.status(_checked(state=State.IDLE, supplies=(_supply("Cyan Toner", 8),)), 10)
    assert (low.text, low.color) == ("Toner low", amber())
    worn = _checked(state=State.IDLE, supplies=(_supply("MP Roller", 3, SupplyKind.OTHER),))
    assert status.status(worn, 10).color == green()
    waste = _supply("Waste Toner Box", 5, SupplyKind.WASTE, receptacle=True)
    full = status.status(_checked(supplies=(waste,)), 10)
    assert (full.text, full.said()) == ("Waste nearly full", "Waste Toner Box nearly full")
    assert full.tip.startswith("Waste Toner Box nearly full\n")


def test_a_paused_printer_with_a_critical_alert_is_a_printer_error() -> None:
    paused = frozenset({Problem.OFFLINE})
    fault = "U1-2320 Fuser error. Printing has stopped."
    broken = _checked(problems=paused, messages=(fault,), critical=(fault,))
    cell = status.status(broken, 10)
    assert (cell.text, cell.color) == ("Printer error", red())
    assert fault in cell.tip
    assert status.reasons(broken, 10) == [Reason.PRINTER_ERROR]
    assert status.attention(broken, 10) is Reason.PRINTER_ERROR

    warned = _checked(problems=paused, messages=("Toner low",))
    assert status.status(warned, 10).text == "Paused"
    assert status.reasons(warned, 10) == []
    assert status.reasons(_checked(problems=paused), 10) == []

    jammed = _checked(problems=paused | {Problem.JAMMED}, messages=(fault,), critical=(fault,))
    assert status.status(jammed, 10).text == "Paper jam"
    assert status.reasons(jammed, 10) == [Reason.JAMMED]


def test_long_status_words_are_shortened_only_in_the_column() -> None:
    service = status.status(_checked(problems=frozenset({Problem.SERVICE_REQUESTED})), 10)
    assert (service.text, service.said()) == ("Needs service", "Service requested")
    output = status.status(_checked(problems=frozenset({Problem.OUTPUT_FULL})), 10)
    assert (output.text, output.said(), output.color) == ("Output full", "Output tray full", red())
    jam = status.status(_checked(problems=frozenset({Problem.JAMMED})), 10)
    assert jam.text == jam.said() == "Paper jam" and not jam.full


def test_toner_shows_the_lowest_toner_or_ink() -> None:
    colour = _checked(supplies=(
        _supply("Black Cartridge", 64), _supply("Cyan Cartridge", 8),
        _supply("Imaging Drum", 2, SupplyKind.DRUM),
    ))  # fmt: skip
    cell = status.toner(colour, 10)
    cyan = themes.ink_colors()["cyan"]
    assert (cell.text, cell.warn, cell.color) == ("Cyan 8 % · low", True, cyan)
    assert "Black Cartridge: 64 %" in cell.tip
    assert not status.toner(colour, 5).warn
    mono = _checked(supplies=(_supply("Toner Cartridge 051", 83),))
    assert status.toner(mono, 10).text == "Toner 83 %"
    some = _checked(supplies=(_supply("Black Cartridge", None, some_left=True),))
    assert status.toner(some, 10).text == "Black: some left"
    silent = status.toner(_checked(supplies=(_supply("Black Cartridge", None),)), 10)
    assert silent.text == "Black: not reported"
    assert "This printer doesn't report a level for this supply." in silent.tip
    assert status.toner(_checked(), 10).text == ""
    assert status.toner(Checked(NOW, offline=True), 10).text == ""


def _panes() -> list[tuple[str, str, str, dict[str, str]]]:
    found = []
    for theme in themes.Registry().all():
        if theme.engine == "custom":
            c = theme.colors
            found.append((theme.id, c["card"], c["sel_solid"], c))
    for scheme in ("dark", "light"):
        c = themes.NATIVE_TOKENS[scheme]
        tint = themes.selection_tint(QColor("#0078d4"), c["card"], c["text"])
        found.append((f"windows-{scheme}", c["card"], tint, themes.TOKENS[scheme]))
    return found


@pytest.mark.parametrize("pane", _panes(), ids=lambda p: p[0])
def test_supply_colours_read_in_every_built_in_theme(pane: tuple[str, str, str, dict]) -> None:
    theme_id, card, selection, c = pane
    for key in ("black", "cyan", "magenta", "other"):
        for back in (card, selection):
            got = themes.contrast_ratio(c[f"ink_{key}"], back)
            assert got >= themes.MARK_CONTRAST, f"{theme_id}: {key} is {got:.2f}:1 on {back}"
    yellow = max(
        (c["ink_yellow"], c["ink_yellow_edge"]), key=lambda ink: themes.contrast_ratio(ink, card)
    )
    for back in (card, selection):
        got = themes.contrast_ratio(yellow, back)
        assert got >= themes.MARK_CONTRAST, f"{theme_id}: yellow is {got:.2f}:1 on {back}"
    assert c["ink_black"] != c["ink_other"]


def test_only_yellow_gets_an_edge(monkeypatch: pytest.MonkeyPatch) -> None:
    inks = {"black": "#374151", "cyan": "#0b7f91", "magenta": "#d22f97", "yellow": "#f2c94c",
            "yellow_edge": "#8d7100", "other": "#68768c"}  # fmt: skip
    monkeypatch.setattr(themes, "ink_colors", lambda: inks)
    assert status.supply_edge(_supply("Yellow Toner", 40)) == "#8d7100"
    assert status.supply_edge(_supply("Cyan Toner", 40)) == "#0b7f91"
    assert status.supply_edge(_supply("Imaging Drum", 40, SupplyKind.DRUM)) == "#68768c"


@pytest.fixture
def lab(tmp_path: Path) -> Path:
    hl, floor = HostList().add_group("Lab")
    hl, printer = hl.add_host("3F-LAB-01", floor.id, address="127.0.0.1")
    hl = hl.update_host(with_info(printer, PrinterInfo(brand="HP", serial="SAMPLE0001")))
    hl, _ = hl.add_host("NO-ANSWER", NO_GROUP, address="192.0.2.99")
    path = tmp_path / "lab.json"
    listfile.save(path, hl, expected=None, kind="printers")
    return path


COLOUR: Objects = {
    reading.SYS_OBJECT_ID: "1.3.6.1.4.1.11.2.3.9.1",
    f"{reading.HR_DEVICE_DESCR}.1": b"HP Color LaserJet SAMPLE-M479",
    f"{reading.HR_PRINTER_STATUS}.1": 3,
    f"{reading.HR_DEVICE_STATUS}.1": 2,
    f"{reading.SERIAL_NUMBER}.1": b"SAMPLE0099",
    f"{reading.MARKERS}.4.1.1": snmp.counter(21_877),  # life count
    **{
        f"{S}.{col}.1.1": v
        for col, v in ((4, 3), (5, 21), (6, b"Cyan Cartridge"), (8, 100), (9, 8))
    },
    **{
        f"{S}.{col}.1.2": v
        for col, v in ((4, 3), (5, 21), (6, b"Black Cartridge"), (8, 100), (9, 71))
    },
}


@pytest.fixture
def printers(
    qapp: QApplication, tmp_path: Path, lab: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[PrintersTool]:
    from test_printers_tool import FakeShell

    from capypanel.core import settings

    (tmp_path / settings.PORTABLE_MARKER).touch()
    monkeypatch.setattr(refresh, "community", lambda: "public")  # never the real vault
    tool = PrintersTool(FakeShell(settings.resolve_paths(tmp_path)))
    assert tool.open_list(lab)
    yield tool
    tool.close()
    tool.deleteLater()


def _row(tool: PrintersTool, name: str) -> QTreeWidgetItem:
    return next(r for r in tool.table._rows.values() if r.text(0) == name)


def _wait(tool: PrintersTool) -> None:
    deadline = time.monotonic() + 10
    while tool._run is not None and time.monotonic() < deadline:
        QApplication.processEvents()
        time.sleep(0.01)
    QApplication.processEvents()
    assert tool._run is None


def test_refresh_reads_each_printer_and_fills_status_toner_and_details(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    with running(COLOUR) as agent:
        monkeypatch.setattr(reading, "read", partial(reading.read, port=agent.port, timeout=0.2))
        printers.commands.refresh_shown.trigger()
        assert not printers.commands.refresh_shown.isEnabled()
        assert printers.working()
        _wait(printers)
    assert not printers.working()
    table = printers.table
    lab = _row(printers, "3F-LAB-01")
    assert lab.text(table.STATUS) == "Toner low"
    assert lab.text(table.TONER) == "Cyan 8 % · low"
    assert _row(printers, "NO-ANSWER").text(table.STATUS) == "Offline"
    assert printers.commands.refresh_shown.isEnabled()
    assert printers._shell.messages[-1] == "Checked 2 printers."  # type: ignore[attr-defined]

    table.select_ids([lab.data(0, ROLE_ID)])
    labels = [w.text() for w in printers.details.findChildren(QLabel)]
    assert "Supplies" in labels and "Cyan Cartridge" in labels and "8 % · Low" in labels
    assert "21,877" in labels or "21.877" in labels
    [says] = [
        w for w in printers.details.findChildren(QLabel) if w.objectName() == "printerSays_serial"
    ]
    assert "SAMPLE0099" in says.text() and "Use this" in says.text()
    assert says.textInteractionFlags() & Qt.TextInteractionFlag.LinksAccessibleByKeyboard


@pytest.mark.parametrize(
    ("checked", "said"),
    [
        (Checked(NOW, refused=snmp.AUTH), "Wrong authentication password or type.\n"
         "Check the SNMP account in Settings › Printers › Connecting."),
        (Checked(NOW, error="SAMPLE <b>bad</b> answer"), "SAMPLE <b>bad</b> answer"),
        (Checked(NOW, offline=True), None),
    ],
)  # fmt: skip
def test_details_say_why_a_printer_refused_or_couldn_t_be_read(
    printers: PrintersTool, checked: Checked, said: str | None
) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers._checked[lab.id] = checked
    printers.table.select_ids([lab.id])
    why = [w for w in printers.details.findChildren(QLabel) if w.objectName() == "statusWhy"]
    assert [w.text() for w in why] == ([said] if said else [])
    assert all(w.textFormat() == Qt.TextFormat.PlainText for w in why)


def test_use_this_copies_the_printer_s_value_into_the_list(printers: PrintersTool) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers.use_value(lab.id, "serial", "sample0099")
    after = printers.document.hosts.host(lab.id)  # type: ignore[union-attr]
    assert after is not None and info_of(after).serial == "SAMPLE0099"


def _refresh(printers: PrintersTool, monkeypatch: pytest.MonkeyPatch, objects: Objects) -> None:
    with running(objects) as agent:
        monkeypatch.setattr(reading, "read", partial(reading.read, port=agent.port, timeout=0.2))
        printers.commands.refresh_shown.trigger()
        _wait(printers)


def _lab_info(printers: PrintersTool) -> PrinterInfo:
    doc = printers.document
    assert doc is not None
    return info_of(next(h for h in doc.hosts.hosts if h.name == "3F-LAB-01"))


def test_refresh_fills_the_printer_s_empty_fields_and_keeps_them_current_after_a_swap(
    printers: PrintersTool, lab: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _refresh(printers, monkeypatch, COLOUR)
    lab_id = next(h.id for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    first = printers._checked[lab_id].reading
    assert first is not None and first.model
    info = _lab_info(printers)
    assert (info.brand, info.model, info.serial) == ("HP", first.model, "SAMPLE0001")
    assert info.from_printer == {"model"}
    assert info_of(next(h for h in listfile.load(lab, "printers").hosts.hosts
                        if h.id == lab_id)).model == first.model  # fmt: skip

    swapped = {**COLOUR, f"{reading.HR_DEVICE_DESCR}.1": b"HP LaserJet SAMPLE-M501",
               f"{reading.SERIAL_NUMBER}.1": b"SAMPLE0123"}  # fmt: skip
    _refresh(printers, monkeypatch, swapped)
    second = printers._checked[lab_id].reading
    assert second is not None and second.model != first.model
    info = _lab_info(printers)
    assert (info.model, info.serial) == (second.model, "SAMPLE0001")


def test_use_this_makes_the_field_follow_the_printer_and_typing_it_ends_that(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    doc = printers.document
    assert doc is not None
    lab = next(h for h in doc.hosts.hosts if h.name == "3F-LAB-01")
    printers.use_value(lab.id, "serial", "sample0099")
    assert _lab_info(printers).from_printer == {"serial"}
    _refresh(printers, monkeypatch, {**COLOUR, f"{reading.SERIAL_NUMBER}.1": b"SAMPLE0123"})
    assert _lab_info(printers).serial == "SAMPLE0123"

    edited = next(h for h in printers.document.hosts.hosts if h.id == lab.id)  # type: ignore[union-attr]
    dialog = PrinterDialog(None, printers.document.hosts, edited)  # type: ignore[union-attr]
    assert dialog.values().info.from_printer == {"model", "serial"}
    dialog.serial.setText("SAMPLE-TYPED")
    assert dialog.values().info.from_printer == {"model"}
    dialog.deleteLater()


def test_a_list_that_can_t_be_written_isn_t_changed_by_refresh(
    printers: PrintersTool, lab: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = lab.read_bytes()
    printers.document.read_only = True  # type: ignore[union-attr]
    _refresh(printers, monkeypatch, COLOUR)
    assert lab.read_bytes() == before
    assert _lab_info(printers).from_printer == frozenset()


def test_a_list_another_pc_saved_meanwhile_is_read_again_and_keeps_its_change(
    printers: PrintersTool, lab: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    theirs = listfile.load(lab, "printers")
    no_answer = next(h for h in theirs.hosts.hosts if h.name == "NO-ANSWER")
    listfile.save(lab, theirs.hosts.update_host(replace(no_answer, notes="moved to 2F")),
                  expected=theirs.stamp, kind="printers")  # fmt: skip
    _refresh(printers, monkeypatch, COLOUR)
    saved = {h.name: h for h in listfile.load(lab, "printers").hosts.hosts}
    assert saved["NO-ANSWER"].notes == "moved to 2F"
    assert info_of(saved["3F-LAB-01"]).from_printer == {"model"}
    assert _lab_info(printers).from_printer == {"model"}
    assert printers.commands.refresh_shown.isEnabled()


def test_a_save_that_fails_leaves_the_list_and_refresh_ready_again(
    printers: PrintersTool, lab: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    before = lab.read_bytes()

    def refused(*_args: object, **_kwargs: object) -> None:
        raise PermissionError("SAMPLE refused")

    monkeypatch.setattr(listfile, "save", refused)
    _refresh(printers, monkeypatch, COLOUR)
    assert lab.read_bytes() == before
    assert _lab_info(printers).from_printer == frozenset()
    assert printers.commands.refresh_shown.isEnabled()


def test_the_printers_guide_points_at_the_real_controls(
    printers: PrintersTool, tmp_path: Path
) -> None:
    guide = printers.guide()
    assert guide.guide_id == "printers" and guide.docs == "printers/checking/"
    assert (Path("docs") / "printers" / "checking.md").exists()
    titles = [
        "Your printer lists", "Tags", "Add printers", "Your printers", "Refresh all",
        "Status and Toner", "Printers that need attention", "Refresh on its own",
        "If nothing shows up",
    ]  # fmt: skip
    steps = list(guide.steps())
    assert [s.title for s in steps] == titles
    assert not any(s.click for s in steps)
    assert steps[1].target() is printers.nav.tags
    assert steps[2].target() is printers.toolbar.inventory_button
    assert steps[3].target() is None and steps[3].near() is printers.table
    assert steps[3].keep_clear() is printers.details
    assert steps[4].target() is printers.toolbar.refresh_button
    for step, page in zip(steps[7:], ("printer_warnings", "printer_connecting"), strict=True):
        assert step.action is not None
        step.action[1]()
        assert printers._shell.settings_pages[-1] == page  # type: ignore[attr-defined]
    printers.resize(1280, 720)
    printers.show()
    QApplication.processEvents()
    box = steps[5].area()
    table = printers.table
    assert box is not None
    assert box.width() == table.columnWidth(table.STATUS) + table.columnWidth(table.TONER)
    table.hideColumn(table.STATUS)
    box = steps[5].area()
    assert box is not None and box.width() == table.columnWidth(table.TONER)
    table.hideColumn(table.TONER)
    assert steps[5].area() is None
    empty = tmp_path / "empty.json"
    listfile.save(empty, HostList(), expected=None, kind="printers")
    assert printers.open_list(empty)
    assert [s.title for s in guide.steps()] == titles


def test_the_low_level_comes_from_settings(printers: PrintersTool) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers._checked[lab.id] = _checked(supplies=(_supply("Black Cartridge", 15),))
    printers.table.show_cells(lab.id)
    assert printers.table._rows[lab.id].text(printers.table.TONER) == "Black 15 %"
    printers.set_low_level(20)
    assert printers.prefs["low_level"] == 20
    assert printers.table._rows[lab.id].text(printers.table.TONER) == "Black 15 % · low"


def test_a_theme_switch_redraws_printers_in_the_new_colours(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers._checked[lab.id] = _checked(supplies=(_supply("Black Cartridge", 5),))
    printers.table.show_cells(lab.id)
    printers.table.select_ids([lab.id])
    row = printers.table._rows[lab.id]
    before = row.data(printers.table.TONER, Qt.ItemDataRole.ForegroundRole)
    assert before.name() == amber()
    other = {**themes.status_colors(), "attention": "#123456"}
    monkeypatch.setattr(themes, "status_colors", lambda: other)
    printers.restyle()
    assert row.data(printers.table.TONER, Qt.ItemDataRole.ForegroundRole).name() == "#123456"
    assert status.status(printers._checked[lab.id], 10).color == "#123456"
    assert any("#123456" in label.styleSheet() for label in printers.details.findChildren(QLabel))


def test_the_report_gets_everything_refresh_read(printers: PrintersTool) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    assert printers._report_cells(lab.id) == ("",) * 6
    printers._checked[lab.id] = _checked(
        state=State.IDLE,
        supplies=(
            _supply("Black Cartridge HP CF258A", 40),
            _supply("Imaging Drum", 80, SupplyKind.DRUM),
        ),
        pages=1_604_394,
        mac="02:00:5E:AA:BB:01",
        firmware="SAMPLE-FW 2.4.1",
    )
    assert printers._report_cells(lab.id) == (
        "Idle", "Black 40 %", "Black Cartridge HP CF258A", "1604394", "02:00:5E:AA:BB:01",
        "SAMPLE-FW 2.4.1",
    )  # fmt: skip


def test_the_printer_s_own_words_show_as_plain_text(printers: PrintersTool) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers._checked[lab.id] = _checked(
        messages=("<b>Tray 2</b> <img src='x'>",), supplies=(_supply("<i>Black</i>", 40),)
    )
    printers.table.show_cells(lab.id)
    tip = printers.table._rows[lab.id].toolTip(printers.table.STATUS)
    assert "&lt;b&gt;Tray 2&lt;/b&gt;" in tip and "<b>" not in tip
    assert "&lt;i&gt;Black&lt;/i&gt;" in printers.table._rows[lab.id].toolTip(printers.table.TONER)
    printers.table.select_ids([lab.id])
    shown = {w.text(): w for w in printers.details.findChildren(QLabel)}
    assert shown["<i>Black</i>"].textFormat() == Qt.TextFormat.PlainText
    assert shown["<b>Tray 2</b> <img src='x'>"].textFormat() == Qt.TextFormat.PlainText


def test_the_toner_column_shows_a_bar_when_settings_asks(printers: PrintersTool) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    black = _supply("Black Cartridge", 15)
    printers._checked[lab.id] = _checked(supplies=(black,))
    printers.table.show_cells(lab.id)
    row = printers.table._rows[lab.id]
    assert row.data(printers.table.TONER, ROLE_SUPPLY) is None
    group = printers.settings_group()
    group.build()
    page = group.general
    page.toner_view.setCurrentIndex(page.toner_view.findData(BARS))
    assert printers.prefs[TONER_VIEW] == BARS
    assert row.data(printers.table.TONER, ROLE_SUPPLY) == black
    assert row.text(printers.table.TONER) == "Black 15 %"
    printers.table.resize(900, 300)
    printers.table.show()
    QApplication.processEvents()
    assert not printers.table.grab().isNull()
    words = printers.table.fontMetrics().horizontalAdvance("100 %")
    assert printers.table.sizeHintForColumn(printers.table.TONER) >= BAR_WIDTH + words
    printers.table.hide()


def test_refresh_on_its_own_checks_every_printer_in_the_list(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert printers.auto_refresh() == 0 and not printers._auto_timer.isActive()
    group = printers.settings_group()
    group.build()
    every = group.general.auto_every
    every.setCurrentIndex(every.findData(15))
    assert printers.prefs[AUTO_REFRESH] == 15
    assert printers._auto_timer.isActive() and printers._auto_timer.interval() == 15 * 60_000
    asked: list[list[str]] = []
    monkeypatch.setattr(
        printers, "check_printers", lambda hosts, quiet: asked.append([h.name for h in hosts])
    )
    printers.search.setText("NO-ANSWER")
    printers._show_items()
    printers._auto_timer.timeout.emit()
    assert sorted(asked[0]) == ["3F-LAB-01", "NO-ANSWER"]
    every.setCurrentIndex(every.findData(0))
    assert not printers._auto_timer.isActive()


def test_settings_keeps_the_community_in_the_vault_only(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    group = printers.settings_group()
    group.build()
    page = group.general
    assert page.version.currentData() == refresh.V2C
    assert "public" in page.account_row.description.text()

    def answer(dialog: QDialog) -> QDialog.DialogCode:
        dialog.field.setText("SAMPLE-community")  # type: ignore[attr-defined]
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(settings_module, "run_modal", answer)
    page.change_button.click()
    assert credstore.load(refresh.COMMUNITY) == "SAMPLE-community"
    assert page.account_row.description.text().startswith("v2c: community string set.")
    assert "SAMPLE-community" not in str(printers.prefs)  # never in the settings file


def test_settings_keeps_the_v3_account_in_the_vault_only(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    group = printers.settings_group()
    group.build()
    page = group.general
    page.version.setCurrentIndex(page.version.findData(refresh.V3))
    assert printers.prefs[SNMP_VERSION] == refresh.V3
    assert "not set" in page.account_row.description.text()

    def fill(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, settings_module.V3AccountDialog)
        dialog.user.setText("sample-reader")
        dialog.auth.setCurrentIndex(dialog.auth.findData(usm.Auth.SHA256))
        dialog.auth_password.setText("short")
        assert not dialog.save_button.isEnabled()  # under 8 characters
        assert "8 characters" in dialog.problem.text()
        dialog.auth_password.setText("auth-pass-1")
        dialog.privacy_password.setText("priv-pass-1")
        assert dialog.save_button.isEnabled()
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(settings_module, "run_modal", fill)
    page.change_button.click()
    assert refresh.v3_account() == usm.Account(
        "sample-reader", usm.Auth.SHA256, "auth-pass-1", usm.Privacy.AES128, "priv-pass-1"
    )
    assert page.account_row.description.text() == (
        "v3: user sample-reader, SHA-256, AES-128. Kept in Windows Credential Manager."
    )
    assert "pass-1" not in str(printers.prefs)

    def keep(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, settings_module.V3AccountDialog)
        assert dialog.auth_password.text() == "" and dialog.privacy_password.text() == ""
        assert dialog.save_button.isEnabled()
        dialog.user.setText("other-reader")
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(settings_module, "run_modal", keep)
    page.change_button.click()
    account = refresh.v3_account()
    assert account is not None and account.user == "other-reader"
    assert account.auth_password == "auth-pass-1"

    def empty(dialog: QDialog) -> QDialog.DialogCode:
        assert isinstance(dialog, settings_module.V3AccountDialog)
        dialog.user.clear()
        assert dialog.save_button.isEnabled()
        assert dialog.problem.text() == "Save forgets the saved account."
        return QDialog.DialogCode.Accepted

    monkeypatch.setattr(settings_module, "run_modal", empty)
    page.change_button.click()
    assert refresh.v3_account() is None
    assert page.account_row.description.text() == "v3: not set. Use Change… to add the user."
    fresh = settings_module.V3AccountDialog(None, None)
    assert not fresh.save_button.isEnabled()
    assert fresh.problem.text() == "Type the user name."


def test_refresh_over_v3_reads_the_printer_or_says_why_it_refused(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    lab = next(h for h in printers.document.hosts.hosts if h.name == "3F-LAB-01")  # type: ignore[union-attr]
    printers.set_snmp_version(refresh.V3)
    printers.check_printers([lab])
    assert printers._run is None
    assert "SNMP v3 account" in printers._shell.messages[-1]  # type: ignore[attr-defined]

    account = usm.Account("sample", usm.Auth.SHA, "auth-pass-1", usm.Privacy.AES128, "priv-pass-1")
    refresh.save_v3_account(account)
    with running(COLOUR, account=account) as agent:
        monkeypatch.setattr(reading, "read", partial(reading.read, port=agent.port, timeout=0.2))
        printers.check_printers([lab])
        _wait(printers)
    assert printers._checked[lab.id].reading is not None

    refresh.save_v3_account(replace(account, auth_password="wrong-pass"))
    with running(COLOUR, account=account) as agent:
        monkeypatch.setattr(reading, "read", partial(reading.read, port=agent.port, timeout=0.2))
        printers.check_printers([lab])
        _wait(printers)
    cell = status.status(printers._checked[lab.id], 10)
    assert cell.text == "Refused"
    assert "wrong authentication password" in cell.tip


def test_refresh_on_its_own_notifies_what_is_new(
    printers: PrintersTool, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[tuple[str, str]] = []
    printers.notify_requested.connect(lambda title, text: sent.append((title, text)))
    assert printers.notify_reasons() == DEFAULT_REASONS
    with running(COLOUR) as agent:
        monkeypatch.setattr(reading, "read", partial(reading.read, port=agent.port, timeout=0.2))
        printers._auto_refresh()
        _wait(printers)
        assert sent == [(
            "2 printers need attention", "3F-LAB-01: Cyan 8 %\nNO-ANSWER: Offline"
        )]  # fmt: skip
        printers._auto_refresh()
        _wait(printers)
        assert len(sent) == 1
        printers.check_printers(printers.document.hosts.hosts)  # type: ignore[union-attr]
        _wait(printers)
        assert len(sent) == 1
        printers.set_warnings(printers.warn_reasons(), frozenset({Reason.OFFLINE}))
        printers._checked.clear()
        printers._count_attention()
        printers._auto_refresh()
        _wait(printers)
    assert sent[-1] == ("1 printer needs attention", "NO-ANSWER: Offline")
    assert len(printers.attention()) == 2
    assert notice_text([f"P{n}" for n in range(7)]).splitlines()[-1] == "and 2 more"


def test_the_old_notification_choice_carries_over_once(printers: PrintersTool) -> None:
    for old, now in ((NOTIFY_OFF, frozenset()), (NOTIFY_LOW, frozenset(Reason)),
                     ("stops", DEFAULT_REASONS), (None, DEFAULT_REASONS)):  # fmt: skip
        printers.prefs.pop(settings_module.WARN_NOTIFY, None)
        printers.prefs[NOTIFY] = old
        assert printers.notify_reasons() == now
    printers.prefs[NOTIFY] = NOTIFY_OFF
    printers.set_warnings(DEFAULT_REASONS, frozenset({Reason.OFFLINE}))
    assert NOTIFY not in printers.prefs
    assert printers.prefs[settings_module.WARN_NOTIFY] == ["offline"]
    assert printers.notify_reasons() == {Reason.OFFLINE}


def test_ticks_saved_before_printer_error_get_it_once(printers: PrintersTool) -> None:
    printers.prefs[settings_module.WARN_HERE] = ["offline", "jammed"]
    printers.prefs[settings_module.WARN_NOTIFY] = ["offline"]
    assert printers.warn_reasons() == {Reason.OFFLINE, Reason.JAMMED, Reason.PRINTER_ERROR}
    assert printers.notify_reasons() == {Reason.OFFLINE, Reason.PRINTER_ERROR}

    printers.set_warnings(frozenset({Reason.OFFLINE}), frozenset({Reason.OFFLINE}))
    assert printers.warn_reasons() == printers.notify_reasons() == {Reason.OFFLINE}
    assert "printer_error" in printers.prefs[settings_module.WARN_KNOWN]


def test_the_warnings_table_ticks_what_warns(printers: PrintersTool) -> None:
    group = printers.settings_group()
    group.build()
    table = group.general.warnings
    rows = [table.table.topLevelItem(i) for i in range(table.table.topLevelItemCount())]
    row = {r.text(0): r for r in rows if r is not None}
    assert list(row) == ["Offline", "Out of paper", "Out of toner", "Paper jam", "Printer error",
                         "Stopped", "Supply low"]  # fmt: skip
    assert table.here() == table.notify() == DEFAULT_REASONS
    assert not table.restore.isEnabled()
    assert table.table.verticalScrollBarPolicy() == Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    assert table.meanings.text().splitlines() == [
        "• Offline: it didn't answer the Refresh.",
        "• Printer error: it paused, with an error of its own shown in Details.",
        "• Stopped: the printer stopped without saying why.",
        "• Supply low: at or below the Low supply level, under Supplies.",
    ]

    lab = printers.document.hosts.hosts[0]  # type: ignore[union-attr]
    printers._checked[lab.id] = Checked(NOW, offline=True)
    printers._count_attention()
    assert printers.attention() == {lab.id: Reason.OFFLINE}
    row["Offline"].setCheckState(1, Qt.CheckState.Unchecked)
    assert printers.warn_reasons() == DEFAULT_REASONS - {Reason.OFFLINE}
    assert printers.notify_reasons() == DEFAULT_REASONS
    assert printers.attention() == {} and printers.attention_strip.isHidden()
    assert table.restore.isEnabled()
    table.restore.click()
    assert printers.warn_reasons() == DEFAULT_REASONS
    assert printers.attention() == {lab.id: Reason.OFFLINE}
    assert not table.restore.isEnabled()

    table.resize(700, 500)
    table.show()
    QApplication.processEvents()
    cell = table.table.visualItemRect(row["Out of paper"])
    left = table.table.header().sectionViewportPosition(2) + 4
    QTest.mouseClick(table.table.viewport(), Qt.MouseButton.LeftButton,
                     pos=QPoint(left, cell.center().y()))  # fmt: skip
    assert printers.notify_reasons() == DEFAULT_REASONS | {Reason.NO_PAPER}
    assert printers.warn_reasons() == DEFAULT_REASONS
    table.hide()
