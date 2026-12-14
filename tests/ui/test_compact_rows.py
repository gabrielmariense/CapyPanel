from collections.abc import Iterator
from pathlib import Path

import pytest
from capywindow import CapyWindow
from PySide6.QtWidgets import QApplication

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import HostList
from capypanel.ui import rows


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, office = HostList().add_group("Office")
    for number in (1, 2):
        hl, _host = hl.add_host(f"PC-{number}", office.id, address=f"192.0.2.{number}")
    listfile.save(tmp_path / "office.json", hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(tmp_path / "office.json")
    win.show_tool("hosts")
    yield win
    win.close()


def _row_height(window: CapyWindow) -> int:
    table = window.hosts.table
    QApplication.processEvents()
    item = table.topLevelItem(0)
    assert item is not None
    return table.visualItemRect(item).height()


def test_compact_rows_take_a_quarter_off_table_rows_and_are_kept(window: CapyWindow) -> None:
    normal = _row_height(window)
    dialog = window.settings_dialog()
    choice = dialog.general.rows
    assert [choice.itemText(i) for i in range(choice.count())] == ["Normal", "Compact"]
    assert choice.currentData() == settings.ROWS_NORMAL
    choice.setCurrentIndex(choice.findData(settings.ROWS_COMPACT))
    assert window.prefs[settings.ROWS_KEY] == settings.ROWS_COMPACT and rows.compact()
    assert _row_height(window) == pytest.approx(normal * rows.SHARE, abs=1)
    assert rows.gap(6) == 3 and rows.gap(1) == 1
    choice.setCurrentIndex(choice.findData(settings.ROWS_NORMAL))
    assert _row_height(window) == normal and not rows.compact()
    dialog.close()


def test_a_window_opened_with_compact_saved_starts_compact(
    qapp: QApplication, tmp_path: Path
) -> None:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1, "rows": "compact"})
    assert rows.compact()
    win.close()
