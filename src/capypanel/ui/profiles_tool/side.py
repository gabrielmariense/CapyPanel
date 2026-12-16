from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import (
    QAbstractListModel,
    QEvent,
    QModelIndex,
    QObject,
    QPersistentModelIndex,
    QRect,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QHelpEvent,
    QPainter,
    QPalette,
    QResizeEvent,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListView,
    QProgressBar,
    QPushButton,
    QSizePolicy,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QToolTip,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.core.remote.user_profiles import Profile
from capypanel.ui import help_links, keyboard
from capypanel.ui.dialogs import quiet_default
from capypanel.ui.hosts_tool.command_windows import risky_button
from capypanel.ui.icons import dot_icon, tabler_icon
from capypanel.ui.list_workspace.details import CopyValue, DetailsPanel
from capypanel.ui.profiles_tool import rows
from capypanel.ui.profiles_tool.panels import ProfileDetails, Shown, amber, card
from capypanel.ui.themes import engine as themes

FOOT = 36
MARK = 14
TAB_LINES = 4
TICKED_LINES = 6
GAP = 2
SPACING = 6
ENTRY = Qt.ItemDataRole.UserRole
Index = QModelIndex | QPersistentModelIndex


@dataclass(frozen=True)
class Entry:
    key: str
    name: str
    words: str = ""
    icon: str = ""
    color: str = ""
    words_color: str = ""
    tip: str = ""
    muted: bool = False


@dataclass(frozen=True)
class HostFacts:
    name: str
    dot: str
    status: str
    address: str
    group: str
    scanned: str
    account: str


@dataclass(frozen=True)
class GroupFacts:
    name: str
    status: str
    checked: str
    unchecked: int
    scanned: str
    deletable: str
    empty: bool = False


def caption(text: str = "") -> QLabel:
    label = QLabel(text)
    label.setObjectName("hint")
    font = QFont(label.font())
    font.setBold(True)
    font.setPointSizeF(font.pointSizeF() * 0.85)
    label.setFont(font)
    return label


def big(text: str = "") -> QLabel:
    label = QLabel(text)
    font = QFont(label.font())
    font.setBold(True)
    font.setPointSizeF(font.pointSizeF() * 1.25)
    label.setFont(font)
    return label


def _thin_bar() -> QProgressBar:
    bar = QProgressBar()
    bar.setObjectName("thin")
    bar.setTextVisible(False)
    bar.setFixedHeight(8)
    return bar


class EntriesModel(QAbstractListModel):
    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.entries: list[Entry] = []

    def rowCount(self, parent: Index = QModelIndex()) -> int:  # noqa: B008
        return 0 if parent.isValid() else len(self.entries)

    def data(self, index: Index, role: int = Qt.ItemDataRole.DisplayRole) -> object:
        if not index.isValid():
            return None
        entry = self.entries[index.row()]
        if role == ENTRY:
            return entry
        if role == Qt.ItemDataRole.DisplayRole:
            return entry.name
        return None

    def show_entries(self, entries: Sequence[Entry]) -> None:
        new = list(entries)
        if [e.key for e in new] == [e.key for e in self.entries]:
            self.entries = new
            if new:
                self.dataChanged.emit(self.index(0), self.index(len(new) - 1))
            return
        self.beginResetModel()
        self.entries = new
        self.endResetModel()


def hint_ink() -> QColor:
    theme = themes.current()
    native = themes.NATIVE_TOKENS[themes.native_scheme()]
    colors = theme.colors if theme.engine == "custom" else native
    return QColor(colors["text2"])


class EntryDelegate(QStyledItemDelegate):
    def __init__(self, line: int, parent: QObject | None = None) -> None:
        super().__init__(parent)
        self.line = line

    def sizeHint(self, option: QStyleOptionViewItem, index: Index) -> QSize:
        return QSize(0, self.line + GAP)

    def boxes(self, rect: QRect, metrics: QFontMetrics, entry: Entry) -> tuple[QRect, QRect, QRect]:
        top, height = rect.top(), self.line
        icon = QRect(rect.left(), top + (height - MARK) // 2, MARK, MARK)
        wide = metrics.horizontalAdvance(entry.words) + 2 if entry.words else 0
        words = QRect(rect.right() - wide + 1, top, wide, height)
        left = icon.right() + 1 + SPACING
        right = words.left() - SPACING if entry.words else rect.right() + 1
        return icon, QRect(left, top, max(right - left, 0), height), words

    def tip(self, rect: QRect, metrics: QFontMetrics, entry: Entry) -> str:
        name = self.boxes(rect, metrics, entry)[1]
        cut = metrics.horizontalAdvance(entry.name) > name.width()
        return "\n".join(line for line in (entry.name if cut else "", entry.tip) if line)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: Index) -> None:
        entry = index.data(ENTRY)
        if not isinstance(entry, Entry):
            return
        # The painter's font, not the option's: under Windows' style the option says 9 pt while
        # the words are drawn at the app's 10 pt.
        metrics = painter.fontMetrics()
        icon, name, words = self.boxes(option.rect, metrics, entry)
        palette = option.palette
        middle = Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        painter.save()
        if entry.icon:
            tabler_icon(entry.icon, QColor(entry.color), MARK).paint(painter, icon)
        role = QPalette.ColorRole.PlaceholderText if entry.muted else QPalette.ColorRole.Text
        painter.setPen(palette.color(role))
        shown = metrics.elidedText(entry.name, Qt.TextElideMode.ElideRight, name.width())
        painter.drawText(name, middle, shown)
        if entry.words:
            painter.setPen(QColor(entry.words_color) if entry.words_color else hint_ink())
            painter.drawText(words, middle, entry.words)
        painter.restore()

    def helpEvent(
        self,
        event: QHelpEvent,
        view: QAbstractItemView,
        option: QStyleOptionViewItem,
        index: Index,
    ) -> bool:
        entry = index.data(ENTRY)
        if event.type() != QEvent.Type.ToolTip or not isinstance(entry, Entry):
            return super().helpEvent(event, view, option, index)
        rect = option.rect
        tip = self.tip(rect, view.viewport().fontMetrics(), entry)
        if tip:
            QToolTip.showText(event.globalPos(), tip, view)
        else:
            QToolTip.hideText()
            event.ignore()
        return True


class Lines(QListView):
    picked = Signal(str)

    def __init__(self, rows: int, *, grows: bool = False) -> None:
        super().__init__()
        self.rows, self.grows = rows, grows
        self.setObjectName("cardLines")
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.line = max(self.fontMetrics().height(), MARK) + 2
        self.entries = EntriesModel(self)
        self.setModel(self.entries)
        self.setItemDelegate(EntryDelegate(self.line, self))
        self.setUniformItemSizes(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.viewport().setCursor(Qt.CursorShape.PointingHandCursor)
        keyboard.tab_stop_while_it_scrolls(self)
        self.clicked.connect(self._pick)
        self.activated.connect(self._pick)
        self.show_entries(())

    def show_entries(self, entries: Sequence[Entry]) -> None:
        bar = self.verticalScrollBar()
        at = bar.value()
        self.entries.show_entries(entries)
        least = self.height_for(len(entries))
        if self.grows:
            self.setMinimumHeight(least)
            self.setMaximumHeight(self.all_height())
            self.updateGeometry()
        else:
            self.setFixedHeight(least)
        self.doItemsLayout()
        bar.setValue(at)

    def sizeHint(self) -> QSize:
        return QSize(super().sizeHint().width(), self.all_height() if self.grows else self.height())

    def all_height(self) -> int:
        return len(self.entries.entries) * (self.line + GAP)

    def height_for(self, count: int) -> int:
        shown = min(count, self.rows)
        return shown * (self.line + GAP)

    def full_height(self) -> int:
        return self.height_for(self.rows)

    def texts(self) -> list[tuple[str, str]]:
        return [(e.name, e.words) for e in self.entries.entries]

    def _pick(self, index: QModelIndex) -> None:
        entry = index.data(ENTRY)
        if isinstance(entry, Entry) and entry.key:
            self.picked.emit(entry.key)

    def initViewItemOption(self, option: QStyleOptionViewItem) -> None:
        super().initViewItemOption(option)
        option.state &= ~QStyle.StateFlag.State_HasFocus


class WholeRows(QWidget):
    def __init__(self, lines: Lines, below: QWidget, gap: int, alone: int = 0) -> None:
        super().__init__()
        self.lines, self.below, self.gap, self.alone = lines, below, gap, alone
        lines.setParent(self)
        below.setParent(self)
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Expanding)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    def refit(self) -> None:
        self.updateGeometry()
        self._place()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        return self._top(self.lines.minimumHeight()) + self._below_height(width)

    def sizeHint(self) -> QSize:
        shown = [w for w in (self.lines, self.below) if not w.isHidden()]
        width = max((w.sizeHint().width() for w in shown), default=0)
        return QSize(width, self._top(self.lines.all_height()) + self.below.sizeHint().height())

    def minimumSizeHint(self) -> QSize:
        shown = [w for w in (self.lines, self.below) if not w.isHidden()]
        width = max((w.minimumSizeHint().width() for w in shown), default=0)
        tall = self._top(self.lines.minimumHeight()) + self.below.minimumSizeHint().height()
        return QSize(width, tall)

    def event(self, event: QEvent) -> bool:
        if event.type() == QEvent.Type.LayoutRequest:
            self.refit()
        return super().event(event)

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._place()

    def _top(self, rows: int) -> int:
        return self.alone if self.lines.isHidden() else rows + self.gap

    def _rows(self, room: int) -> int:
        if self.lines.isHidden():
            return 0
        step = self.lines.line + GAP
        return max(self.lines.minimumHeight(), min(self.lines.all_height(), room // step * step))

    def _below_height(self, width: int) -> int:
        tall = self.below.heightForWidth(width) if self.below.hasHeightForWidth() else -1
        return tall if tall >= 0 else self.below.sizeHint().height()

    def _place(self) -> None:
        width = self.width()
        below = self._below_height(width)
        rows = self._rows(self.height() - self.gap - below)
        self.lines.setGeometry(0, 0, width, rows)
        self.below.setGeometry(0, self._top(rows), width, below)


def _column(frame: QFrame) -> QVBoxLayout:
    column = QVBoxLayout(frame)
    column.setContentsMargins(14, 12, 14, 12)
    column.setSpacing(3)
    return column


class ProgressCard(QFrame):
    go_to = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        _as_card(self)
        self.caption = caption()
        self.title = big()
        self.summary = DetailsPanel.muted("")
        self.bar = _thin_bar()
        self.lines = Lines(TAB_LINES)
        self.lines.picked.connect(self.go_to)
        column = _column(self)
        column.addWidget(self.caption)
        column.addWidget(self.title)
        column.addWidget(self.summary)
        column.addSpacing(4)
        column.addWidget(self.bar)
        column.addSpacing(6)
        column.addWidget(self.lines)
        column.addStretch(1)
        self.show_tabs((), 0)

    def show_tabs(self, entries: Sequence[Entry], done: int) -> None:
        total = len(entries)
        self.caption.setText(_("PROGRESS"))
        if total:
            self.title.setText(
                ngettext("{n} host in tabs", "{n} hosts in tabs", total).format(n=total)
            )
            working = total - done
            self.summary.setText(
                ngettext("{n} working", "{n} working", working).format(n=working)
                + " · "
                + ngettext("{n} done", "{n} done", done).format(n=done)
            )
        else:
            self.title.setText(_("No host in tabs"))
            self.summary.setText(_("Double-click a host to open it, or pick hosts and click "
                                   "Scan to scan them here."))  # fmt: skip
        self.bar.setVisible(bool(total))
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(done)
        self.lines.show_entries(entries)
        self.setFixedHeight(self._height())

    def _height(self) -> int:
        one_line = self.summary.fontMetrics().height()
        parts = (self.caption.sizeHint().height(), self.title.sizeHint().height(), one_line,
                 self.bar.height(), self.lines.full_height())  # fmt: skip
        return 12 + sum(parts) + 3 * (len(parts) + 1) + 4 + 6 + 12


def _as_card(frame: QFrame) -> None:
    template = card()
    frame.setObjectName(template.objectName())
    frame.setFrameShape(template.frameShape())
    frame.setBackgroundRole(template.backgroundRole())
    frame.setAutoFillBackground(True)
    template.deleteLater()


def _rule() -> QFrame:
    rule = QFrame()
    rule.setObjectName("detailsRule")
    return rule


class HostCard(QFrame):
    go_to = Signal(str)
    copied = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        _as_card(self)
        self.heading = caption()
        self.dot = QLabel()
        self.name = CopyValue("")
        self.name.setFont(big().font())
        self.name.setStyleSheet("QLabel#copyValue { padding-left: 0px; margin-left: -4px; }")
        self.name.copied.connect(self.copied)
        self.status = DetailsPanel.muted("")
        top = QHBoxLayout()
        top.setSpacing(10)
        top.addWidget(self.dot)
        top.addWidget(self.name, 1)
        self._labels = [QLabel() for _n in range(4)]
        self._values = [CopyValue("") for _n in range(4)]
        grid = QGridLayout()
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(2)
        grid.setColumnStretch(1, 1)
        grid.setColumnMinimumWidth(0, 92)
        for index, (label, value) in enumerate(zip(self._labels, self._values, strict=True)):
            label.setObjectName("hint")
            value.copied.connect(self.copied)
            grid.addWidget(label, index, 0)
            grid.addWidget(value, index, 1)
        self._ticked_title = QLabel()
        self._ticked_title.setObjectName("detailsSection")
        self.ticked = Lines(TAB_LINES, grows=True)
        self.ticked.picked.connect(self.go_to)
        self._ticked_hint = DetailsPanel.muted("")
        self._section = QWidget()
        section = QVBoxLayout(self._section)
        section.setContentsMargins(0, 10, 0, 0)
        section.setSpacing(3)
        section.addWidget(_rule())
        section.addSpacing(6)
        section.addWidget(self._ticked_title)
        self.fit = WholeRows(self.ticked, self._ticked_hint, 7)
        section.addWidget(self.fit)
        column = _column(self)
        column.addWidget(self.heading)
        column.addLayout(top)
        column.addWidget(self.status)
        column.addSpacing(4)
        column.addLayout(grid)
        column.addWidget(self._section, 1)
        column.addStretch()
        self.show_ticked(())

    def show_group(self, facts: GroupFacts) -> None:
        self.heading.setText(_("HOSTS SHOWN"))
        self.name.set_text(facts.name)
        self.dot.hide()
        self.status.setText(facts.status)
        if facts.empty:
            for widget in (*self._labels, *self._values):
                widget.hide()
            return
        self._show(
            (
                (_("Status"), facts.checked),
                (pgettext("hosts", "Not checked"), str(facts.unchecked)),
                (_("Scanned"), facts.scanned),
                (_("Can be deleted"), facts.deletable),
            )
        )

    def show_host(self, facts: HostFacts) -> None:
        self.heading.setText(_("SELECTED HOST"))
        self.name.set_text(facts.name)
        self.dot.setVisible(bool(facts.dot))
        if facts.dot:
            self.dot.setPixmap(dot_icon(facts.dot, 12).pixmap(12, 12))
        self.status.setText(facts.status)
        self._show(
            (
                (_("Address"), facts.address),
                (_("Group"), facts.group),
                (_("Scanned at"), facts.scanned),
                (_("As"), facts.account),
            )
        )

    def show_ticked(self, entries: Sequence[Entry]) -> None:
        self._ticked_title.setText(_("Ticked in tabs"))
        self._ticked_hint.setText(_("A click goes to the host's tab."))
        self.ticked.show_entries(entries)
        self._section.setVisible(bool(entries))
        self.fit.refit()

    def values(self) -> dict[str, str]:
        pairs = zip(self._labels, self._values, strict=True)
        return {a.text(): b.copy_text() for a, b in pairs if not a.isHidden()}

    def _show(self, pairs: Sequence[tuple[str, str]]) -> None:
        for (label, value), name, shown in zip(pairs, self._labels, self._values, strict=True):
            name.setText(label)
            shown.set_text(value)
            name.show()
            shown.show()


class TickedCard(QFrame):
    picked = Signal(str)

    def __init__(self) -> None:
        super().__init__()
        _as_card(self)
        self.caption = caption()
        self.title = big()
        self.lines = Lines(TICKED_LINES, grows=True)
        self.lines.picked.connect(self.picked)
        self.hint = DetailsPanel.muted("")
        self.fit = WholeRows(self.lines, self.hint, 7, alone=4)
        column = _column(self)
        column.addWidget(self.caption)
        column.addWidget(self.title)
        column.addSpacing(4)
        column.addWidget(self.fit, 1)
        self.show_ticked((), {}, scanned=False)

    def show_ticked(self, ticked: Sequence[Profile], sizes: dict[str, int], scanned: bool) -> None:
        self.caption.setText(_("TICKED TO DELETE"))
        entries = [
            Entry(p.ident, rows.user_text(p),
                  rows.size_text(sizes[p.ident]) if p.ident in sizes else "", "trash", amber())
            for p in ticked
        ]  # fmt: skip
        self.lines.show_entries(entries)
        self.lines.setVisible(bool(entries))
        if not ticked:
            self.title.setText(_("No profile ticked"))
            self.title.setStyleSheet("")
            self.hint.setText(
                _(
                    "Tick in the table: the box, a double-click on the row, "
                    "or Space on the selected rows."
                )
                if scanned
                else _("The profiles show once the host is scanned.")
            )
        else:
            n = len(ticked)
            words = ngettext("{n} profile", "{n} profiles", n).format(n=n)
            size = sum(sizes.get(p.ident, 0) for p in ticked)
            self.title.setText(f"{words} · {rows.size_text(size)}" if size else words)
            self.title.setStyleSheet(f"color: {amber()};")
            self.hint.setText(_("A click on a line shows the profile in the table."))
        self.fit.refit()


class RunCard(QFrame):
    picked = Signal(str)
    log_requested = Signal()
    closed = Signal()

    def __init__(self) -> None:
        super().__init__()
        _as_card(self)
        self._over = False
        self.caption = caption()
        self.title = big()
        self.title.setWordWrap(True)
        self.second = DetailsPanel.muted("")
        self.bar = _thin_bar()
        self.lines = Lines(TICKED_LINES, grows=True)
        self.lines.picked.connect(self.picked)
        self.note = DetailsPanel.muted("")
        self.log_button = QPushButton()
        self.close_button = QPushButton()
        for button in (self.log_button, self.close_button):
            button.setAutoDefault(False)
        self.log_button.clicked.connect(self.log_requested)
        self.close_button.clicked.connect(self.closed)
        buttons = QHBoxLayout()
        buttons.addWidget(self.log_button)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        below = QWidget()
        under = QVBoxLayout(below)
        under.setContentsMargins(0, 0, 0, 0)
        under.setSpacing(3)
        under.addWidget(self.note)
        under.addLayout(buttons)
        self.fit = WholeRows(self.lines, below, 11)
        column = _column(self)
        column.addWidget(self.caption)
        column.addWidget(self.title)
        column.addWidget(self.second)
        column.addSpacing(4)
        column.addWidget(self.bar)
        column.addSpacing(8)
        column.addWidget(self.fit, 1)

    def show_run(self, over: bool, title: str, second: str, ended: int, total: int,
                 entries: Sequence[Entry]) -> None:  # fmt: skip
        self._over = over
        self.caption.setText(_("DELETION FINISHED") if over else _("DELETING PROFILES"))
        self.title.setText(title)
        self.second.setText(second)
        self.bar.setRange(0, max(total, 1))
        self.bar.setValue(max(total, 1) if over else ended)
        self.lines.show_entries(entries)
        self.note.setText(
            _("The current profile finishes first; the queued ones don't start. Every delete "
              "goes in the history.")
        )  # fmt: skip
        self.log_button.setText(_("Open the history"))
        self.close_button.setText(_("Close"))
        self.note.setVisible(not over)
        self.log_button.setVisible(over)
        self.close_button.setVisible(over)
        self.fit.refit()

    def over(self) -> bool:
        return self._over


class Foot(QWidget):
    def __init__(self) -> None:
        super().__init__()
        self.delete_button = risky_button("")
        self.cancel_button = QPushButton()
        self.cancel_button.setAutoDefault(False)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.setSpacing(0)
        for button in (self.delete_button, self.cancel_button):
            button.setFixedHeight(FOOT)
            column.addWidget(button)
        self.cancel_button.hide()

    def show_delete(self, text: str, enabled: bool, tip: str) -> None:
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        self.delete_button.setText(" " + text)
        self.delete_button.setEnabled(enabled)
        self.delete_button.setToolTip(tip)
        self.delete_button.setIcon(tabler_icon("trash", QColor(amber()) if enabled else muted))
        self.delete_button.show()
        self.cancel_button.hide()

    def show_cancel(self, enabled: bool) -> None:
        color = self.cancel_button.palette().color(QPalette.ColorRole.ButtonText)
        self.cancel_button.setText(" " + _("Cancel the rest"))
        self.cancel_button.setIcon(tabler_icon("x", color))
        self.cancel_button.setEnabled(enabled)
        self.cancel_button.show()
        self.delete_button.hide()


class ProfileWindow(QDialog):
    tick_toggled = Signal(bool)
    copied = Signal(str)

    def __init__(self, parent: QWidget | None, host: str, user: str) -> None:
        super().__init__(parent)
        self.setWindowTitle(_("Profile {user} on {host}").format(user=user, host=host))
        self.details = ProfileDetails()
        self.details.copied.connect(self.copied)
        self.tick = QCheckBox(_("Tick to delete"))
        self.tick.toggled.connect(self.tick_toggled)
        self.close_button = QPushButton(_("Close"))
        quiet_default(self.close_button)
        self.close_button.clicked.connect(self.accept)
        self.help_button = help_links.HelpButton("profiles-see-which-profiles-can-be-deleted")
        buttons = QHBoxLayout()
        buttons.addWidget(self.help_button)
        buttons.addWidget(self.tick)
        buttons.addStretch(1)
        buttons.addWidget(self.close_button)
        column = QVBoxLayout(self)
        column.setContentsMargins(12, 12, 12, 12)
        column.setSpacing(10)
        column.addWidget(self.details, 1)
        column.addLayout(buttons)
        self.resize(460, 560)
        self.close_button.setFocus()

    def show_profile(self, shown: Shown, ticked: bool, can_tick: bool) -> None:
        self.details.show_item(shown, 1)
        self.tick.blockSignals(True)
        self.tick.setChecked(ticked)
        self.tick.blockSignals(False)
        self.tick.setEnabled(can_tick)
        self.tick.setToolTip(
            "" if can_tick else _("Only a profile that can be deleted, outside a delete run")
        )
