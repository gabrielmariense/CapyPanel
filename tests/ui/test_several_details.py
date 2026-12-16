from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import pytest
from capywindow import CapyWindow
from PySide6.QtCore import QRect, Qt
from PySide6.QtGui import QFontMetrics, QIcon, QImage, QPainter
from PySide6.QtTest import QTest
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QLabel,
    QMenu,
    QStyleOptionViewItem,
    QWidget,
)

from capypanel.core import settings
from capypanel.core.hosts import listfile
from capypanel.core.hosts.model import HostList
from capypanel.core.remote import access, identity, places, power, services, sessions
from capypanel.core.remote.access import Reason, RemoteError
from capypanel.core.remote.sessions import Session
from capypanel.core.remote.status import Status
from capypanel.ui import checks as check_texts
from capypanel.ui.hosts_tool.host_state import PendingPower
from capypanel.ui.hosts_tool.several_details import HostsView, SeveralRow
from capypanel.ui.list_workspace.details import MENU_GAP, MENU_ICON
from capypanel.ui.printers_tool.details import PrinterDetailsPanel
from capypanel.ui.ssh_tool.details import SshDetailsPanel
from capypanel.ui.themes import engine as themes

ANA = Session("ana", "", "console", "active", None, session_id=1, locked=False)
BRUNO = Session("bruno", "", "rdp", "disconnected", None, session_id=2)


@pytest.fixture(autouse=True)
def no_real_calls(monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("a test reached a real Windows call")

    for module, name in ((identity, "check"), (sessions, "read_sessions"), (sessions, "log_off"),
                         (power, "restart"), (power, "shut_down"), (power, "cancel"),
                         (services, "restart_service"), (access, "check_reachable"),
                         (places, "open_folder"), (places, "open_console")):  # fmt: skip
        monkeypatch.setattr(module, name, refuse)


@pytest.fixture
def window(qapp: QApplication, tmp_path: Path) -> Iterator[CapyWindow]:
    (tmp_path / settings.PORTABLE_MARKER).touch()
    hl, lab = HostList().add_group("Lab A")
    hl, front = hl.add_group("Front desk")
    for name, address, group in [("Desk 1", "192.0.2.1", lab.id), ("Desk 2", "192.0.2.2", lab.id),
                                  ("Desk 3", "192.0.2.3", front.id),
                                  ("Desk 4", "192.0.2.4", "")]:  # fmt: skip
        hl, _host = hl.add_host(name, group, address=address)
    path = tmp_path / "lab.json"
    listfile.save(path, hl, expected=None)
    win = CapyWindow(settings.resolve_paths(tmp_path), {"schema": 1})
    win.hosts.open_list(path)
    yield win
    win.close()


def _ids(win: CapyWindow) -> dict[str, str]:
    assert win.hosts.document is not None
    return {h.name: h.id for h in win.hosts.document.hosts.hosts}


def _known(win: CapyWindow) -> tuple[datetime, datetime]:
    tool, ids = win.hosts, _ids(win)
    later = datetime.now(UTC).replace(microsecond=0)
    sooner = later - timedelta(minutes=18)
    unreachable = RemoteError(Reason.UNREACHABLE, 53)
    tool._status_found[ids["Desk 1"]] = (Status.ONLINE, later, None)  # noqa: SLF001
    tool._status_found[ids["Desk 2"]] = (Status.ONLINE, sooner, None)  # noqa: SLF001
    tool._status_found[ids["Desk 3"]] = (Status.OFFLINE, later, None)  # noqa: SLF001
    tool._users_found[ids["Desk 1"]] = ((ANA, BRUNO), None, later)  # noqa: SLF001
    tool._users_found[ids["Desk 2"]] = ((), None, sooner)  # noqa: SLF001
    tool._users_found[ids["Desk 3"]] = (None, unreachable, later)  # noqa: SLF001
    at = later + timedelta(minutes=10)
    tool._pending[ids["Desk 2"]] = PendingPower(True, at, later)  # noqa: SLF001
    return sooner, at


def _select_all(win: CapyWindow) -> None:
    win.hosts.table.select_ids(_ids(win).values())


def _texts(win: CapyWindow, name: str) -> list[str]:
    page = win.hosts.details._scroll.widget()  # noqa: SLF001
    assert page is not None
    return [label.text() for label in page.findChildren(QLabel, name)]


def test_several_hosts_show_where_when_counts_who_and_every_host(window: CapyWindow) -> None:
    sooner, at = _known(window)
    _select_all(window)
    details = window.hosts.details
    assert _texts(window, "severalTitle") == ["4 hosts selected"]
    hints = _texts(window, "hint")
    first, last = check_texts.clock_text(sooner), check_texts.clock_text(at - timedelta(minutes=10))
    assert hints[:2] == [
        "In 3 groups: Lab A, Front desk, No group",
        f"Checked between {first} and {last}.",
    ]
    counts = _texts(window, "severalCounts")[0]
    assert "2 online" in counts and "1 offline" in counts and "1 not checked" in counts
    assert counts.index("online") < counts.index("offline") < counts.index("not checked")
    assert _texts(window, "severalPending") == ["1 host with a pending restart"]
    assert "2 people on 1 host: 1 active, 1 disconnected." in hints
    assert "No one on 1 host; 2 not read." in hints
    hosts = details.hosts_list
    assert hosts is not None
    assert hosts.row_texts() == [
        ("Desk 1", "ana, bruno (disconnected)"),
        ("Desk 3", "Unreachable"),
        ("Desk 4", "not read"),
        ("Desk 2", "No one"),
    ]
    model = hosts.model()
    tip = model.data(model.index(3, 0), Qt.ItemDataRole.ToolTipRole)
    assert tip == f"Desk 2\nNo one\nRestart at {check_texts.clock_text(at)}"


def test_never_checked_hosts_say_so_and_a_group_line_needs_a_group(window: CapyWindow) -> None:
    ids = _ids(window)
    window.hosts.table.select_ids([ids["Desk 1"], ids["Desk 2"]])
    assert _texts(window, "hint")[:2] == ["In 1 group: Lab A", "Not checked: use Refresh"]
    assert _texts(window, "severalPending") == []
    assert "No one on" not in " ".join(_texts(window, "hint"))
    window.hosts.table.select_ids([ids["Desk 4"], ids["Desk 3"]])
    assert _texts(window, "hint")[0] == "In 2 groups: Front desk, No group"


def test_the_grid_runs_the_menu_s_commands_on_the_selected_hosts(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    _select_all(window)
    tool, details = window.hosts, window.hosts.details
    ran: list[tuple[str, list[str]]] = []
    for name in ("open_tools", "open_several"):
        monkeypatch.setattr(tool, name, lambda c, hosts: ran.append((c, [h.name for h in hosts])))
    refreshed: list[list[str]] = []
    monkeypatch.setattr(tool, "check_hosts",
                        lambda hosts, **_k: refreshed.append([h.name for h in hosts]))  # fmt: skip
    buttons = details.buttons
    assert [buttons[k].text() for k in ("refresh", "commands", "users", "power")] == [
        "Refresh", "Commands", "Users", "Power",
    ]  # fmt: skip
    assert buttons["refresh"].toolTip() == "Refresh 4 hosts"
    buttons["refresh"].click()
    assert sorted(refreshed[0]) == ["Desk 1", "Desk 2", "Desk 3", "Desk 4"]

    share, folder = buttons["quick:c-share"], buttons["quick:user-folder"]
    assert share.isEnabled()
    assert share.toolTip().endswith("Opens a window on each host, the first 10.")
    assert not folder.isEnabled()
    assert folder.toolTip().endswith("One host at a time: select just one to use it.")
    assert buttons["quick:message"].isEnabled()
    share.click()
    assert ran[-1][0] == "c-share" and len(ran[-1][1]) == 4
    buttons["quick:message"].click()
    assert ran[-1][0] == "message" and len(ran[-1][1]) == 4

    details.users_menu.aboutToShow.emit()
    assert [a.text() for a in details.users_menu.actions()] == [
        "Send a message to 4 hosts…", "Log off everyone on 4 hosts…",
    ]  # fmt: skip
    details.users_menu.actions()[1].trigger()
    assert ran[-1][0] == "log-off"
    details.power_menu.aboutToShow.emit()
    assert [a.text() for a in details.power_menu.actions()] == [
        "Wake 4 hosts", "Restart 4 hosts…", "Shut down 4 hosts…", "",
        "Cancel the pending restart on 4 hosts",
    ]  # fmt: skip
    details.commands_menu.aboutToShow.emit()
    groups = [a.text() for a in details.commands_menu.actions()]
    assert groups == ["Check", "Folders", "Admin tools", "Users", "Printers", "Power"]
    printers = details.commands_menu.actions()[4].menu()
    assert isinstance(printers, QMenu)
    printers.actions()[0].trigger()
    assert ran[-1][0] == "spooler"


def test_a_greyed_button_s_icon_takes_the_faded_ink_of_its_words(window: CapyWindow) -> None:
    _select_all(window)
    buttons = window.hosts.details.buttons
    share, folder = buttons["quick:c-share"], buttons["quick:user-folder"]
    assert share.isEnabled() and not folder.isEnabled()
    faded = themes.faded_ink().name()

    def inks(mode: QIcon.Mode) -> set[str]:
        image = folder.icon().pixmap(folder.iconSize(), mode).toImage()
        pixels = (
            image.pixelColor(x, y) for x in range(image.width()) for y in range(image.height())
        )
        return {p.name() for p in pixels if p.alpha() == 255}

    assert faded in inks(QIcon.Mode.Disabled)
    assert faded not in inks(QIcon.Mode.Normal)


def test_buttons_keep_one_host_s_widths_and_its_menus_come_back(window: CapyWindow) -> None:
    _known(window)
    ids = _ids(window)
    _select_all(window)
    details = window.hosts.details
    hosts = details.hosts_list
    assert hosts is not None and hosts.frameShape() == QFrame.Shape.NoFrame
    several = {key: button.width() for key, button in details.buttons.items()}
    commands = details.buttons["commands"]
    drawn = commands.fontMetrics().horizontalAdvance(commands.text()) + MENU_GAP + MENU_ICON
    assert several["commands"] > drawn
    window.hosts.table.select_ids([ids["Desk 1"]])
    assert details.hosts_list is None
    assert {key: details.buttons[key].width() for key in several} == several
    details.power_menu.aboutToShow.emit()
    assert [a.text() for a in details.power_menu.actions()][:2] == ["Wake", "Restart…"]


def test_a_click_on_the_list_never_changes_the_selection(window: CapyWindow) -> None:
    _select_all(window)
    hosts = window.hosts.details.hosts_list
    assert hosts is not None
    before = sorted(window.hosts.table.selected_ids())
    spot = hosts.visualRect(hosts.model().index(1, 0)).center()
    viewport: QWidget = hosts.viewport()
    QTest.mouseClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
    QTest.mouseDClick(viewport, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
    assert sorted(window.hosts.table.selected_ids()) == before
    assert hosts.selectionModel().selectedIndexes() == []


def test_results_redraw_the_page_once_the_second_is_up(window: CapyWindow) -> None:
    _select_all(window)
    tool, ids = window.hosts, _ids(window)
    assert "4 not checked" in _texts(window, "severalCounts")[0]
    now = datetime.now(UTC)
    for name in ("Desk 1", "Desk 2"):
        tool._status_found[ids[name]] = (Status.ONLINE, now, None)  # noqa: SLF001
        tool._result_changed(ids[name])  # noqa: SLF001
    assert "4 not checked" in _texts(window, "severalCounts")[0]
    assert tool._several_timer.isActive()  # noqa: SLF001
    tool._several_timer.stop()  # noqa: SLF001
    tool._show_several()  # noqa: SLF001
    counts = _texts(window, "severalCounts")[0]
    assert "2 online" in counts and "2 not checked" in counts


def test_selecting_several_hosts_reads_nothing(
    window: CapyWindow, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(window.hosts.runner, "read_facts", lambda *_a: pytest.fail("read"))
    _select_all(window)
    assert not window.hosts._facts_timer.isActive()  # noqa: SLF001
    assert window.hosts._run is None  # noqa: SLF001


def test_printers_and_ssh_keep_their_line_for_several(qapp: QApplication) -> None:
    printers = PrinterDetailsPanel()
    printers.show_item(None, 2)
    assert printers._hint.text() == "2 printers selected"  # noqa: SLF001
    assert printers._pages.currentIndex() == 0  # noqa: SLF001
    printers.show_item(None, 0, summary="3 printers shown")
    hint = "3 printers shown\n\nSelect a printer to see its details."
    assert printers._hint.text() == hint  # noqa: SLF001
    ssh = SshDetailsPanel()
    ssh.show_item(None, 3)
    assert ssh._hint.text() == "3 hosts selected"  # noqa: SLF001
    assert ssh._pages.currentIndex() == 0  # noqa: SLF001


def test_a_host_s_name_is_measured_in_the_font_it_is_drawn_in(qapp: QApplication) -> None:
    view = HostsView([SeveralRow("a", "Desk 1")])
    small = view.font()
    small.setPointSizeF(6)
    view.setFont(small)
    view.resize(380, 120)
    image = QImage(380, 40, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    big = painter.font()
    big.setPointSizeF(16)
    painter.setFont(big)
    drawn: list[tuple[int, str]] = []
    real = painter.drawText

    class Watched:
        def __getattr__(self, name: str) -> Any:
            return getattr(painter, name)

        def drawText(self, rect: Any, flags: Any, text: str) -> None:  # noqa: N802 (Qt's name)
            drawn.append((rect.width(), text))
            real(rect, flags, text)

    option = QStyleOptionViewItem()
    view.initViewItemOption(option)
    option.rect = QRect(0, 0, 380, 40)
    view.itemDelegate().paint(Watched(), option, view.model().index(0, 0))  # type: ignore[arg-type]
    painter.end()
    width, name = drawn[0]
    assert name == "Desk 1" and width >= QFontMetrics(big).horizontalAdvance("Desk 1")
