from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QMenu,
    QToolButton,
)

from capypanel.core.i18n import _
from capypanel.ui.hosts_tool.actions import HostsActions
from capypanel.ui.icons import tabler_icon
from capypanel.ui.main_window.toolbar import ToolBar, tool_button
from capypanel.ui.shortcuts import key_tip


class HostsToolBar(ToolBar):
    def __init__(self, commands: HostsActions) -> None:
        super().__init__()
        self.connect_button = tool_button(dropdown=True)
        self.connect_menu = QMenu(self.connect_button)
        self.connect_button.setMenu(self.connect_menu)
        self.refresh_button = tool_button()
        self.refresh_button.clicked.connect(commands.refresh_shown.trigger)
        self._refresh = commands.refresh_shown
        self._refresh.changed.connect(self._key_tips)
        self.facts_button = tool_button()
        self.facts_button.clicked.connect(commands.read_facts_shown.trigger)
        self.commands_button = tool_button()
        self.commands_button.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.commands_menu = QMenu(self.commands_button)
        self.commands_button.setMenu(self.commands_menu)
        self.inventory_button = tool_button(dropdown=True)
        self.inventory_menu = QMenu(self.inventory_button)
        self.inventory_button.setMenu(self.inventory_menu)
        self.report_button = tool_button()
        self.report_button.clicked.connect(commands.export_hosts.trigger)
        self.add_group(
            [self.connect_button, self.refresh_button, self.facts_button, self.commands_button]
        )
        self.add_group([self.inventory_button])
        self.add_group([self.report_button])
        self.retranslate()

    def retranslate(self) -> None:
        gap = " "
        self.connect_button.setText(gap + _("Connect"))
        self.connect_button.setToolTip(
            _("Connect to the selected hosts, once with another profile, or by address")
        )
        self.refresh_button.setText(gap + _("Refresh all"))
        self._key_tips()
        self.facts_button.setText(gap + _("Read PC facts"))
        self.facts_button.setToolTip(_("Read the PC facts of every host shown"))
        self.commands_button.setText(gap + _("Commands"))
        self.commands_button.setToolTip(
            _("Open the Commands window for the selected host; the arrow lists its commands")
        )
        self.inventory_button.setText(gap + _("Inventory"))
        self.inventory_button.setToolTip(_("Add hosts and groups, or import a list of hosts"))
        self.report_button.setText(gap + _("Report"))
        self.report_button.setToolTip(
            _("Save the hosts you pick, with the columns you pick, as a CSV file")
        )

    def _key_tips(self) -> None:
        words = _("Refresh the status and logged-on users of every host shown (a group's, or "
                  "the ones a search leaves)")  # fmt: skip
        self.refresh_button.setToolTip(key_tip(words, self._refresh))

    def restyle(self) -> None:
        color = self.connect_button.palette().color(QPalette.ColorRole.ButtonText)
        self.connect_button.setIcon(tabler_icon("plug-connected", color))
        self.refresh_button.setIcon(tabler_icon("refresh", color))
        self.facts_button.setIcon(tabler_icon("device-desktop-analytics", color))
        self.commands_button.setIcon(tabler_icon("bolt", color))
        self.inventory_button.setIcon(tabler_icon("plus", color))
        self.report_button.setIcon(tabler_icon("report-analytics", color))
        self.retranslate()
