from collections.abc import Callable
from typing import TYPE_CHECKING, Any, Protocol

from PySide6.QtCore import QModelIndex, QPersistentModelIndex, QPoint, QRegularExpression, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QRegularExpressionValidator
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QMenu,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.hosts.commands import WORD_MOST
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.core.remote import services
from capypanel.core.remote.services import Service, StartType
from capypanel.ui import checks as check_texts
from capypanel.ui.dialogs import ok_cancel, run_modal
from capypanel.ui.hosts_tool.command_windows import (
    SEARCH,
    WIDE,
    Question,
    ReadList,
    risky_button,
)
from capypanel.ui.icons import dot_icon, tabler_icon
from capypanel.ui.notes import escape, hint
from capypanel.ui.themes import engine as themes

if TYPE_CHECKING:
    from capypanel.ui.hosts_tool.runner import HostTarget, Report, Runner

NAME, STATE, START, SHORT = range(4)
SERVICE = Qt.ItemDataRole.UserRole
PINNED = Qt.ItemDataRole.UserRole + 1
PIN = 14
MOST_NAMED = 8
DOTS = {
    "running": "online", "stopped": "offline", "starting": "working", "stopping": "working",
    "continuing": "working", "pausing": "working", "paused": "attention",
}  # fmt: skip


class Pinning(Protocol):
    def pinned_service(self, name: str) -> bool: ...

    def quick_word_taken(self, word: str) -> bool: ...

    def pin_service(self, name: str, display: str, word: str) -> None: ...

    def unpin_service(self, name: str) -> None: ...


class _PinAfter(QStyledItemDelegate):
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        super().paint(painter, option, index)
        if not index.data(PINNED):
            return
        shown = QStyleOptionViewItem(option)
        self.initStyleOption(shown, index)
        widget = shown.widget  # type: ignore[attr-defined]
        style = widget.style() if widget is not None else None
        if style is None:
            return
        text = style.subElementRect(QStyle.SubElement.SE_ItemViewItemText, shown, widget)
        written = shown.fontMetrics.horizontalAdvance(shown.text)  # type: ignore[attr-defined]
        left = text.left() + min(written, text.width() - PIN - 4) + 6
        muted = shown.palette.color(QPalette.ColorRole.PlaceholderText)  # type: ignore[attr-defined]
        top = text.top() + (text.height() - PIN) // 2
        tabler_icon("pin", muted, PIN).paint(painter, left, top, PIN, PIN)


class PinDialog(QDialog):
    def __init__(self, parent: QWidget | None, service: Service,
                 taken: Callable[[str], bool]) -> None:  # fmt: skip
        super().__init__(parent)
        self._taken = taken
        self.setWindowTitle(_("Pin {service}").format(service=service.display))
        self.word = QLineEdit(service.name if len(service.name) <= WORD_MOST else "")
        self.word.setMaxLength(WORD_MOST)
        self.word.setValidator(QRegularExpressionValidator(QRegularExpression(r"\S*"), self.word))
        self.word.textChanged.connect(self._update)
        self.clash = hint()
        self.clash.setObjectName("warning")
        self.buttons = ok_cancel(self, _("&Pin"))
        form = QFormLayout()
        form.addRow(_("&Word on the button:"), self.word)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(hint(_("One word, nine letters at most, like the other buttons.")))
        layout.addWidget(self.clash)
        layout.addWidget(self.buttons)
        self.setMinimumWidth(WIDE)
        self._update()

    def _update(self) -> None:
        word = self.word.text().strip()
        taken = bool(word) and self._taken(word)
        self.clash.setText(_("Another quick command already uses “{word}”.").format(word=word))
        self.clash.setVisible(taken)
        ok = self.buttons.button(QDialogButtonBox.StandardButton.Ok)
        ok.setEnabled(bool(word) and not taken)


def state_text(state: str) -> str:
    texts = {
        "running": pgettext("service", "Running"),
        "stopped": pgettext("service", "Stopped"),
        "starting": pgettext("service", "Starting"),
        "stopping": pgettext("service", "Stopping"),
        "continuing": pgettext("service", "Starting"),
        "pausing": pgettext("service", "Stopping"),
        "paused": pgettext("service", "Paused"),
    }
    return texts.get(state, state)


def start_text(start: StartType) -> str:
    return {
        StartType.AUTOMATIC: pgettext("service", "Automatic"),
        StartType.DELAYED: pgettext("service", "Automatic (delayed)"),
        StartType.MANUAL: pgettext("service", "Manual"),
        StartType.DISABLED: pgettext("service", "Disabled"),
    }[start]


def ask_restart_service(
    parent: QWidget | None, host: str, service: str, dependents: list[str], *, vnc: bool
) -> bool:
    lines = [_("It stops for a few seconds, then starts again.")]
    if dependents:
        names = ", ".join(dependents[:MOST_NAMED])
        more = len(dependents) - MOST_NAMED
        if more > 0:
            names = ngettext("{names} and {n} more", "{names} and {n} more", more).format(
                names=names, n=more
            )
        lines.append(
            ngettext(
                "{n} service depends on it and restarts with it: {names}.",
                "{n} services depend on it and restart with it: {names}.",
                len(dependents),
            ).format(n=len(dependents), names=names)
        )
    if vnc:
        lines.append(
            _(
                "Anyone connected to {host} through it loses the connection and has to connect "
                "again."
            ).format(host=host)
        )
    box = Question(
        parent,
        _("Restart a service"),
        _("Restart {service} on {host}?").format(service=service, host=host),
        "<br>".join(escape(line) for line in lines),
        _("&Restart"),
        place="commands-open-a-pcs-folders-and-admin-tools",
    )
    return run_modal(box) == QDialog.DialogCode.Accepted


def ask_start_service(parent: QWidget | None, host: str, service: str) -> bool:
    box = Question(
        parent,
        _("Start a service"),
        _("Start {service} on {host}?").format(service=service, host=host),
        escape(_("Windows starts the services it needs first.")),
        _("&Start"),
        place="commands-open-a-pcs-folders-and-admin-tools",
    )
    return run_modal(box) == QDialog.DialogCode.Accepted


class ServicesDialog(ReadList):
    READ = "Services"
    HELP_PLACE = "commands-restart-a-service"

    def __init__(self, parent: QWidget | None, runner: "Runner", target: "HostTarget",
                 report: "Report", *, vnc: bool,
                 pinning: Pinning | None = None) -> None:  # fmt: skip
        super().__init__(parent, runner, target)
        self._report, self._vnc, self._pinning = report, vnc, pinning
        self._services: list[Service] = []
        self._busy = ""
        self._reading = False
        self.setWindowTitle(_("Restart a service on {host}").format(host=target.name))
        self.table.setHeaderLabels([_("Name"), _("State"), _("Start type"), _("Service name")])
        self.table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.table.customContextMenuRequested.connect(self._menu)
        self.table.itemSelectionChanged.connect(self._update)
        self.table.setItemDelegateForColumn(NAME, _PinAfter(self.table))
        header = self.table.header()
        header.setStretchLastSection(False)
        header.setSectionResizeMode(NAME, QHeaderView.ResizeMode.Stretch)
        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search services"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(SEARCH)
        self.search.setMaximumWidth(280)
        self.search.textChanged.connect(self._filter)
        self.restart_button = risky_button(_("R&estart…"))
        self.start_button = QPushButton(_("&Start…"))
        self.start_button.setAutoDefault(False)
        self.pin_button = QPushButton(_("&Pin…"))
        self.pin_button.setAutoDefault(False)
        self.pin_button.setVisible(pinning is not None)
        self.restart_button.clicked.connect(self._restart)
        self.start_button.clicked.connect(self._start)
        self.pin_button.clicked.connect(self._pin)
        top = QHBoxLayout()
        top.addWidget(self.search)
        top.addStretch(1)
        top.addWidget(self.summary)
        self.summary.setWordWrap(False)
        actions = QHBoxLayout()
        for button in (self.restart_button, self.start_button, self.pin_button, self.read_button):
            actions.addWidget(button)
        actions.addStretch(1)
        note = hint(_("Restart and Start ask first. There's no Stop here: stopping the wrong "
                      "service can break a PC."))  # fmt: skip
        bottom = QHBoxLayout()
        bottom.addWidget(self.help_button)
        bottom.addStretch(1)
        bottom.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.table, 1)
        layout.addLayout(actions)
        layout.addWidget(note)
        layout.addLayout(bottom)
        self.resize(900, 620)
        self._update()
        self.read()

    def work(self, account: Any) -> list[Service]:
        return services.read_services(self.target.address, account)

    def read(self) -> None:
        self._busy = ""
        self._reading = True
        super().read()
        self._update()

    def _read(self, found: Any) -> None:
        self._reading = False
        super()._read(found)

    def _failed(self, error: BaseException) -> None:
        from capypanel.ui.hosts_tool.runner import failed_text

        self._reading = False
        super()._failed(error)
        if self._alive():
            self._update()
            self.summary.setText(failed_text(_("read the services"), self.target.name, error))

    def show_rows(self, found: list[Service]) -> None:
        before = self.picked()
        self._services = list(found)
        self.table.clear()
        if self._vnc:
            vnc = [s for s in self._services if s.vnc]
            self._heading(_("VNC server, for connecting to {host}").format(host=self.target.name))
            for service in vnc:
                self._row(service)
            if not vnc:
                none = _("No UltraVNC, TightVNC, TigerVNC or RealVNC service on {host}.")
                self._note(none.format(host=self.target.name))
            self._heading(_("All services"))
        for service in self._services:
            if not (self._vnc and service.vnc):
                self._row(service)
        none = self._none_found()
        self.table.addTopLevelItem(none)
        none.setFirstColumnSpanned(True)
        for column in (STATE, START, SHORT):
            self.table.resizeColumnToContents(column)
        keep = before.name if before is not None else None
        for item in self._items():
            index = item.data(NAME, SERVICE)
            if isinstance(index, int) and index >= 0 and self._services[index].name == keep:
                self.table.setCurrentItem(item)
        self._filter()

    def _heading(self, text: str) -> None:
        item = QTreeWidgetItem([text.upper()])
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        font = item.font(NAME)
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 0.85)
        item.setFont(NAME, font)
        item.setForeground(NAME, self.palette().color(QPalette.ColorRole.PlaceholderText))
        self.table.addTopLevelItem(item)
        item.setFirstColumnSpanned(True)

    def _note(self, text: str) -> QTreeWidgetItem:
        item = QTreeWidgetItem([text])
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        item.setForeground(NAME, self.palette().color(QPalette.ColorRole.PlaceholderText))
        self.table.addTopLevelItem(item)
        item.setFirstColumnSpanned(True)
        return item

    def _none_found(self) -> QTreeWidgetItem:
        item = QTreeWidgetItem([""])
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        item.setForeground(NAME, self.palette().color(QPalette.ColorRole.PlaceholderText))
        item.setData(NAME, SERVICE, -1)
        return item

    def _row(self, service: Service) -> None:
        item = QTreeWidgetItem(
            [service.display, state_text(service.state), start_text(service.start), service.name]
        )
        item.setData(NAME, SERVICE, self._services.index(service))
        pinned = self._pinned(service)
        item.setData(NAME, PINNED, pinned)
        mark = "\n" + _("Pinned to your quick commands") if pinned else ""
        item.setToolTip(NAME, service.display + mark)
        dot = DOTS.get(service.state)
        if dot:
            item.setIcon(STATE, dot_icon(themes.status_color(dot)))
        if service.start is StartType.DISABLED:
            muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
            for column in range(4):
                item.setForeground(column, QColor(muted))
        self.table.addTopLevelItem(item)

    def _items(self) -> list[QTreeWidgetItem]:
        found = (self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount()))
        return [item for item in found if item is not None]

    def _filter(self) -> None:
        needle = self.search.text().strip().casefold()
        shown = 0
        for item in self._items():
            index = item.data(NAME, SERVICE)
            if isinstance(index, int) and index >= 0:
                service = self._services[index]
                hidden = bool(needle) and not any(
                    needle in text.casefold() for text in (service.display, service.name)
                )
                item.setHidden(hidden)
                shown += not hidden
        none = self._items()[-1] if self._items() else None
        if none is not None and none.data(NAME, SERVICE) == -1:
            none.setText(NAME, _("No service matches “{text}”.").format(text=self.search.text()))
            none.setHidden(not needle or shown > 0)
        for item in self._items():
            if item.data(NAME, SERVICE) is None:
                item.setHidden(bool(needle))
        if self.read_at is not None and not self._busy and not self._reading:
            total = len(self._services)
            if shown == total:
                count = ngettext("{n} service", "{n} services", total).format(n=total)
            else:
                count = _("{shown} of {total} services").format(shown=shown, total=total)
            self.summary.setText(_("{count} on {host} · read at {when}").format(
                count=count, host=self.target.name,
                when=check_texts.clock_text(self.read_at)))  # fmt: skip
        self._update()

    def picked(self) -> Service | None:
        item = self.table.currentItem()
        index = item.data(NAME, SERVICE) if item is not None and item.isSelected() else None
        if isinstance(index, int) and 0 <= index < len(self._services):
            return self._services[index]
        return None

    def _update(self) -> None:
        picked = None if self._busy else self.picked()
        can_restart = (picked is not None and picked.state == "running"
                       and picked.start is not StartType.DISABLED)  # fmt: skip
        can_start = (picked is not None and picked.state == "stopped"
                     and picked.start is not StartType.DISABLED)  # fmt: skip
        self.restart_button.setEnabled(can_restart)
        self.start_button.setEnabled(can_start)
        self.read_button.setEnabled(not self._busy and not self._reading)
        why = _("Restart is for a running service, Start for a stopped one.")
        if picked is not None and picked.start is StartType.DISABLED:
            disabled = _("Disabled services can't be started here: CapyPanel doesn't change a "
                         "start type.")  # fmt: skip
            self.start_button.setToolTip(disabled)
            self.restart_button.setToolTip(_("Disabled services can't be restarted here: Windows "
                                             "wouldn't start them again."))  # fmt: skip
        else:
            self.start_button.setToolTip("" if can_start else why)
            self.restart_button.setToolTip("" if can_restart else why)
        pinned = picked is not None and self._pinned(picked)
        self.pin_button.setText(_("&Unpin") if pinned else _("&Pin…"))
        off = picked is not None and picked.start is StartType.DISABLED and not pinned
        self.pin_button.setEnabled(picked is not None and not off)
        self.pin_button.setToolTip(self.start_button.toolTip() if off else "")

    def _menu(self, where: QPoint) -> None:
        if self.picked() is None:
            return
        menu = QMenu(self)
        for button in (self.restart_button, self.start_button, self.pin_button):
            action = menu.addAction(button.text())
            action.setEnabled(button.isEnabled())
            action.triggered.connect(button.click)
        menu.exec(self.table.viewport().mapToGlobal(where))

    def _working(self, text: str) -> None:
        self._busy = text
        self.summary.setText(text)
        self._update()

    def _after(self, ran: bool) -> None:
        if not self._alive():
            return
        if ran:
            self.read()
        else:
            self._busy = ""
            self._filter()

    def _restart(self) -> None:
        service = self.picked()
        if service is None:
            return
        self._working(_("Restarting {service}…").format(service=service.display))
        self.runner.restart_service(self.target, self._report, service.name, service.display,
                                    then=self._after, parent=self)  # fmt: skip

    def _start(self) -> None:
        service = self.picked()
        if service is None:
            return
        self._working(_("Starting {service}…").format(service=service.display))
        self.runner.start_service(self.target, self._report, service.name, service.display,
                                  then=self._after, parent=self)  # fmt: skip

    def _pinned(self, service: Service) -> bool:
        return self._pinning is not None and self._pinning.pinned_service(service.name)

    def _pin(self) -> None:
        service, pinning = self.picked(), self._pinning
        if service is None or pinning is None:
            return
        if self._pinned(service):
            pinning.unpin_service(service.name)
        elif service.name.casefold() == services.SPOOLER.casefold():
            pinning.pin_service(service.name, service.display, "")
        else:
            box = PinDialog(self, service, pinning.quick_word_taken)
            if run_modal(box) != QDialog.DialogCode.Accepted:
                return
            pinning.pin_service(service.name, service.display, box.word.text().strip())
        self.show_rows(self._services)
