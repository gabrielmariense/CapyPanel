from PySide6.QtCore import (
    QAbstractItemModel,
    QEvent,
    QModelIndex,
    QPersistentModelIndex,
    QPoint,
    QRect,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import QKeyEvent, QMouseEvent, QPainter
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QHeaderView,
    QPushButton,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidgetItem,
    QVBoxLayout,
    QWidget,
)

from capypanel.core.i18n import _
from capypanel.ui.notes import notes
from capypanel.ui.printers_tool.status import DEFAULT_REASONS, Reason
from capypanel.ui.tables import grid_table, with_buttons

HERE, NOTIFY = 1, 2
_REASON = Qt.ItemDataRole.UserRole


def _meanings() -> dict[Reason, str]:
    return {
        Reason.STOPPED: _("Stopped: the printer stopped without saying why."),
        Reason.OFFLINE: _("Offline: it didn't answer the Refresh."),
        Reason.LOW: _("Supply low: at or below the Low supply level, under Supplies."),
        Reason.PRINTER_ERROR: _(
            "Printer error: it paused, and its own alert in Details is critical."
        ),  # fmt: skip
    }


class CentredTick(QStyledItemDelegate):
    def paint(
        self,
        painter: QPainter,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> None:
        opt = QStyleOptionViewItem(option)
        self.initStyleOption(opt, index)
        widget = opt.widget  # type: ignore[attr-defined]
        style = widget.style() if widget else QApplication.style()
        box = style.subElementRect(QStyle.SubElement.SE_ItemViewItemCheckIndicator, opt, widget)
        opt.features &= ~QStyleOptionViewItem.ViewItemFeature.HasCheckIndicator  # type: ignore[attr-defined]
        opt.text = ""  # type: ignore[attr-defined]
        style.drawControl(QStyle.ControlElement.CE_ItemViewItem, opt, painter, widget)
        tick = QStyleOptionViewItem(opt)
        tick.rect = QRect(QPoint(0, 0), box.size() if box.width() > 0 else QSize(16, 16))  # type: ignore[attr-defined]
        tick.rect.moveCenter(option.rect.center())  # type: ignore[attr-defined]
        on = index.data(Qt.ItemDataRole.CheckStateRole) in (Qt.CheckState.Checked, 2)
        flags = tick.state & ~(QStyle.StateFlag.State_On | QStyle.StateFlag.State_Off)  # type: ignore[attr-defined]
        tick.state = flags | (QStyle.StateFlag.State_On if on else QStyle.StateFlag.State_Off)  # type: ignore[attr-defined]
        style.drawPrimitive(QStyle.PrimitiveElement.PE_IndicatorItemViewItemCheck, tick, painter,
                            widget)  # fmt: skip

    def editorEvent(
        self,
        event: QEvent,
        model: QAbstractItemModel,
        option: QStyleOptionViewItem,
        index: QModelIndex | QPersistentModelIndex,
    ) -> bool:
        clicked = (
            isinstance(event, QMouseEvent)
            and event.type() == QEvent.Type.MouseButtonRelease
            and event.button() == Qt.MouseButton.LeftButton
            and option.rect.contains(event.position().toPoint())  # type: ignore[attr-defined]
        )
        pressed = isinstance(event, QKeyEvent) and event.key() in (
            Qt.Key.Key_Space,
            Qt.Key.Key_Select,
        )
        if not (clicked or pressed):
            # The press and double-click a click brings stay here, so they never tick twice.
            return isinstance(event, QMouseEvent) and event.type() in (
                QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonDblClick
            )  # fmt: skip
        on = index.data(Qt.ItemDataRole.CheckStateRole) in (Qt.CheckState.Checked, 2)
        state = Qt.CheckState.Unchecked if on else Qt.CheckState.Checked
        return model.setData(index, state, Qt.ItemDataRole.CheckStateRole)


class WarningsTable(QWidget):
    changed = Signal()

    def __init__(self, here: frozenset[Reason], notify: frozenset[Reason]) -> None:
        super().__init__()
        self.table = table = grid_table([_("Reason"), _("In CapyPanel"), _("Windows notification")])
        table.setSelectionMode(QAbstractItemView.SelectionMode.NoSelection)
        table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectItems)
        head = table.headerItem()
        delegate = CentredTick(table)
        for column in (HERE, NOTIFY):
            head.setTextAlignment(column, Qt.AlignmentFlag.AlignCenter)
            table.setItemDelegateForColumn(column, delegate)
        words = {reason: reason.words() for reason in Reason}
        order = sorted(Reason, key=lambda r: words[r].casefold())
        for reason in order:
            row = QTreeWidgetItem([words[reason], "", ""])
            row.setData(0, _REASON, reason.value)
            row.setFlags(row.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            table.addTopLevelItem(row)
        meanings = _meanings()
        self.meanings = notes(*(meanings[r] for r in order if r in meanings))
        self.restore = QPushButton(_("&Restore default"))
        self._tick(here, notify, say=False)
        header = table.header()
        header.setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        widest = max(header.fontMetrics().horizontalAdvance(head.text(c)) for c in (HERE, NOTIFY))
        for column in (HERE, NOTIFY):
            header.setSectionResizeMode(column, QHeaderView.ResizeMode.Fixed)
            table.setColumnWidth(column, widest + 48)
        table.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        table.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        row_h = table.sizeHintForRow(0)
        if row_h <= 0:
            row_h = table.fontMetrics().height() + 16  # the stylesheet pads each row
        table.setFixedHeight(
            header.sizeHint().height() + table.topLevelItemCount() * row_h
            + 2 * table.frameWidth()
        )  # fmt: skip
        self.restore.clicked.connect(lambda: self._tick(DEFAULT_REASONS, DEFAULT_REASONS))
        table.itemChanged.connect(self._ticked)
        column = QVBoxLayout(self)
        column.setContentsMargins(0, 0, 0, 0)
        column.addWidget(
            notes(_("Which reasons count as a warning. The table's Status always shows every one."))
        )
        column.addWidget(with_buttons(table, [self.restore]))
        column.addWidget(self.meanings)

    def _rows(self) -> list[tuple[Reason, QTreeWidgetItem]]:
        items = (self.table.topLevelItem(i) for i in range(self.table.topLevelItemCount()))
        return [(Reason(item.data(0, _REASON)), item) for item in items if item is not None]

    def _ticked_in(self, column: int) -> frozenset[Reason]:
        return frozenset(
            r for r, item in self._rows() if item.checkState(column) == Qt.CheckState.Checked
        )

    def here(self) -> frozenset[Reason]:
        return self._ticked_in(HERE)

    def notify(self) -> frozenset[Reason]:
        return self._ticked_in(NOTIFY)

    def _tick(self, here: frozenset[Reason], notify: frozenset[Reason], say: bool = True) -> None:
        self.table.blockSignals(True)
        for reason, item in self._rows():
            for column, chosen in ((HERE, here), (NOTIFY, notify)):
                state = Qt.CheckState.Checked if reason in chosen else Qt.CheckState.Unchecked
                item.setCheckState(column, state)
        self.table.blockSignals(False)
        self.table.viewport().update()
        self._update()
        if say:
            self.changed.emit()

    def _ticked(self, *_args: object) -> None:
        if self.table.signalsBlocked():
            return
        self._update()
        self.changed.emit()

    def _update(self) -> None:
        self.restore.setEnabled((self.here(), self.notify()) != (DEFAULT_REASONS, DEFAULT_REASONS))
