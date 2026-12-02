from collections.abc import Iterator
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import QSize, Qt
from PySide6.QtWidgets import QApplication

from capypanel.core import settings
from capypanel.core.hosts import history, listfile
from capypanel.core.hosts.history import Line, Result
from capypanel.core.hosts.model import HostList
from capypanel.ui.hosts_tool.history_window import (
    PC,
    RESULT,
    TIME,
    TODAY,
    WHAT,
    HistoryWindow,
    result_text,
)

BY = "EXAMPLE\\zed"


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for name, address in [("PC-1", "192.0.2.1"), ("PC-2", "192.0.2.2")]:
        hl, _host = hl.add_host(name, office.id, address=address)
    path = tmp_path / "office.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


def _id(win: CapyWindow, name: str) -> str:
    assert win.hosts.document is not None
    return next(h.id for h in win.hosts.document.hosts.hosts if h.name == name)


def _at(days_ago: int, hour: int = 9) -> datetime:
    local = datetime.now().astimezone().replace(hour=hour, minute=0, second=0, microsecond=0)
    return (local - timedelta(days=days_ago)).astimezone(UTC)


def _line(win: CapyWindow, name: str, command: str, result: Result, days_ago: int,
          **more: object) -> Line:  # fmt: skip
    address = "192.0.2.1" if name == "PC-1" else "192.0.2.2"
    return Line(_at(days_ago), BY, _id(win, name), name, address, command, result, **more)  # type: ignore[arg-type]


def _three(win: CapyWindow) -> list[Line]:
    lines = [
        _line(win, "PC-1", "delete-profile", Result.SKIPPED, 3, people=("rui",)),
        _line(win, "PC-2", "log-off", Result.FAILED, 1, people=("bia",), reason="not-admin"),
        _line(win, "PC-1", "restart", Result.DONE, 0, delay=5),
    ]
    win.hosts.record(lines)
    return lines


def _open(win: CapyWindow, host_id: str | None = None, kind: str | None = None) -> HistoryWindow:
    win.hosts.open_history(kind)
    shown = win.hosts._history_window
    assert isinstance(shown, HistoryWindow)
    if host_id is not None:
        shown.pc.setCurrentIndex(shown.pc.findData(host_id))
    return shown


def _seen(shown: HistoryWindow) -> list[str]:
    rows = (shown.table.topLevelItem(i) for i in range(shown.table.topLevelItemCount()))
    return [" | ".join(item.text(c) for c in range(5)).rstrip(" |")
            for item in rows if item is not None and not item.isHidden()]  # fmt: skip


def test_the_window_groups_the_lists_lines_by_day_newest_first(window: CapyWindow) -> None:
    _three(window)
    shown = _open(window)
    assert shown.windowTitle() == "History of office" and not shown.isModal()
    assert shown.size() == QSize(1100, 640).expandedTo(shown.minimumSizeHint())
    seen = _seen(shown)
    assert seen[0] == "TODAY" and seen[2] == "YESTERDAY" and len(seen) == 6
    assert seen[1].split(" | ")[1:] == ["PC-1", "Restart in 5 minutes", "Done", BY]
    assert seen[3].split(" | ")[1:3] == ["PC-2", "Couldn't log off bia"]
    assert seen[5].split(" | ")[1:4] == ["PC-1", "Profile skipped: rui", "Skipped"]
    assert shown.count.text() == "3 lines"
    assert not shown.table.header().sectionsClickable()
    headings = [shown.table.topLevelItem(i) for i in (0, 2, 4)]
    assert all(h is not None and h.flags() == Qt.ItemFlag.NoItemFlags for h in headings)
    failed = shown.table.topLevelItem(3)
    assert failed is not None and failed.toolTip(RESULT) == failed.text(RESULT)
    assert failed.toolTip(PC) == "192.0.2.2" and not failed.icon(RESULT).isNull()
    shown.close()


def test_filters_by_pc_what_when_and_search_hide_days_left_empty(window: CapyWindow) -> None:
    lines = _three(window)
    shown = _open(window)
    shown.pc.setCurrentIndex(shown.pc.findData(_id(window, "PC-1")))
    assert "YESTERDAY" not in _seen(shown) and shown.count.text() == "2 of 3 lines"
    shown.pc.setCurrentIndex(0)
    shown.what.setCurrentIndex(shown.what.findData("delete-profile"))
    assert len(_seen(shown)) == 2 and "Profile skipped: rui" in _seen(shown)[1]
    shown.what.setCurrentIndex(0)
    shown.when.setCurrentIndex(shown.when.findData(TODAY))
    assert _seen(shown)[0] == "TODAY" and len(_seen(shown)) == 2
    shown.show_only()
    shown.search.setText("BIA")
    assert len(_seen(shown)) == 2 and result_text(lines[1]) in _seen(shown)[1]
    shown.search.setText("nobody here")
    assert _seen(shown) == ["No line matches"] and shown.count.text() == "0 of 3 lines"
    assert not shown.copy_button.isEnabled()
    shown.close()


def test_a_long_pc_name_never_widens_the_window(window: CapyWindow) -> None:
    shown = _open(window)
    least = shown.minimumSizeHint().width()
    long = "RECEPTION-" + "X" * 70
    window.hosts.record([Line(_at(0), BY, "gone", long, "192.0.2.9", "wake", Result.DONE)])
    assert shown.pc.findText(long) > 0 and shown.minimumSizeHint().width() == least
    assert shown.pc.view().minimumWidth() > shown.pc.width()
    shown.close()


def test_the_what_list_groups_kinds_by_tool_under_headings_that_cant_be_picked(
    window: CapyWindow,
) -> None:
    shown = _open(window)
    texts = [shown.what.itemText(i) for i in range(shown.what.count())]
    assert texts[:3] == ["All commands", "HOSTS", "Restart"]
    assert texts[-2:] == ["PROFILE CLEANUP", "Delete profiles"]
    model = shown.what.model()
    heading = model.index(1, 0)
    assert not model.flags(heading) & Qt.ItemFlag.ItemIsEnabled
    assert [shown.when.itemText(i) for i in range(shown.when.count())] == [
        "Today", "Last 7 days", "Last 30 days", "Any time"
    ]  # fmt: skip
    assert shown.when.currentText() == "Any time" and shown.pc.currentText() == "All PCs"
    shown.close()


def test_opening_again_brings_the_same_window_with_the_asked_filter_and_lines_come_live(
    window: CapyWindow,
) -> None:
    _three(window)
    shown = _open(window)
    shown.table.topLevelItem(1).setSelected(True)  # type: ignore[union-attr]
    again = _open(window, _id(window, "PC-2"))
    assert again is shown and shown.pc.currentText() == "PC-2"
    assert shown.count.text() == "1 of 3 lines"
    shown.show_only()
    window.hosts.record([_line(window, "PC-2", "wake", Result.DONE, 0)])
    assert shown.count.text() == "4 lines"
    picked = [item.text(WHAT) for item in shown.table.selectedItems()]
    assert picked == ["Restart in 5 minutes"]
    shown.close()


def test_opening_the_window_reads_lines_others_wrote_since_the_list_opened(
    window: CapyWindow,
) -> None:
    _three(window)
    rui = history.places(window.hosts.list_path(), window.hosts._user_dir, "rui@EXAMPLE")
    theirs = replace(_line(window, "PC-2", "wake", Result.DONE, 0), by="EXAMPLE\\rui")
    history.write(rui, [theirs])
    shown = _open(window)
    assert shown.count.text() == "4 lines"
    shown.close()


def test_copy_takes_the_picked_lines_or_every_line_shown_with_its_day(
    window: CapyWindow,
) -> None:
    _three(window)
    shown = _open(window)
    shown.copy()
    rows = QApplication.clipboard().text().splitlines()
    assert rows[0].split("\t") == ["Day", "Time", "PC", "What", "Result", "By"]
    assert len(rows) == 4 and rows[1].split("\t")[2:4] == ["PC-1", "Restart in 5 minutes"]
    first = shown.table.topLevelItem(1)
    assert first is not None and rows[1].split("\t")[1] == first.text(TIME)
    assert rows[1].split("\t")[0] not in ("Today", "TODAY")
    shown.table.topLevelItem(3).setSelected(True)  # type: ignore[union-attr]
    shown.copy()
    rows = QApplication.clipboard().text().splitlines()
    assert len(rows) == 2 and rows[1].split("\t")[3] == "Couldn't log off bia"
    shown.close()


def test_an_empty_history_says_so_and_the_kept_here_line_shows_only_when_it_applies(
    window: CapyWindow,
) -> None:
    shown = _open(window)
    assert _seen(shown) == ["Nothing done on this list yet"] and shown.count.text() == "0 lines"
    assert shown.only_here.isHidden()
    titles, advance = shown.table.headerItem(), shown.table.header().fontMetrics().horizontalAdvance
    assert titles is not None
    for column in range(shown.table.columnCount()):
        assert shown.table.columnWidth(column) > advance(titles.text(column)), titles.text(column)
    shown.close()
    own = window.hosts._history_places().own
    own.parent.mkdir(parents=True, exist_ok=True)
    own.write_bytes(b"")
    shown = _open(window)
    assert not shown.only_here.isHidden()
    shown.close()


def test_it_opens_on_one_kind_when_asked_and_view_history_has_ctrl_h(
    window: CapyWindow, tmp_path: Path
) -> None:
    _three(window)
    window.hosts.open_history("restart")
    shown = window.hosts._history_window
    assert isinstance(shown, HistoryWindow) and shown.what.currentData() == "restart"
    assert shown.help_button.place() == "commands-the-history"
    a = window.hosts.commands
    assert a.show_history.shortcut().toString() == "Ctrl+H" and a.show_history.isEnabled()
    assert a.show_history in window.hosts.view_actions()[-1]
    a.show_history.trigger()
    assert shown.what.currentData() is None and window.hosts._history_window is shown
    other = tmp_path / "lab.json"
    listfile.save(other, HostList(), expected=None)
    window.hosts.open_list(other)
    assert not shown.isVisible()
    window.hosts.open_history()
    again = window.hosts._history_window
    assert isinstance(again, HistoryWindow) and again is not shown
    assert again.windowTitle() == "History of lab"
    again.close()
