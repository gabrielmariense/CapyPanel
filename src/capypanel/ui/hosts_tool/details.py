from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import shiboken6
from PySide6.QtCore import QLocale, QPoint, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetrics, QPalette
from PySide6.QtWidgets import (
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from capypanel.core import i18n
from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts.history import Line
from capypanel.core.hosts.model import Host
from capypanel.core.hosts.several import ON_SEVERAL, OPEN_TOOLS
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.core.remote.access import Reason, RemoteError, code_text
from capypanel.core.remote.inventory import PowerShellBlocked
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui import help_links
from capypanel.ui.at_once import AT_ONCE
from capypanel.ui.hosts_tool import quick
from capypanel.ui.hosts_tool.history_part import MARK, HistoryLine
from capypanel.ui.hosts_tool.host_state import Facts, PendingPower, Woken
from capypanel.ui.hosts_tool.several_details import (
    HostsView,
    SeveralDetails,
    checked_line,
    counts_html,
    groups_line,
    logged_on_lines,
    pending_line,
)
from capypanel.ui.icons import dot_icon, tabler_icon
from capypanel.ui.list_workspace.details import GAP, MENU_GAP, MENU_ICON, DetailsPanel
from capypanel.ui.notes import Elided, escape
from capypanel.ui.rows import gap as row_gap
from capypanel.ui.themes import engine as themes

NOBODY_FOR = timedelta(minutes=10)
ICON = 18
PICKER_HEIGHT = 28
GB = 1024**3
SEVERAL = "several"
HISTORY_GAP = 6
MENU_ROOM = 2  # the chevron draws inside its icon's box, so a pixel a side is enough


@dataclass(frozen=True)
class HostDetails:
    host: Host
    group: str
    profile: str
    status: tuple[Status, datetime] | None = None
    users: tuple[Sequence[Session] | None, RemoteError | None, datetime] | None = None
    facts: Facts | None = None
    pending: PendingPower | None = None
    woken: Woken | None = None
    mac: str = ""
    history: Sequence[Line] = ()
    commands_as: tuple[str, bool, str] = ("", False, "")
    profile_user: str = ""
    quick: tuple[str, ...] = host_commands.QUICK
    hidden: frozenset[str] = frozenset()


class HostDetailsPanel(DetailsPanel):
    command_clicked = Signal(str)
    several_clicked = Signal(str)
    commands_requested = Signal()
    session_menu_requested = Signal(object, QPoint)
    read_facts = Signal()
    cancel_pending = Signal()
    history_requested = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        self.profile_menu = QMenu(self)
        self.account_menu = QMenu(self)
        self.users_menu = QMenu(self)
        self.power_menu = QMenu(self)
        self.commands_menu = QMenu(self)
        self.buttons: dict[str, QToolButton] = {}
        self.hosts_list: HostsView | None = None
        self.history_link: QLabel | None = None

    def show_host(
        self,
        details: HostDetails | SeveralDetails | None,
        selected: int,
        summary: str = "",
        needle: str = "",
    ) -> None:
        self.show_item(details, selected, summary, needle)

    def selected_text(self, selected: int) -> str:
        return ngettext("{n} host selected", "{n} hosts selected", selected).format(n=selected)

    def pick_hint(self) -> str:
        return _("Select a host to see its details.")

    def item_id(self, shown: object) -> str:
        if isinstance(shown, SeveralDetails):
            return SEVERAL
        return shown.host.id if isinstance(shown, HostDetails) else ""

    def build_page(self, layout: QVBoxLayout, shown: object, needle: str) -> None:
        old = self.hosts_list
        kept = old.verticalScrollBar().value() if old and shiboken6.isValid(old) else 0
        self.hosts_list = None
        self.history_link = None
        if isinstance(shown, SeveralDetails):
            self._several_page(layout, shown, kept)
            return
        assert isinstance(shown, HostDetails)
        self.heading(layout, shown.host.name, shown.status)
        layout.addSpacing(6)
        layout.addWidget(self._command_grid(shown))
        if shown.pending is not None and shown.pending.at > datetime.now(UTC):
            layout.addSpacing(8)
            layout.addWidget(self._pending_strip(shown.pending))
        elif shown.woken is not None:
            layout.addSpacing(8)
            layout.addWidget(self._woken_strip(shown.woken))

        host, hidden = shown.host, shown.hidden
        said = shown.status is not None and shown.status[0] is not Status.ONLINE
        if "connection" not in hidden:
            self._connection(layout, shown)
        if "users" not in hidden:
            self.users(layout, shown.users, said=said)
        if "history" not in hidden:
            self._history(layout, shown.history, shown.host.id)
        if "facts" not in hidden:
            self.facts(layout, shown.facts, said=said, mac=shown.mac)
        if "tags" not in hidden:
            self.section(layout, _("Tags"))
            layout.addWidget(self.chips(host.tags) if host.tags else self.muted("—"))
        if "notes" not in hidden:
            self.section(layout, _("Notes"))
            layout.addWidget(self.notes(host.notes, needle) if host.notes else self.muted("—"))
        self.hidden_line(layout, len(hidden))

    def _several_page(self, layout: QVBoxLayout, shown: SeveralDetails, kept: int) -> None:
        title = QLabel(self.selected_text(len(shown.rows)))
        title.setObjectName("severalTitle")
        title.setWordWrap(True)
        font = QFont(title.font())
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.25)
        title.setFont(font)
        layout.addWidget(title)
        if shown.groups:
            layout.addWidget(self.muted(groups_line(shown.groups)))
        age = self.muted(checked_line(shown.rows))
        age.setToolTip(_("From each host's last Refresh. A command's window reads them again "
                         "before anything runs."))  # fmt: skip
        layout.addWidget(age)
        layout.addSpacing(6)
        layout.addWidget(self._several_grid(shown))

        self.section(layout, _("Status"))
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        counts = QLabel(counts_html(shown.rows, muted))
        counts.setObjectName("severalCounts")
        counts.setTextFormat(Qt.TextFormat.RichText)
        counts.setWordWrap(True)
        layout.addWidget(counts)
        if pending := pending_line(shown.rows):
            line = QLabel(pending)
            line.setObjectName("severalPending")
            line.setWordWrap(True)
            line.setStyleSheet(f"color: {themes.status_color('attention')};")
            layout.addWidget(line)

        self.section(layout, _("Logged on"))
        for text in logged_on_lines(shown.rows):
            layout.addWidget(self.muted(text))

        self.section(layout, _("Hosts"))
        layout.addSpacing(4)
        self.hosts_list = hosts = HostsView(shown.rows)
        layout.addWidget(hosts, 1000)
        if kept:
            QTimer.singleShot(0, hosts, lambda: hosts.verticalScrollBar().setValue(kept))

    def _several_grid(self, shown: SeveralDetails) -> QWidget:
        widget = QWidget()
        column = QVBoxLayout(widget)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(GAP + 4)
        self.buttons = {}
        text = self.palette().color(QPalette.ColorRole.Text)
        amber = QColor(themes.status_color("attention"))
        fixed = quick.fixed_labels()
        width, n = self._button_width(), len(shown.rows)

        every = _("Re&fresh {n} hosts").format(n=n).replace("&", "")
        refresh = self.word_button("refresh", text, fixed["refresh"], every)
        refresh.clicked.connect(lambda: self.several_clicked.emit("refresh"))
        refresh.setEnabled(shown.reachable and not shown.refreshing)
        commands = self.word_button("bolt", text, fixed["commands"],
                                    _("Every command that runs on several hosts"),
                                    menu=self.commands_menu)  # fmt: skip
        users = self.word_button("user-x", amber, fixed["users"],
                                 _("Log off everyone on {n} hosts…").format(n=n).rstrip("…"),
                                 risky=True, menu=self.users_menu)  # fmt: skip
        power = self.word_button("power", amber, fixed["power"], _("Restart or shut down"),
                                 risky=True, menu=self.power_menu)  # fmt: skip
        for button in (commands, users, power):
            button.setEnabled(shown.reachable)
        self.buttons.update(refresh=refresh, commands=commands, users=users, power=power)
        column.addLayout(self.button_rows([refresh, commands, users, power], width))

        picked: list[QToolButton] = []
        for command_id in shown.quick:
            command = host_commands.command(command_id)
            name = quick.command_name(command).rstrip("…")
            color = amber if command.risky else text
            button = self.word_button(command.icon, color, quick.short_label(command_id), name,
                                      risky=command.risky)  # fmt: skip
            if command_id in ON_SEVERAL:
                button.setEnabled(shown.reachable)
                button.clicked.connect(lambda _c=False, c=command_id: self.several_clicked.emit(c))
                if command_id in OPEN_TOOLS:
                    each = _("Opens a window on each host, the first {n}.").format(n=AT_ONCE)
                    button.setToolTip(f"{name}\n{each}")
            else:
                button.setEnabled(False)
                one = _("One host at a time: select just one to use it.")
                button.setToolTip(f"{name}\n{one}")
            self.buttons[f"quick:{command_id}"] = button
            picked.append(button)
        if picked:
            column.addLayout(self.button_rows(picked, width))
        return widget

    def _connection(self, layout: QVBoxLayout, shown: HostDetails) -> None:
        self.section(layout, _("Connection"))
        host = shown.host
        self.profile_button = self._profile_picker(shown.profile, shown.profile_user)
        self.account_button = self._account_picker(*shown.commands_as)
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(row_gap(6))
        grid.setColumnStretch(1, 1)
        rows: tuple[tuple[str, QWidget], ...] = (
            (_("Address"), self.value("address", host.address) if host.address
             else self.muted("—")),
            (_("Group"), self.value("group", shown.group) if shown.group else self.muted("—")),
            (_("Connect with"), self.profile_button),
            (_("Commands run as"), self.account_button),
        )  # fmt: skip
        for row, (label, value) in enumerate(rows):
            name = QLabel(label)
            name.setObjectName("hint")
            grid.addWidget(name, row, 0, Qt.AlignmentFlag.AlignVCenter)
            grid.addWidget(value, row, 1, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(grid)

    def _command_grid(self, details: HostDetails) -> QWidget:
        widget = QWidget()
        column = QVBoxLayout(widget)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(GAP + 4)
        self.buttons = {}
        text = self.palette().color(QPalette.ColorRole.Text)
        amber = QColor(themes.status_color("attention"))
        reachable = bool(details.host.connect_address)
        fixed = quick.fixed_labels()
        width = self._button_width()

        refresh = self.word_button("refresh", text, fixed["refresh"],
                               _("Refresh host: status, logged-on users and PC facts"))  # fmt: skip
        refresh.clicked.connect(lambda: self.command_clicked.emit("all-checks"))
        commands = self.word_button("bolt", text, fixed["commands"],
                                _("Every command for this PC, in the Commands window"))  # fmt: skip
        commands.clicked.connect(self.commands_requested)
        people = _people(details)
        users = self.word_button("user-x", amber, fixed["users"],
                                 _("Log off or disconnect someone"), risky=True,
                                 menu=self.users_menu)  # fmt: skip
        users.setEnabled(reachable and bool(people))
        if reachable and not people:
            users.setToolTip(_("No one is signed in, or no one was checked: use Refresh"))
        power = self.word_button("power", amber, fixed["power"], _("Restart or shut down"),
                                 risky=True, menu=self.power_menu)  # fmt: skip
        for button in (refresh, commands, power):
            button.setEnabled(reachable)
        self.buttons.update(refresh=refresh, commands=commands, users=users, power=power)
        column.addLayout(self.button_rows([refresh, commands, users, power], width))

        who, nobody = _folder_user(details), _nobody(details)
        picked: list[QToolButton] = []
        for command_id in details.quick:
            command = host_commands.command(command_id)
            name = quick.command_name(command)
            enabled = reachable
            if command.needs_user and nobody:
                name = _("{command} (nobody signed in)").format(command=name.rstrip("…"))
                enabled = False
            elif command_id == "user-folder" and who:
                name = _("{command} ({user})").format(command=name, user=who)
            color = amber if command.risky else text
            button = self.word_button(command.icon, color, quick.short_label(command_id),
                                      name.rstrip("…"), risky=command.risky)  # fmt: skip
            button.setEnabled(enabled)
            button.clicked.connect(lambda _c=False, c=command_id: self.command_clicked.emit(c))
            self.buttons[f"quick:{command_id}"] = button
            picked.append(button)
        if picked:
            column.addLayout(self.button_rows(picked, width))
        return widget

    def _button_width(self) -> int:
        fixed = quick.fixed_labels()
        menus = ("commands", "users", "power")
        words = [word for key, word in fixed.items() if key not in menus]
        advance = self.fontMetrics().horizontalAdvance
        menu = max(advance(fixed[key]) for key in menus) + MENU_GAP + MENU_ICON + MENU_ROOM
        return max(self.grid_width([*words, *quick.words()]), menu)

    def minimum_width(self) -> int:
        return self.grid_minimum(self._button_width())

    def _pending_strip(self, pending: PendingPower) -> QFrame:
        strip = QFrame()
        strip.setObjectName("attentionStrip")
        grid = QGridLayout(strip)
        grid.setContentsMargins(10, 6, 6, 6)
        clock = QLabel()
        amber = QColor(themes.status_color("attention"))
        clock.setPixmap(tabler_icon("clock", amber, 16).pixmap(16, 16))
        when = check_texts.clock_text(pending.at)
        heading = _("Restarts at {when}") if pending.restart else _("Shuts down at {when}")
        heading = QLabel(f"<b>{escape(heading.format(when=when))}</b>")
        lines = [_("You asked at {when}.").format(when=check_texts.clock_text(pending.asked))]
        if pending.told:
            lines.append(_("{names} got your message.").format(names=", ".join(pending.told)))
        about = QLabel(" ".join(lines))
        about.setWordWrap(True)
        cancel = QPushButton(_("Cancel restart") if pending.restart else _("Cancel shutdown"))
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.cancel_pending)
        grid.addWidget(clock, 0, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(heading, 0, 1)
        grid.addWidget(about, 1, 1)
        grid.addWidget(cancel, 2, 1, Qt.AlignmentFlag.AlignRight)
        grid.setColumnStretch(1, 1)
        return strip

    def _woken_strip(self, woken: Woken) -> QFrame:
        strip = QFrame()
        strip.setObjectName("attentionStrip")
        grid = QGridLayout(strip)
        grid.setContentsMargins(10, 6, 6, 6)
        icon = QLabel()
        amber = QColor(themes.status_color("attention"))
        icon.setPixmap(tabler_icon("sunrise", amber, 16).pixmap(16, 16))
        heading = _("Wake sent {when}").format(when=check_texts.clock_text(woken.at))
        about = QLabel(_("Sent doesn't mean it's on: CapyPanel says when the PC answers."))
        about.setWordWrap(True)
        grid.addWidget(icon, 0, 0, Qt.AlignmentFlag.AlignTop)
        grid.addWidget(QLabel(f"<b>{escape(heading)}</b>"), 0, 1)
        grid.addWidget(about, 1, 1)
        grid.setColumnStretch(1, 1)
        return strip

    def _profile_picker(self, profile: str, user: str) -> "ValuePicker":
        tip = _("What Connect opens, and the login it uses. Refresh's logged-on users and the "
                "commands use the account under it.")  # fmt: skip
        if user:
            tip = f"{_('Signs in as {user}').format(user=user)}\n{tip}"
        picker = ValuePicker(profile or "—", ("key",) if user else (), tip)
        picker.clicked.connect(lambda: self._open_menu(self.profile_menu, picker))
        return picker

    def _account_picker(self, account: str, own: bool, tip: str) -> "ValuePicker":
        if own:
            tip = f"{_('Only this PC')}\n{tip}"
        picker = ValuePicker(account, ("pin",) if own else (), tip)
        picker.clicked.connect(lambda: self._open_menu(self.account_menu, picker))
        return picker

    def _open_menu(self, menu: QMenu, picker: QWidget) -> None:
        menu.aboutToShow.emit()
        menu.popup(picker.mapToGlobal(QPoint(0, picker.height())))

    def heading(
        self,
        layout: QVBoxLayout,
        host_name: str,
        checked: tuple[Status, datetime] | None,
        *,
        unchecked: str = "",
    ) -> None:
        row = QHBoxLayout()
        row.setSpacing(4)
        name = self.value("name", host_name)
        font = QFont(name.font())
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 1.25)
        name.setFont(font)
        status = checked[0] if checked else None
        color = themes.status_color(status if status is not None else "offline")
        line = QFontMetrics(font).height()
        size = round(line * 0.5)
        dot = QLabel()
        dot.setPixmap(dot_icon(color, size).pixmap(size, size))
        dot.setFixedHeight(line + 4)
        dot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        row.addWidget(dot, 0, Qt.AlignmentFlag.AlignTop)
        row.addWidget(name, 1)
        layout.addLayout(row)
        if checked is None:
            line = unchecked or _("Not checked: use Refresh")
        else:
            found, when = checked
            line = _("{status} · checked {when}").format(
                status=check_texts.status_text(found), when=check_texts.clock_text(when)
            )
        layout.addWidget(self.muted(line))

    def users(
        self,
        layout: QVBoxLayout,
        users: tuple[Sequence[Session] | None, RemoteError | None, datetime] | None,
        *,
        said: bool = False,
    ) -> None:
        if users is None:
            self.section(layout, _("Logged on"))
            layout.addWidget(self.muted(_("Not checked")))
            return
        found, error, when = users
        sessions = found or ()
        clock = check_texts.clock_text(when)
        if error is not None or not sessions:
            self.section(layout, _("Logged on · {when}").format(when=clock))
            if error is not None:
                text = (
                    "—" if said and _unreached(error) else check_texts.users_text(sessions, error)
                )
                failed = self.muted(text)
                failed.setToolTip(check_texts.users_tip(error, when))
                layout.addWidget(failed)
            else:
                layout.addWidget(self.muted(_("No one logged on")))
            return
        heading = _("Logged on ({n}) · {when}").format(n=len(sessions), when=clock)
        self.section(layout, heading)
        for session in check_texts.by_state(sessions):
            layout.addWidget(self._session(session))

    def _history(self, layout: QVBoxLayout, lines: Sequence[Line], host_id: str) -> None:
        self.section(layout, _("History"))
        if not lines:
            layout.addWidget(self.muted("—"))
            return
        for index, line in enumerate(lines):
            if index:
                layout.addSpacing(HISTORY_GAP)
            layout.addWidget(HistoryLine(line))
        color = help_links.link_color(self.palette()).name()
        words = escape(pgettext("history", "Show all"))
        link = self.history_link = QLabel(f'<a href="all" style="color: {color};">{words}</a>')
        link.setTextFormat(Qt.TextFormat.RichText)
        link.setTextInteractionFlags(help_links.LINK_KEYS)
        link.setContentsMargins(MARK + HISTORY_GAP, 0, 0, 0)
        link.linkActivated.connect(lambda _href: self.history_requested.emit(host_id))
        layout.addSpacing(HISTORY_GAP)
        layout.addWidget(link)

    def _session(self, session: Session) -> QWidget:
        row = QWidget()
        row.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        row.customContextMenuRequested.connect(
            lambda pos, s=session, r=row: self.session_menu_requested.emit(s, r.mapToGlobal(pos))
        )
        grid = QGridLayout(row)
        grid.setContentsMargins(0, 2, 0, 2)
        grid.setVerticalSpacing(1)
        name = self.value("users", check_texts.user_name(session))
        name.setToolTip(
            check_texts.user_name(session, full=True)
            + "\n"
            + _("Click to copy, right-click for what you can do")
        )
        name.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        name.customContextMenuRequested.connect(
            lambda pos, s=session, n=name: self.session_menu_requested.emit(s, n.mapToGlobal(pos))
        )
        grid.addWidget(name, 0, 0)
        states = {"active": _("Active"), "disconnected": _("Disconnected"), "idle": _("Idle")}
        badge = QLabel(states.get(session.state, session.state))
        badge.setObjectName("stateBadge")
        badge.setProperty("active", session.state == "active")
        grid.addWidget(badge, 0, 1, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        kinds = {"console": _("Console"), "rdp": _("Remote Desktop")}
        parts = [kinds.get(session.kind, ""), session.client]
        if session.logon_time is not None:
            parts.append(_("since {when}").format(when=check_texts.clock_text(session.logon_time)))
        about = self.muted(" · ".join(p for p in parts if p))
        about.setContentsMargins(7, 0, 0, 0)
        grid.addWidget(about, 1, 0, 1, 2)
        grid.setColumnStretch(0, 1)
        return row

    def facts(
        self,
        layout: QVBoxLayout,
        facts: Facts | None,
        *,
        button: bool = True,
        said: bool = False,
        mac: str = "",
    ) -> None:
        other_mac = "" if facts is not None and facts.pc is not None and facts.pc.mac else mac
        if facts is None:
            self.section(layout, _("PC facts"))
            layout.addWidget(self.muted(_("Not read yet")))
        else:
            when = check_texts.clock_text(facts.read)
            heading = (
                _("PC facts · reading…") if facts.reading
                else _("PC facts · {when}").format(when=when)
            )  # fmt: skip
            self.section(layout, heading)
            quick_pending = facts.quick_reading and not facts.quick_kept
            pc_pending = facts.pc_reading and facts.pc is None
            quick_error = None if facts.quick_kept else facts.quick_error
            pc_error = None if facts.pc is not None else facts.pc_error
            rows: list[tuple[str, str, str | None, BaseException | None, bool]] = [
                ("restarted", _("Last restart"), restart_text(facts.restarted),
                 quick_error, quick_pending),
                ("space", _("Free on C:"), space_text(facts), quick_error, quick_pending),
                ("windows", _("Windows"), windows_text(facts), pc_error, pc_pending),
                ("model", _("Model"), model_text(facts), pc_error, pc_pending),
                ("serial", _("Serial"), facts.pc.serial if facts.pc else None, pc_error,
                 pc_pending),
                ("memory", _("Memory"), memory_text(facts), pc_error, pc_pending),
                ("bios", _("BIOS"), facts.pc.bios if facts.pc else None, pc_error, pc_pending),
            ]  # fmt: skip
            if not other_mac:
                rows.append(("mac", _("MAC address"), facts.pc.mac if facts.pc else None,
                             pc_error, pc_pending))  # fmt: skip
            failed = [
                e for e, kept in ((facts.quick_error, facts.quick_kept),
                                  (facts.pc_error, facts.pc is not None))
                if e is not None and kept and not (said and _unreached(e))
            ]  # fmt: skip
            told = list(dict.fromkeys(facts_error_text(e) for e in failed))
            for why in told:
                layout.addWidget(self._warning("facts_error", why))
            if told:
                shown = _("Showing what was read {when}.").format(when=when)
                layout.addWidget(self._indented(self.muted(shown)))
            unread = facts.pc.unread if facts.pc is not None else {}
            errors = [error or unread.get(key) for key, _l, _v, error, _p in rows]
            whys = {facts_error_text(e) for e in errors if e is not None}
            if all(e is not None for e in errors) and len(whys) == 1:
                first = next(e for e in errors if e is not None)
                if said and _unreached(first):
                    layout.addWidget(self.muted("—"))
                else:
                    layout.addWidget(self._warning("facts_error", whys.pop()))
                rows = []
            for key, label, value, error, pending in rows:
                error = error or unread.get(key)
                layout.addWidget(self.muted(label))
                if pending:
                    layout.addWidget(self._indented(self.muted(_("Reading…"))))
                elif error is not None and facts_error_text(error) not in told:
                    layout.addWidget(self._warning(f"{key}_error", facts_error_text(error)))
                elif value:
                    layout.addWidget(self.value(key, value))
                else:
                    layout.addWidget(self._indented(self.muted("—")))
        if other_mac:
            layout.addWidget(self.muted(_("MAC address")))
            layout.addWidget(self.value("mac", other_mac))
        if not button:
            return
        again = QPushButton(_("Read again") if facts is not None else _("Read"))
        again.setAutoDefault(False)
        again.setEnabled(facts is None or not facts.reading)
        again.clicked.connect(self.read_facts)
        line = QHBoxLayout()
        line.addWidget(again)
        line.addStretch(1)
        layout.addSpacing(4)
        layout.addLayout(line)

    @staticmethod
    def _indented(label: QLabel) -> QLabel:
        label.setContentsMargins(7, 2, 0, 2)
        return label

    def _warning(self, key: str, text: str) -> QLabel:
        label = self.value(key, text)
        label.setStyleSheet(f"QLabel#copyValue {{ color: {themes.status_color('attention')}; }}")
        return label


def _people(details: HostDetails) -> list[Session]:
    return list(details.users[0] or ()) if details.users is not None else []


def _nobody(details: HostDetails) -> bool:
    if details.users is None:
        return False
    sessions, error, when = details.users
    return error is None and not sessions and datetime.now(when.tzinfo) - when < NOBODY_FOR


def _folder_user(details: HostDetails) -> str:
    from capypanel.ui.hosts_tool.runner import folder_user

    who = folder_user(_people(details))
    return who.user if who is not None else ""


def restart_text(when: datetime | None) -> str | None:
    return check_texts.clock_text(when) if when is not None else None


def gigabytes(size: int) -> str:
    value = size / GB
    number = QLocale(i18n.language()).toString(value, "f", 1 if value < 100 else 0)
    return _("{n} GB").format(n=number)


def space_text(facts: Facts) -> str | None:
    space = facts.space
    if space is None:
        return None
    return _("{free} of {total}").format(free=gigabytes(space.free), total=gigabytes(space.total))


def windows_text(facts: Facts) -> str | None:
    pc = facts.pc
    if pc is None:
        return None
    name = f"{pc.windows} {pc.release}".strip()
    return f"{name} · {pc.build}" if pc.build else name


def model_text(facts: Facts) -> str | None:
    pc = facts.pc
    if pc is None:
        return None
    maker = pc.maker.strip()
    first = maker.split()[0] if maker else ""
    if first and not pc.model.casefold().startswith(first.casefold()):
        return f"{first} {pc.model}".strip()
    return pc.model or maker or None


def memory_text(facts: Facts) -> str | None:
    pc = facts.pc
    if pc is None or not pc.memory:
        return None
    return _("{n} GB").format(n=round(pc.memory / GB))


def _unreached(error: BaseException) -> bool:
    return isinstance(error, RemoteError) and error.reason is Reason.UNREACHABLE


def facts_error_text(error: BaseException) -> str:
    if isinstance(error, RemoteError):
        return {
            Reason.UNREACHABLE: _("Not reached: the PC didn't answer"),
            Reason.NOT_ADMIN: _("No access: needs an admin account on this PC"),
            Reason.REJECTED: _("No access: the PC didn't accept the account"),
            Reason.OTHER: _("Couldn't read: Windows error {code}").format(
                code=code_text(error.code)
            ),
        }[error.reason]
    if isinstance(error, TimeoutError):
        return _("Couldn't read: it took too long to answer")
    if isinstance(error, PowerShellBlocked):
        return _("Couldn't read: Windows didn't let PowerShell start on your PC (an antivirus "
                 "may block it)")  # fmt: skip
    return _("Couldn't read: {error}").format(error=error)


class ValuePicker(QPushButton):
    def __init__(self, text: str, marks: Sequence[str], tip: str) -> None:
        super().__init__()
        self.setObjectName("valuePicker")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip(tip)
        self.marks = tuple(marks)
        self.label = Elided(text)
        row = QHBoxLayout(self)
        row.setContentsMargins(8, 3, 6, 3)
        row.setSpacing(6)
        row.addWidget(self.label, 1)
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        text_color = self.palette().color(QPalette.ColorRole.Text)
        for icon, color in [*((m, muted) for m in self.marks), ("chevron-down", text_color)]:
            mark = QLabel()
            mark.setPixmap(tabler_icon(icon, color, 14).pixmap(14, 14))
            row.addWidget(mark)
        for child in self.findChildren(QLabel):
            child.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setMinimumHeight(PICKER_HEIGHT)

    def value_text(self) -> str:
        return self.label.full

    def sizeHint(self) -> QSize:
        hint = super().sizeHint()
        layout = self.layout()
        if layout is not None:
            hint = hint.expandedTo(layout.sizeHint())
        return QSize(hint.width(), max(hint.height(), PICKER_HEIGHT))
