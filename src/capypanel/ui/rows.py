from PySide6.QtCore import QModelIndex, QObject, QPersistentModelIndex, QSize, Signal
from PySide6.QtWidgets import QAbstractItemView, QStyledItemDelegate, QStyleOptionViewItem

SHARE = 0.75


class _Switch(QObject):
    changed = Signal()


_switch: _Switch | None = None
_compact = False


def switch() -> _Switch:
    global _switch
    if _switch is None:
        _switch = _Switch()
    return _switch


def compact() -> bool:
    return _compact


def set_compact(on: bool) -> None:
    global _compact
    if on == _compact:
        return
    _compact = on
    switch().changed.emit()


def gap(normal: int) -> int:
    return max(1, normal // 2) if _compact else normal


class RowDelegate(QStyledItemDelegate):
    def __init__(self, view: QAbstractItemView) -> None:
        super().__init__(view)
        switch().changed.connect(view.doItemsLayout)

    def sizeHint(
        self, option: QStyleOptionViewItem, index: QModelIndex | QPersistentModelIndex
    ) -> QSize:
        size = super().sizeHint(option, index)
        if _compact:
            size.setHeight(round(size.height() * SHARE))
        return size
