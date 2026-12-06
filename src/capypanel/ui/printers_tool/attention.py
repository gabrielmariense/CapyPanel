from collections import Counter
from collections.abc import Iterable

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QWidget

from capypanel.core.i18n import _, ngettext
from capypanel.core.printers.reading import SupplyKind
from capypanel.ui import help_links
from capypanel.ui.icons import tabler_icon
from capypanel.ui.printers_tool import status
from capypanel.ui.printers_tool.status import Attention, Checked, Reason, amber

MOST_LINES = 5

ICON = 16


def reasons_text(found: Iterable[Reason]) -> str:
    return ", ".join(_counts(found))


def _counts(found: Iterable[Reason]) -> list[str]:
    counts = Counter(reason.kind for reason in found)
    texts = {
        Attention.STOPPED: lambda n: ngettext("{n} stopped", "{n} stopped", n),
        Attention.PRINTER_ERROR: lambda n: ngettext("{n} printer error", "{n} printer errors", n),
        Attention.OFFLINE: lambda n: ngettext("{n} offline", "{n} offline", n),
        Attention.LOW: lambda n: ngettext("{n} low", "{n} low", n),
    }
    return [texts[kind](counts[kind]).format(n=counts[kind]) for kind in Attention if counts[kind]]


def _together(count: str) -> str:
    """A count's number never ends a line away from its word when the strip wraps."""
    return f'<span style="white-space: nowrap">{count}</span>'


def attention_text(n: int) -> str:
    return ngettext("{n} printer needs attention", "{n} printers need attention", n).format(n=n)


def why_text(checked: Checked, why: Reason, low: int) -> str:
    reading = checked.reading
    if why is not Reason.LOW or reading is None:
        return why.words()
    lows = [s for s in reading.supplies if status.is_low(s, low)]
    lowest = min(lows, key=lambda s: s.percent or 0)
    if lowest.kind in (SupplyKind.TONER, SupplyKind.INK) and lowest.percent is not None:
        return _("{colour} {percent} %").format(
            colour=status.colour_name(lowest), percent=lowest.percent
        )
    return status.low_text(lowest)


def notice_text(lines: list[str]) -> str:
    shown = lines[:MOST_LINES]
    if more := len(lines) - len(shown):
        shown.append(ngettext("and {n} more", "and {n} more", more).format(n=more))
    return "\n".join(shown)


HELP_PLACE = "printers-checking-see-which-printers-need-attention"


class AttentionStrip(QFrame):
    show_clicked = Signal()

    def __init__(self) -> None:
        super().__init__()
        self.setObjectName("attentionStrip")
        self._icon = QLabel()
        self.restyle()
        self._words = ""
        self._text = QLabel()
        self._text.setTextFormat(Qt.TextFormat.RichText)
        self._text.setWordWrap(True)
        self._text.setOpenExternalLinks(False)
        self._text.setTextInteractionFlags(help_links.LINK_KEYS)
        self._text.linkActivated.connect(lambda _href: help_links.open_place(HELP_PLACE))
        self.button = QPushButton()
        self.button.setAutoDefault(False)
        self.button.clicked.connect(self.show_clicked)
        row = QHBoxLayout(self)
        row.setContentsMargins(10, 4, 4, 4)
        row.addWidget(self._icon)
        row.addWidget(self._text, 1)
        row.addWidget(self.button)
        self.hide()

    def tab_stops(self) -> tuple[QWidget, ...]:
        return self._text, self.button

    def restyle(self) -> None:
        icon = tabler_icon("alert-triangle", QColor(amber()), ICON)
        self._icon.setPixmap(icon.pixmap(ICON, ICON))
        if getattr(self, "_words", ""):
            self._show_words()

    def _show_words(self) -> None:
        # Judged on the strip's own tint, not the window's colour its label keeps: in dark
        # themes the link blue is too faint on the strip.
        link = help_links.strip_anchor(HELP_PLACE, self)
        self._text.setText(f"{self._words}&nbsp;&nbsp;{link}")
        self._text.setToolTip(help_links.url(HELP_PLACE))

    def show_found(self, found: list[Reason], only_them: bool) -> None:
        n = len(found)
        self.setVisible(bool(n))
        if not n:
            return
        if only_them:
            text = ngettext(
                "Showing the <b>{n} printer</b> that needs attention.",
                "Showing the <b>{n} printers</b> that need attention.",
                n,
            ).format(n=n)
            self.button.setText(_("Show all"))
            self.button.setToolTip(_("Show every printer again"))
        else:
            text = ngettext(
                "<b>{n} printer</b> needs attention: {reasons}.",
                "<b>{n} printers</b> need attention: {reasons}.",
                n,
            ).format(n=n, reasons=", ".join(map(_together, _counts(found))))
            self.button.setText(_("Show"))
            self.button.setToolTip(_("List only the printers that need attention"))
        self._words = text
        self._show_words()
