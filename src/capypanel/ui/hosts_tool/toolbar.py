from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import (
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMenu,
    QPushButton,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.i18n import _
from capypanel.ui import spacing
from capypanel.ui.hosts_tool.actions import HostsActions
from capypanel.ui.icons import tabler_icon
from capypanel.ui.main_window.toolbar import ToolBar, tool_button
from capypanel.ui.shortcuts import key_tip


class RefreshPanel(QFrame):
    run_clicked = Signal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("card")
        self.setFrameShape(QFrame.Shape.StyledPanel)
        self.setBackgroundRole(QPalette.ColorRole.Base)
        self.setAutoFillBackground(True)
        self._check_title = _section("")
        self.status_box, self.users_box = QCheckBox(), QCheckBox()
        self.run_button = QPushButton()
        self.run_button.setDefault(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(spacing.PANEL, spacing.CONTROLS, spacing.PANEL, spacing.PANEL)
        for widget in (self._check_title, self.status_box, self.users_box):
            layout.addWidget(widget)
        row = QHBoxLayout()
        row.addStretch(1)
        row.addWidget(self.run_button)
        layout.addSpacing(spacing.ICON)
        layout.addLayout(row)
        self.status_box.toggled.connect(self._update)
        self.users_box.toggled.connect(self._update)
        self.run_button.clicked.connect(self._run)
        self.retranslate()

    def retranslate(self) -> None:
        self._check_title.setText(_("Refresh every host shown").upper())
        self.status_box.setText(_("&Status"))
        self.users_box.setText(_("&Logged-on users"))
        self.run_button.setText(_("&Run"))

    def choices(self) -> dict[str, bool]:
        return {"status": self.status_box.isChecked(), "users": self.users_box.isChecked()}

    def set_choices(self, saved: object) -> None:
        saved = saved if isinstance(saved, dict) else {}
        self.status_box.setChecked(saved.get("status", True) is not False)
        self.users_box.setChecked(saved.get("users", True) is not False)
        self._update()

    def _update(self) -> None:
        self.run_button.setEnabled(self.status_box.isChecked() or self.users_box.isChecked())

    def _run(self) -> None:
        self.hide()
        self.run_clicked.emit()


class HostsToolBar(ToolBar):
    refresh_panel_requested = Signal(QPoint)

    def __init__(self, commands: HostsActions) -> None:
        super().__init__()
        self.connect_button = tool_button(dropdown=True)
        self.connect_menu = QMenu(self.connect_button)
        self.connect_button.setMenu(self.connect_menu)
        self.refresh_button = tool_button()
        self.refresh_button.clicked.connect(commands.refresh_shown.trigger)
        self._refresh = commands.refresh_shown
        self._refresh.changed.connect(self._key_tips)
        self.refresh_button.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.refresh_button.customContextMenuRequested.connect(
            lambda _pos: self.refresh_panel_requested.emit(
                self.refresh_button.mapToGlobal(QPoint(0, self.refresh_button.height()))
            )
        )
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
        words = _("Refresh every host shown (a group's, or the ones a search leaves), with the "
                  "checks ticked on a right-click")  # fmt: skip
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


def _section(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("menuSection")
    return label
