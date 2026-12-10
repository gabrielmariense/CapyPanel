from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QTreeWidgetItem

from capypanel.core.hosts.model import Host
from capypanel.core.i18n import _
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.hosts_tool import details as fact_texts
from capypanel.ui.hosts_tool.host_state import Facts
from capypanel.ui.list_workspace.panels import ROLE_NOTHING, ROLE_SORT, ItemTable

ROLE_QUIET = Qt.ItemDataRole.UserRole + 2
FACTS = ("serial", "model", "windows", "memory", "bios", "space", "restarted", "facts_read")


@dataclass(frozen=True)
class Cells:
    status: tuple[str, str, QIcon | None, bool] = ("", "", None, False)
    user: tuple[str, str, QIcon | None, bool] = ("", "", None, False)
    unchecked: bool = False
    facts: tuple[tuple[str, str, str], ...] = ()


def fact_words(facts: Facts | None) -> tuple[str, ...]:
    if facts is None:
        return ()
    pc = facts.pc
    return (
        pc.serial if pc else "",
        fact_texts.model_text(facts) or "",
        fact_texts.windows_text(facts) or "",
        fact_texts.memory_text(facts) or "",
        pc.bios if pc else "",
        fact_texts.space_text(facts) or "",
        fact_texts.restart_text(facts.restarted) or "",
        check_texts.clock_text(facts.read) if pc is not None or facts.quick_kept else "",
    )


def fact_cells(facts: Facts | None) -> tuple[tuple[str, str, str], ...]:
    if facts is None:
        return ()
    pc, space = facts.pc, facts.space
    slow, light = _read_tip(facts.pc_at), _read_tip(facts.quick_at)
    tips = (slow, slow, slow, slow, slow, light, light, _read_tip(facts.read))
    keys = (
        "", "", "", _number(pc.memory if pc else 0), "", _number(space.free if space else 0),
        _moment(facts.restarted), _moment(facts.read),
    )  # fmt: skip
    cells = zip(fact_words(facts), tips, keys, strict=True)
    return tuple((text, tip if text else "", key if text else "") for text, tip, key in cells)


def _read_tip(when: datetime | None) -> str:
    return _("Read {when}.").format(when=check_texts.when_text(when)) if when is not None else ""


def _number(value: int) -> str:
    return f"{value:020d}"


def _moment(when: datetime | None) -> str:
    return _number(int(when.timestamp())) if when is not None else ""


def not_checked() -> Cells:
    tip = _("Not checked: use Refresh")
    return Cells((_("Not checked"), tip, None, True), ("", tip, None, True), unchecked=True)


class HostTable(ItemTable):
    ADDRESS, STATUS, USER, FIRST_FACT = 1, 2, 3, 4
    COLUMNS = ("computer", "address", "status", "user", *FACTS, "tags")
    TAGS = FIRST_FACT + len(FACTS)
    FACT_COLUMNS = range(FIRST_FACT, TAGS)
    SEARCHED = frozenset({0, USER, ADDRESS, STATUS, TAGS, *FACT_COLUMNS})
    EMPTY = {USER: 24, **dict(zip(FACT_COLUMNS, (14, 24, 36, 8, 12, 20, 18, 18), strict=True))}
    ICONS = frozenset({STATUS})
    OFF = frozenset(FACTS)
    FIXED = frozenset({"status"})
    GIVES_WAY = (ADDRESS, STATUS)

    def __init__(self) -> None:
        self._cells: Mapping[str, Cells] = {}
        super().__init__()

    def retranslate(self) -> None:
        self.setHeaderLabels(
            [
                _("Name"), _("Address"), _("Status"), _("User"), _("Serial"), _("Model"),
                _("Windows"), _("Memory"), _("BIOS"), _("Free on C:"), _("Last restart"),
                _("Facts read"), _("Tags"),
            ]
        )  # fmt: skip

    def row_texts(self, item: Host) -> list[str]:
        return [item.name, item.address, "", "", *[""] * len(FACTS), ", ".join(item.tags)]

    def longest_texts(self, column: int) -> Sequence[str]:
        if column != self.STATUS:
            return ()
        late = check_texts.clock_text(datetime.now().astimezone().replace(hour=22, minute=58))
        return (
            *(check_texts.status_text(state) for state in Status),
            _("Not checked"),
            _("Restart at {when}").format(when=late),
            _("Shutdown at {when}").format(when=late),
            _("Wake sent {when}").format(when=late),
        )

    def decorate(self, row: QTreeWidgetItem, item: Host) -> None:
        self._fill(row, self._cells.get(item.id))

    def show_hosts(self, hosts: Sequence[Host], cells: Mapping[str, Cells]) -> None:
        self._cells = cells
        self.show_items(hosts)

    def changeEvent(self, event: QEvent) -> None:
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange:
            for row in self._rows.values():
                self._tint(row)

    def shown_ids(self) -> list[str]:
        return list(self._rows)

    def show_cells(self, host_id: str, cells: Cells) -> None:
        row = self._rows.get(host_id)
        if row is not None:
            self._fill(row, cells)

    def _fill(self, row: QTreeWidgetItem, cells: Cells | None) -> None:
        cells = cells or not_checked()
        row.setData(self.STATUS, ROLE_NOTHING, cells.unchecked)
        for column, (text, tip, icon, quiet) in (
            (self.STATUS, cells.status),
            (self.USER, cells.user),
        ):
            row.setText(column, text)
            row.setToolTip(column, tip)
            row.setIcon(column, icon if icon is not None else QIcon())
            row.setData(column, ROLE_QUIET, quiet)
        facts = cells.facts or (("", "", ""),) * len(FACTS)
        for column, (text, tip, key) in zip(self.FACT_COLUMNS, facts, strict=True):
            row.setText(column, text)
            row.setToolTip(column, tip)
            row.setData(column, ROLE_SORT, key or None)
        self._tint(row)

    def _tint(self, row: QTreeWidgetItem) -> None:
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        for column in (self.STATUS, self.USER):
            quiet = bool(row.data(column, ROLE_QUIET))
            row.setData(column, Qt.ItemDataRole.ForegroundRole, muted if quiet else None)
