from collections.abc import Sequence
from dataclasses import dataclass
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton, QWidget

from capypanel.core.i18n import _, ngettext
from capypanel.core.ssh.host import SshInfo, is_port
from capypanel.ui import help_links, spacing
from capypanel.ui.hosts_tool.result_strip import IconBesideText, hint_mark
from capypanel.ui.icons import tabler_icon
from capypanel.ui.themes import engine as themes

KEY = "open_at_quit"
NAMED = 5


@dataclass(frozen=True)
class LeftOpen:
    name: str
    destination: str
    info: SshInfo


def to_prefs(left: Sequence[LeftOpen]) -> list[dict[str, object]]:
    return [
        {"name": c.name, "destination": c.destination, "port": c.info.port, "login": c.info.login}
        for c in left
    ]


def from_prefs(value: object) -> list[LeftOpen]:
    left = []
    for entry in value if isinstance(value, list) else []:
        if not isinstance(entry, dict):
            continue
        name, destination = entry.get("name"), entry.get("destination")
        port, login = entry.get("port"), entry.get("login", "")
        if not (isinstance(name, str) and isinstance(destination, str) and destination):
            continue
        if isinstance(port, int) and is_port(port) and isinstance(login, str):
            left.append(LeftOpen(name or destination, destination, SshInfo(port, login)))
    return left


class LeftOpenStrip(QFrame):
    connect_to = Signal(object)
    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("resultStrip")
        self.setProperty("hint", True)
        self._left: list[LeftOpen] = []
        self._used: set[int] = set()
        self._icon = QLabel()
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.label.setTextFormat(Qt.TextFormat.RichText)
        self.label.setOpenExternalLinks(False)
        self.label.setTextInteractionFlags(help_links.LINK_KEYS)
        self.label.linkActivated.connect(self._clicked)
        self.close_button = QToolButton()
        self.close_button.setAutoRaise(True)
        self.close_button.clicked.connect(self._close)
        self._lead = IconBesideText(self._icon, self.label)
        row = QHBoxLayout(self)
        row.setContentsMargins(spacing.CONTROLS, spacing.ICON, spacing.ICON, spacing.ICON)
        row.addWidget(self._lead, 1, Qt.AlignmentFlag.AlignVCenter)
        row.addWidget(self.close_button, 0, Qt.AlignmentFlag.AlignTop)
        themes.switches().switched.connect(self._restyle)
        self.retranslate()
        self._restyle()
        self.hide()

    def show_left(self, left: Sequence[LeftOpen]) -> None:
        self._left, self._used = list(left), set()
        self.retranslate()
        self.setVisible(bool(self._left))

    def retranslate(self) -> None:
        self.close_button.setToolTip(_("Close"))
        self.label.setToolTip(_("Click a name to connect to it again"))
        n = len(self._left)
        names = ", ".join(
            escape(c.name) if i in self._used else f'<a href="{i}">{escape(c.name)}</a>'
            for i, c in enumerate(self._left[:NAMED])
        )
        if n > NAMED:
            more = n - NAMED
            names = escape(ngettext("{names} and {n} more", "{names} and {n} more", more)).format(
                names=names, n=more
            )
        words = ngettext(
            "You quit with {n} connection open: {names}.",
            "You quit with {n} connections open: {names}.",
            n,
        )
        self.label.setText(escape(words).format(n=n, names=names))

    def _clicked(self, href: str) -> None:
        index = int(href)
        self._used.add(index)
        self.retranslate()
        if len(self._used) == len(self._left):
            self._close()
        self.connect_to.emit(self._left[index])

    def _close(self) -> None:
        self.hide()
        self.closed.emit()

    def _restyle(self) -> None:
        self._icon.setPixmap(tabler_icon("info-circle", hint_mark(self), 16).pixmap(16, 16))
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        self.close_button.setIcon(tabler_icon("x", muted, 14))
        self._lead.fit_icon()
