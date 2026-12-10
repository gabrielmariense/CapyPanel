import html
import logging
import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import shiboken6
from PySide6.QtCore import QPoint, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QActionGroup, QColor, QGuiApplication, QKeySequence, QPalette
from PySide6.QtWidgets import (
    QDialog,
    QLabel,
    QMenu,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from capypanel.core import settings
from capypanel.core.hosts import accounts as account_links
from capypanel.core.hosts import card as host_card
from capypanel.core.hosts import commands as host_commands
from capypanel.core.hosts import facts_store, history
from capypanel.core.hosts.accounts import WINDOWS, Scope
from capypanel.core.hosts.bulk import listed_at
from capypanel.core.hosts.commands import GROUP_NAMES
from capypanel.core.hosts.commands import Group as CommandGroup
from capypanel.core.hosts.document import OpenList, starter_list
from capypanel.core.hosts.model import NO_GROUP, Group, Host, HostList, HostListRuleError
from capypanel.core.hosts.several import OPEN_TOOLS
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.core.remote import access, checks, services, wake
from capypanel.core.remote.access import Account, Reason, RemoteError
from capypanel.core.remote.checks import Checks, Found
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Answer, Status
from capypanel.core.tools.catalog import Catalogs
from capypanel.core.tools.connect import SessionCredentials, Target
from capypanel.core.tools.profile_store import ProfileStore
from capypanel.ui import checks as check_texts
from capypanel.ui import help_links
from capypanel.ui.at_once import AT_ONCE
from capypanel.ui.checks import AccountDialog, CheckRun
from capypanel.ui.connect import Connector, Request
from capypanel.ui.dialogs import run_modal
from capypanel.ui.export_hosts import ExportDialog
from capypanel.ui.groups import ROLE_ID
from capypanel.ui.guides import Guide, Step
from capypanel.ui.hosts import HostDialog, ProfilePicker, confirm, group_path, host_list_texts
from capypanel.ui.hosts_tool import quick
from capypanel.ui.hosts_tool.accounts import Accounts, used_for, windows_account
from capypanel.ui.hosts_tool.actions import create_actions, retranslate_actions
from capypanel.ui.hosts_tool.details import NOBODY_FOR, HostDetails, HostDetailsPanel
from capypanel.ui.hosts_tool.history_part import error_fields
from capypanel.ui.hosts_tool.host_state import Card, Facts, PendingPower, Woken
from capypanel.ui.hosts_tool.result_strip import ResultStrip
from capypanel.ui.hosts_tool.runner import (
    HostTarget,
    Outcome,
    Recorded,
    Report,
    Runner,
    folder_user,
)
from capypanel.ui.hosts_tool.settings import HostsSettings, SettingsPrefs
from capypanel.ui.hosts_tool.several import SeveralDialog
from capypanel.ui.hosts_tool.several_details import SeveralDetails, SeveralRow, status_counts
from capypanel.ui.hosts_tool.table import Cells, HostTable, fact_cells, fact_words, not_checked
from capypanel.ui.hosts_tool.toolbar import HostsToolBar
from capypanel.ui.icons import dot_icon, tabler_icon
from capypanel.ui.import_hosts import HostsImportDialog
from capypanel.ui.list_workspace.customize import Part
from capypanel.ui.list_workspace.panels import SAMPLE_ID, is_sample, offers_typed, sample_tag
from capypanel.ui.list_workspace.texts import EmptyTexts, ListTexts
from capypanel.ui.list_workspace.workspace import ListWorkspace
from capypanel.ui.main_window.tool import Shell
from capypanel.ui.menus import shortcut_text
from capypanel.ui.saved_credentials import KeptLogin
from capypanel.ui.shortcuts import KeyCommand, portable
from capypanel.ui.themes import engine as themes

log = logging.getLogger(__name__)
MANY_USER_CHECKS = 50
MANY_FACT_READS = 50
NAMED = 5
COMMAND_SHORTCUTS = {
    "c-share": "Ctrl+E",
    "path": "Ctrl+Shift+O",
    "user-folder": "Ctrl+Shift+U",
    "computer-management": "Ctrl+Shift+M",
}
RECENT_PATHS = 10
QUICK_KEY = "quick_commands"
PINS_KEY = "pinned_services"
HISTORY_DAYS_KEY = "history_days"
NOTES_KEY = "notes_seen"
NO_ASK_KEY = "no_account_ask"
FACTS_AFTER = 1_500  # ms
SEVERAL_EVERY = 1_000  # ms
WATCH_EVERY = 15_000  # ms
WATCH_FOR = timedelta(minutes=20)
WAKE_FOR = timedelta(minutes=5)
PROFILE_CLEANUP = "profiles"  # its id, not its module: Profile cleanup imports this one
SSH = "ssh"


@runtime_checkable
class OpensHosts(Protocol):
    def open_hosts(self, ids: Sequence[str], focus: bool) -> None: ...


class HostsTool(ListWorkspace):
    TOOL_ID = "hosts"
    ICON = "device-desktop"
    HELP_PLACE = "hosts/host-lists/"
    INHERITS_TOP_LEVEL = True  # 0.19 kept the Hosts settings at the top level
    checks_changed = Signal()
    host_changed = Signal(str)

    def __init__(self, shell: Shell):
        self.commands = create_actions(None)
        self.table: HostTable = HostTable()
        self.details: HostDetailsPanel = HostDetailsPanel()
        self.toolbar: HostsToolBar = HostsToolBar(self.commands)
        super().__init__(
            shell,
            commands=self.commands,
            toolbar=self.toolbar,
            table=self.table,
            details=self.details,
        )
        for action in vars(self.commands).values():
            action.setParent(self)
        credentials = SessionCredentials()
        self.connector = Connector(self, Catalogs.for_paths(shell.paths), credentials)
        self.connector.open_settings = lambda: self._shell.open_settings("connections")
        self.connector.first_time = self._first_time
        self.details.profile_menu.aboutToShow.connect(
            lambda: self._fill_details_profile_menu(self.details.profile_menu)
        )
        self.details.account_menu.aboutToShow.connect(
            lambda: self._fill_hosts_account_menu(self.details.account_menu, self.selected_items())
        )

        self._status_found: dict[str, tuple[Status, datetime, Answer | None]] = {}
        self._users_found: dict[
            str, tuple[tuple[Session, ...] | None, RemoteError | None, datetime]
        ] = {}
        self._run: CheckRun | None = None
        self.accounts = Accounts(self)
        self.accounts.changed.connect(self._accounts_changed)
        self._refused: list[str] = []
        self._reported: set[str] = set()
        self._targets: list[tuple[str, str]] = []

        self._facts: dict[str, Facts] = {}
        self._cards: dict[str, Card] = {}
        self._cleaned: dict[str, tuple[str, datetime]] = {}
        self._facts_unsaved: set[str] = set()
        self._facts_failed: list[str] = []
        self._facts_read = 0
        self._user_dir = shell.paths.user_dir
        self._account = shell.paths.account
        self._history: list[history.Line] = []
        self._pending: dict[str, PendingPower] = {}
        self._woken: dict[str, Woken] = {}
        self._probing: set[str] = set()
        self._back_online: str | None = None
        self.runner = Runner(self)
        self.runner.facts_changed.connect(self._facts_changed)
        self.result_strip = ResultStrip()
        column = self.items_pane.layout()
        assert isinstance(column, QVBoxLayout)
        column.insertWidget(1, self.result_strip)
        host_commands.set_pins(host_commands.pins_from(self.prefs.get(PINS_KEY)))
        self.host_actions = self._make_host_actions()
        self._commands_window: QDialog | None = None
        self._history_window: QDialog | None = None
        self._typed_host = ""
        self._connect_typed = QAction(self)
        self._connect_typed.triggered.connect(lambda: self.manual_connect_to(self._typed_host))
        self._facts_timer = QTimer(self)
        self._facts_timer.setSingleShot(True)
        self._facts_timer.setInterval(FACTS_AFTER)
        self._facts_timer.timeout.connect(self._read_shown_facts)
        self._several_timer = QTimer(self)
        self._several_timer.setSingleShot(True)
        self._several_timer.setInterval(SEVERAL_EVERY)
        self._several_timer.timeout.connect(self._show_several)
        self._watch = QTimer(self)
        self._watch.setInterval(WATCH_EVERY)
        self._watch.timeout.connect(self._watch_power)

        self._progress = QLabel()
        self._stop_button = QToolButton()
        self._stop_button.setText(_("Stop"))
        self._stop_button.clicked.connect(self.stop_checks)
        for widget in (self._progress, self._stop_button):
            widget.hide()
        self._fill_inventory()
        self._connect()
        self.restore_layout()
        self.settings_pages = HostsSettings(self)
        self._auto_timer = QTimer(self)
        self._auto_timer.timeout.connect(self._auto_status_check)
        self._apply_auto_status()
        self.open_first_list()

    def status_widgets(self) -> list[QWidget]:
        return [self._progress, self._stop_button]

    def _fill_inventory(self) -> None:
        a = self.commands
        inventory = self.toolbar.inventory_menu
        inventory.addActions([a.add_host, a.add_group, a.manage_groups])
        inventory.addAction(self.sort_groups_action)
        inventory.addSeparator()
        inventory.addAction(a.import_hosts)

    def _connect(self) -> None:
        a = self.commands
        a.add_host.triggered.connect(self.add_item)
        a.import_hosts.triggered.connect(self.import_hosts)
        a.export_hosts.triggered.connect(self.export_hosts)
        # Toolbar menus take keys only while open: these shortcuts live on the tool.
        self.addActions([a.copy_address, a.refresh_shown, a.add_host, a.manual_connect])
        self.addAction(a.show_history)
        a.show_history.triggered.connect(lambda: self.open_history())
        a.refresh_shown.triggered.connect(
            lambda: self.check_hosts(self.visible_items(), status=True, users=True)
        )
        a.read_facts_shown.triggered.connect(lambda: self.read_many_facts(self.visible_items()))
        a.show_domains.toggled.connect(self._show_domains)
        self.toolbar.connect_menu.aboutToShow.connect(self._fill_connect_menu)
        a.connect_host.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
        self.table.addAction(a.connect_host)
        a.connect_host.triggered.connect(self.connect_selected)
        a.manual_connect.triggered.connect(self.manual_connect)
        a.copy_address.triggered.connect(lambda: self._copy(lambda h: h.target))
        a.connection_profiles.triggered.connect(lambda: self._shell.open_settings("connections"))
        a.saved_credentials.triggered.connect(lambda: self._shell.open_saved_credentials())
        self.toolbar.commands_button.clicked.connect(
            lambda: self.open_commands(self.selected_target())
        )
        self.toolbar.commands_menu.aboutToShow.connect(
            lambda: self._fill_commands_menu(self.toolbar.commands_menu, window=True)
        )
        details = self.details
        details.command_clicked.connect(self.run_on_selected)
        details.session_menu_requested.connect(self._session_menu)
        details.read_facts.connect(self._read_facts_again)
        details.cancel_pending.connect(lambda: self.run_on_selected("cancel-restart"))
        details.users_menu.aboutToShow.connect(self._fill_users_menu)
        details.power_menu.aboutToShow.connect(self._fill_power_menu)
        details.commands_requested.connect(lambda: self.open_commands(self.selected_target()))
        details.several_clicked.connect(self.run_on_several)
        details.commands_menu.aboutToShow.connect(self._fill_several_commands_menu)

    def restore_layout(self) -> None:
        super().restore_layout()
        check_texts.show_domains(self.commands.show_domains.isChecked())

    def view_choices(self) -> dict[str, QAction]:
        return {**super().view_choices(), "domains": self.commands.show_domains}

    def view_actions(self) -> list[list[QAction]]:
        panes, table = super().view_actions()
        return [panes, [*table, self.commands.show_domains], [self.commands.show_history]]

    def key_commands(self) -> list[KeyCommand]:
        """Never one that disturbs the PC's user (Restart, Shut down, Restart Print Spooler)."""
        own = [
            KeyCommand(
                f"command.{command_id}",
                action,
                self.TOOL_ID,
                portable(action.shortcut()),
                name=lambda c=command: _(c.name),
            )
            for command_id, action in self.host_actions.items()
            if (command := host_commands.command(command_id)).group is not host_commands.Group.POWER
            and not command.risky
        ]
        return [*super().key_commands(), *own]

    def _first_time(self, note: str) -> bool:
        kept = self.prefs.get(NOTES_KEY)
        seen = [n for n in kept if isinstance(n, str)] if isinstance(kept, list) else []
        if note in seen:
            return False
        self.prefs[NOTES_KEY] = [*seen, note]
        self._shell.save_prefs()
        return True

    def save_state(self) -> None:
        super().save_state()
        self._save_facts()
        if self._run is not None:
            self._run.stop()

    @classmethod
    def prepare(cls, paths: settings.Paths) -> None:
        try:
            store = ProfileStore(paths.profiles_dir)
            store.place_starters()
            store.empty_saved_passwords()
        except OSError:
            log.exception("Couldn't place the connection profiles in %s", paths.profiles_dir)

    def tool_name(self) -> str:
        return _("Hosts")

    def menu_name(self) -> str:
        return _("&Hosts")

    def list_texts(self) -> ListTexts:
        return host_list_texts()

    def items_text(self, n: int) -> str:
        return ngettext("{n} host", "{n} hosts", n).format(n=n)

    def remove_items_text(self, items: Sequence[Host]) -> tuple[str, str]:
        if len(items) == 1:
            text = _("Remove “{name}” from the list?").format(name=items[0].name)
        else:
            text = ngettext(
                "Remove {n} host from the list?", "Remove {n} hosts from the list?", len(items)
            ).format(n=len(items))
        return _("Remove hosts"), text

    def search_fields(self) -> tuple[list[str], str]:
        table = self.table
        fields = [_("name")]
        fields += [_("address")] if not table.isColumnHidden(table.ADDRESS) else []
        fields += [_("status")] if not table.isColumnHidden(table.STATUS) else []
        fields += [_("user")] if not table.isColumnHidden(table.USER) else []
        if any(not table.isColumnHidden(c) for c in table.FACT_COLUMNS):
            fields.append(pgettext("search", "PC facts"))
        fields += [_("tags")] if not table.isColumnHidden(table.TAGS) else []
        fields.append(_("notes"))
        return fields, _("Searches every host in the list (Ctrl+F)")

    def selected_text(self, n: int) -> str:
        return ngettext("{n} selected", "{n} selected", n).format(n=n)

    def found_text(self, n: int) -> str:
        return ngettext("{n} found", "{n} found", n).format(n=n)

    def counted_text(self, name: str, n: int) -> str:
        return ngettext("{name} ({n} host)", "{name} ({n} hosts)", n).format(name=name, n=n)

    def selected_source_texts(self) -> tuple[str, str]:
        return _("Selected hosts"), _("the selected hosts")

    def lists_page(self) -> str:
        return "hosts"

    def only_tags_text(self, shown: int, total: int) -> str:
        return _("Only hosts with all of: {tags} · {shown} of {total} shown").format(
            tags="{tags}", shown=shown, total=total
        )

    def no_match_text(self) -> str:
        return _("No hosts in this group have all the picked tags.")

    def empty_texts(self) -> EmptyTexts:
        return EmptyTexts(
            _("This list has no hosts yet.\nAdd one, or import several at once."),
            _("This list has no hosts."),
            _("This group has no hosts yet."),
            _("Every host is in a group."),
            _("No host matches “{text}”."),
        )

    def import_action(self) -> QAction | None:
        return self.commands.import_hosts

    def typed_offer(self, typed: str, rows: Sequence[Host]) -> list[QAction]:
        if not offers_typed(typed, rows):
            return []
        self._typed_host = typed
        self._connect_typed.setText(_("Connect to {host}…").format(host=typed.replace("&", "&&")))
        return [self._connect_typed]

    def restyle(self) -> None:
        super().restyle()
        for host_id in self.table.shown_ids():
            self.table.show_cells(host_id, self._cells(host_id))
        self.result_strip.restyle()
        text = self.palette().color(QPalette.ColorRole.Text)
        self.commands.show_history.setIcon(tabler_icon("history", text))
        self._selection_changed()

    def guide(self) -> Guide:
        bar = self.toolbar

        def buttons() -> list[QWidget]:
            found = getattr(self.details, "buttons", {})
            return [b for b in found.values() if shiboken6.isValid(b)]

        def steps() -> list[Step]:
            buttons_step = [
                Step(_("Command buttons"),
                     _("One click runs a command on the picked host. The top row is always "
                       "there, and the rows below are your quick commands. Choose them with a "
                       "right-click on this panel, or in Settings › Hosts › General."),
                     buttons, lambda: self.details, join=True),
            ] if any(b.isVisibleTo(self) for b in buttons()) else []  # fmt: skip
            return [
                Step(_("Your lists"),
                     _("Pick a list here: the shared one everyone on this PC sees, your "
                       "personal one, or one you added. Click a group below it to see just that "
                       "group's hosts."), lambda: self.nav),
                Step(_("Tags"),
                     _("Tags mark hosts across groups. The sample PC has one, \"{tag}\". Pick a "
                       "tag here to see only the hosts that have it.").format(tag=sample_tag()),
                     lambda: self.nav.tags),
                Step(_("Add hosts"),
                     _("The Inventory menu adds hosts one at a time or imports many at once. A "
                       "right-click on the table can add one too."),
                     lambda: bar.inventory_button),
                Step(_("Details"),
                     _("The host you pick in the table shows here, with all its details. To see "
                       "everything you can do with a host, right-click it in the table."),
                     lambda: self.details, area=lambda: self.sample_row(self.window())),
                Step(_("Connect"),
                     _("Opens the remote screen of the host you picked. The tool it uses comes "
                       "from the host's connection profile, in Settings › Hosts › Connecting."),
                     lambda: bar.connect_button),
                Step(_("Refresh all"),
                     _("Checks every host shown: whether it's on, and who's logged on."),
                     lambda: bar.refresh_button),
                *buttons_step,
                Step(_("Commands"),
                     _("Opens every command for the picked host. A right-click on a host has "
                       "them too, under All commands. They run with your Windows account; if a "
                       "PC refuses it, CapyPanel asks for another, kept in Settings › Hosts › "
                       "Credentials."), lambda: bar.commands_button),
            ]  # fmt: skip

        return Guide("hosts", steps, docs="hosts/host-lists/", setup=self.show_sample,
                     cleanup=self.hide_sample)  # fmt: skip

    def sample_item(self, group: str) -> Host:
        """A documentation address (192.0.2.x): it never answers."""
        return Host(id=SAMPLE_ID, name=_("SAMPLE-PC"), group=group, address="192.0.2.10",
                    tags=(sample_tag(),), notes=_("Shown only while a guide is open."))  # fmt: skip

    def retranslate(self) -> None:
        retranslate_actions(self.commands)
        self._retranslate_host_actions()
        self.result_strip.retranslate()
        self.toolbar.retranslate()
        self._stop_button.setText(_("Stop"))
        super().retranslate()

    def add_item_action(self) -> QAction:
        return self.commands.add_host

    def add_item(self) -> None:
        self._add_host()

    def _add_host(
        self, address: str = "", profile: str = "", parent: QWidget | None = None
    ) -> str | None:
        doc = self._writable()
        if doc is None:
            return None
        base = doc.hosts if doc.hosts.groups or doc.hosts.hosts else starter_list()
        dialog = HostDialog(
            parent or self,
            base,
            default_group=self.nav.selected_group_id(),
            profiles=self._profile_picker(base),
        )
        if address:
            dialog.name.setText(address)
            dialog.address.setText(address)
            index = dialog.profile.findData(profile)
            if profile and index >= 0:
                dialog.profile.setCurrentIndex(index)
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return None
        values = dialog.values()
        try:
            new, host = base.add_host(
                values.name,
                values.group,
                address=values.address,
                tags=values.tags,
                notes=values.notes,
                profile=values.profile,
            )
        except HostListRuleError as e:
            self._error(str(e), place="hosts-list-rule")
            return None
        if not self._commit(new):
            return None
        self.table.select_ids([host.id])
        return host.id

    def edit_item(self, item: Host) -> None:
        doc = self._writable()
        if doc is None:
            return
        dialog = HostDialog(self, doc.hosts, item, profiles=self._profile_picker(doc.hosts))
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return
        values = dialog.values()
        edited = replace(
            item,
            name=values.name,
            address=values.address,
            group=values.group,
            tags=values.tags,
            notes=values.notes,
            profile=values.profile,
        )
        try:
            new = doc.hosts.update_host(edited)
        except HostListRuleError as e:
            self._error(str(e), place="hosts-list-rule")
            return
        moved = edited.connect_address != item.connect_address
        if moved:
            self._status_found.pop(item.id, None)
            self._users_found.pop(item.id, None)
            self._facts.pop(item.id, None)
        if self._commit(new) and moved:
            self._forget_facts({item.id})

    def import_hosts(self) -> None:
        doc = self._writable()
        if doc is None:
            return
        dialog = HostsImportDialog(self, doc.hosts, self.nav.selected_group_id() or NO_GROUP)
        new = dialog.imported_list() if run_modal(dialog) == QDialog.DialogCode.Accepted else None
        if new is not None and self._commit(new):
            added = dialog.added()
            note = ngettext("Added {n} host.", "Added {n} hosts.", added).format(n=added)
            self._shell.show_message(note, 10_000)

    def export_hosts(self) -> None:
        doc = self._doc
        if doc is None or not doc.hosts.hosts:
            return
        sources, current = self.report_sources(doc.hosts)

        def results(host_id: str) -> tuple[str, str]:
            cells = self._cells(host_id)
            return ("" if cells.unchecked else cells.status[0]), cells.user[0]

        def checked_at(host_id: str) -> tuple[datetime | None, datetime | None]:
            status, users = self._status_found.get(host_id), self._users_found.get(host_id)
            return (status[1] if status else None), (users[2] if users else None)

        def progress() -> tuple[int, int] | None:
            return (self._run.done, self._run.total) if self._run is not None else None

        dialog = ExportDialog(
            self,
            doc.hosts,
            sources,
            current,
            list_name=doc.path.stem,
            prefs=self.prefs,
            save_prefs=self._save_prefs,
            results=results,
            refresh=lambda hosts, status, users: self.check_hosts(
                hosts, status=status, users=users
            ),
            stop=self.stop_checks,
            progress=progress,
            checked_at=checked_at,
            mac_of=lambda host_id: (self.wake_card(host_id) or ("", ""))[0],
        )
        self.checks_changed.connect(dialog.checks_changed)
        try:
            run_modal(dialog)
        finally:
            self.checks_changed.disconnect(dialog.checks_changed)
        if dialog.outcome:
            self._shell.show_message(dialog.outcome, 10_000)

    def _copy(self, value: Callable[[Host], str]) -> None:
        hosts = self.selected_items()
        if hosts:
            QGuiApplication.clipboard().setText("\n".join(value(h) for h in hosts))

    def activate_selected(self) -> None:
        self.connect_selected()

    def connect_selected(self, profile: str | None = None) -> None:
        hosts = self.selected_items()
        if not hosts or self._doc is None:
            return
        missing = [h for h in hosts if not h.connect_address]
        if len(hosts) == 1 and missing:
            self._ask_for_address(missing[0])
            return
        host_list = self._doc.hosts
        requests = [
            Request(
                h.name,
                Target(h.connect_address),
                profile or host_list.profile_of(h, self._profile_exists)[0],
            )
            for h in hosts
            if h.connect_address
        ]
        started = self.connector.connect(requests) if requests else 0
        if started:
            self._shell.show_message(
                ngettext("Opened {n} remote screen.", "Opened {n} remote screens.", started).format(
                    n=started
                ),
                5000,
            )
        if missing:
            names = ", ".join(h.name for h in missing[:5]) + (" …" if len(missing) > 5 else "")
            self._error(
                ngettext(
                    "{n} host has no address and was skipped: {names}",
                    "{n} hosts have no address and were skipped: {names}",
                    len(missing),
                ).format(n=len(missing), names=names),
                place="connect-name-not-address",
            )

    def _ask_for_address(self, host: Host) -> None:
        box = QMessageBox(
            QMessageBox.Icon.Warning,
            _("No address"),
            _(
                "“{name}” has no address, and its name can't be used as one: a computer name "
                "has no spaces or symbols other than - and _."
            ).format(name=host.name),
            parent=self,
        )
        edit = box.addButton(_("&Edit host…"), QMessageBox.ButtonRole.AcceptRole)
        box.addButton(QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(edit)
        help_links.add_link(box, "connect-name-not-address")
        edit.setEnabled(self._writable() is not None)
        run_modal(box)
        if box.clickedButton() is edit:
            self.edit_item(host)

    def manual_connect(self) -> None:
        self.open_commands(None)

    def manual_connect_to(self, typed: str) -> None:
        self.open_commands(None, typed.strip())

    def open_commands(self, target: HostTarget | None, typed: str = "") -> None:
        from capypanel.ui.hosts_tool.commands_window import CommandsWindow

        open_one = self._commands_window
        if isinstance(open_one, CommandsWindow) and shiboken6.isValid(open_one):
            open_one.switch_to(target, self.profile_for(target), typed)
            open_one.show()
            open_one.raise_()
            open_one.activateWindow()
            return
        window = CommandsWindow(self, target, self.profile_for(target), typed)
        window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        window.destroyed.connect(lambda: setattr(self, "_commands_window", None))
        self._commands_window = window
        # Over the main window, where it opened from; it isn't owned by it, so Windows wouldn't.
        window.move(self.window().frameGeometry().center() - window.rect().center())
        window.show()

    def _fill_connect_menu(self) -> None:
        a = self.commands
        menu = self.toolbar.connect_menu
        menu.clear()
        menu.addAction(a.connect_host)
        menu.setDefaultAction(a.connect_host)
        for profile_id, name in self.connector.choices():
            item = menu.addAction(
                _("Connect with {profile}").format(profile=name.replace("&", "&&"))
            )
            item.setEnabled(bool(self.table.selected_ids()))
            item.triggered.connect(lambda _c=False, p=profile_id: self.connect_selected(p))
        menu.addSeparator()
        menu.addActions([a.manual_connect, a.connection_profiles, a.saved_credentials])

    def kept_logins(self) -> list[KeptLogin]:
        catalogs = self.connector.catalogs
        logins = []
        for profile_id, credential, saved in self.connector.credentials.kept():
            profile = catalogs.profiles.find(profile_id)
            entry = catalogs.tools.find(profile.tool) if profile else None
            logins.append(
                KeptLogin(
                    profile.name if profile else profile_id,
                    entry.item.name if entry else "—",
                    credential.user or _("(password only)"),
                    saved,
                    lambda p=profile_id: self._forget_kept(p),
                )
            )
        return [*logins, *self.accounts.kept_logins()]

    def _forget_kept(self, profile_id: str) -> None:
        try:
            self.connector.credentials.forget(profile_id)
        finally:
            self._update_state()

    def every_kept_login(self) -> list[KeptLogin]:
        return self._shell.kept_logins()

    def open_saved_credentials(self, parent: QWidget) -> None:
        self._shell.open_saved_credentials(parent)

    def _profile_picker(self, host_list: HostList) -> ProfilePicker:
        connector = self.connector
        return ProfilePicker(
            choices=connector.choices(),
            inherited=lambda group_id: connector.inherited_label(
                *host_list.group_profile(group_id or None, self._profile_exists)
            ),
            label=connector.label,
        )

    def _profile_exists(self, profile_id: str) -> bool:
        return self.connector.catalogs.profiles.find(profile_id) is not None

    def _add_profile_menu(
        self, menu: QMenu, current: set[str], follow_text: str, apply: Callable[[str], None]
    ) -> None:
        submenu = menu.addMenu(_("Connection &profile"))
        submenu.setEnabled(self._writable() is not None)
        self._fill_profile_menu(submenu, current, follow_text, apply)

    def _fill_profile_menu(
        self, submenu: QMenu, current: set[str], follow_text: str, apply: Callable[[str], None]
    ) -> None:
        exclusive = QActionGroup(submenu)
        choices = [("", follow_text), *self.connector.choices()]
        if len(current) == 1 and next(iter(current)) not in dict(choices):
            own = next(iter(current))
            choices.insert(1, (own, self.connector.label(own)))
        for profile_id, text in choices:
            item = submenu.addAction(text.replace("&", "&&"))
            item.setCheckable(True)
            item.setChecked(current == {profile_id})
            exclusive.addAction(item)
            item.triggered.connect(lambda _checked=False, p=profile_id: apply(p))
            if not profile_id:
                submenu.addSeparator()

    def set_group_profile(self, group_id: str, profile: str) -> None:
        doc = self._writable()
        if doc is not None and doc.hosts.group(group_id) is not None:
            self._commit(doc.hosts.set_group_profile(group_id, profile))
            self._selection_changed()

    def set_host_profile(self, host_id: str, profile: str) -> None:
        doc = self._writable()
        if doc is not None and doc.hosts.host(host_id) is not None:
            self._commit(doc.hosts.set_hosts_profile([host_id], profile))
            self._selection_changed()

    def _fill_details_profile_menu(self, menu: QMenu) -> None:
        menu.clear()
        doc = self._doc
        ids = self.table.selected_ids()
        host = doc.hosts.host(ids[0]) if doc is not None and len(ids) == 1 else None
        if doc is None or host is None:
            return
        follow = self.connector.inherited_label(
            *doc.hosts.group_profile(host.group or None, self._profile_exists)
        )
        self._fill_profile_menu(
            menu, {host.profile}, follow, lambda p: self.set_host_profile(host.id, p)
        )
        for action in menu.actions():
            action.setEnabled(self._writable() is not None)
        menu.addSeparator()
        menu.addAction(self.commands.connection_profiles)

    def _host_targets(self, hosts: Sequence[Host]) -> list[HostTarget]:
        return [HostTarget(h.id, h.name, h.connect_address) for h in hosts if h.connect_address]

    def _fill_account_menu(
        self,
        menu: QMenu,
        current: set[str | None],
        follow_text: str,
        apply: Callable[[str | None], None],
        another: Callable[[], None],
    ) -> None:
        menu.clear()
        exclusive = QActionGroup(menu)
        mine = _("Your Windows account ({user})").format(user=windows_account())
        choices: list[tuple[str | None, str]] = [(None, follow_text), (WINDOWS, mine)]
        choices += [(user, user) for user in account_links.users(self.accounts.links)]
        for user, text in choices:
            item = menu.addAction(text.replace("&", "&&"))
            item.setCheckable(True)
            item.setChecked(current == {user})
            exclusive.addAction(item)
            item.triggered.connect(lambda _checked=False, u=user: apply(u))
            if user is None:
                menu.addSeparator()
        menu.addSeparator()
        menu.addAction(_("&Another account…"), another)

    def _follow_text(self, targets: Sequence[HostTarget]) -> str:
        if len(targets) != 1:
            return _("Follow Accounts")
        own = self.accounts.own(targets[0])
        rest = [lk for lk in self.accounts.links if lk is not own]
        link = account_links.pick(rest, self.accounts.place(targets[0]))
        user = link.user if link is not None and link.user else _("your Windows account")
        return _("Follow Accounts: {user}").format(user=user)

    def _fill_hosts_account_menu(self, menu: QMenu, hosts: Sequence[Host]) -> None:
        targets = self._host_targets(hosts)
        menu.clear()
        if not targets:
            return
        current = {own.user if (own := self.accounts.own(t)) else None for t in targets}

        def another() -> None:
            account = self._ask_another(targets[0].name if len(targets) == 1 else "")
            if account is not None:
                self.accounts.set_pcs(targets, account.user)

        self._fill_account_menu(menu, current, self._follow_text(targets),
                                lambda u: self.accounts.set_pcs(targets, u), another)  # fmt: skip

    def _fill_group_account_menu(self, menu: QMenu, group: Group) -> None:
        row = self.accounts.group_row(group.id)

        def another() -> None:
            account = self._ask_another(group.name)
            if account is not None:
                self.accounts.set_group(group.id, account.user)

        current = {row.user if row else None}
        apply = lambda u: self.accounts.set_group(group.id, u)  # noqa: E731
        self._fill_account_menu(menu, current, _("Follow Accounts"), apply, another)

    def _ask_another(self, where: str) -> Account | None:
        text = (_("Use an account that is an administrator of {host}, such as a domain admin.")
                .format(host=where) if where else
                _("Use an account that is an administrator of these PCs, such as a domain "
                  "admin."))  # fmt: skip
        dialog = AccountDialog(self, text)
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return None
        account = dialog.account()
        self.accounts.keep(account, remember=dialog.remember.isChecked())
        return account

    def settings_group(self) -> HostsSettings:
        return self.settings_pages

    def profiles_changed(self) -> None:
        self._selection_changed()
        from capypanel.ui.hosts_tool.commands_window import CommandsWindow

        window = self._commands_window
        if isinstance(window, CommandsWindow) and shiboken6.isValid(window):
            window.profiles_changed()

    def apply_prefs(self, prefs: SettingsPrefs) -> None:
        self.apply_list_prefs(
            prefs.start_list, prefs.start_view, prefs.added_lists, prefs.hidden_lists
        )
        on, minutes = prefs.auto_status
        self.prefs["auto_status"] = {"on": on, "minutes": minutes}
        self.prefs[HISTORY_DAYS_KEY] = history.clamp_days(prefs.history_days)
        self._apply_auto_status()
        self._save_prefs()
        self._update_state()

    def list_switched(self) -> None:
        self._save_facts()
        self._status_found.clear()
        self._users_found.clear()
        self._facts.clear()
        self._cards.clear()
        self._cleaned.clear()
        self._history.clear()
        window = self._history_window
        if window is not None and shiboken6.isValid(window):
            window.close()

    def list_opened(self, doc: OpenList | None) -> None:
        where = self._facts_places()
        if doc is None or where is None:
            return
        self._history = history.read(self._history_places())
        addresses = {h.id: h.connect_address for h in doc.hosts.hosts}
        kept = facts_store.for_hosts(facts_store.load(where), addresses)
        for host_id, facts in kept.items():
            if facts.cleaned_at is not None:
                self._cleaned[host_id] = (facts.address, facts.cleaned_at)
            if facts.card_at is not None and facts.card:
                card = Card(facts.address, facts.card, facts.card_net, facts.card_at)
                self._cards[host_id] = card
            when = facts.pc_at or facts.quick_at
            if when is not None:
                self._facts[host_id] = Facts(
                    when, facts.address, False, False, facts.space, facts.restarted, None,
                    facts.pc, None, facts.quick_at, facts.pc_at,
                )  # fmt: skip

    def _commit(self, new: HostList) -> bool:
        doc = self._doc
        before = {h.id for h in doc.hosts.hosts} if doc is not None else set[str]()
        if not super()._commit(new):
            return False
        gone = before - {h.id for h in new.hosts}
        for host_id in gone:
            self._facts.pop(host_id, None)
            self._cards.pop(host_id, None)
            self._cleaned.pop(host_id, None)
        self._forget_facts(gone)
        return True

    def kept_names(self) -> dict[str, facts_store.KeptFacts]:
        where, doc = self._facts_places(), self._doc
        if where is None or doc is None:
            return {}
        addresses = {h.id: h.connect_address for h in doc.hosts.hosts}
        return facts_store.for_hosts(facts_store.load(where), addresses)

    def keep_names(self, names: dict[str, tuple[str, str]]) -> None:
        where = self._facts_places()
        names = {key: found for key, found in names.items() if not is_sample(key)}
        if where is not None and names:
            facts_store.keep_names(where, names, datetime.now(UTC))

    def keep_second_name(self, target: HostTarget, name: str) -> None:
        where = self._facts_places()
        if where is not None and not is_sample(target.key):
            facts_store.keep_second_name(where, target.key, target.address, name)

    def open_several(self, command_id: str, hosts: Sequence[Host]) -> None:
        doc = self._doc
        if doc is None:
            return
        picked = [h for h in hosts if not is_sample(h.id)]
        shown_ids = {h.id for h in self.visible_items()}
        shown = self.table.in_shown_order([h for h in picked if h.id in shown_ids])
        targets = self._host_targets(shown)
        if len(targets) < len(shown):
            n = len(shown) - len(targets)
            self._shell.show_message(ngettext("{n} host has no address and was skipped.",
                                              "{n} hosts have no address and were skipped.",
                                              n).format(n=n), 10_000)  # fmt: skip
        if not targets:
            return
        accounts = self._accounts_of([(t.key, t.address) for t in targets])
        if accounts is None:
            return
        groups = group_names(shown, doc.hosts)
        dialog = SeveralDialog(
            self, self, command_id, targets, accounts=accounts, kept=self.kept_names(),
            groups=groups, hidden=len(picked) - len(shown),
        )  # fmt: skip
        run_modal(dialog)

    def open_tools(self, command_id: str, hosts: Sequence[Host]) -> None:
        shown_ids = {h.id for h in self.visible_items()}
        shown = self.table.in_shown_order([h for h in hosts if h.id in shown_ids])
        targets = self._host_targets([h for h in shown if not is_sample(h.id)])
        note = ""
        if len(targets) > AT_ONCE:
            note = pgettext("hosts", "Only the first {n} open at once.").format(n=AT_ONCE)
        self.runner.open_tools(command_id, targets, self.show_outcome, note)

    def keep_saying(self, text: str) -> None:
        self._shell.show_message(text, 0)

    def _facts_places(self) -> facts_store.Places | None:
        doc = self._doc
        return facts_store.places(doc.path, self._user_dir) if doc is not None else None

    def _forget_facts(self, host_ids: set[str]) -> None:
        where = self._facts_places()
        if where is not None and host_ids:
            facts_store.forget(where, host_ids)

    def _store_facts(self, key: str) -> None:
        self._facts_unsaved.add(key)
        if self._run is None:
            self._save_facts()

    def _save_facts(self) -> None:
        keys, self._facts_unsaved = self._facts_unsaved, set()
        where, doc = self._facts_places(), self._doc
        if where is None or doc is None:
            return
        ours: dict[str, facts_store.KeptFacts] = {}
        for key in keys:
            host = doc.hosts.host(key)
            if host is None or is_sample(key):
                continue
            address = host.connect_address
            facts, card = self._facts.get(key), self._cards.get(key)
            kept = nothing = facts_store.KeptFacts(address)
            if facts is not None and facts.address == address and (facts.quick_at or facts.pc_at):
                kept = facts_store.KeptFacts(
                    address, facts.quick_at, facts.space, facts.restarted, facts.pc_at, facts.pc
                )
            if card is not None and card.address == address:
                kept = replace(kept, card_at=card.at, card=card.mac, card_net=card.net)
            if kept != nothing:
                ours[key] = kept
        facts_store.save(where, ours)

    def fill_table(self, items: Sequence[Host]) -> None:
        self.table.show_hosts(items, {h.id: self._cells(h.id) for h in items})

    def matches(self, item: Host, needle: str) -> bool:
        table = self.table
        if super().matches(item, needle):
            return True
        if not table.isColumnHidden(table.ADDRESS) and needle in item.address.casefold():
            return True
        shown = not table.isColumnHidden(table.STATUS)
        if shown and needle in self._status_cell(item.id)[0][0].casefold():
            return True
        if not table.isColumnHidden(table.TAGS) and any(needle in t.casefold() for t in item.tags):
            return True
        if not all(table.isColumnHidden(column) for column in table.FACT_COLUMNS):
            facts = fact_words(self.facts_of(item.id))
            for column, text in zip(table.FACT_COLUMNS, facts, strict=False):
                if needle in text.casefold() and not table.isColumnHidden(column):
                    return True
        if table.isColumnHidden(table.USER):
            return False
        sessions = (self._users_found.get(item.id) or ((), None, None))[0] or ()
        return any(needle in check_texts.user_name(s).casefold() for s in sessions)

    def _show_domains(self, shown: bool) -> None:
        check_texts.show_domains(shown)
        self._show_items()

    def show_details(self, items: Sequence[Host]) -> None:
        if len(items) == 1 and self._doc is not None:
            host_list, host = self._doc.hosts, items[0]
            status = self._status_found.get(host.id)
            details = HostDetails(
                host,
                group_path(host_list, host.group),
                self.connector.label(host_list.profile_of(host, self._profile_exists)[0]),
                status=(status[0], status[1]) if status else None,
                users=self._users_found.get(host.id),
                facts=self.facts_of(host.id),
                pending=self._pending.get(host.id),
                woken=self._woken.get(host.id),
                mac=(self.wake_card(host.id) or ("", ""))[0],
                profile_user=self._profile_user(
                    host_list.profile_of(host, self._profile_exists)[0]
                ),
                commands_as=self._commands_as(host),
                quick=self.quick_commands(),
                hidden=self.hidden_parts(),
            )
            self.details.show_host(details, 1, needle=self._needle())
            if host.connect_address and self._unread(host.id) and not is_sample(host.id):
                self._facts_timer.start()
        elif len(items) > 1 and self._doc is not None:
            self._facts_timer.stop()
            self._several_timer.stop()
            self.details.show_host(self._several_details(items), len(items))
        else:
            self.details.show_host(None, len(items), summary=self._summary())

    def _several_details(self, items: Sequence[Host]) -> SeveralDetails:
        assert self._doc is not None
        host_list, now = self._doc.hosts, datetime.now(UTC)
        rows: list[SeveralRow] = []
        ordered = self.table.in_shown_order(items)
        for host in ordered:
            status, pending = self._status_found.get(host.id), self._pending.get(host.id)
            rows.append(SeveralRow(
                host.id, host.name, (status[0], status[1]) if status else None,
                self._users_found.get(host.id),
                pending if pending is not None and pending.at > now else None,
            ))  # fmt: skip
        groups = group_names(ordered, host_list)
        return SeveralDetails(
            tuple(rows), tuple(groups), self.quick_commands(),
            reachable=any(h.connect_address for h in items), refreshing=self._run is not None,
        )  # fmt: skip

    def _show_several(self) -> None:
        if len(self.table.selected_ids()) > 1:
            self.show_details(self.selected_items())

    def _show_several_soon(self) -> None:
        if not self._several_timer.isActive():
            self._several_timer.start()

    def _profile_user(self, profile_id: str) -> str:
        try:
            kept = self.connector.credentials.get(profile_id or self._default_profile())
        except OSError:
            return ""
        return kept.user if kept is not None else ""

    def _default_profile(self) -> str:
        return self.connector.catalogs.profiles.default_id()

    def _commands_as(self, host: Host) -> tuple[str, bool, str]:
        used = _("Used for Refresh's logged-on users and the commands run on this PC, not for "
                 "Connect.")  # fmt: skip
        link = self.accounts.link_for(HostTarget(host.id, host.name, host.connect_address))
        if link is None:
            why = _("No row of Settings › Hosts › Credentials names this PC, so it's "
                    "the Windows account you're signed in with.")  # fmt: skip
            return windows_account(), False, f"{used}\n{why}"
        own = link.scope is Scope.PC
        where = _("Settings › Hosts › Credentials: {uses}").format(uses=used_for(link, self._doc))
        user = windows_account() if link.user == WINDOWS else link.user
        return user, own, f"{used}\n{where}"

    def _summary(self) -> str:
        items = (self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount()))
        shown = [item.data(0, ROLE_ID) for item in items if item is not None]
        if not shown:
            return ""
        states = [found[0] if (found := self._status_found.get(i)) else None for i in shown]
        lines = [ngettext("{n} host shown", "{n} hosts shown", len(shown)).format(n=len(shown))]
        lines += [text for _state, text in status_counts(states)]
        return "\n".join(lines)

    def update_tool_state(self, writable: bool, selected: int) -> None:
        doc = self._doc
        a = self.commands
        a.add_host.setEnabled(writable)
        a.import_hosts.setEnabled(writable)
        a.export_hosts.setEnabled(doc is not None and bool(doc.hosts.hosts))
        a.show_history.setEnabled(doc is not None)
        for action in (a.connect_host, a.copy_address):
            action.setEnabled(selected > 0)
        self._update_host_actions()
        shown = self.table.topLevelItemCount() > 0
        a.refresh_shown.setEnabled(shown and self._run is None)
        self.toolbar.refresh_button.setEnabled(shown and self._run is None)
        a.read_facts_shown.setEnabled(shown and self._run is None)
        self.toolbar.facts_button.setEnabled(shown and self._run is None)

    def status_extras(self, doc: OpenList) -> list[str]:
        if not self._status_found:
            return []
        found = (self._status_found.get(h.id) for h in doc.hosts.hosts)
        online = sum(1 for f in found if f is not None and f[0] is Status.ONLINE)
        return [ngettext("{n} online", "{n} online", online).format(n=online)]

    def copy_action(self, key: str) -> QAction | None:
        return self.commands.copy_address if key == "address" else None

    def fill_item_menu(self, menu: QMenu, items: Sequence[Host]) -> None:
        a = self.commands
        menu.addAction(a.connect_host)
        menu.setDefaultAction(a.connect_host)
        menu.addSeparator()
        if len(items) == 1:
            self._update_host_actions()
            target = self.selected_target()
            refresh = menu.addAction(_("Re&fresh host"))
            refresh.setEnabled(target is not None)
            refresh.triggered.connect(lambda: self.run_on_selected("all-checks"))
            first = self.quick_commands()[: host_commands.MENU_QUICK]
            if first:
                menu.addSeparator()
                menu.addActions([self.host_actions[command_id] for command_id in first])
            menu.addSeparator()
            every = menu.addAction(_("&All commands…"))
            every.setEnabled(target is not None)
            every.triggered.connect(lambda: self.open_commands(self.selected_target()))
            self._add_open_in(menu, items, PROFILE_CLEANUP, _("&Open in Profile cleanup"))
            self._add_open_in(menu, items, SSH, _("Open in SS&H"))
        else:
            refresh = menu.addAction(_("Re&fresh {n} hosts").format(n=len(items)))
            refresh.setEnabled(self._run is None)
            refresh.triggered.connect(
                lambda: self.check_hosts(self.selected_items(), status=True, users=True)
            )
            n = len(items)
            facts = menu.addAction(_("Re&ad PC facts of {n} hosts").format(n=n))
            facts.setEnabled(self._run is None)
            facts.triggered.connect(lambda: self.read_many_facts(self.selected_items()))
            menu.addSeparator()
            self._add_several_groups(menu, n)
            menu.addSeparator()
            many = _("&Open {n} hosts in Profile cleanup").format(n=n)
            self._add_open_in(menu, items, PROFILE_CLEANUP, many)
            self._add_open_in(menu, items, SSH, _("Open {n} hosts in SS&H").format(n=n))
            menu.addSeparator()
            account = menu.addMenu(_("Commands run a&s"))
            self._fill_hosts_account_menu(account, items)
            account.setEnabled(bool(account.actions()))
        menu.addSeparator()
        self.add_copy_menu(menu)
        menu.addSeparator()
        if len(items) == 1:
            menu.addAction(a.edit)
        self.add_move_menu(menu, items)
        menu.addAction(a.remove)

    def _add_several_groups(self, menu: QMenu, n: int) -> None:
        for group, lines in self._several_lines().items():
            self._add_several_lines(menu.addMenu(_(GROUP_NAMES[group])), lines, n)

    def _add_several_lines(self, menu: QMenu, lines: Sequence[tuple[str, str]], n: int) -> None:
        for command_id, text in lines:
            toggle = command_id == host_commands.NO_ACCOUNT_ASK
            if host_commands.command(command_id).apart and not toggle:
                menu.addSeparator()
            line = menu.addAction(text.format(n=n).replace("&", "&&"))
            if toggle:
                line.setCheckable(True)
                line.setChecked(not any(map(self.asks_account, self.table.selected_ids())))
            line.triggered.connect(lambda _c=False, c=command_id: self.run_on_several(c))

    def run_on_several(self, command_id: str) -> None:
        if command_id == host_commands.NO_ACCOUNT_ASK:
            ids = self.table.selected_ids()
            ask = not any(map(self.asks_account, ids))
            self.set_account_ask(ids, ask=ask)
            self.say(_account_ask_text(self._names_line(ids), ask=ask))
        elif command_id == "refresh":
            self.check_hosts(self.selected_items(), status=True, users=True)
        elif command_id == "wake":
            self.wake_hosts(self.selected_items())
        elif command_id in OPEN_TOOLS:
            self.open_tools(command_id, self.selected_items())
        else:
            self.open_several(command_id, self.selected_items())

    def _fill_several_commands_menu(self) -> None:
        menu = self.details.commands_menu
        menu.clear()
        self._add_several_groups(menu, len(self.table.selected_ids()))

    def _several_lines(self) -> dict[CommandGroup, tuple[tuple[str, str], ...]]:
        on_each = _("Restart {service} on {n} hosts…")
        pinned = tuple(
            (pin.id, on_each.replace("{service}", _braces(pin.display)))
            for pin in host_commands.pins()
        )
        return dict((
            (CommandGroup.CHECK, (
                (host_commands.NO_ACCOUNT_ASK, _("Don't ask for another account for {n} hosts")),
            )),
            (CommandGroup.FOLDERS, (
                ("c-share", _("Open C$ on {n} hosts")),
                ("startup", _("Open the Startup folder on {n} hosts")),
                ("path", _("Open a path on {n} hosts…")),
            )),
            (CommandGroup.ADMIN, (
                ("computer-management", _("Open Computer Management on {n} hosts")),
                ("event-viewer", _("Open Event Viewer on {n} hosts")),
                ("services", _("Open Services on {n} hosts")),
                *pinned,
            )),
            (CommandGroup.USERS, (
                ("message", _("Send a message to {n} hosts…")),
                ("log-off", _("Log off everyone on {n} hosts…")),
            )),
            (CommandGroup.PRINTERS, (
                ("spooler", _("Restart Print Spooler on {n} hosts…")),
            )),
            (CommandGroup.POWER, (
                ("wake", _("Wake {n} hosts")),
                ("restart", _("Restart {n} hosts…")),
                ("shut-down", _("Shut down {n} hosts…")),
                ("cancel-restart", _("Cancel the pending restart on {n} hosts")),
            )),
        ))  # fmt: skip

    def _add_open_in(self, menu: QMenu, items: Sequence[Host], tool_id: str, text: str) -> None:
        tool = self._shell.tool(tool_id)
        if not isinstance(tool, OpensHosts):
            return
        line = menu.addAction(text)
        line.setIcon(tabler_icon(tool.ICON, menu.palette().color(QPalette.ColorRole.Text)))
        ids = [host.id for host in items]
        line.triggered.connect(lambda: self.open_in(tool_id, ids))

    def open_in(self, tool_id: str, ids: Sequence[str]) -> None:
        tool = self._shell.tool(tool_id)
        if isinstance(tool, OpensHosts) and self._shell.show_tool(tool_id):
            tool.open_hosts(ids, True)

    def quick_commands(self) -> tuple[str, ...]:
        return host_commands.quick_from(self.prefs.get(QUICK_KEY))

    def set_quick_commands(self, picked: Sequence[str]) -> None:
        self.prefs[QUICK_KEY] = list(host_commands.quick_from(list(picked)))
        self._save_prefs()
        self._selection_changed()

    def pinned_service(self, name: str) -> bool:
        pin_id = _pin_id(name)
        if pin_id == "spooler":
            return pin_id in self.quick_commands()
        return host_commands.pin_of(pin_id) is not None

    def quick_word_taken(self, word: str) -> bool:
        wanted = word.strip().casefold()
        return any(word.casefold() == wanted for word in quick.words())

    def pin_service(self, name: str, display: str, word: str) -> None:
        if _pin_id(name) != "spooler":
            pin = host_commands.Pin(name, display, word)
            kept = [p for p in host_commands.pins() if p.id != pin.id]
            self._set_pins([*kept, pin])
        self.set_quick_commands([*self.quick_commands(), _pin_id(name)])

    def unpin_service(self, name: str) -> None:
        gone = _pin_id(name)
        self._set_pins([p for p in host_commands.pins() if p.id != gone])
        self.set_quick_commands([c for c in self.quick_commands() if c != gone])

    def _set_pins(self, pins: Sequence[host_commands.Pin]) -> None:
        host_commands.set_pins(pins)
        self.prefs[PINS_KEY] = host_commands.pins_data(pins)
        for command_id in [c for c in self.host_actions if c.startswith(host_commands.PINNED)]:
            self.removeAction(self.host_actions.pop(command_id))
        made = {pin.id: self._host_action(pin.id) for pin in pins}
        self.host_actions.update(made)
        self._retranslate_host_actions(made)

    def details_parts(self) -> list[Part]:
        return [
            Part("connection", _("Connection"), _("Address, profile, account")),
            Part("users", _("Logged-on users"), _("Who is signed in now")),
            Part("facts", _("PC facts"), _("Model, Windows, memory, disk")),
            Part("tags", _("Tags"), _("The host's tags")),
            Part("notes", _("Notes"), _("The host's notes")),
        ]

    def details_always(self) -> str:
        return _("Always shown: the host's name, its status and a pending restart's warning.")

    def command_shortcuts(self) -> dict[str, str]:
        return {
            command_id: shortcut_text(action)
            for command_id, action in self.host_actions.items()
            if not action.shortcut().isEmpty()
        }

    def customize_tabs(self) -> list[tuple[str, QWidget]]:
        from capypanel.ui.hosts_tool.quick_chooser import QuickChooser

        chooser = QuickChooser(self.quick_commands(), self.command_shortcuts())
        chooser.changed.connect(self.set_quick_commands)
        return [(_("Quick commands"), chooser)]

    def fill_group_menu(self, menu: QMenu, group: Group) -> None:
        assert self._doc is not None
        menu.addSeparator()
        follow = self.connector.inherited_label(
            *self._doc.hosts.group_profile(group.parent, self._profile_exists)
        )
        self._add_profile_menu(
            menu, {group.profile}, follow, lambda p: self.set_group_profile(group.id, p)
        )
        self._fill_group_account_menu(menu.addMenu(_("Commands run a&s")), group)
        hosts = list(self._doc.hosts.hosts_in(group.id))
        menu.addSeparator()
        refresh = menu.addAction(_("Re&fresh group"))
        refresh.setEnabled(bool(hosts) and self._run is None)
        refresh.triggered.connect(lambda: self.check_hosts(hosts, status=True, users=True))
        facts = menu.addAction(_("Re&ad PC facts of the group"))
        facts.setEnabled(bool(hosts) and self._run is None)
        facts.triggered.connect(lambda: self.read_many_facts(hosts))

    def read_many_facts(self, hosts: Sequence[Host]) -> None:
        if self._run is not None:
            return
        hosts = [h for h in hosts if not is_sample(h.id)]
        targets = [(h.id, h.connect_address) for h in hosts if h.connect_address]
        skipped = len(hosts) - len(targets)
        if skipped:
            note = ngettext(
                "{n} host has no address and was skipped.",
                "{n} hosts have no address and were skipped.",
                skipped,
            )
            self._shell.show_message(note.format(n=skipped), 10_000)
        if len(targets) > MANY_FACT_READS and not confirm(
            self,
            _("Read PC facts"),
            _("Read the PC facts of {n} hosts?").format(n=len(targets)),
            _("Read"),
        ):
            return
        accounts = self._accounts_of(targets) if targets else None
        if accounts is not None:
            wanted = Checks(True, False, self._ports(), facts=True, pc=True, card=True)
            self._start(targets, wanted, accounts)

    def check_hosts(
        self, hosts: Sequence[Host], *, status: bool, users: bool, facts: bool = True
    ) -> None:
        if self._run is not None or not (status or users):
            return
        hosts = [h for h in hosts if not is_sample(h.id)]  # a guide's sample: never read
        targets = self._refusing_last(
            [(h.id, h.connect_address) for h in hosts if h.connect_address]
        )
        skipped = len(hosts) - len(targets)
        if skipped:
            note = ngettext(
                "{n} host has no address and was skipped.",
                "{n} hosts have no address and were skipped.",
                skipped,
            )
            self._shell.show_message(note.format(n=skipped), 10_000)
        if (
            users
            and len(targets) > MANY_USER_CHECKS
            and not confirm(
                self,
                _("Refresh logged-on users"),
                _("Check who is logged on to {n} hosts?").format(n=len(targets)),
                _("Refresh"),
            )
        ):
            return
        accounts = self._accounts_of(targets) if users and targets else {}
        unasked: set[str] = set()
        if facts and not users:
            accounts, unasked = self._accounts_without_asking(targets)
        if targets and accounts is not None:
            seen = status or users
            wanted = Checks(seen, users, self._ports(), facts=facts, card=seen)
            self._start(targets, wanted, accounts, unasked)

    def _accounts_without_asking(
        self, targets: Sequence[tuple[str, str]]
    ) -> tuple[dict[str, Account | None], set[str]]:
        found: dict[str, Account | None] = {}
        unasked: set[str] = set()
        for key, address in targets:
            go, account = self.accounts.account_for(self._target(key, address), None)
            found[key] = account
            if not go:
                unasked.add(key)
        return found, unasked

    def _refusing_last(self, targets: list[tuple[str, str]]) -> list[tuple[str, str]]:
        """Hosts that refused last time go last: a typed password is proven first, so they
        can't stop the rest."""
        return sorted(targets, key=lambda target: self._refused_before(target[0]))

    def _refused_before(self, host_id: str) -> bool:
        found = self._users_found.get(host_id)
        error = found[1] if found is not None else None
        return error is not None and error.reason is Reason.REJECTED

    def working(self) -> bool:
        return self.checking()

    def checking(self) -> bool:
        return self._run is not None

    def check_progress(self) -> tuple[int, int] | None:
        return (self._run.done, self._run.total) if self._run is not None else None

    def auto_status(self) -> tuple[bool, int]:
        saved = self.prefs.get("auto_status")
        saved = saved if isinstance(saved, dict) else {}
        minutes = saved.get("minutes", 5)
        minutes = minutes if isinstance(minutes, int) and 1 <= minutes <= 120 else 5
        return saved.get("on") is True, minutes

    def _apply_auto_status(self) -> None:
        on, minutes = self.auto_status()
        if on:
            self._auto_timer.start(minutes * 60_000)
        else:
            self._auto_timer.stop()

    def _auto_status_check(self) -> None:
        hosts = self.visible_items()
        if self._run is None and hosts:
            self.check_hosts(hosts, status=True, users=False, facts=False)

    def _accounts_of(self, targets: Sequence[tuple[str, str]]) -> dict[str, Account | None] | None:
        found: dict[str, Account | None] = {}
        for key, address in targets:
            go, account = self.accounts.account_for(self._target(key, address), self)
            if not go:
                return None
            found[key] = account
        return found

    def _target(self, key: str, address: str) -> HostTarget:
        host = self._doc.hosts.host(key) if self._doc else None
        return HostTarget(key, host.name if host else address, address)

    def _start(
        self,
        targets: list[tuple[str, str]],
        wanted: Checks,
        accounts: dict[str, Account | None] | None = None,
        no_facts: Collection[str] = (),
    ) -> None:
        accounts = accounts or {}
        run = CheckRun(targets, wanted, accounts.get, no_facts)
        run.found.connect(self._found)
        run.finished.connect(self._run_finished)
        self._run, self._refused, self._reported = run, [], set()
        self._facts_failed, self._facts_read = [], 0
        self._targets = targets
        self._show_progress()
        self._stop_button.setEnabled(True)
        self._update_state()
        self._show_several()
        self.checks_changed.emit()
        log.info(
            "Refresh: %d hosts (status=%s, users=%s, typed accounts=%d)",
            len(targets), wanted.status, wanted.users, len({a for a in accounts.values() if a}),
        )  # fmt: skip
        run.start()

    def stop_checks(self) -> None:
        if self._run is not None:
            self._run.stop()
            self._stop_button.setEnabled(False)

    def _found(self, host_id: str, found: Found) -> None:
        run = self._run
        if run is None:
            return
        run.done += 1
        self._reported.add(host_id)
        if found.status is not None:
            self._status_found[host_id] = (found.status, found.when, found.answered)
        if run.wanted.users and (found.sessions is not None or found.users_error is not None):
            self._users_found[host_id] = (found.sessions, found.users_error, found.when)
            error = found.users_error
            if error is not None and (
                error.reason is Reason.REJECTED
                or (error.reason is Reason.NOT_ADMIN and self.asks_account(host_id))
            ):
                self._refused.append(host_id)
        if run.wanted.pc and checks.account_rejected(found):
            self._refused.append(host_id)
        self._keep_found_facts(host_id, found, run.wanted.pc)
        self._keep_card(host_id, found)
        self.table.show_cells(host_id, self._cells(host_id))
        self.host_changed.emit(host_id)
        selected = self.table.selected_ids()
        if selected in ([host_id], []):
            self._selection_changed()
        else:
            if len(selected) > 1:
                self._show_several_soon()
            self._update_state()
        self._show_progress()
        self.checks_changed.emit()

    def _keep_found_facts(self, host_id: str, found: Found, asked: bool = False) -> None:
        host = self._doc.hosts.host(host_id) if self._doc else None
        failed = asked and (found.facts_error is not None or found.pc_error is not None)
        if host is None or (found.space is None and found.pc is None and not failed):
            return
        if asked:
            if found.pc is not None:
                self._facts_read += 1
            else:
                self._facts_failed.append(host_id)
        old = self._facts.get(host_id)
        if old is not None and old.address == host.connect_address:
            if old.reading:
                return
            facts = old
        else:
            facts = Facts(found.when, host.connect_address, False, False)
        if found.space is not None:
            facts = replace(
                facts, space=found.space, restarted=found.restarted, quick_at=found.when,
                quick_error=None,
            )  # fmt: skip
        elif asked:
            facts = replace(facts, quick_error=found.facts_error)
        if found.pc is not None:
            facts = replace(facts, pc=found.pc, pc_at=found.when, pc_error=None)
        elif asked:
            facts = replace(facts, pc_error=found.pc_error)
        self._facts[host_id] = replace(facts, when=found.when)
        self._facts_unsaved.add(host_id)

    def _keep_card(self, host_id: str, found: Found) -> None:
        host = self._doc.hosts.host(host_id) if self._doc else None
        if host is None or found.card is None or is_sample(host_id):
            return
        self._cards[host_id] = Card(host.connect_address, *found.card, found.when)
        self._facts_unsaved.add(host_id)

    def keep_light_facts(self, target: HostTarget, found: tuple[Any, datetime]) -> None:
        self._keep_found_facts(target.key, Found(space=found[0], restarted=found[1]))
        if self._run is None:
            self._save_facts()

    def _show_progress(self) -> None:
        run = self._run
        if run is not None:
            words = (
                _("Reading PC facts: {done} of {total}…") if run.wanted.pc
                else _("Checking {done} of {total}…")
            )  # fmt: skip
            self._progress.setText(words.format(done=run.done, total=run.total))
        self._progress.setVisible(run is not None)
        self._stop_button.setVisible(run is not None)

    def _run_finished(self) -> None:
        run = self._run
        if run is None:
            return
        self._run = None
        self._save_facts()
        self._show_progress()
        self._update_state()
        self._show_several()
        self.checks_changed.emit()
        if run.wanted.pc:
            self._say_facts_read(run)
        elif run.stopped and run.done < run.total:
            left = run.total - run.done
            note = ngettext(
                "Stopped: {n} host wasn't checked.", "Stopped: {n} hosts weren't checked.", left
            )
            self._shell.show_message(note.format(n=left), 10_000)
        else:
            self._shell.show_message(
                ngettext("Checked {n} host.", "Checked {n} hosts.", run.done).format(n=run.done),
                5000,
            )
        if (run.wanted.users and (self._refused or run.halted)) or (run.wanted.pc and run.halted):
            self._ask_account(run)

    def _say_facts_read(self, run: CheckRun) -> None:
        read, failed = self._facts_read, self._facts_failed
        notes = [
            ngettext("PC facts read on {n} host.", "PC facts read on {n} hosts.", read).format(
                n=read
            )
        ]
        if failed:
            notes.append(
                ngettext(
                    "{n} host couldn't be read: {names}.",
                    "{n} hosts couldn't be read: {names}.",
                    len(failed),
                ).format(n=len(failed), names=self._names_line(failed))
            )
        left = run.total - run.done
        if run.stopped and left > 0:
            notes.append(
                ngettext(
                    "Stopped: {n} host wasn't read.", "Stopped: {n} hosts weren't read.", left
                ).format(n=left)
            )
        self._shell.show_message(" ".join(notes), 15_000 if len(notes) > 1 else 5000)

    def _ask_account(self, run: CheckRun) -> None:
        rejected = run.rejected[-1] if run.rejected else None
        account = rejected or next((a for a in map(run.account_of, self._refused) if a), None)
        first = self._name_of(self._refused[-1]) if self._refused else ""
        if rejected is not None:
            first = next((self._name_of(k) for k in reversed(self._refused)
                          if run.account_of(k) == rejected), first)  # fmt: skip
            text = _(
                "“{host}” rejected the account “{user}”, so CapyPanel stopped before trying it "
                "on other computers. Type the password again, or use another account."
            ).format(host=first, user=rejected.user)
        elif account is None:
            text = ngettext(
                "{n} computer didn't let your Windows account see who is logged on. Use another "
                "account, such as an administrator of those computers?",
                "{n} computers didn't let your Windows account see who is logged on. Use another "
                "account, such as an administrator of those computers?",
                len(self._refused),
            ).format(n=len(self._refused))
        else:
            text = ngettext(
                "{n} computer didn't let “{user}” see who is logged on. Use another account?",
                "{n} computers didn't let “{user}” see who is logged on. Use another account?",
                len(self._refused),
            ).format(n=len(self._refused), user=account.user)
        if self._refused:
            text = f"{text}\n\n{self._names_line(self._refused)}"
        again = [t for t in self._targets if t[0] not in self._reported]
        again += [t for t in self._targets if t[0] in self._refused]
        uses = self.accounts.uses_for([self._target(*t) for t in again or self._targets])
        saved = account is not None and self.accounts.saved(account.user)
        dialog = AccountDialog(self, text, account.user if account else "",
                               saved=saved, uses=uses)  # fmt: skip
        if run_modal(dialog) != QDialog.DialogCode.Accepted:
            return
        link = dialog.link()
        assert link is not None
        self.accounts.use(link, dialog.account(), remember=dialog.remember.isChecked())
        accounts = self._accounts_of(again) if again else None
        if accounts is not None:
            self._start(again, replace(run.wanted, account=None), accounts)

    def _names_line(self, host_ids: Sequence[str]) -> str:
        names = sorted({self._name_of(i) for i in host_ids}, key=str.casefold)
        shown = ", ".join(names[:NAMED])
        if len(names) <= NAMED:
            return shown
        more = len(names) - NAMED
        return ngettext("{names} and {n} more", "{names} and {n} more", more).format(
            names=shown, n=more
        )

    def _name_of(self, host_id: str) -> str:
        host = self._doc.hosts.host(host_id) if self._doc else None
        return host.name if host else host_id

    def _ports(self) -> tuple[int, ...]:
        return checks.tool_ports(e.item for e in self.connector.catalogs.tools.all())

    def _cells(self, host_id: str) -> Cells:
        status_cell, said = self._status_cell(host_id)
        users = self._users_found.get(host_id)
        user_cell: tuple[str, str, Any, bool] = not_checked().user
        if users is not None:
            found, error, when = users
            text, tip = check_texts.users_text(found, error), check_texts.users_tip(error, when)
            if found:
                tip = f"{check_texts.users_text(found, error, full=True)}\n{tip}"
            if not self.asks_account(host_id):
                never = _("CapyPanel doesn't ask for another account for this PC.")
                tip = f"{tip}\n{never}"
            user_cell = (text, tip, None, error is not None or not found)
        return Cells(status_cell, user_cell, not said, fact_cells(self.facts_of(host_id)))

    def _status_cell(self, host_id: str) -> tuple[tuple[str, str, Any, bool], bool]:
        status = self._status_found.get(host_id)
        status_cell: tuple[str, str, Any, bool] = not_checked().status
        said = status is not None
        if status is not None:
            state, when, answered = status
            status_cell = (
                check_texts.status_text(state),
                check_texts.status_tip(state, when, answered),
                dot_icon(themes.status_color(state)),
                state is not Status.ONLINE,
            )
        pending = self._pending.get(host_id)
        if pending is not None and pending.at > datetime.now(UTC):
            said = True
            when = check_texts.clock_text(pending.at)
            status_cell = (
                _("Restart at {when}").format(when=when)
                if pending.restart
                else _("Shutdown at {when}").format(when=when),
                _("CapyPanel asked for it at {when}.").format(
                    when=check_texts.clock_text(pending.asked)
                ),
                tabler_icon("clock", QColor(themes.status_color("attention")), 14),
                False,
            )
        woken = self._woken.get(host_id)
        if woken is not None and not (pending is not None and pending.at > datetime.now(UTC)):
            said = True
            when = check_texts.clock_text(woken.at)
            status_cell = (
                _("Wake sent {when}").format(when=when),
                _("Sent doesn't mean it's on: CapyPanel says when the PC answers."),
                tabler_icon("sunrise", QColor(themes.status_color("attention")), 14),
                False,
            )
        return status_cell, said

    def _make_host_actions(self) -> dict[str, QAction]:
        made = {}
        for command in host_commands.COMMANDS:
            if not command.per_person:
                made[command.id] = self._host_action(command.id)
        made.update({pin.id: self._host_action(pin.id) for pin in host_commands.pins()})
        self._retranslate_host_actions(made)
        return made

    def _host_action(self, command_id: str) -> QAction:
        action = QAction(self)
        action.setCheckable(command_id == host_commands.NO_ACCOUNT_ASK)
        if command_id in COMMAND_SHORTCUTS:
            action.setShortcut(QKeySequence(COMMAND_SHORTCUTS[command_id]))
        action.triggered.connect(lambda _c=False, c=command_id: self.run_on_selected(c))
        self.addAction(action)
        return action

    def _retranslate_host_actions(self, actions: dict[str, QAction] | None = None) -> None:
        for command_id, action in (actions or self.host_actions).items():
            command = host_commands.command(command_id)
            action.setText(quick.command_name(command).replace("&", "&&"))
            action.setToolTip(quick.command_description(command))
            action.setStatusTip(quick.command_description(command))

    def _update_host_actions(self) -> None:
        target = self.selected_target()
        for command_id, action in self.host_actions.items():
            enabled = target is not None
            if command_id == "cancel-restart":
                enabled = enabled and target is not None and target.key in self._pending
            action.setEnabled(enabled)
        self.host_actions[host_commands.NO_ACCOUNT_ASK].setChecked(
            target is not None and not self.asks_account(target.key)
        )
        if target is None:
            return
        who = folder_user(self._known_sessions(target.key))
        nobody = self._nobody_signed_in(target.key)
        for command in host_commands.COMMANDS:
            if not command.needs_user or command.id not in self.host_actions:
                continue
            name = _(command.name)
            if nobody:
                name = _("{command} (nobody signed in)").format(command=name.rstrip("…"))
            elif who is not None and command.id == "user-folder":
                name = _("{command} ({user})").format(command=name, user=who.user)
            action = self.host_actions[command.id]
            action.setText(name.replace("&", "&&"))
            action.setEnabled(not nobody)

    def _nobody_signed_in(self, key: str) -> bool:
        found = self._users_found.get(key)
        if found is None:
            return False
        sessions, error, when = found
        return error is None and not sessions and datetime.now(when.tzinfo) - when < NOBODY_FOR

    def selected_target(self) -> HostTarget | None:
        hosts = self.selected_items()
        if len(hosts) != 1 or not hosts[0].connect_address:
            return None
        host = hosts[0]
        return HostTarget(host.id, host.name, host.connect_address)

    def run_on_selected(self, command_id: str) -> None:
        target = self.selected_target()
        if target is not None:
            self.runner.run(command_id, target, self.show_outcome)

    def show_outcome(self, _command_id: str, outcome: Outcome) -> None:
        if outcome.running:
            self.say(html.unescape(re.sub(r"<[^>]+>", "", outcome.text)))
            return
        self.result_strip.show_outcome(outcome)

    def save_prefs(self) -> None:
        self._save_prefs()

    def open_settings(self, page: str) -> None:
        self._shell.open_settings(page)

    def _add_command_menus(self, menu: QMenu) -> None:
        self._update_host_actions()
        target = self.selected_target()
        for group in CommandGroup:
            submenu = menu.addMenu(_(GROUP_NAMES[group]))
            for command in host_commands.in_group(group):
                if command.apart:
                    submenu.addSeparator()
                submenu.addAction(self.host_actions[command.id])
            submenu.setEnabled(target is not None)

    def _fill_commands_menu(self, menu: QMenu, *, window: bool = False) -> None:
        menu.clear()
        self._add_command_menus(menu)
        if window:
            menu.addSeparator()
            every = menu.addAction(_("&All commands…"))
            every.setEnabled(self.selected_target() is not None)
            every.triggered.connect(lambda: self.open_commands(self.selected_target()))

    def _known_sessions(self, key: str) -> tuple[Session, ...]:
        found = self._users_found.get(key)
        return tuple(found[0] or ()) if found is not None else ()

    def _fill_users_menu(self) -> None:
        menu = self.details.users_menu
        menu.clear()
        if (n := len(self.table.selected_ids())) > 1:
            self._add_several_lines(menu, self._several_lines()[CommandGroup.USERS], n)
            return
        target = self.selected_target()
        if target is None:
            return
        amber = QColor(themes.status_color("attention"))
        from capypanel.ui.hosts_tool.command_windows import where_text

        for index, session in enumerate(check_texts.by_state(self._known_sessions(target.key))):
            if index:
                menu.addSeparator()
            heading = menu.addAction(f"{session.user}  ({where_text(session)})")
            heading.setEnabled(False)
            for command_id, text, icon in (
                ("log-off", _("Log off {user}…"), "logout"),
                ("disconnect", _("Disconnect {user}…"), "plug-connected-x"),
            ):
                item = menu.addAction(
                    tabler_icon(icon, amber), text.format(user=session.user).replace("&", "&&")
                )
                item.triggered.connect(
                    lambda _c=False, c=command_id, s=session: self.runner.run(
                        c, target, self.show_outcome, session=s
                    )
                )

    def _fill_power_menu(self) -> None:
        menu = self.details.power_menu
        menu.clear()
        if (n := len(self.table.selected_ids())) > 1:
            self._add_several_lines(menu, self._several_lines()[CommandGroup.POWER], n)
            return
        self._update_host_actions()
        amber = QColor(themes.status_color("attention"))
        text = self.palette().color(self.foregroundRole())
        for command_id, color in (("wake", text), ("restart", amber), ("shut-down", amber),
                                  ("cancel-restart", text)):  # fmt: skip
            if command_id == "cancel-restart":
                menu.addSeparator()
            action = self.host_actions[command_id]
            item = menu.addAction(
                tabler_icon(host_commands.command(command_id).icon, color), action.text()
            )
            item.setEnabled(action.isEnabled())
            item.triggered.connect(action.trigger)

    def _session_menu(self, session: Session, where: QPoint) -> None:
        target = self.selected_target()
        if target is not None:
            self.session_menu(session, where, target, self.show_outcome)

    def session_menu(
        self,
        session: Session,
        where: QPoint,
        target: HostTarget,
        report: Report,
        parent: QWidget | None = None,
    ) -> None:
        menu = QMenu(parent or self)
        name = session.user.replace("&", "&&")
        for command_id, text in (
            ("message", _("Send a message to {user}…")),
            (None, ""),
            ("disconnect", _("Disconnect {user}…")),
            ("log-off", _("Log off {user}…")),
        ):
            if command_id is None:
                menu.addSeparator()
                continue
            item = menu.addAction(text.format(user=name))
            item.triggered.connect(
                lambda _c=False, c=command_id: self.runner.run(
                    c, target, report, parent=parent, session=session
                )
            )
        if parent is None:
            menu.addSeparator()
            self.add_copy_menu(menu)
        menu.exec(where)

    def status_found(self, key: str) -> tuple[Status, datetime] | None:
        found = self._status_found.get(key)
        return (found[0], found[1]) if found is not None else None

    def profile_for(self, target: HostTarget | None) -> str:
        if target is not None and self._doc is not None:
            host = self._doc.hosts.host(target.key)
            if host is not None:
                return self._doc.hosts.profile_of(host, self._profile_exists)[0]
        return self.connector.default_profile()

    def connects_by_vnc(self, target: HostTarget) -> bool:
        catalogs = self.connector.catalogs
        profile = catalogs.profiles.find(self.profile_for(target))
        tool = catalogs.tools.find(profile.tool) if profile is not None else None
        return tool is not None and tool.item.kind == "vnc"

    def host_choices(self) -> list[HostTarget]:
        return self._host_targets(self.table.in_shown_order(self.visible_items()))

    def host_named(self, typed: str) -> HostTarget | None:
        wanted = typed.strip().casefold()
        hosts = self._doc.hosts.hosts if self._doc is not None else ()
        found = next((h for h in hosts if h.connect_address and wanted in
                      (h.name.casefold(), h.connect_address.casefold())), None)  # fmt: skip
        return self._host_targets([found])[0] if found is not None else None

    def recent_addresses(self) -> list[str]:
        saved = self.prefs.get("recent_addresses")
        return [a for a in saved if isinstance(a, str)] if isinstance(saved, list) else []

    def remember_address(self, typed: str) -> None:
        kept = [typed, *(a for a in self.recent_addresses() if a.casefold() != typed.casefold())]
        self.prefs["recent_addresses"] = kept[:RECENT_PATHS]
        self._save_prefs()

    def why_not_add(self, name: str, address: str) -> str:
        doc = self._doc
        if doc is None:
            return _("No host list is open.")
        wanted = address.strip().casefold()
        listed = [h for h in doc.hosts.hosts if h.connect_address.casefold() == wanted]
        if listed:
            return "\n".join(listed_at(doc.hosts, h, name) for h in listed)
        return _("This list is read-only.") if doc.read_only else ""

    def add_typed_host(self, address: str, profile: str) -> str | None:
        return self._add_host(address, profile, parent=self._commands_window)

    def keep_pref(self, key: str, value: object) -> None:
        self.prefs[key] = value
        self._save_prefs()

    def _accounts_changed(self) -> None:
        self._update_state()
        if len(self.selected_items()) == 1:
            self._selection_changed()

    def asks_account(self, host_id: str) -> bool:
        kept = self.prefs.get(NO_ASK_KEY)
        return not (isinstance(kept, list) and host_id in kept)

    def set_account_ask(self, host_ids: Sequence[str], *, ask: bool) -> None:
        kept = self.prefs.get(NO_ASK_KEY)
        marked = [i for i in kept if isinstance(i, str)] if isinstance(kept, list) else []
        if ask:
            marked = [i for i in marked if i not in host_ids]
        else:
            marked += [i for i in host_ids if i not in marked]
        if marked:
            self.prefs[NO_ASK_KEY] = marked
        else:
            self.prefs.pop(NO_ASK_KEY, None)
        self._save_prefs()
        for host_id in host_ids:
            if self._doc is not None and self._doc.hosts.host(host_id) is not None:
                self.table.show_cells(host_id, self._cells(host_id))
            self.host_changed.emit(host_id)

    def switch_account_ask(self, target: HostTarget, report: Report) -> None:
        ask = not self.asks_account(target.key)
        self.set_account_ask([target.key], ask=ask)
        report(host_commands.NO_ACCOUNT_ASK, Outcome(_account_ask_text(target.name, ask=ask)))

    def users_found(
        self, key: str
    ) -> tuple[tuple[Session, ...] | None, RemoteError | None, datetime] | None:
        return self._users_found.get(key)

    def keep_users(
        self, key: str, found: tuple[Session, ...] | None, error: RemoteError | None
    ) -> None:
        self._users_found[key] = (found, error, datetime.now(UTC))
        self._result_changed(key)

    def check_target(self, target: HostTarget, *, users: bool, report: Report | None) -> None:
        if self._run is not None:
            if report is not None:
                report(
                    "users" if users else "status",
                    Outcome(
                        _("A Refresh is running. Try again once it ends."), RuntimeError("busy")
                    ),  # fmt: skip
                )
            return
        targets = [(target.key, target.address)]
        accounts = self._accounts_of(targets) if users else {}
        if accounts is not None:
            self._start(targets, Checks(True, users, self._ports(), card=True), accounts)

    def recheck(self, target: HostTarget) -> None:
        if is_sample(target.key):
            return
        go, account = self.accounts.account_for(target, None)
        wanted = Checks(True, go, self._ports(), account=account, card=True)

        def found(seen: Found) -> None:
            if seen.sessions is not None or seen.users_error is not None:
                self._users_found[target.key] = (seen.sessions, seen.users_error, seen.when)
            self.keep_status(target.key, seen)

        def failed(error: BaseException) -> None:
            log.info("%s couldn't be checked again: %s", target.name, error)

        self.runner.call(lambda _account: checks.run(target.address, wanted), found, failed)

    def status_check(self) -> Checks:
        return Checks(users=False, ports=self._ports(), card=True)

    def keep_status(self, host_id: str, found: Found) -> None:
        if found.status is not None:
            self._status_found[host_id] = (found.status, found.when, found.answered)
        self._keep_card(host_id, found)
        if self._run is None:
            self._save_facts()
        self._result_changed(host_id)

    def say(self, text: str) -> None:
        self._shell.show_message(text, 5000)

    def recent_paths(self) -> list[str]:
        saved = self.prefs.get("recent_paths")
        return [p for p in saved if isinstance(p, str)] if isinstance(saved, list) else []

    def remember_path(self, typed: str) -> None:
        kept = [typed, *(p for p in self.recent_paths() if p.casefold() != typed.casefold())]
        self.prefs["recent_paths"] = kept[:RECENT_PATHS]
        self._save_prefs()

    def csv_folder(self, folder: str | None) -> str:
        if folder is not None:
            self.prefs["programs_folder"] = folder
            self._save_prefs()
            return folder
        saved = self.prefs.get("programs_folder")
        return saved if isinstance(saved, str) else ""

    def facts_reading(self, target: HostTarget) -> None:
        now, old = datetime.now(UTC), self._facts.get(target.key)
        if old is None or old.address != target.address:
            self._facts[target.key] = Facts(now, target.address)
        else:
            self._facts[target.key] = replace(
                old, when=now, quick_reading=True, pc_reading=True, quick_error=None, pc_error=None
            )

    def keep_facts(
        self,
        target: HostTarget,
        *,
        quick: tuple[Any, datetime] | None = None,
        quick_error: BaseException | None = None,
        slow: Any = None,
        slow_error: BaseException | None = None,
    ) -> None:
        key, now = target.key, datetime.now(UTC)
        facts = self._facts.get(key)
        if facts is None or facts.address != target.address:
            return
        if quick is not None:
            facts = replace(
                facts, space=quick[0], restarted=quick[1], quick_at=now, quick_reading=False
            )
        if quick_error is not None:
            facts = replace(facts, quick_error=quick_error, quick_reading=False)
        if slow is not None:
            facts = replace(facts, pc=slow, pc_at=now, pc_reading=False)
        if slow_error is not None:
            facts = replace(facts, pc_error=slow_error, pc_reading=False)
        self._facts[key] = facts = replace(facts, when=now)
        if not facts.reading:
            self._store_facts(key)

    def _unread(self, key: str) -> bool:
        facts = self.facts_of(key)
        return facts is None or (not facts.reading and facts.pc is None and facts.pc_error is None)

    def facts_of(self, key: str) -> Facts | None:
        facts, doc = self._facts.get(key), self._doc
        host = doc.hosts.host(key) if doc is not None else None
        if facts is None or host is None or facts.address != host.connect_address:
            return None
        return facts

    def _facts_changed(self, key: str) -> None:
        self._result_changed(key)

    def _result_changed(self, key: str) -> None:
        self.table.show_cells(key, self._cells(key))
        selected = self.table.selected_ids()
        if selected == [key]:
            self._selection_changed()
        elif len(selected) > 1:
            self._show_several_soon()
        self.host_changed.emit(key)

    def _read_shown_facts(self) -> None:
        target = self.selected_target()
        if target is not None and self._unread(target.key):
            self.runner.read_facts(target)

    def _read_facts_again(self) -> None:
        target = self.selected_target()
        if target is not None:
            self.runner.read_facts(target)

    def power_started(
        self,
        target: HostTarget,
        *,
        restart: bool,
        at: datetime,
        asked: datetime,
        told: Sequence[str],
    ) -> None:
        self._pending[target.key] = PendingPower(
            restart, at, asked, tuple(told), name=target.name, address=target.address
        )
        if restart:
            self._watch.start()
        wait = max(0, int((at - datetime.now(UTC)).total_seconds() * 1000)) + 500
        QTimer.singleShot(wait, self, lambda: self._power_time(target.key))
        self._result_changed(target.key)

    def _power_time(self, key: str) -> None:
        pending = self._pending.get(key)
        if pending is not None and not pending.restart:
            self._pending.pop(key)
        self._result_changed(key)

    def power_cancelled(self, target: HostTarget) -> None:
        if self._pending.pop(target.key, None) is not None:
            self._result_changed(target.key)

    def pending_power(self, key: str) -> PendingPower | None:
        return self._pending.get(key)

    def cleaned_at(self, key: str) -> datetime | None:
        kept, doc = self._cleaned.get(key), self._doc
        host = doc.hosts.host(key) if doc is not None else None
        return kept[1] if kept and host is not None and kept[0] == host.connect_address else None

    def list_path(self) -> Path | None:
        return self._doc.path if self._doc is not None else None

    def _is_open(self, list_path: Path | None) -> bool:
        return list_path is None or list_path == self.list_path()

    def keep_cleaned(self, target: HostTarget, at: datetime, list_path: Path | None = None) -> bool:
        if is_sample(target.key):
            return True
        if self._is_open(list_path):
            self._cleaned[target.key] = (target.address, at)
        path = list_path or self.list_path()
        if path is None:
            return True
        where = facts_store.places(path, self._user_dir)
        kept = facts_store.KeptFacts(target.address, cleaned_at=at)
        return facts_store.save(where, {target.key: kept}) != where.own

    def _history_places(self, list_path: Path | None = None) -> history.Places:
        return history.places(list_path or self.list_path(), self._user_dir, self._account)

    def history_days(self) -> int:
        return history.clamp_days(self.prefs.get(HISTORY_DAYS_KEY, history.KEEP_DAYS))

    def history_line(
        self,
        target: HostTarget,
        record: Recorded,
        account: Account | None,
        error: BaseException | None = None,
        *,
        result: history.Result | None = None,
        run: str = "",
    ) -> history.Line:
        by = windows_account()
        used = account.user if account is not None else ""
        reason, text = error_fields(error) if error is not None else ("", "")
        if result is None:
            result = history.Result.FAILED if error is not None else history.Result.DONE
        return history.Line(
            datetime.now(UTC), by, target.key, target.name, target.address, record.command,
            result, record.people, used if used.casefold() != by.casefold() else "",
            record.delay, reason, text, run, record.service,
        )  # fmt: skip

    def record(self, lines: Sequence[history.Line], list_path: Path | None = None) -> None:
        kept = [line for line in lines if not is_sample(line.host_id)]
        if not kept:
            return
        where = self._history_places(list_path)
        written = history.write(where, kept, keep_days=self.history_days())
        if not self._is_open(list_path):
            return
        self._history.extend(kept)
        self._reload_history()
        if written == where.own and where.mine is not None:
            only_here = _(
                "The history is kept on this PC only: CapyPanel can't write to the list's folder."
            )
            self._shell.show_message(only_here)

    def open_history(self, kind: str | None = None) -> None:
        from capypanel.ui.hosts_tool.history_window import HistoryWindow

        doc = self._doc
        if doc is None:
            return
        window = self._history_window
        if (
            not isinstance(window, HistoryWindow)
            or not shiboken6.isValid(window)
            or (not window.isVisible())
        ):
            self._history = history.read(self._history_places())
            window = HistoryWindow(self, self._list_name(doc.path))
            window.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
            window.destroyed.connect(lambda _gone=None, w=window: self._history_closed(w))
            self._history_window = window
            window.move(self.window().frameGeometry().center() - window.rect().center())
        window.show_only(kind)
        window.show()
        window.raise_()
        window.activateWindow()

    def _history_closed(self, window: QDialog) -> None:
        if self._history_window is window:
            self._history_window = None

    def history_lines(self) -> list[history.Line]:
        return list(self._history)

    def history_pcs(self) -> dict[str, str]:
        doc = self._doc
        return {host.id: host.name for host in doc.hosts.hosts} if doc is not None else {}

    def history_only_here(self) -> bool:
        where = self._history_places()
        return where.mine is not None and where.own.exists()

    def _reload_history(self) -> None:
        from capypanel.ui.hosts_tool.history_window import HistoryWindow

        window = self._history_window
        if isinstance(window, HistoryWindow) and shiboken6.isValid(window):
            window.reload()

    def wake_card(self, key: str) -> tuple[str, str] | None:
        facts, card, doc = self.facts_of(key), self._cards.get(key), self._doc
        host = doc.hosts.host(key) if doc is not None else None
        found: list[tuple[datetime, str, str]] = []
        if facts is not None and facts.pc is not None and facts.pc.mac and facts.pc_at:
            found.append((facts.pc_at, facts.pc.mac, facts.pc.net))
        if card is not None and host is not None and card.address == host.connect_address:
            found.append((card.at, card.mac, card.net))
        if not found:
            imported = host_card.mac_of(host) if host is not None else ""
            return (imported, "") if imported else None
        _at, mac, net = max(found)
        return mac, net

    def wake_sent(self, target: HostTarget) -> None:
        self._woken[target.key] = Woken(datetime.now(UTC), target.name, target.address)
        self._watch.start()
        self._result_changed(target.key)

    def wake_hosts(self, hosts: Sequence[Host]) -> None:
        targets = self._host_targets([h for h in hosts if not is_sample(h.id)])
        sent: list[str] = []
        unknown: list[str] = []
        failed: list[str] = []
        recorded: list[history.Line] = []
        run = history.run_id()
        for target in targets:
            card = self.wake_card(target.key)
            if card is None:
                unknown.append(target.key)
                continue
            try:
                wake.send(*card)
            except OSError as e:
                log.info("Wake for %s couldn't be sent: %s", target.name, e)
                failed.append(target.key)
                recorded.append(self.history_line(target, Recorded("wake"), None, e, run=run))
                continue
            self._woken[target.key] = Woken(datetime.now(UTC), target.name, target.address)
            sent.append(target.key)
            recorded.append(self.history_line(target, Recorded("wake"), None, run=run))
            self.table.show_cells(target.key, self._cells(target.key))
        self.record(recorded)
        if sent:
            self._watch.start()
            self._show_several_soon()
        n = len(sent)
        lines = [ngettext("Wake sent to {n} host.", "Wake sent to {n} hosts.", n).format(n=n)]
        if n := len(unknown):
            text = ngettext("{n} host has no known MAC address and was skipped: {names}.",
                            "{n} hosts have no known MAC address and were skipped: {names}.",
                            n)  # fmt: skip
            lines.append(text.format(n=n, names=self._names_line(unknown)))
        if n := len(failed):
            text = ngettext("The signal couldn't be sent to {n} host: {names}.",
                            "The signal couldn't be sent to {n} hosts: {names}.", n)  # fmt: skip
            lines.append(text.format(n=n, names=self._names_line(failed)))
        self._shell.show_message(" ".join(lines), 15_000)

    def _watch_power(self) -> None:
        now = datetime.now(UTC)
        for key, pending in list(self._pending.items()):
            if now < pending.at:
                continue
            if not pending.restart:
                continue
            if now > pending.at + WATCH_FOR:
                self._pending.pop(key)
                self._result_changed(key)
                continue
            if key not in self._probing:
                self._probe(key, pending)
        for key, woken in list(self._woken.items()):
            if now > woken.at + WAKE_FOR:
                self._woken.pop(key)
                self._result_changed(key)
                text = _("{host} didn't answer {n} minutes after the wake signal. Its firmware "
                         "or network card may not allow it, or it's on another subnet that doesn't "
                         "pass the signal on.")  # fmt: skip
                minutes = int(WAKE_FOR.total_seconds() // 60)
                self._shell.show_message(text.format(host=woken.name, n=minutes), 30_000)
            elif key not in self._probing:
                self._probe_woken(key, woken)
        if not any(p.restart for p in self._pending.values()) and not self._woken:
            self._watch.stop()

    def _probe_woken(self, key: str, woken: Woken) -> None:
        self._probing.add(key)

        def answered(_value: object) -> None:
            self._probing.discard(key)
            if self._woken.get(key) is not woken:
                return
            self._woken.pop(key)
            now = datetime.now(UTC)
            self._status_found[key] = (Status.ONLINE, now, None)
            self._back_online = key
            self._result_changed(key)
            self.notify_requested.emit(
                _("{host} is back online").format(host=woken.name),
                _("Wake was sent at {at} and it answered at {now}. Click to show it.").format(
                    at=check_texts.clock_text(woken.at), now=check_texts.clock_text(now)
                ),
            )

        def silent(_error: BaseException) -> None:
            self._probing.discard(key)

        self.runner.call(lambda _account: access.check_reachable(woken.address),
                         answered, silent)  # fmt: skip

    def _probe(self, key: str, pending: PendingPower) -> None:
        self._probing.add(key)

        def answered(_value: object) -> None:
            self._probing.discard(key)
            if self._pending.get(key) is not pending:
                return
            if pending.went_down:
                self._pending.pop(key)
                self._back(key, pending)
            self._result_changed(key)

        def silent(_error: BaseException) -> None:
            self._probing.discard(key)
            if self._pending.get(key) is pending and not pending.went_down:
                self._pending[key] = replace(pending, went_down=True)
                self.recheck(HostTarget(key, pending.name, pending.address))

        self.runner.call(lambda _account: access.check_reachable(pending.address),
                         answered, silent)  # fmt: skip

    def _back(self, key: str, pending: PendingPower) -> None:
        self._back_online = key
        if not is_sample(key):
            target = HostTarget(key, pending.name, pending.address)
            self.runner.read_light_facts(target)
            self.recheck(target)
        self.notify_requested.emit(
            _("{host} is back online").format(host=pending.name),
            _("It restarted at {at} and answered again at {now}. Click to show it.").format(
                at=check_texts.clock_text(pending.at),
                now=check_texts.clock_text(datetime.now(UTC)),
            ),
        )

    def show_attention(self) -> None:
        if self._back_online is not None:
            self.table.select_ids([self._back_online])


def group_names(hosts: Sequence[Host], host_list: HostList) -> list[str]:
    names: list[str] = []
    loose = False
    for host in hosts:
        group = host_list.group(host.group) if host.group else None
        if group is None:
            loose = True
        elif group.name not in names:
            names.append(group.name)
    if names and loose:
        names.append(_("No group"))
    return names


def _account_ask_text(names: str, *, ask: bool) -> str:
    if ask:
        return _("CapyPanel asks for another account for {names} again.").format(names=names)
    return _("CapyPanel doesn't ask for another account for {names}.").format(names=names)


def _braces(text: str) -> str:
    return text.replace("{", "{{").replace("}", "}}")


def _pin_id(name: str) -> str:
    pin_id = host_commands.PINNED + name.casefold()
    return "spooler" if name.casefold() == services.SPOOLER.casefold() else pin_id
