from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime

from PySide6.QtCore import QAbstractListModel, QModelIndex, QPersistentModelIndex, QRect, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPalette, QPen
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QListView,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QWidget,
)

from capypanel.core.hosts.several import at_screen
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.core.remote.access import RemoteError
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.hosts_tool.host_state import PendingPower
from capypanel.ui.hosts_tool.several import NAMED_GROUPS, people_line
from capypanel.ui.notes import escape
from capypanel.ui.themes import engine as themes

ROW = Qt.ItemDataRole.UserRole
DOT = 8
SHOWN_ROWS = 5

Users = tuple[Sequence[Session] | None, RemoteError | None, datetime]
Index = QModelIndex | QPersistentModelIndex


@dataclass(frozen=True)
class SeveralRow:
    key: str
    name: str
    status: tuple[Status, datetime] | None = None
    users: Users | None = None
    pending: PendingPower | None = None


@dataclass(frozen=True)
class SeveralDetails:
    rows: tuple[SeveralRow, ...]
    groups: tuple[str, ...] = ()
    quick: tuple[str, ...] = ()
    reachable: bool = True
    refreshing: bool = False


def read_people(row: SeveralRow) -> Sequence[Session] | None:
    if row.users is None or row.users[1] is not None:
        return None
    return row.users[0] or ()


def groups_line(groups: Sequence[str]) -> str:
    places = ngettext("{n} group", "{n} groups", len(groups)).format(n=len(groups))
    if len(groups) > NAMED_GROUPS:
        return _("In {groups}").format(groups=places)
    return _("In {groups}: {names}").format(groups=places, names=", ".join(groups))


def checked_line(rows: Sequence[SeveralRow]) -> str:
    times = [row.status[1] for row in rows if row.status is not None]
    if not times:
        return pgettext("hosts", "Not checked: use Refresh")
    first, last = check_texts.clock_text(min(times)), check_texts.clock_text(max(times))
    if first == last:
        return pgettext("hosts", "Checked {when}.").format(when=last)
    return _("Checked between {first} and {last}.").format(first=first, last=last)


def status_counts(states: Sequence[Status | None]) -> list[tuple[Status | None, str]]:
    counts: dict[Status | None, int] = {}
    for state in states:
        counts[state] = counts.get(state, 0) + 1
    texts: tuple[tuple[Status | None, Callable[[int], str]], ...] = (
        (Status.ONLINE, lambda n: ngettext("{n} online", "{n} online", n)),
        (Status.OFFLINE, lambda n: ngettext("{n} offline", "{n} offline", n)),
        (Status.NOT_FOUND, lambda n: ngettext("{n} not found", "{n} not found", n)),
        (None, lambda n: ngettext("{n} not checked", "{n} not checked", n)),
    )  # literal texts, so the translation script finds them
    return [(state, text(n).format(n=n)) for state, text in texts if (n := counts.get(state, 0))]


def counts_html(rows: Sequence[SeveralRow], muted: QColor) -> str:
    parts = []
    for state, text in status_counts([row.status[0] if row.status else None for row in rows]):
        color = themes.status_color(state) if state is not None else muted.name()
        mark = "●" if state is not None else "○"
        parts.append(f'<span style="color: {color};">{mark}</span> {escape(text)}')
    return ", ".join(parts)


def pending_line(rows: Sequence[SeveralRow]) -> str:
    n = sum(1 for row in rows if row.pending is not None)
    if not n:
        return ""
    hosts = ngettext("{n} host", "{n} hosts", n).format(n=n)
    return _("{hosts} with a pending restart").format(hosts=hosts)


def logged_on_lines(rows: Sequence[SeveralRow]) -> list[str]:
    read = [(row, people) for row in rows if (people := read_people(row)) is not None]
    signed_in = [people for _row, people in read if people]
    nobody = len(read) - len(signed_in)
    unread = len(rows) - len(read)
    lines = []
    if signed_in:
        lines.append(people_line([s for people in signed_in for s in people], len(signed_in)))
    parts = []
    if nobody:
        hosts = ngettext("{n} host", "{n} hosts", nobody).format(n=nobody)
        parts.append(_("No one on {hosts}").format(hosts=hosts))
    if unread:
        parts.append(ngettext("{n} not read", "{n} not read", unread).format(n=unread))
    if parts:
        lines.append("; ".join(parts) + ".")
    return lines


def place(row: SeveralRow) -> int:
    online = row.status is not None and row.status[0] is Status.ONLINE
    people = read_people(row)
    if row.status is not None and not online:
        return 2
    if people and any(at_screen(s) for s in people):
        return 0
    if people:
        return 1
    return 3 if online else 2


def in_order(rows: Sequence[SeveralRow]) -> list[SeveralRow]:
    return sorted(rows, key=place)


def users_text(row: SeveralRow) -> str:
    if row.users is None:
        return _("not read")
    found, error, _when = row.users
    return check_texts.users_text(found, error)


def badge_text(pending: PendingPower) -> str:
    when = check_texts.clock_text(pending.at)
    if pending.restart:
        return _("Restart at {when}").format(when=when)
    return _("Shutdown at {when}").format(when=when)


class HostsModel(QAbstractListModel):
    def __init__(self, rows: Sequence[SeveralRow], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._rows = list(rows)

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        row = self._rows[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return row.name
        if role == Qt.ItemDataRole.ToolTipRole:
            lines = [row.name, users_text(row)]
            if row.pending is not None:
                lines.append(badge_text(row.pending))
            return "\n".join(lines)
        if role == ROW:
            return row
        return None


class HostsDelegate(QStyledItemDelegate):
    def sizeHint(self, option: QStyleOptionViewItem, index: Index) -> QSize:
        return QSize(0, max(option.fontMetrics.height() + 8, 24))

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Index) -> None:
        row = index.data(ROW)
        if not isinstance(row, SeveralRow):
            return
        palette = option.palette
        # The painter's font, not the option's: under Windows' style the option says 9 pt while
        # the words are drawn at the app's 10 pt.
        metrics = painter.fontMetrics()
        text = palette.color(QPalette.ColorRole.Text)
        muted = palette.color(QPalette.ColorRole.PlaceholderText)
        amber = QColor(themes.status_color("attention"))
        rect = option.rect.adjusted(6, 0, -6, 0)
        painter.save()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        dot = QRect(rect.left(), rect.center().y() - DOT // 2 + 1, DOT, DOT)
        if row.status is None:
            painter.setPen(QPen(muted, 1.2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(dot.adjusted(1, 1, -1, -1))
        else:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(themes.status_color(row.status[0])))
            painter.drawEllipse(dot)
        left, right = dot.right() + 9, rect.right()
        if row.pending is not None:
            words = badge_text(row.pending)
            width = metrics.horizontalAdvance(words) + 12
            badge = QRect(right - width, rect.top() + 4, width, rect.height() - 8)
            painter.setPen(QPen(amber, 1))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRoundedRect(badge, 4, 4)
            painter.drawText(badge, Qt.AlignmentFlag.AlignCenter, words)
            right = badge.left() - 8
        room = max(right - left, 0)
        users = users_text(row)
        name_room = min(metrics.horizontalAdvance(row.name), room * 3 // 5)
        middle = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.setPen(text)
        name = metrics.elidedText(row.name, Qt.TextElideMode.ElideRight, name_room)
        painter.drawText(QRect(left, rect.top(), name_room, rect.height()), middle, name)
        rest = room - name_room - 12
        if rest > 0:
            painter.setPen(muted)
            shown = metrics.elidedText(users, Qt.TextElideMode.ElideRight, rest)
            spot = QRect(left + name_room + 12, rect.top(), rest, rect.height())
            painter.drawText(spot, middle, shown)
        painter.restore()


class HostsView(QListView):
    def __init__(self, rows: Sequence[SeveralRow]) -> None:
        super().__init__()
        self.setObjectName("severalHosts")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setModel(HostsModel(in_order(rows), self))
        self.setItemDelegate(HostsDelegate(self))
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        line = max(self.fontMetrics().height() + 8, 24)
        frame = 2 * self.frameWidth()
        self.setMinimumHeight(min(len(rows), SHOWN_ROWS) * line + frame)

    def row_texts(self) -> list[tuple[str, str]]:
        model = self.model()
        rows = (model.data(model.index(i, 0), ROW) for i in range(model.rowCount()))
        return [(row.name, users_text(row)) for row in rows if isinstance(row, SeveralRow)]

    def initViewItemOption(self, option: QStyleOptionViewItem) -> None:
        super().initViewItemOption(option)
        option.state &= ~QStyle.StateFlag.State_HasFocus
