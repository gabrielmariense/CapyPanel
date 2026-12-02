from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Protocol

from PySide6.QtCore import QDateTime, QLocale, Qt, QTimeZone
from PySide6.QtGui import QColor, QGuiApplication, QPalette, QStandardItemModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDialog,
    QHBoxLayout,
    QHeaderView,
    QLineEdit,
    QPushButton,
    QTreeWidget,
    QTreeWidgetItem,
    QVBoxLayout,
)

from capypanel.core import i18n
from capypanel.core.hosts.bulk import write_csv
from capypanel.core.hosts.history import Line, Result
from capypanel.core.i18n import _, ngettext, pgettext
from capypanel.ui import checks as check_texts
from capypanel.ui import help_links
from capypanel.ui.dialogs import quiet_default
from capypanel.ui.hosts_tool.command_windows import SEARCH
from capypanel.ui.hosts_tool.history_part import MARK, reason_words, what_text, who_text
from capypanel.ui.icons import tabler_icon
from capypanel.ui.notes import hint
from capypanel.ui.tables import fit_menu
from capypanel.ui.themes import engine as themes

TIME, PC, WHAT, RESULT, BY = range(5)
LINE = Qt.ItemDataRole.UserRole
RESULT_MOST = 320
TITLE_ROOM = 24  # a header's padding on both sides, so a column never cuts its own title
PC_LETTERS, WHAT_LETTERS = 16, 20
POPUP_ROOM = 32
SIZE = (1100, 640)
HOSTS_KINDS = (
    "restart", "shut-down", "cancel-restart", "wake", "log-off", "disconnect", "message",
    "spooler", "service-restart", "service-start",
)  # fmt: skip
PROFILES_KINDS = ("delete-profile",)
TODAY, WEEK, MONTH, ALL = "today", "week", "month", "all"
DAYS = {WEEK: 7, MONTH: 30}


class HistorySource(Protocol):
    def history_lines(self) -> list[Line]: ...

    def history_pcs(self) -> dict[str, str]: ...

    def history_only_here(self) -> bool: ...


def kind_text(command: str) -> str:
    texts: dict[str, Callable[[], str]] = {
        "restart": lambda: pgettext("history kind", "Restart"),
        "shut-down": lambda: pgettext("history kind", "Shut down"),
        "cancel-restart": lambda: pgettext("history kind", "Cancel the pending restart"),
        "wake": lambda: pgettext("history kind", "Wake"),
        "log-off": lambda: pgettext("history kind", "Log off"),
        "disconnect": lambda: pgettext("history kind", "Disconnect"),
        "message": lambda: pgettext("history kind", "Send a message"),
        "spooler": lambda: pgettext("history kind", "Restart Print Spooler"),
        "service-restart": lambda: _("Restart a service"),
        "service-start": lambda: _("Start a service"),
        "delete-profile": lambda: pgettext("history kind", "Delete profiles"),
    }
    return texts.get(command, lambda: command)()


def result_text(line: Line) -> str:
    if line.result is Result.FAILED:
        words = reason_words(line)
        return words if words.startswith(line.host) else words[:1].upper() + words[1:]
    if line.result is Result.SKIPPED:
        return pgettext("history", "Skipped")
    return pgettext("history", "Done")


def day_of(line: Line) -> date:
    return check_texts.local(line.at).date()


def day_heading(day: date, today: date) -> str:
    if day == today:
        return pgettext("day", "Today")
    if day == today - timedelta(days=1):
        return pgettext("day", "Yesterday")
    return check_texts.date_text(day)


def time_text(when: datetime) -> str:
    moment = QDateTime.fromSecsSinceEpoch(int(when.timestamp()), QTimeZone.systemTimeZone())
    return QLocale(i18n.language()).toString(moment.time(), QLocale.FormatType.ShortFormat)


def _whole(combo: QComboBox) -> None:
    metrics = combo.fontMetrics()
    widest = max((metrics.horizontalAdvance(combo.itemText(i)) for i in range(combo.count())),
                 default=0)  # fmt: skip
    combo.view().setMinimumWidth(widest + POPUP_ROOM)


def _mark(line: Line) -> tuple[str, str]:
    if line.result is Result.FAILED:
        return "circle-x", "stopped"
    if line.result is Result.SKIPPED:
        return "alert-triangle", "attention"
    return "circle-check", "online"


class HistoryWindow(QDialog):
    def __init__(self, source: HistorySource, list_name: str) -> None:
        # Not owned by the main window, so either can be in front; MainWindow.closeEvent closes it.
        super().__init__(None)
        self._source = source
        self._lines: list[Line] = []
        self._names: dict[str, str] = {}
        self._empty: QTreeWidgetItem | None = None
        self.setWindowTitle(_("History of {list}").format(list=list_name))
        self.search = QLineEdit()
        self.search.setPlaceholderText(_("Search the history"))
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(SEARCH)
        self.search.setMaximumWidth(SEARCH)
        self.pc = QComboBox()
        self.what = QComboBox()
        self.what.setMaxVisibleItems(20)
        self.when = QComboBox()
        for text, key in ((pgettext("when", "Today"), TODAY), (_("Last 7 days"), WEEK),
                          (_("Last 30 days"), MONTH), (_("Any time"), ALL)):  # fmt: skip
            self.when.addItem(text, key)
        self.when.setCurrentIndex(self.when.findData(ALL))
        for combo, name in ((self.pc, _("PC")), (self.what, _("What")), (self.when, _("When"))):
            combo.setAccessibleName(name)
        for combo, letters in ((self.pc, PC_LETTERS), (self.what, WHAT_LETTERS)):
            combo.setSizeAdjustPolicy(
                QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon
            )
            combo.setMinimumContentsLength(letters)
        self._fill_what()
        _whole(self.what)
        self.count = hint()
        self.count.setWordWrap(False)
        self.table = QTreeWidget()
        self.table.setObjectName("grid")
        self.table.setRootIsDecorated(False)
        self.table.setUniformRowHeights(True)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.table.setHeaderLabels([_("Time"), _("PC"), _("What"), _("Result"), _("By")])
        header = self.table.header()
        header.setSectionsClickable(False)
        header.setSectionsMovable(False)
        header.setStretchLastSection(False)
        header.setSectionResizeMode(QHeaderView.ResizeMode.Interactive)
        header.setSectionResizeMode(WHAT, QHeaderView.ResizeMode.Stretch)
        fit_menu(self.table)
        self.copy_button = QPushButton(_("&Copy"))
        self.copy_button.setAutoDefault(False)
        self.copy_button.clicked.connect(self.copy)
        self.only_here = hint(
            _("The history is kept on this PC only: CapyPanel can't write to the list's folder.")
        )
        self.close_button = QPushButton(_("Close"))
        quiet_default(self.close_button)
        self.close_button.clicked.connect(self.close)
        self.help_button = help_links.HelpButton("commands-the-history")
        top = QHBoxLayout()
        top.addWidget(self.search)
        for combo in (self.pc, self.what, self.when):
            top.addWidget(combo)
        top.addStretch(1)
        top.addWidget(self.count)
        copy_row = QHBoxLayout()
        copy_row.addWidget(self.copy_button)
        copy_row.addStretch(1)
        bottom = QHBoxLayout()
        bottom.addWidget(self.help_button)
        bottom.addStretch(1)
        bottom.addWidget(self.close_button)
        layout = QVBoxLayout(self)
        layout.addLayout(top)
        layout.addWidget(self.table, 1)
        layout.addLayout(copy_row)
        layout.addWidget(self.only_here)
        layout.addLayout(bottom)
        self.resize(*SIZE)
        self.search.textChanged.connect(self._filter)
        for combo in (self.pc, self.what, self.when):
            combo.currentIndexChanged.connect(self._filter)
        self.table.itemSelectionChanged.connect(self._update)
        self.reload()

    def reload(self) -> None:
        written = reversed(self._source.history_lines())
        self._lines = sorted(written, key=lambda line: line.at, reverse=True)
        self._names = self._source.history_pcs()
        self.only_here.setVisible(self._source.history_only_here())
        self._fill_pcs()
        self._fill_rows()

    def show_only(self, kind: str | None = None) -> None:
        self.search.clear()
        self.when.setCurrentIndex(self.when.findData(ALL))
        self.pc.setCurrentIndex(0)
        self.what.setCurrentIndex(max(self.what.findData(kind), 0) if kind else 0)
        self._filter()

    def lines_shown(self) -> list[Line]:
        return [line for item in self._rows() if not item.isHidden()
                if isinstance(line := item.data(TIME, LINE), Line)]  # fmt: skip

    def copy(self) -> None:
        picked = [item.data(TIME, LINE) for item in self.table.selectedItems()]
        lines = [line for line in picked if isinstance(line, Line)] or self.lines_shown()
        place = {id(line): n for n, line in enumerate(self._lines)}
        lines.sort(key=lambda line: place.get(id(line), 0))
        header = [_("Day"), _("Time"), _("PC"), _("What"), _("Result"), _("By")]
        rows = [[check_texts.date_text(day_of(line)), time_text(line.at), self._pc_name(line),
                 what_text(line), result_text(line), who_text(line)] for line in lines]  # fmt: skip
        QGuiApplication.clipboard().setText(write_csv(header, rows, "\t"))

    def _pc_name(self, line: Line) -> str:
        return self._names.get(line.host_id, line.host)

    def _fill_pcs(self) -> None:
        kept = self.pc.currentData()
        names: dict[str, str] = {line.host_id: line.host for line in reversed(self._lines)}
        names.update({key: name for key, name in self._names.items() if key in names})
        self.pc.blockSignals(True)
        self.pc.clear()
        self.pc.addItem(_("All PCs"), None)
        for key, name in sorted(names.items(), key=lambda pair: pair[1].casefold()):
            self.pc.addItem(name, key)
        self.pc.setCurrentIndex(max(self.pc.findData(kept), 0) if kept else 0)
        self.pc.blockSignals(False)
        _whole(self.pc)

    def _fill_what(self) -> None:
        self.what.addItem(_("All commands"), None)
        for heading, kinds in ((_("Hosts"), HOSTS_KINDS), (_("Profile cleanup"), PROFILES_KINDS)):
            self._heading_item(heading)
            for kind in kinds:
                self.what.addItem(kind_text(kind), kind)

    def _heading_item(self, text: str) -> None:
        self.what.addItem(text.upper())
        model = self.what.model()
        assert isinstance(model, QStandardItemModel)
        item = model.item(self.what.count() - 1)
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        font = item.font()
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 0.85)
        item.setFont(font)
        item.setForeground(self.palette().color(QPalette.ColorRole.PlaceholderText))

    def _fill_rows(self) -> None:
        picked = {item.data(TIME, LINE) for item in self.table.selectedItems()}
        today = datetime.now().astimezone().date()
        muted = self.palette().color(QPalette.ColorRole.PlaceholderText)
        items: list[QTreeWidgetItem] = []
        day: date | None = None
        for line in self._lines:
            if day_of(line) != day:
                day = day_of(line)
                items.append(self._day_item(day_heading(day, today), muted))
            items.append(self._line_item(line, muted))
        self.table.setUpdatesEnabled(False)
        self.table.clear()
        self.table.addTopLevelItems(items)
        for item in items:
            if item.data(TIME, LINE) is None:
                item.setFirstColumnSpanned(True)
        empty = self._empty = self._note_item(muted)
        self.table.addTopLevelItem(empty)
        empty.setFirstColumnSpanned(True)
        for item in items:
            if item.data(TIME, LINE) in picked:
                item.setSelected(True)
        titles = self.table.headerItem()
        advance = self.table.header().fontMetrics().horizontalAdvance
        for column in (TIME, PC, RESULT, BY):
            self.table.resizeColumnToContents(column)
            title = advance(titles.text(column)) + TITLE_ROOM if titles is not None else 0
            self.table.setColumnWidth(column, max(self.table.columnWidth(column), title))
        self.table.setColumnWidth(RESULT, min(self.table.columnWidth(RESULT), RESULT_MOST))
        self.table.setUpdatesEnabled(True)
        self._filter()

    def _day_item(self, text: str, muted: QColor) -> QTreeWidgetItem:
        item = QTreeWidgetItem([text.upper()])
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        font = item.font(TIME)
        font.setBold(True)
        font.setPointSizeF(font.pointSizeF() * 0.85)
        item.setFont(TIME, font)
        item.setForeground(TIME, muted)
        return item

    def _note_item(self, muted: QColor) -> QTreeWidgetItem:
        item = QTreeWidgetItem([""])
        item.setFlags(Qt.ItemFlag.NoItemFlags)
        item.setForeground(TIME, muted)
        return item

    def _line_item(self, line: Line, muted: QColor) -> QTreeWidgetItem:
        result = result_text(line)
        item = QTreeWidgetItem(
            [time_text(line.at), self._pc_name(line), what_text(line), result, who_text(line)]
        )
        item.setData(TIME, LINE, line)
        item.setForeground(TIME, muted)
        item.setToolTip(TIME, check_texts.when_text(line.at))
        item.setToolTip(PC, line.address)
        item.setToolTip(WHAT, what_text(line))
        item.setToolTip(RESULT, result)
        item.setToolTip(BY, who_text(line))
        name, color = _mark(line)
        item.setIcon(RESULT, tabler_icon(name, QColor(themes.status_color(color)), MARK))
        return item

    def _rows(self) -> list[QTreeWidgetItem]:
        found = (self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount()))
        return [item for item in found if item is not None]

    def _matches(self, line: Line, needle: str, since: datetime | None) -> bool:
        if since is not None and line.at < since:
            return False
        host, kind = self.pc.currentData(), self.what.currentData()
        if host and line.host_id != host:
            return False
        if kind and line.command != kind:
            return False
        if not needle:
            return True
        texts = (self._pc_name(line), line.host, line.address, what_text(line), result_text(line),
                 who_text(line), *line.people)  # fmt: skip
        return any(needle in text.casefold() for text in texts)

    def _since(self) -> datetime | None:
        now = datetime.now().astimezone()
        picked = self.when.currentData()
        if picked == TODAY:
            return now.replace(hour=0, minute=0, second=0, microsecond=0)
        if picked in DAYS:
            return now - timedelta(days=DAYS[picked])
        return None

    def _filter(self) -> None:
        needle, since = self.search.text().strip().casefold(), self._since()
        shown, heading = 0, None
        under = 0
        for item in self._rows():
            line = item.data(TIME, LINE)
            if isinstance(line, Line):
                hidden = not self._matches(line, needle, since)
                item.setHidden(hidden)
                shown += not hidden
                under += not hidden
            elif item is not self._empty:
                if heading is not None:
                    heading.setHidden(not under)
                heading, under = item, 0
        if heading is not None:
            heading.setHidden(not under)
        total, empty = len(self._lines), self._empty
        if empty is None:
            return
        empty.setText(TIME, _("Nothing done on this list yet") if not total
                      else _("No line matches"))  # fmt: skip
        empty.setHidden(shown > 0)
        if shown == total:
            self.count.setText(ngettext("{n} line", "{n} lines", total).format(n=total))
        else:
            self.count.setText(_("{shown} of {total} lines").format(shown=shown, total=total))
        self._update()

    def _update(self) -> None:
        self.copy_button.setEnabled(bool(self.lines_shown()))
