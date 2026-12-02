from dataclasses import dataclass

from PySide6.QtCore import QObject
from PySide6.QtGui import QAction

from capypanel.core.i18n import _
from capypanel.ui.list_workspace import actions as list_actions
from capypanel.ui.list_workspace.actions import ListActions, retranslate_list_actions
from capypanel.ui.main_window.actions import make_actions


@dataclass(frozen=True)
class HostsActions(ListActions):
    add_host: QAction
    import_hosts: QAction
    export_hosts: QAction
    connect_host: QAction
    manual_connect: QAction
    copy_address: QAction
    refresh_shown: QAction
    read_facts_shown: QAction
    connection_profiles: QAction
    saved_credentials: QAction
    show_domains: QAction
    show_history: QAction


SHORTCUTS = {
    **list_actions.SHORTCUTS,
    "add_host": "Ctrl+N",
    "connect_host": "Return",
    "manual_connect": "Ctrl+M",
    "copy_address": "Ctrl+Shift+C",
    "refresh_shown": "F5",
    "show_history": "Ctrl+H",
}
CHECKABLE = {*list_actions.CHECKABLE, "show_domains"}


def create_actions(parent: QObject | None) -> HostsActions:
    actions = make_actions(HostsActions, parent, SHORTCUTS, CHECKABLE)
    retranslate_actions(actions)
    return actions


def retranslate_actions(a: HostsActions) -> None:
    retranslate_list_actions(a)
    a.add_host.setText(_("Add &host…"))
    a.import_hosts.setText(_("&Import hosts…"))
    a.export_hosts.setText(_("&Report…"))
    a.connect_host.setText(_("&Connect"))
    a.manual_connect.setText(_("&Manual connection…"))
    a.copy_address.setText(_("&Address"))
    a.refresh_shown.setText(_("Refresh all"))
    a.read_facts_shown.setText(_("Read PC facts"))
    a.connection_profiles.setText(_("Connection &profiles…"))
    a.saved_credentials.setText(_("Sa&ved credentials…"))
    a.show_domains.setText(_("Show users' do&main"))
    a.show_history.setText(_("H&istory…"))
