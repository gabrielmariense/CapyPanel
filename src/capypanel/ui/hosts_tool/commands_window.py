from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from html import escape as _escape
from typing import TYPE_CHECKING, Any

import shiboken6
from PySide6.QtCore import QEvent, QObject, QPoint, Qt, QTimer, Signal
from PySide6.QtGui import (
    QCloseEvent,
    QColor,
    QGuiApplication,
    QKeyEvent,
    QPalette,
    QStandardItemModel,
    QTextDocumentFragment,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core import i18n
from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts.bulk import write_csv
from capypanel.core.hosts.commands import GROUP_NAMES, HostCommand
from capypanel.core.hosts.commands import Group as CommandGroup
from capypanel.core.hosts.model import MAX_ADDRESS
from capypanel.core.i18n import _
from capypanel.core.remote import drives, host_printers, services
from capypanel.core.remote.access import Account, RemoteError
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.core.tools.connect import Target
from capypanel.ui import checks as check_texts
from capypanel.ui import help_links, spacing
from capypanel.ui.connect import Request
from capypanel.ui.dialogs import kept_size, run_modal
from capypanel.ui.hosts_tool import command_windows as windows
from capypanel.ui.hosts_tool import drive_windows, quick
from capypanel.ui.hosts_tool.details import HostDetailsPanel
from capypanel.ui.hosts_tool.host_state import Facts
from capypanel.ui.hosts_tool.runner import (
    RETRY_REASONS,
    HostTarget,
    Outcome,
    failed_text,
    folder_user,
    reason_place,
)
from capypanel.ui.icons import dot_icon, tabler_icon
from capypanel.ui.themes import engine as themes

if TYPE_CHECKING:
    from capypanel.ui.hosts_tool.tool import HostsTool

SIZE = (1120, 620)
SIZE_KEY = "commands_size"
GROUPS_WIDTH = 150
GROUP_ROOM = 34  # px past a group's name: the rows' padding (10 + 10), the frame and air
ROW_SPACING = 2
RESULTS_WIDTH = 400
PROFILE_WIDTH = 160
ROW = 28
APART = 8
ICON = 16
LISTS = ("printers", "programs", "drives")
COMMAND_PLACES = {
    "all-checks": "hosts-checking-check-your-hosts",
    "status": "hosts-checking-check-your-hosts",
    "users": "hosts-checking-see-who-is-logged-on",
    "facts": "hosts-checking-read-a-pcs-facts",
    "programs": "commands-see-whats-installed-and-mapped",
    "drives": "commands-see-whats-installed-and-mapped",
    "c-share": "commands-open-a-pcs-folders-and-admin-tools",
    "user-folder": "commands-open-a-pcs-folders-and-admin-tools",
    "startup": "commands-open-a-pcs-folders-and-admin-tools",
    "path": "commands-open-a-pcs-folders-and-admin-tools",
    "computer-management": "commands-open-a-pcs-folders-and-admin-tools",
    "event-viewer": "commands-open-a-pcs-folders-and-admin-tools",
    "services": "commands-open-a-pcs-folders-and-admin-tools",
    "restart-service": "commands-restart-a-service",
    "message": "commands-message-log-off-or-disconnect-someone",
    "disconnect": "commands-message-log-off-or-disconnect-someone",
    "log-off": "commands-message-log-off-or-disconnect-someone",
    "printers": "commands-fix-a-pcs-printing",
    "spooler": "commands-fix-a-pcs-printing",
    "wake": "commands-wake-a-pc",
    "restart": "commands-restart-or-shut-down-a-pc",
    "shut-down": "commands-restart-or-shut-down-a-pc",
    "cancel-restart": "commands-restart-or-shut-down-a-pc",
    host_commands.NO_ACCOUNT_ASK: "hosts-checking-when-a-host-refuses-your-account",
}
TABLE_ROW = 30
MOST_TABLE = 330


def split_address(typed: str) -> Target:
    typed = typed.strip()
    name, colon, port = typed.rpartition(":")
    if colon and name and ":" not in name and port.isdigit() and 0 < int(port) < 65536:
        return Target(name, int(port))
    return Target(typed)


@dataclass(frozen=True)
class Shown:
    target: HostTarget
    command: HostCommand
    status: tuple[Status, datetime] | None
    users: tuple[Sequence[Session] | None, RemoteError | None, datetime] | None
    facts: Facts | None
    outcome: Outcome | None
    listed: "Listed | None" = None


@dataclass(frozen=True)
class Listed:
    reading: bool = True
    when: datetime | None = None
    rows: Sequence[Any] = field(default_factory=tuple)
    spooler: str = ""


def list_title(command_id: str) -> str:
    return {"printers": _("Printers"), "programs": _("Installed programs"),
            "drives": _("Mapped drives")}[command_id]  # fmt: skip


class Results(HostDetailsPanel):
    list_menu_requested = Signal(str, int, QPoint)  # command id, row (-1: none), where

    def item_id(self, shown: object) -> str:
        return shown.target.key if isinstance(shown, Shown) else ""

    def pick_hint(self) -> str:
        return _("Type a host name or address to run its commands.")

    def build_page(self, layout: QVBoxLayout, shown: object, needle: str) -> None:
        assert isinstance(shown, Shown)
        self.heading(layout, shown.target.name, shown.status,
                     unchecked=_("Not checked yet: run Status"))  # fmt: skip
        command = shown.command
        if command.id == "status":
            self.section(layout, _("Status"))
            text = (_("Run checks whether it answers.") if shown.status is None
                    else check_texts.status_tip(*shown.status))  # fmt: skip
            layout.addWidget(self.muted(text))
        elif command.id == "users":
            self.users(layout, shown.users)
        elif command.id == "facts":
            self.facts(layout, shown.facts, button=False)
        elif command.id == "all-checks":
            self.users(layout, shown.users)
            self.facts(layout, shown.facts, button=False)
        elif command.id in LISTS:
            self._listed(layout, shown)
        else:
            self.section(layout, quick.command_name(command).rstrip("…"))
            if shown.outcome is None:
                layout.addWidget(self.muted(quick.command_description(command)))
            self._outcome(layout, shown.outcome)

    def _listed(self, layout: QVBoxLayout, shown: Shown) -> None:
        listed, printers = shown.listed, shown.command.id == "printers"
        mapped = shown.command.id == "drives"
        title = list_title(shown.command.id)
        if listed is None or listed.reading or listed.when is None:
            self.section(layout, _("{title} · reading…").format(title=title) if listed
                         else title)  # fmt: skip
            if listed is None:
                layout.addWidget(self.muted(_(shown.command.description)))
            self._outcome(layout, shown.outcome)
            return
        when = check_texts.clock_text(listed.when)
        one_person = mapped and len({p.user for p in listed.rows}) == 1
        if one_person:
            self.section(layout, _("{title} · {person} · {when}").format(
                title=title, person=listed.rows[0].user, when=when))  # fmt: skip
        elif printers or mapped:
            self.section(layout, _("{title} · {when}").format(title=title, when=when))
        else:
            self.section(layout, _("{title} · {n} · {when}").format(
                title=title, n=len(listed.rows), when=when))  # fmt: skip
        table = QTreeWidget()
        table.setObjectName("grid")
        table.setRootIsDecorated(False)
        table.setUniformRowHeights(True)
        table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        if printers:
            table.setHeaderLabels([_("Printer"), _("Status"), _("Jobs")])
            for printer in listed.rows:
                row = QTreeWidgetItem([printer.name, windows.printer_status(printer),
                                       str(printer.jobs)])  # fmt: skip
                row.setIcon(1, dot_icon(themes.status_color(windows.printer_dot(printer))))
                table.addTopLevelItem(row)
        elif mapped:
            shown_rows = drive_windows.drive_rows(listed.rows)
            table.setHeaderLabels(drive_windows.drive_header())
            table.setTextElideMode(Qt.TextElideMode.ElideMiddle)
            for drive in shown_rows:
                texts = drive_windows.row_text(drive)
                row = QTreeWidgetItem(texts)
                for column, text in enumerate(texts):
                    row.setToolTip(column, text)
                table.addTopLevelItem(row)
            table.setColumnHidden(0, one_person)
        else:
            table.setHeaderLabels([_("Name"), _("Version")])
            for program in listed.rows:
                table.addTopLevelItem(QTreeWidgetItem([program.name, program.version]))
        header = table.header()
        header.setStretchLastSection(False)
        stretch = 2 if mapped else 0
        fit, fill = header.ResizeMode.ResizeToContents, header.ResizeMode.Stretch
        for column in range(table.columnCount()):
            header.setSectionResizeMode(column, fill if column == stretch else fit)
        count = table.topLevelItemCount()
        row_height = table.sizeHintForRow(0) if count else TABLE_ROW
        rows = max(count, 1) * max(row_height, 1)
        frame = 2 * table.frameWidth() + 4
        table.setFixedHeight(min(MOST_TABLE, header.sizeHint().height() + rows + frame))
        table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        command_id = shown.command.id

        def menu(pos: QPoint) -> None:
            item = table.itemAt(pos)
            index = table.indexOfTopLevelItem(item) if item is not None else -1
            if item is not None:
                table.setCurrentItem(item)
            self.list_menu_requested.emit(command_id, index, table.viewport().mapToGlobal(pos))

        table.customContextMenuRequested.connect(menu)
        layout.addWidget(table)
        if printers:
            states = {"running": _("running"), "stopped": _("stopped"),
                      "starting": _("starting"), "stopping": _("stopping")}  # fmt: skip
            spooler = states.get(listed.spooler, listed.spooler)
            line = (_("Print Spooler: {state}. Right-click a printer to clear its queue.")
                    .format(state=spooler) if spooler
                    else _("Right-click a printer to clear its queue."))  # fmt: skip
        elif mapped:
            line = _(drive_windows.SAVED_NOTE)
        else:
            line = _("Right-click to copy a row, copy or export the list, or open it in its own "
                     "window with a search.")  # fmt: skip
        layout.addWidget(self.muted(line))
        self._outcome(layout, shown.outcome)

    def _copy_all(self, text: str) -> None:
        QGuiApplication.clipboard().setText(text)
        self.copied.emit(_("the answer and its output"))

    def _outcome(self, layout: QVBoxLayout, outcome: Outcome | None) -> None:
        if outcome is None:
            return
        answer = QLabel(outcome.text)
        answer.setTextFormat(Qt.TextFormat.RichText)
        answer.setWordWrap(True)
        answer.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        if outcome.failed:
            answer.setObjectName("warningText")
        layout.addWidget(answer)
        place = reason_place(outcome.error) if outcome.error is not None else ""
        if place:
            link = help_links.anchor(place, answer.palette(), help_links.CARD)
            answer.setText(f"{outcome.text}&nbsp;&nbsp;{link}")
            answer.setOpenExternalLinks(False)
            answer.setTextInteractionFlags(
                Qt.TextInteractionFlag.TextSelectableByMouse | help_links.LINK_KEYS
            )
            answer.linkActivated.connect(lambda _href: help_links.open_place(place))
            answer.setToolTip(help_links.url(place))
        whole = QTextDocumentFragment.fromHtml(outcome.text).toPlainText()
        copy = QLabel(f'<a href="copy">{_escape(_("Copy all"))}</a>')
        copy.setTextFormat(Qt.TextFormat.RichText)
        copy.setToolTip(_("Copies the answer and everything the PC wrote"))
        copy.linkActivated.connect(lambda _href: self._copy_all(whole))
        layout.addWidget(copy)
        if outcome.retry is not None:
            link = QLabel(f'<a href="retry">{_("Try another account…")}</a>')
            link.setTextFormat(Qt.TextFormat.RichText)
            link.linkActivated.connect(lambda _href, r=outcome.retry: r())
            layout.addWidget(link)


class CommandRow(QFrame):
    def __init__(self, window: "CommandsWindow", command: HostCommand, shortcut: str = "") -> None:
        super().__init__()
        self.command = command
        self.setObjectName("commandRow")
        self.setProperty("risky", command.risky)
        self.setProperty("picked", False)
        self._window = window
        self.gap: QWidget | None = None
        icon = self._icon = QLabel()
        self.restyle()
        self.name = QLabel()
        self.name.setObjectName("commandName")
        self.name.setWordWrap(True)
        self.name.setProperty("risky", command.risky)
        self.keys = QLabel(shortcut)
        self.keys.setObjectName("hint")
        self.keys.setVisible(bool(shortcut))
        self.run = QPushButton(_("&Run"))
        self.run.setObjectName("risky" if command.risky else "")
        self.run.clicked.connect(lambda: window.run(command))
        self.about = QLabel(quick.command_description(command))
        self.about.setObjectName("hint")
        self.about.setWordWrap(True)
        grid = QGridLayout(self)
        grid.setContentsMargins(8, 3, 6, 3)
        grid.setHorizontalSpacing(spacing.CONTROLS)
        grid.addWidget(icon, 0, 0, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.name, 0, 1)
        grid.addWidget(self.keys, 0, 2, Qt.AlignmentFlag.AlignVCenter)
        grid.addWidget(self.run, 0, 3)
        grid.addWidget(self.about, 1, 1, 1, 3)
        grid.setColumnStretch(1, 1)
        self.setSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Minimum)
        self.set_name(quick.command_name(command))
        self.set_picked(False)

    def restyle(self) -> None:
        text = self.palette().color(QPalette.ColorRole.Text)
        color = QColor(themes.status_color("attention")) if self.command.risky else text
        self._icon.setPixmap(tabler_icon(self.command.icon, color, ICON).pixmap(ICON, ICON))

    def set_name(self, text: str) -> None:
        self.name.setText(text)

    def set_picked(self, picked: bool) -> None:
        self.setProperty("picked", picked)
        font = self.name.font()
        font.setBold(picked)
        self.name.setFont(font)
        self.run.setVisible(picked)
        self.run.setDefault(picked)
        self.about.setVisible(picked)
        self.setMinimumHeight(ROW)
        self.style().unpolish(self)
        self.style().polish(self)

    def mousePressEvent(self, event: object) -> None:
        self._window.pick(self)

    def mouseDoubleClickEvent(self, event: object) -> None:
        self._window.pick(self)  # a double-click doesn't run: risky ones mustn't run by accident


class CommandsWindow(QDialog):
    def __init__(
        self, tool: "HostsTool", target: HostTarget | None, profile: str, typed: str = ""
    ) -> None:
        # Not owned by the main window, so either can be in front; MainWindow.closeEvent closes it.
        super().__init__(None)
        self._tool = tool
        self._typed = target is None
        self._shown_key = target.key if target else ""
        self._outcomes: dict[tuple[str, str], Outcome] = {}
        self._lists: dict[tuple[str, str], Listed] = {}

        self.address = QComboBox()
        self.address.setEditable(True)
        self.address.setInsertPolicy(QComboBox.InsertPolicy.NoInsert)
        self.address.setMaxVisibleItems(15)
        self._choices = {t.key: t for t in tool.host_choices()}
        for choice in self._choices.values():
            same = choice.name.casefold() == choice.address.casefold()
            shown = choice.name if same else f"{choice.name} · {choice.address}"
            self.address.addItem(shown, choice.key)
        recent = tool.recent_addresses()
        if self._choices and recent:
            self._add_heading(_("Recent"))
        self.address.addItems(recent)
        self._put_target(target, typed)
        line = self.address.lineEdit()
        assert line is not None
        line.setMaxLength(MAX_ADDRESS)
        line.setPlaceholderText(_("Host name or IP address"))
        address_label = QLabel(_("&Host:"))
        address_label.setBuddy(self.address)
        self.profile = QComboBox()
        for profile_id, text in tool.connector.choices():
            self.profile.addItem(text, profile_id)
        self.profile.setCurrentIndex(max(self.profile.findData(profile), 0))
        profile_label = QLabel(_("&Profile:"))
        profile_label.setBuddy(self.profile)
        self.connect_button = QPushButton(_("&Connect"))
        self.connect_button.setObjectName("primary")
        self.connect_button.setAutoDefault(False)
        self.connect_button.clicked.connect(self._connect)
        profiles_name = _("Connection &profiles…").replace("&", "")
        self.profiles_button = QPushButton()
        self.profiles_button.setAutoDefault(False)
        self.profiles_button.setToolTip(profiles_name)
        self.profiles_button.setAccessibleName(profiles_name)
        self.profiles_button.clicked.connect(lambda: tool.open_settings("connections"))
        side = self.profile.sizeHint().height()
        self.profiles_button.setFixedSize(side, side)
        self.connect_button.setFixedHeight(side)  # the Windows themes pad the main button more
        top = QHBoxLayout()
        top.setSpacing(spacing.CONTROLS)
        top.addWidget(address_label)
        top.addWidget(self.address, 1)
        top.addSpacing(spacing.CONTROLS)
        top.addWidget(profile_label)
        self.profile.setMinimumWidth(PROFILE_WIDTH)
        top.addWidget(self.profile)
        top.addWidget(self.profiles_button)
        top.addWidget(self.connect_button)
        for before, after in ((self.address, self.profile), (self.profile, self.profiles_button),
                              (self.profiles_button, self.connect_button)):  # fmt: skip
            QWidget.setTabOrder(before, after)

        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search"))
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        self.groups = QListWidget()
        self.groups.setObjectName("pageList")
        self.groups.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.groups.itemClicked.connect(self._jump)
        self.groups.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        metrics = self.groups.fontMetrics()
        longest = max(
            metrics.horizontalAdvance(name)
            for group in CommandGroup
            for name in i18n.in_every_language(GROUP_NAMES[group])
        )
        groups_width = max(GROUPS_WIDTH, longest + GROUP_ROOM)
        for widget in (self.search, self.groups):
            widget.setFixedWidth(groups_width)
        left = QVBoxLayout()
        left.setSpacing(8)
        left.addWidget(self.search)
        left.addWidget(self.groups, 1)
        self._headings: dict[CommandGroup, QLabel] = {}
        self._gaps: dict[CommandGroup, QWidget] = {}
        self.rows: list[CommandRow] = []
        column = QWidget()
        rows = QVBoxLayout(column)
        rows.setContentsMargins(0, 0, 8, 0)
        rows.setSpacing(ROW_SPACING)
        shortcuts = tool.command_shortcuts()
        for group in CommandGroup:
            commands = host_commands.in_group(group)
            if not commands:
                continue
            heading = QLabel(_(GROUP_NAMES[group]).upper())
            heading.setObjectName("groupHeading")
            self._gaps[group] = _gap(6 - ROW_SPACING)
            rows.addWidget(self._gaps[group])
            rows.addWidget(heading)
            self._headings[group] = heading
            item = QListWidgetItem(_(GROUP_NAMES[group]))
            item.setData(Qt.ItemDataRole.UserRole, group)
            self.groups.addItem(item)
            for command in commands:
                row = CommandRow(self, command, shortcuts.get(command.id, ""))
                if command.apart:
                    row.gap = _gap(APART - ROW_SPACING)
                    rows.addWidget(row.gap)
                self.rows.append(row)
                rows.addWidget(row)
        rows.addStretch(1)
        self.list = QScrollArea()
        self.list.setWidget(column)
        self.list.setWidgetResizable(True)
        self.list.setFrameShape(QFrame.Shape.NoFrame)
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.verticalScrollBar().valueChanged.connect(self._follow_scroll)
        self.results = Results()
        self.results.setMinimumWidth(RESULTS_WIDTH)
        self.results.session_menu_requested.connect(self._session_menu)
        self.results.list_menu_requested.connect(self._list_menu)
        self.results.copied.connect(lambda text: tool.say(_("Copied: {text}").format(text=text)))

        hint = QLabel(_("↑ ↓ pick, Enter runs, typing searches. Commands that need more open a "
                        "small window; risky ones ask first."))  # fmt: skip
        hint.setObjectName("hint")
        self.add_button = QPushButton(_("A&dd to host list…"))
        self.add_button.setAutoDefault(False)
        self.add_button.setToolTip(_("Adds this PC to the open host list"))
        self.add_button.clicked.connect(self._add_to_list)
        close = QPushButton(_("Close"))
        close.setAutoDefault(False)
        close.clicked.connect(self.close)

        grid = QGridLayout(self)
        grid.setContentsMargins(spacing.WINDOW, spacing.PANEL, spacing.WINDOW, spacing.PANEL)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(spacing.CONTROLS)
        grid.addLayout(top, 0, 0, 1, 4)
        grid.addLayout(left, 1, 0, 2, 1)
        grid.addWidget(_divider(), 1, 1, 2, 1)
        grid.addWidget(self.list, 1, 2, 2, 1)
        grid.addWidget(_divider(), 1, 3, 2, 1)
        grid.addWidget(self.results, 0, 4, 3, 1)
        grid.addWidget(hint, 3, 0, 1, 5)
        self.help_button = help_links.HelpButton(self.help_place)
        bottom = QHBoxLayout()
        bottom.addWidget(self.help_button)
        bottom.addWidget(self.add_button)
        bottom.addStretch(1)
        bottom.addWidget(close)
        grid.addLayout(bottom, 4, 0, 1, 5)
        grid.setColumnMinimumWidth(0, groups_width)
        fixed = 2 * spacing.WINDOW + groups_width + 2 + 4 * grid.horizontalSpacing()
        grid.setColumnStretch(2, max(SIZE[0] - fixed - RESULTS_WIDTH, 1))
        grid.setColumnStretch(4, RESULTS_WIDTH)
        grid.setRowStretch(2, 1)
        self.resize(*kept_size(tool.prefs.get(SIZE_KEY), SIZE))

        self._picked: CommandRow | None = None
        tool.host_changed.connect(self._changed)
        tool.runner.facts_changed.connect(self._changed)
        themes.switches().switched.connect(self._restyle)
        self.address.editTextChanged.connect(self._address_typed)
        self.search.installEventFilter(self)
        self._filter()
        self._show_target()
        (self.address if self._typed else self.search).setFocus()

    def _put_target(self, target: HostTarget | None, typed: str = "") -> None:
        if target is None:
            self.address.setCurrentIndex(-1)
            self.address.setEditText(typed)
        elif (index := self.address.findData(target.key)) >= 0:
            self.address.setCurrentIndex(index)
        else:
            self.address.setCurrentIndex(-1)
            self.address.setEditText(target.name)

    def switch_to(self, target: HostTarget | None, profile: str, typed: str = "") -> None:
        self._typed = target is None
        self._put_target(target, typed)
        if target is not None and (index := self.profile.findData(profile)) >= 0:
            self.profile.setCurrentIndex(index)
        self._show_target()
        (self.address if self._typed else self.search).setFocus()

    def _add_heading(self, text: str) -> None:
        self.address.addItem(text.upper())
        model = self.address.model()
        assert isinstance(model, QStandardItemModel)
        item = model.item(self.address.count() - 1)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        font = item.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 0.85)
        item.setFont(font)
        item.setForeground(self.palette().color(QPalette.ColorRole.PlaceholderText))

    def target(self) -> HostTarget | None:
        typed = self.address.currentText().strip()
        if not typed:
            return None
        index = self.address.findText(typed, Qt.MatchFlag.MatchFixedString)
        picked = self._choices.get(self.address.itemData(index)) if index >= 0 else None
        if picked is not None:
            return picked
        found = self._tool.host_named(typed)
        if found is not None:
            return found
        address = split_address(typed).address
        return HostTarget("@" + address.casefold(), address, address)

    def _address_typed(self) -> None:
        target = self.target()
        key = target.key if target else ""
        if key != self._shown_key and target is not None and not target.key.startswith("@"):
            index = self.profile.findData(self._tool.profile_for(target))
            if index >= 0:
                self.profile.setCurrentIndex(index)
        self._shown_key = key
        self._show_target()

    def _show_target(self) -> None:
        target = self.target()
        typed = target.key.startswith("@") if target else self._typed
        title = _("Manual connection") if typed else _("Commands")
        self.setWindowTitle(f"{title} · {target.name}" if target else title)
        listed = target is not None and not target.key.startswith("@")
        for row in self.rows:
            row.run.setEnabled(listed if row.command.id == host_commands.NO_ACCOUNT_ASK
                               else target is not None)  # fmt: skip
        self.connect_button.setEnabled(self.profile.count() > 0)
        self._style_connect(waiting=target is None)
        self._update_add()
        self._update_names()
        self._show_results()

    def _update_add(self) -> None:
        target = self.target()
        why = self._tool.why_not_add(target.name, target.address) if target else ""
        self.add_button.setEnabled(target is not None and not why)
        self.add_button.setToolTip(why or _("Adds this PC to the open host list"))

    def _update_names(self) -> None:
        target = self.target()
        found = self._tool.users_found(target.key) if target else None
        who = folder_user(found[0] if found else None)
        for row in self.rows:
            if row.command.id == "user-folder":
                row.set_name(_("{user}'s folder").format(user=who.user) if who
                             else _(row.command.name))  # fmt: skip
            elif row.command.id == host_commands.NO_ACCOUNT_ASK:
                on = target is not None and not self._tool.asks_account(target.key)
                row.run.setText(_("Ask &again") if on else _("Do&n't ask"))

    def _changed(self, key: str) -> None:
        target = self.target()
        if target is not None and key == target.key:
            self._update_names()
            self._show_results()

    def pick(self, row: CommandRow) -> None:
        if self._picked is row:
            return
        if self._picked is not None:
            self._picked.set_picked(False)
        self._picked = row
        row.set_picked(True)
        QTimer.singleShot(0, self, lambda: self._scroll_to(row))
        self._show_results()

    def _scroll_to(self, row: CommandRow) -> None:
        self.list.ensureWidgetVisible(row, 0, 4)
        self.list.horizontalScrollBar().setValue(0)

    def help_place(self) -> str:
        command = self.picked()
        window = "commands-the-commands-window"
        return COMMAND_PLACES.get(command.id, window) if command else window

    def picked(self) -> HostCommand | None:
        return self._picked.command if self._picked is not None else None

    def run(self, command: HostCommand) -> None:
        target = self.target()
        if target is None:
            return
        if target.key.startswith("@"):
            self._tool.remember_address(self.address.currentText().strip())
        if command.id in LISTS:
            self._read_list(command.id, target)
        else:
            self._tool.runner.run(command.id, target, self._reporter(target), parent=self)
        self._show_results()

    def _read_list(self, command_id: str, target: HostTarget) -> None:
        key = (target.key, command_id)
        before = self._lists.get(key)
        self._lists[key] = Listed(True, before.when if before else None,
                                  before.rows if before else ())  # fmt: skip
        self._outcomes.pop(key, None)

        def work(account: Account | None) -> Listed:
            if command_id == "drives":
                people = drives.saved_drives(target.address, account)
                return Listed(False, datetime.now(UTC), people)
            if command_id == "programs":
                from capypanel.core.remote import inventory

                rows: Sequence[Any] = inventory.installed_programs(target.address, account)
                return Listed(False, datetime.now(UTC), rows)
            rows = host_printers.list_printers(target.address, account)
            try:
                spooler = services.service_state(target.address, services.SPOOLER, account)
            except RemoteError:
                spooler = ""
            return Listed(False, datetime.now(UTC), rows, spooler)

        def done(listed: Listed) -> None:
            if self._alive():
                self._lists[key] = listed
                self._show_results()

        def failed(error: BaseException) -> None:
            if not self._alive():
                return
            self._lists.pop(key, None)
            action = {
                "printers": _("read the printers"),
                "programs": _("read the installed programs"),
                "drives": _("read the mapped drives"),
            }[command_id]
            retry = None
            if isinstance(error, RemoteError) and error.reason in RETRY_REASONS:
                again = lambda: self._read_list(command_id, target)  # noqa: E731
                retry = lambda: self._tool.runner.another_account(target, error, again)  # noqa: E731
            self._outcomes[key] = Outcome(failed_text(action, target.name, error), error, retry)
            self._show_results()

        self._tool.runner.call(work, done, failed, target)

    def _list_menu(self, command_id: str, index: int, where: QPoint) -> None:
        target = self.target()
        listed = self._lists.get((target.key, command_id)) if target else None
        if target is None or listed is None:
            return
        menu = QMenu(self)
        if command_id == "drives":
            header = drive_windows.drive_header()
            rows = [drive_windows.row_text(r) for r in drive_windows.drive_rows(listed.rows)]
            copy = menu.addAction(_("&Copy row"))
            copy.setEnabled(0 <= index < len(rows))
            if 0 <= index < len(rows):
                text = "\t".join(rows[index])
                copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(text))
            menu.addAction(_("Copy &list"), lambda: QGuiApplication.clipboard().setText(
                write_csv(header, rows, "\t")))  # fmt: skip
            menu.exec(where)
            return
        row = listed.rows[index] if 0 <= index < len(listed.rows) else None
        if command_id == "printers":
            clear = menu.addAction(_("Clear &queue…"))
            clear.setEnabled(row is not None and row.jobs > 0)
            clear.triggered.connect(lambda: self._clear_queue(target, row))
            copy = menu.addAction(_("&Copy row"))
            copy.setEnabled(row is not None)
            if row is not None:
                text = "\t".join([row.name, windows.printer_status(row), str(row.jobs)])
                copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(text))
        else:
            header, rows = windows.program_header(), windows.program_rows(listed.rows)
            copy = menu.addAction(_("&Copy row"))
            copy.setEnabled(row is not None)
            copy.triggered.connect(lambda: QGuiApplication.clipboard().setText(
                "\t".join(rows[index])))  # fmt: skip
            menu.addSeparator()
            menu.addAction(_("Copy &list"), lambda: QGuiApplication.clipboard().setText(
                write_csv(header, rows, "\t")))  # fmt: skip
            menu.addAction(_("&Export CSV…"), lambda: windows.export_csv(
                self, target.name, header, rows, self._tool.csv_folder))  # fmt: skip
            menu.addSeparator()
            menu.addAction(_("&Open in its own window…"), lambda: run_modal(
                windows.ProgramsDialog(self, self._tool.runner, target, self._tool.csv_folder,
                                       listed.rows, listed.when)))  # fmt: skip
        menu.exec(where)

    def _clear_queue(self, target: HostTarget, printer: Any) -> None:
        if printer is None or not windows.ask_clear_queue(self, target.name, printer):
            return
        key = (target.key, "printers")

        def done(_value: object) -> None:
            if not self._alive():
                return
            self._tool.say(_("Cleared the queue of {printer} on {host}.").format(
                printer=printer.name, host=target.name))  # fmt: skip
            self._read_list("printers", target)

        def failed(error: BaseException) -> None:
            if not self._alive():
                return
            action = _("clear the queue of {printer}").format(printer=printer.name)
            self._outcomes[key] = Outcome(failed_text(action, target.name, error), error)
            self._show_results()

        self._tool.runner.call(
            lambda account: host_printers.clear_queue(target.address, printer.name, account),
            done,
            failed,
            target,
        )

    def _alive(self) -> bool:
        return shiboken6.isValid(self) and shiboken6.isValid(self.results)

    def _reporter(self, target: HostTarget) -> Callable[[str, Outcome], None]:
        def report(command_id: str, outcome: Outcome) -> None:
            if self._alive():
                self._outcomes[(target.key, command_id)] = outcome
                self._show_results()

        return report

    def _show_results(self) -> None:
        target, command = self.target(), self.picked()
        if target is None or command is None:
            self.results.show_item(None, 0)
            return
        tool = self._tool
        status = tool.status_found(target.key)
        self.results.show_item(
            Shown(
                target,
                command,
                status,
                tool.users_found(target.key),
                tool.facts_of(target.key),
                self._outcomes.get((target.key, command.id)),
                self._lists.get((target.key, command.id)),
            ),
            1,
        )

    def _style_connect(self, *, waiting: bool) -> None:
        button = self.connect_button
        if button.property("waiting") != waiting:
            button.setProperty("waiting", waiting)
            style = button.style()
            style.unpolish(button)
            style.polish(button)
        color = button.palette().color(QPalette.ColorRole.Link) if waiting else QColor("#ffffff")
        button.setIcon(tabler_icon("plug-connected", color))
        text = self.profiles_button.palette().color(QPalette.ColorRole.ButtonText)
        self.profiles_button.setIcon(tabler_icon("settings", text))

    def _restyle(self) -> None:
        for row in self.rows:
            row.restyle()
        self._style_connect(waiting=self.target() is None)
        self._show_results()

    def profiles_changed(self) -> None:
        shown = self.profile.currentData()
        self.profile.clear()
        for profile_id, text in self._tool.connector.choices():
            self.profile.addItem(text, profile_id)
        self.profile.setCurrentIndex(max(self.profile.findData(shown), 0))
        self.connect_button.setEnabled(self.profile.count() > 0)

    def _session_menu(self, session: Session, where: QPoint) -> None:
        target = self.target()
        if target is not None:
            self._tool.session_menu(session, where, target, self._reporter(target), parent=self)

    def _visible_rows(self) -> list[CommandRow]:
        return [r for r in self.rows if not r.isHidden()]

    def _move(self, step: int) -> None:
        shown = self._visible_rows()
        if not shown:
            return
        index = shown.index(self._picked) if self._picked in shown else -1
        self.pick(shown[max(0, min(len(shown) - 1, index + step))])

    def _filter(self) -> None:
        needle = self.search.text().strip().casefold()
        for row in self.rows:
            text = f"{row.name.text()} {row.about.text()}".casefold()
            row.setHidden(bool(needle) and needle not in text)
            if row.gap is not None:
                row.gap.setHidden(row.isHidden())
        first = True
        for index in range(self.groups.count()):
            item = self.groups.item(index)
            group = CommandGroup(item.data(Qt.ItemDataRole.UserRole))  # Qt hands back a str
            any_shown = any(not r.isHidden() for r in self.rows if r.command.group == group)
            self._headings[group].setHidden(not any_shown)
            self._gaps[group].setHidden(not any_shown or first)
            first = first and not any_shown
            item.setHidden(not any_shown)
        shown = self._visible_rows()
        if shown and self._picked not in shown:
            self.pick(shown[0])
            self.list.verticalScrollBar().setValue(0)

    def _jump(self, item: QListWidgetItem) -> None:
        heading = self._headings[item.data(Qt.ItemDataRole.UserRole)]
        bar = self.list.verticalScrollBar()
        bar.setValue(min(heading.y(), bar.maximum()))
        rows = [r for r in self._visible_rows() if r.command.group == item.data(
            Qt.ItemDataRole.UserRole)]  # fmt: skip
        if rows:
            self.pick(rows[0])

    def _follow_scroll(self, value: int) -> None:
        current = None
        for index in range(self.groups.count()):
            item = self.groups.item(index)
            if item.isHidden():
                continue
            heading = self._headings[item.data(Qt.ItemDataRole.UserRole)]
            if heading.y() <= value + ROW:
                current = item
        bar = self.list.verticalScrollBar()
        if value >= bar.maximum() and bar.maximum() > 0:
            shown = [self.groups.item(i) for i in range(self.groups.count())
                     if not self.groups.item(i).isHidden()]  # fmt: skip
            current = shown[-1] if shown else current
        if current is not None:
            self.groups.blockSignals(True)
            self.groups.setCurrentItem(current)
            self.groups.blockSignals(False)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if (
            watched is self.search
            and isinstance(event, QKeyEvent)
            and event.type() == QEvent.Type.KeyPress
            and event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down)
        ):
            self._move(-1 if event.key() == Qt.Key.Key_Up else 1)
            return True
        return super().eventFilter(watched, event)

    def closeEvent(self, event: QCloseEvent) -> None:
        self.search.removeEventFilter(self)
        super().closeEvent(event)

    def done(self, result: int) -> None:
        size = [self.width(), self.height()]
        if size != self._tool.prefs.get(SIZE_KEY, list(SIZE)):
            self._tool.keep_pref(SIZE_KEY, size)
        super().done(result)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Up, Qt.Key.Key_Down):
            self._move(-1 if event.key() == Qt.Key.Key_Up else 1)
            return
        text = event.text()
        if (
            text
            and text.isprintable()
            and not event.modifiers()
            & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier)
        ):
            self.search.setFocus()
            self.search.insert(text)
            return
        super().keyPressEvent(event)

    def _connect(self) -> None:
        target = self.target()
        if target is None:
            self.address.setFocus(Qt.FocusReason.OtherFocusReason)
            return
        if target.key.startswith("@"):
            typed = self.address.currentText().strip()
            self._tool.remember_address(typed)
            where = split_address(typed)
        else:
            where = Target(target.address)
        self._tool.connector.connect(
            [Request(target.name, where, self.profile.currentData() or "")], parent=self
        )

    def _add_to_list(self) -> None:
        target = self.target()
        if target is None:
            return
        host_id = self._tool.add_typed_host(target.address, self.profile.currentData() or "")
        if host_id is not None:
            self._update_add()


def _gap(height: int) -> QWidget:
    gap = QWidget()
    gap.setFixedHeight(height)
    return gap


def _divider() -> QFrame:
    line = QFrame()
    line.setObjectName("pagesDivider")
    line.setFixedWidth(1)
    return line
